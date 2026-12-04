"""Seal three bounded intervention examples against actual state and paid-selection receipts."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path

from ..function.actions import walk
from ..storage import ROOT,NOTES,checksum,write_json

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def part(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def select_trace(record,*names):
    return {k:record[k]["row_sha256"] for k in names}

def prepare(directory,verification=None,encounters=None):
    directory=Path(directory)
    source=directory/'intervention-golden-traces.json'
    traces=json.loads(source.read_bytes())['traces']
    for name,row in traces.items():
        if part({k:v for k,v in row.items() if k!='row_sha256'})!=row['row_sha256']:raise ValueError(('modified trace',name))
    spell=traces['scc-success-and-grant-on']['source_parameters']
    thirty=walk(spell['initial'],spell['events'],seed=spell['seed'],rules={'barbs_range_ft':30})
    saved=traces['scc-success-and-grant-off']
    expected=[r['raw'] for r in saved['result'] if r['measure']=='success']
    now=[json.dumps(s['outcome']['success']) for s in thirty['transitions'] if s['kind']=='outcome']
    if now!=expected or now!=['true','false'] or thirty['final']['actors']['bard']['slots']!=[2]:raise ValueError('range control failed')
    on_trace=traces['scc-success-and-grant-on']
    on=[r['raw'] for r in on_trace['result'] if r['measure']=='success']
    if on!=['false','true']:raise ValueError('paid reaction trace differs')
    payment=NOTES/'barbs-purchases-redeemed-strict.csv';source_code=NOTES/'barbs_purchases.py'
    with payment.open(encoding='utf-8-sig',newline='') as f:
        picks=[r for r in csv.DictReader(f) if r['身份']=='Artificer' and r['等级']=='4' and r['条件路线']=='fey']
    if len(picks)!=2:raise ValueError('missing matched alternatives for the two parties')
    pay_evidence=json.loads((NOTES/'barbs-purchases-redeemed-strict-run.json').read_bytes())
    if checksum(NOTES/pay_evidence['archive'])!=pay_evidence['sha256']:raise ValueError('paid alternative archive changed')
    baseline=traces['two-standards-on'];par=baseline['source_parameters'];e=par['events']
    predicted=('start_turn','Banner of Life','advance','start_turn','Banner of Life','short_rest','dawn')
    if tuple(q['action'] for q in e)!=predicted:raise ValueError('the original schedule changed')
    # Retain all real actions and rolls. Put the same actual short rest between the two fights.
    order=[0,1,2,5,3,4,6]
    compared=walk(par['initial'],[e[i] for i in order],seed=par['seed'])
    bearer=compared['final']['actors']['bearer']
    original_final=baseline['state'][baseline['step'][-1]['after_id']]
    if (original_final['leadership'],original_final['life_charges'],bearer['leadership'],bearer['life_charges'])!=(17,3,14,3):raise ValueError('short rest/carry control failed')
    if compared['final']['actors']['patient']['hp']!=42:raise ValueError('same actual healing not conserved')
    current_path=Path(verification) if verification is not None else directory/'function-current-verification.json'
    current=json.loads(current_path.read_bytes())
    if verification is not None:
        candidates=(directory/'function-current.sqlite3.next',directory/'function-current.sqlite3')
        if not any(f.is_file() and checksum(f)==current['sha256'] for f in candidates):raise ValueError('staged verification has no matching measured database')
    sample=next(c for c in current['changes'] if c['identity']=="Warlord/Chieftain's Presence/KT-CLL" and c['level']==5 and c['team']=='mixed')
    flag_scope={k:v for k,v in current['changes_coverage'].items() if 'Warlord/' in k}
    if not current['functional_joint_complete'] or len(flag_scope)!=18 or any(v!=list(range(5,21)) for v in flag_scope.values()):
        raise ValueError('source-316 joint measurement incomplete')
    actor_levels=sum(map(len,flag_scope.values()))
    flag_counts={'actor_levels':actor_levels,'day_confirmations':actor_levels*20,
                'field_confirmations':actor_levels*92,'controlled_cases':actor_levels*44}
    schedule_path=directory/'function-scenario-controls.json'
    schedules=json.loads(schedule_path.read_bytes())
    carried={}
    for key,routes in schedules['same_paid_roster_and_real_stock'].items():
        carried[key]={}
        for actor,result in routes.items():
            if result['confirmation_seed']!=870251 or len(result['means'])!=26 or len(result['initial_and_final'])!=2:
                raise ValueError(('incomplete campaign handoff',key,actor))
            carried[key][actor]={'first':result['means'][0],'second':result['means'][13],'policy':result['policy']}
    required={'10/11/none','10/11/short','10/11/long','11/10/none'}
    if set(carried)!=required or not (carried['10/11/none']['candidate']['second']<
            carried['10/11/short']['candidate']['second']<carried['10/11/long']['candidate']['second']):
        raise ValueError('same inventory and recovery comparison failed')
    combined={task:[{k:row[k] for k in ('actor','world','samples','seed','policy') if k in row}|
                    {'mean':row['mean'][0] if isinstance(row['mean'],list) else row['mean']}
                    for row in proof['outcomes']] for task,proof in schedules['combination'].items()}
    new_frames={'scc_range_30':thirty,'same_day_short_rest_before_second_fight':compared}
    frames=directory/'intervention-additional-traces.json';write_json(frames,new_frames)
    cases=[
        {'type':'ban_or_reprice_and_restore_real_preparation','scope':'40-foot hostile hit, other ally at 20 feet; and an archived Artificer level 4 paid build in the mixed/fixed-Bard parties',
         'actual_resource':'r1/spell/SCC/Silvery%20Barbs','actual_paid_comparison':'Replace the qualifying actual Evocation Adept half-feat with Fey Touched: Misty Step + Silvery Barbs or Misty Step + Bless. Independently prepared spells survive.',
         'eligible_fraction':picks[0]['原构筑中真实可换选择份额'],'samples_per_confirmation':int(picks[0]['每组确认样本']),
         'same_reference':'matched pre-purchase Artificer and the alternate purchase, same day/field/party for each row; the isolated action has the same bard/hostile/beneficiary and same faces.',
         'reused':select_trace(traces,'scc-success-and-grant-on','scc-success-and-grant-off'),'new_evaluation':'one unchanged event sequence with a 30-ft radius, no other scenario was re-run',
         'observed':{'range60_hostile_hit':False,'range60_ally_check':True,'range60_cost':'one first-level slot and the bard reaction','ban_or_30ft_hostile_hit':True,'ban_or_30ft_ally_check':False,'ban_or_30ft_slots_remaining':[2],
              'archived_paid_data':picks,'matched_action_30_hash':part(thirty)},
         'evidence':[{'path':payment.relative_to(ROOT).as_posix(),'sha256':checksum(payment)},
                     {'path':(NOTES/pay_evidence['archive']).relative_to(ROOT).as_posix(),'sha256':pay_evidence['sha256']},
                     {'path':source_code.relative_to(ROOT).as_posix(),'sha256':checksum(source_code)}],
         'limitation':'The paid-build study is version-labelled historical evidence; the 40-ft action is a current typed positive/negative test, not a 30-ft population rerank.'},
        {'type':'publication_with_new_resources','source':'KibblesWarlordPlayerPack, digital publication 316','scope':'Four items together on legal preselected equipment, all 18 Warlord/shelf identities at levels 5–20; two isolated pairs test positive and absent items.',
         'reference':'same named Warlord, same shelf, ordinary replacement and fixed Bard; no qualifying non-Warlord attunement in the tested parties',
         'reused':select_trace(traces,'formation-on','formation-off','two-standards-on','two-standards-off'),
         'new_evaluation':'none; existing real same-party on/off replays are retained',
         'observed':{'formation':{'mark_ft':90,'normal_unavailable':True,'paid_range_ft':120,'fear_save_without':False,'fear_save_within_30_ft':True},
             'life_and_everlasting':{'two_real_turn_start_dice':[2,3],'life_spent':{'charges':2,'leadership':5,'bonus_actions':2},'construct_HP_from_0':[20,42],'no_item_final_HP':0},
             'actual_function_module_counts':flag_counts,'matched_level_example':sample},
         'evidence':[{'path':'function-current-verification.json','sha256':checksum(current_path)},{'path':'function-current.sqlite3','sha256_at_receipt':current['sha256']},
             {'path':'docs/work-notes/published-coverage/warlord-banners.json','sha256':checksum(NOTES/'warlord-banners.json')}],
         'limitation':'This example certifies the named function correction and native resource actions. Its parent receipt may separately await score gates or unrelated domain replays.'},
        {'type':'same_day_order_and_rest','scope':'One bearer, one construct patient at 60 ft; the same seven time/turn/action events including one completed short rest and one dawn.',
         'reference':'same original party state, two true distinct turn starts, fixed dice and seed 119; both legal heals retained',
         'reused':select_trace(traces,'two-standards-on'),'new_evaluation':'One reordered execution only; no stored score was reweighted as a substitute for play.',
         'observed':{'original_order':list(range(7)),'new_order':order,'original_final_leadership':17,'new_final_leadership':14,
             'both_final_charges':3,'both_total_healing_HP':42,'reason':'Rest after both fights refills after the last three Leadership Dice are spent. Moving that rest earlier prevents the second zero-pool refund and puts those three dice after recovery. Only dawn recharges the item.','new_frame_hash':part(compared)},
         'referenced_action_program':{'path':'strength/function/actions.py','sha256':checksum(ROOT/'strength/function/actions.py')},
         'limitation':'The encounter comparison applies to the named two days, paid party and fixed preparation. Other schedules can be evaluated with the same interpreter and their own duty mix.'}]
    schedule_source={'path':schedule_path.name,'sha256':checksum(schedule_path)}
    selective=combined.get('control.6.0',[])
    actual={(r['world'],r['actor']):r['mean'] for r in selective}
    if not (abs(actual['before','candidate']-.35)<1e-9 and abs(actual['after','candidate']-.30)<1e-9):
        raise ValueError('unverified actual skill substitution')
    cases[0]['matched_combination']={'resources':schedules['joint_typed_changes']['resources'],'outcomes':combined,'evidence':schedule_source}
    cases[-1]['campaign_replay']={'level':12,'validation_samples':48,'validation_seed':870251,
        'order_and_recovery':carried,'state_trace':'same_paid_roster_and_real_stock/*/{candidate,reference}/initial_and_final',
        'evidence':schedule_source}
    within_path=Path(encounters) if encounters is not None else directory/'function-within-day-controls.json'
    within=json.loads(within_path.read_bytes())
    if (within['identity'],within['level'],within['confirmations'],within['each'])!=('base:Warlord/KT-CLL',12,[870251,431887],512):
        raise ValueError('the within-day matched sample changed')
    exact={}
    for r in within['measurements']:
        k=(r['team'],'/'.join(r['order']),r['rest_between'])
        if k in exact or r['other_terms_unchanged']!=108 or not r['observations']:raise ValueError(('within-day projection',k))
        for ob in r['observations']:
            if len(ob['confirmations'])!=2 or any(x[arm]['n']!=512 for x in ob['confirmations'] for arm in ('before','after')):raise ValueError(('within-day confirmation',k))
        exact[k]=(r['task_pp'],r['difference_pp'])
    forward='arcane_council/harbour';reverse='harbour/arcane_council'
    for team,loss in (('mixed',-12.7685546875),('bard',-1.07421875)):
        if any(exact[team,order,'printed'][1]!=0 for order in (forward,reverse)) or exact[team,reverse,'long'][1]!=0 or exact[team,forward,'long'][1]!=loss:
            raise ValueError(('unverified deadline or action ordering',team))
    cases[-1]['within_one_adventure_day']={'identity':within['identity'],'level':within['level'],'task':'day.12',
        'confirmation_seeds':within['confirmations'],'samples_per_confirmation':512,'unchanged_other_terms':108,
        'same_gate_cap_start':sorted({r['cap_start'] for r in within['measurements']}),
        'outcomes':[{'team':k[0],'encounter_order':k[1],'interval':k[2],'task_seat_pp':values[0],'difference_pp':values[1]} for k,values in sorted(exact.items())],
        'mechanism':'A long rest after the council expires the harbour commitment. Completing the harbour first retains it. Reversing the visits with the printed rest leaves both team outcomes equal.',
        'evidence':{'path':'function-within-day-controls.json','sha256':checksum(within_path)}}
    report={'complete':True,'completion_applies_to':'the three named, bounded acceptances; no universal houserule coverage is claimed',
            'scope_authority':json.loads((directory/'public-scope-ready.json').read_bytes())['authoritative']['scope'],
            'paired_traces':{'path':source.name,'sha256':checksum(source),'source_table':'function-causal.sqlite3::trial/step/cost/result/link/state','original_count':len(traces)},
            'new_traces':{'path':frames.name,'sha256':checksum(frames),'count':2},'cases':cases}
    write_json(directory/'intervention-acceptance.json',report)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--verification',type=Path);p.add_argument('--encounters',type=Path)
    opts=p.parse_args();result=prepare(opts.directory,opts.verification,opts.encounters);print(result['complete'],len(result['cases']))
