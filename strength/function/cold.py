"""Run bounded original task coordinates from printed rules into an independent work directory."""
from __future__ import annotations
from argparse import ArgumentParser
from copy import deepcopy
from functools import cache
import gzip,hashlib,json,math,os,sys
from pathlib import Path
from .core import ROOT,REF,FIXED,PUB,packed,sha,tier
from .cold_context import Cold,FLAGS
from .replay import envelope,options,packet,execute
from .source_programs import MODEL
from strength.storage import atomic_bytes,write_json

SAMPLES=(2048,512);SCREENS=(160,48);FIELD_SCREENS=(128,48)
TRAIN=290117
CONFIRMS={'official':(870251,1208749),'publisher':(870251,431887),'field':(1512201,8804107)}
PILOTS=(7102403,6417211)

def coordinates(level):
    """Physical calendar and outcome tests; free/occupied action is only available for the six defined posts."""
    start=5*(tier(level)-1)
    for d in range(start,start+5):
        for team in ('mixed','bard'):
            for rep in (0,1):yield ('day',d,0,False,team,rep)
    for job in range(17):
        for branch in (0,1):
            for locked in ((False,True) if job<6 else (False,)):
                for rep in (0,1):yield ('field',job,branch,locked,'mixed',rep)

def requested(context,identity,level,environment,changes,samples=None,screen=None):
    co=context._cohort(identity,level)
    context.ensure_world(4 if context.executable(identity,level)=='warlord316' else co)
    cfg=envelope(changes);opt=options(cfg)
    from .rules import SCC,BANNERS
    supported=set(BANNERS.values())|{SCC}
    for instruction in cfg['resources']:
        if instruction['id'] not in supported and not (instruction['op']=='add' and any(x['resource_id']==instruction['id'] for x in opt['custom'])):
            raise ValueError(('requires a funded action or an identified access adapter',instruction))
    if context.executable(identity,level)=='warlord316' and not any(r['id'].split('/')[-1].lower().startswith('banner') for r in cfg['resources']):
        from .rules import BANNERS
        if not any(r['id'] in BANNERS.values() for r in cfg['resources']):opt.update(flags=set(FLAGS),before_flags=set(FLAGS))
    return dict(co=co,identity=identity,lv=level,env=environment,opts=opt,samples=samples or SAMPLES[int(bool(co))],
                screen=screen,noted=cfg)

def one_packet(context,r,subset,*,plan=None):
    subset=list(subset)
    if not subset:raise ValueError('no selected task')
    group=int(bool(r['co']));kind,idx,b,lock,team,z=subset[0];first=5*(tier(r['lv'])-1)
    if any(kind!=e[0] for e in subset):raise ValueError('do not combine different clocks in one policy training')
    label,spec=packet(context,r['identity'],r['lv'],r['env'],team,r['opts'],task=(f'day.{idx}' if kind=='day' else f'field.{idx}.{b}'),
                    samples=r['samples'],screen=r['screen'] or (SCREENS if kind=='day' else FIELD_SCREENS)[group],trace_samples=0,cohort=r['co'])
    base=context.executable(r['identity'],r['lv'])
    if base!='standard' and base!='warlord316':label=base+label.removeprefix('standard')
    context.ensure_program(label)
    if r.get('scenario') is not None:
        change=r['scenario']
        if kind!='day' or any(cell[1]!=change['template_day'] for cell in subset):raise ValueError('the custom scenario requires its specified original encounter schedule')
        spec['world']=modify_scene(spec['world'],change)
    if plan is not None:
        spec.pop('official_day_preparation',None)
        if plan!='original':spec['official_day_preparation']=plan
    jobs=[]
    for k,i,b,locked,s,j in subset:
        sd=(CONFIRMS['publisher' if group else 'official'] if k=='day' else CONFIRMS['field'])[j]
        p={'kind':k,'task':i,'branch':b,'locked':locked,'team':s,'seed':sd,'train':(TRAIN,913991 if group else TRAIN)[j] if k=='day' else 492713,
           'policies':[0,1,2,3] if k=='day' else ([2,0,1] if i<3 else [0]),
           'seats':['candidate','reference'] if k=='day' else ['candidate','reference','bard']}
        if k=='day':p['days']=r['opts']['order'] or [i]
        jobs.append(p)
    spec['jobs']=jobs
    return label,spec

def fingerprint(x):return hashlib.sha256(packed(x).encode()).hexdigest()

