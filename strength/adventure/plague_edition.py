"""Cold source 3B logistics/individual-contagion slice; not the whole scored card."""
from pathlib import Path
import json,os,shutil,tempfile
from . import party_edition,plague_choices,plague_rules,turn_rules,custody_events,managed_action_timing
from .rmi_edition import mechanism_session
from .live_pilot import ROOT,HERE,encode,sha,tree,write,refresh_runtime_manifests

MODULES=('plague.mjs','plague_stock.mjs','plague_disease.mjs','plague_policy.mjs','managed_action_timing.mjs')

def build(work):
    work=Path(work).resolve();party_edition.require(not work.is_relative_to(ROOT),'external plague work required')
    # Druid1 is a separate optional real-source nutrition witness, never a fifth
    # default PC or a free helper in the four-person reference episode.
    picks=(*plague_choices.PICKS,'Druid:1:0:0:0:0')
    base=party_edition.build(work,picks,cantrip_choices=plague_choices.CANTRIPS,
        invocation_choices={plague_choices.PICKS[2]:plague_choices.invocation_journal()})
    original=tree(base);rules=plague_rules.evidence()
    party_edition.require(custody_events.SOURCE==plague_rules.SOURCE,'custody/plague source version mismatch')
    pins={'XPHB:'+k:('5etools-src/data/'+f,p,h) for k,(f,p,h) in custody_events.PINS.items()}
    drop_rules={'edition':'source-custody-events-v1','sourceCommit':custody_events.SOURCE,
                'rules':{k.split(':',1)[1]:v for k,v in plague_rules.verified_rows(pins).items()}}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest=Path(tmp)/'edition';shutil.copytree(base,dest);(dest/'manifest.json').unlink();adv=dest/'adventure'
        packet=json.loads((dest/'packet.json').read_bytes());refs={r['sourceId']:r for r in packet['sources']}
        import cards
        body_scores={}
        for pick,sel in packet['selections'].items():
            scores=list(cards.attributes(sel['identity'],sel['level'],0))
            party_edition.require([(x-10)//2 for x in scores]==sel['profile']['stat'],'unreviewed actual ability scores')
            body_scores[sel['identity']]=scores
        for row in [*rules['rules'].values(),*drop_rules['rules'].values()]:
            ref=row['ref'];party_edition.require(ref['sourceId'] not in refs or refs[ref['sourceId']]==ref,'source alias changed')
            refs[ref['sourceId']]=ref
        packet['sources']=list(refs.values());(dest/'packet.json').write_bytes(encode(packet))
        turns=turn_rules.evidence(dest,packet['nativePath'])
        rel=lambda p:os.path.relpath(dest/p,adv).replace(os.sep,'/')
        write(adv/'plague-own-turns.mjs',turn_rules.binding(rel(packet['nativePath']),rel(turns['healing']['path']),turns))
        write(adv/'plague-native.mjs',('export {healAmount} from '+json.dumps(rel(turns['healing']['path']))+';\n').encode())
        shutil.copyfile(HERE/'turn_authority.mjs',adv/'turn_authority.mjs')
        session,proof=mechanism_session()
        session=managed_action_timing.session(session)
        proof.update(scope='Only 3B: order managed points with due world events/completions; no query flush or extra turns.',installedSha256=sha(session))
        write(adv/'managed-action-timing.json',encode(managed_action_timing.evidence(rules)))
        write(adv/'plague-session.mjs',session);write(adv/'plague-host-evidence.json',encode(proof))
        for name in MODULES:shutil.copyfile(HERE/name,adv/name)
        shutil.copyfile(HERE/'custody_events.mjs',adv/'custody_events.mjs')
        write(adv/'custody-event-rules.json',encode(drop_rules));write(adv/'plague-rules.json',encode(rules))
        write(adv/'plague-choices.json',encode({'preparation':plague_choices.PREPARATION,'tome':plague_choices.TOME,'bodyScores':body_scores,
            'bodyScoresProducer':{'path':'docs/work-notes/base-class-trial/cards.py','sha256':sha((ROOT/'docs/work-notes/base-class-trial/cards.py').read_bytes()),'symbol':'attributes'},
            'initialInvocations':plague_choices.invocation_journal(),
            'scope':'Explicit new initial source choices; real preparation/conjuration still require actual rest events.'}))
        write(adv/'plague-build-evidence.json',encode({'baseFiles':original,'producer':sha(Path(__file__).read_bytes()),
            'rulesProducer':sha((HERE/'plague_rules.py').read_bytes()),'choicesProducer':sha((HERE/'plague_choices.py').read_bytes()),
            'timingProducer':sha((HERE/'managed_action_timing.py').read_bytes()),
            'sharedInventory':sha((HERE/'casting_inventory.mjs').read_bytes()),
            'dependencyInvocations':sha((HERE/'warlock_invocation_choices.py').read_bytes()),
            'scope':'No old ranking/DPR/weights or original runtime package is overwritten; rankEligible=false.'}))
        refresh_runtime_manifests(dest);manifest=encode(tree(dest));out=work/sha(manifest);write(dest/'manifest.json',manifest)
        if out.exists():party_edition.require(tree(out)==tree(dest),'changed plague edition')
        else:dest.rename(out)
    party_edition.require(tree(base)==original,'changed parent source party edition')
    return out

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',type=Path,required=True)
    print(build(p.parse_args().work))