def modify_scene(world,definition):
    """A labelled variant retains the template's actual scripted objectives, deadline and action rules."""
    allowed={'id','template_day','briefing','combat_points','monsters'}
    if set(definition)-allowed or not isinstance(definition.get('id'),str) or not definition['id'].strip():
        raise ValueError('a custom scenario needs an id, a printed day template and only supported fields')
    w=deepcopy(world);i=definition['template_day']
    if type(i) is not int or not 0<=i<len(w['cards']):raise ValueError('unknown printed day')
    card=w['cards'][i];card['name']=definition['id']
    if 'combat_points' in definition:
        n=definition['combat_points']
        if type(n) not in (float,int) or not 0<=n<=100:raise ValueError('combat weight must be 0 to 100')
        card['combat_points']=n
    if 'briefing' in definition:
        all_labels={x['briefing'] for x in w['cards']}
        if definition['briefing'] not in all_labels:raise ValueError(('use an existing explicitly scheduled preparation window',sorted(all_labels)))
        card['briefing']=definition['briefing']
    for name,changes in definition.get('monsters',{}).items():
        if name not in w['monsters'] or set(changes)-{'hp','ac','save','lr'}:raise ValueError(('unknown printed opponent or independent rule knob',name))
        target=w['monsters'][name]
        for field,value in changes.items():
            if field=='save':
                if not isinstance(value,list) or len(value)!=6 or any(type(n) is not int or not -30<=n<=50 for n in value):raise ValueError('give all six integer save modifiers')
            elif type(value) is not int or value<(0 if field=='lr' else 1):raise ValueError(('invalid opponent property',field,value))
            target[field]=value
    return w

def nova_training(ctx,key,level,arm):
    """Original whole-tier preparation choice, independently trained with n=384 twice.

    If no member of either party can choose Holy Nova, all three policies have identical
    behaviour and only the original arm is needed. Training uses no frozen result file.
    """
    if key in (REF,FIXED):return 'original'
    t=tier(level);tk=(key,t,arm)
    if tk in ctx.plans:return ctx.plans[tk]
    from official_func_nova_peers import has_route
    stage=[l for l in range(1,ctx.names[key]['cap']+1) if tier(l)==t]
    active=[]
    for lv in stage:
        found=False
        for k in (key,FIXED,REF):
            for w in (0,1,3):
                for kit in range(4):
                    if any(has_route(p) for row in ctx.prepared(k,lv,w,kit,cohort=0) for p in row['profiles']):
                        found=True;break
                if found:break
            if found:break
        if found:active.append(lv)
    if not active:ctx.plans[tk]='original';return 'original'
    tests={mode:[0.,0.] for mode in ('original','off','reserve')};ctx._training=True
    try:
        for lv in active:
            dims=[e for e in coordinates(lv) if e[0]=='day']
            for mode in tests:
                r=requested(ctx,key,lv,'standard',{},384,160);label,s=one_packet(ctx,r,dims,plan=mode)
                for j,job in enumerate(s['jobs']):job.update(seed=PILOTS[dims[j][-1]],seats=['candidate'])
                trials=execute(ctx,(label,s))
                for e,v in zip(dims,trials,strict=True):tests[mode][e[-1]]+=100*v['seats']['candidate']['mean'][0]
    finally:ctx._training=False
    denominator=len(stage)*10
    scores={m:[x/denominator for x in arr] for m,arr in tests.items()};win='off'
    for other in ('reserve','original'):
        if all(x>y+1e-10 for x,y in zip(scores[other],scores[win],strict=True)):win=other
    ctx.plans[tk]=win
    out=ctx.workspace/'training'/f'{fingerprint(tk)}.json';out.parent.mkdir(parents=True,exist_ok=True)
    write_json(out,{'identity':key,'tier':t,'arm':arm,'scheduled_levels':stage,'levels_with_access':active,'samples':384,'seeds':PILOTS,'means':scores,'selected':win})
    return win

def measure(work,identity,level,*,environment='standard',changes=None,selection=None,samples=None,screen=None,
            context=None,cold_train=True,required_mode=None,scenario=None):
    own=context is None;c=context or Cold(work)
    try:
        coords=list(coordinates(level) if selection is None else selection)
        if not coords or any(x not in set(coordinates(level)) for x in coords):raise ValueError('out-of-tier scene or undefined field/branch/lock')
        case=requested(c,identity,level,environment,changes or {},samples,screen);official=not case['co']
        if scenario is not None:
            if case['opts']['order'] or environment!='standard':raise ValueError('a new standard-day template requires its own single encounter slot')
            case['scenario']=scenario
        share=c.paid.SHARES.get(c.names[identity]['class_name'],0.) if official and identity not in (REF,FIXED) else 0.
        arms=[('base',1-share),('paid',share)] if share else [('base',1.)];outputs=[];receipts=[]
        for arm,p in arms:
            c.current_arm=arm
            if official and any(e[0]=='day' for e in coords):
                if cold_train:nova_training(c,identity,level,arm)
                elif required_mode is None:raise ValueError('disabling training requires an explicitly identified manual preparation arm')
                else:c.plans[identity,tier(level),arm]=required_mode
            part={}
            for kind in ('day','field'):
                sub=[e for e in coords if e[0]==kind]
                if not sub:continue
                # Within-day reordering affects the selected scenario only.
                grouped=[sub] if not case['opts'].get('within') or kind!='day' else [[x for x in sub if x[1]==i] for i in sorted({a[1] for a in sub})]
                for items in grouped:
                    label,s=one_packet(c,case,items);v=execute(c,(label,s))
                    receipts.append({'arm':arm,'weight':p,'kind':kind,'program':label,'source_program_sha256':c.programs[label.split(':')[0]],
                              'request_sha256':fingerprint(s),'results_sha256':fingerprint(v),'source_profile_count':len(s['profiles'])})
                    part.update(zip(items,v,strict=True))
            outputs.append((p,part))
        out=[]
        for coord in coords:
            first=outputs[0][1][coord];seats={}
            for seat in first['seats']:
                values={arm:part[coord]['seats'][seat] for (arm,_),(_,part) in zip(arms,outputs,strict=True)}
                seats[seat]={'mean':[math.fsum(p*part[coord]['seats'][seat]['mean'][j] for p,part in outputs) for j in range(len(first['seats'][seat]['mean']))],
                             'policy_by_funded_body':{n:v['policy'] for n,v in values.items()}}
            out.append({'coordinate':coord,'seed':first['seed'],'samples':first['samples'],'train':first['training_seed'],'screen':first['screen'],'seats':seats})
        return {'complete':True,'identity':identity,'level':level,'environment':environment,'changes':case['noted'],'receipts':receipts,'observations':out,
                'input_type':'printed character and monster rules; fixed build and scenario decisions; independent policy screening','programs_sha256':sha(MODEL),'custom_scenario':scenario}
    finally:
        if own:c.close()

def main():
    p=ArgumentParser(description=__doc__);p.add_argument('work',type=Path);p.add_argument('identity');p.add_argument('level',type=int)
    p.add_argument('--task',help='day.0 or field.6.1');p.add_argument('--environment',default='standard');p.add_argument('--changes',type=Path)
    p.add_argument('--samples',type=int);p.add_argument('--screen',type=int);p.add_argument('--scenario',type=Path)
    p.add_argument('--test-nova-plan',choices=('original','reserve','off'),help='explicit sensitivity only; otherwise two pilots choose the whole-tier preparation')
    a=p.parse_args();chosen=list(coordinates(a.level))
    if a.task:
        q=a.task.split('.');chosen=[e for e in chosen if e[0]==q[0] and e[1]==int(q[1]) and (len(q)<3 or e[2]==int(q[2]))]
    spec=json.loads(a.changes.read_bytes()) if a.changes else {}
    scenario=json.loads(a.scenario.read_bytes()) if a.scenario else None
    if scenario is not None:chosen=[r for r in chosen if r[0]=='day' and r[1]==scenario['template_day']]
    result=measure(a.work,a.identity,a.level,environment=a.environment,changes=spec,selection=chosen,samples=a.samples,screen=a.screen,cold_train=a.test_nova_plan is None,required_mode=a.test_nova_plan,scenario=scenario)
    dest=a.work/'observations'/(fingerprint([a.identity,a.level,a.environment,spec,chosen,a.samples,a.screen,a.test_nova_plan,scenario])+'.json.gz');dest.parent.mkdir(parents=True,exist_ok=True)
    atomic_bytes(dest,gzip.compress(packed(result).encode(),mtime=0));print(json.dumps({'file':str(dest),'sha256':sha(dest),'count':len(result['observations'])},ensure_ascii=False))
if __name__=='__main__':main()
