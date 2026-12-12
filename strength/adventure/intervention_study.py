"""Split the 72 unbound T3 witness episodes by declared prior use, never impute it."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import controlled_recheck
from .live_pilot import HERE, ROOT, encode, sha, tree, refresh_runtime_manifests
from .native_edition import once
from .validation import verify_bundle

REF=ROOT/'docs/work-notes/adventure-policy-evidence/reassessment-20261212/controls.json'
WORKER=HERE/'intervention_study.mjs'


def change(path, edits):
    raw=path.read_bytes()
    for old,new in edits:
        raw=once(raw,old.encode(),new.encode())
    path.write_bytes(raw)


def build(parent,work):
    if parent.name!=json.loads(REF.read_bytes())['editions']['after']:
        raise ValueError('not the recorded controlled recheck')
    verify_bundle(parent,parent.name)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        root=Path(tmp)/'history'
        shutil.copytree(parent,root)
        adv=root/'adventure'
        (root/'manifest.json').unlink()
        config=json.loads((adv/'controlled.json').read_bytes())
        config.update(historyParent=parent.name,historyProducer=sha(Path(__file__).read_bytes()))
        (adv/'controlled.json').write_bytes(encode(config))
        change(adv/'controlled.mjs',[
            ('function open({level,','function open({priorUse,hurry,level,'),
            ('return {kit,level,heal,reach,','return {hurry,kit,level,heal,reach,'),
            ('inventory:inventory.forActor(id),lastLongRestFinished:null',
             """inventory:inventory.forActor(id),lastLongRestFinished:null,
      ...(id==='Cleric'?{interventionHistory:{remainingLongRests:Number(priorUse),
           evidence:priorUse?'project:already-used-since-rest':'project:unused-since-rest'}}:{})"""),
            ("export function runControlled({level=1,", "export function runControlled({priorUse,hurry=false,level=1,"),
            ("  const opts={level,subject,mode,seed,variant,holySymbol,kit,stoneBearer};",
             """  check(level===11&&typeof priorUse==='boolean'&&arm==='both'&&!tasks.length,'11th level history only');
  check(typeof hurry==='boolean','explicit approach policy required');
  const opts={priorUse,hurry,level,subject,mode,seed,variant,holySymbol,kit,stoneBearer};""")])
        # Reuse the exact target checks, questioning, movement and desk handoff.
        # The special route is a fallback only for the one bounded transaction.
        change(adv/'witness_trial.mjs',[
            ('const visit=(id,x,range,fn)=>{','const visit=(id,x,range,fn,dash=false)=>{'),
            ('if(step(id,x,range)){reached=true;fn();}',"""if(step(id,x,range)){reached=true;fn();}
        else if(dash&&w.useMain(id,'Dash',{source:w.rule('Dash').ref})){
          const a=w.actor(id);
          w.s(id).move+=Math.max(0,a.p.speed-5*a.exhaust);
          reached=step(id,x,range);
        }"""),
            ('c.visit(id,body.x,reach,()=>{})',"c.visit(id,body.x,reach,()=>{},w.hurry&&offer.route==='intervention')"),
            ("const other=g.families?.some(f=>f!=='slot'&&",
             """const boundDI=id==='Cleric'&&name===DEAD&&samePrint(g.ruleRef??g.sourceRef,w.rule('witness Divine Intervention'));
      const other=g.families?.some(f=>!(boundDI&&f==='intervention')&&f!=='slot'&&"""),
            ('function slotQuote(w,id,spell) {',"""function diQuote(w,id,spell) {
  if(id!=='Cleric'||spell!==DEAD||!w.able(id)||!w.features(id,'Divine Intervention'))return null;
  const q=w.options(id,spell,'intervention').find(({ticket:{cost:c}})=>
    samePrint(c.printRef,w.rule(spell))&&samePrint(c.sourceRef,w.rule('witness Divine Intervention'))&&
    c.rank===3&&c.slotRank===null&&c.channel==='main'&&c.duration===6);
  return q??null;
}

function slotQuote(w,id,spell) {"""),
            ('const quote=()=>scroll?readScroll(w,id,spell):slotQuote(w,id,spell);',
             "const quote=()=>scroll?readScroll(w,id,spell):route==='intervention'?diQuote(w,id,spell):slotQuote(w,id,spell);"),
            ('if(!w.member(id).io.commit(q.req,q.ticket))return false;',"""const prior=w.member(id).io.snapshot().state;
      if(!w.member(id).io.commit(q.req,q.ticket))return false;
      if(route==='intervention') {
        const after=w.member(id).io.snapshot().state;
        if(!prior.di||prior.diLongRests||after.di||after.diLongRests!==1||diQuote(w,id,spell)||
           JSON.stringify(prior.slots)!==JSON.stringify(after.slots))throw Error('bad intervention debit');
        w.emit('witness-intervention',{id,spell,remainingLongRests:after.diLongRests,
          source:w.rule('witness Divine Intervention').ref});
      }"""),
            ("""    if(name!==EYE&&w.features(id,'Divine Intervention')) {
      // This parent opens without explicit intervention usage history.
      // The feature is real; a guaranteed use is not inferred.
      unsupported.push({id,spell:name,source:w.rule('witness Divine Intervention').ref});
    }""","""    if(name===DEAD&&w.features(id,'Divine Intervention')) {
      const state=w.member(id).io.snapshot().state;
      const available=!!diQuote(w,id,name);
      if(!available&&state.di&&state.diLongRests===0)
        throw Error('no verified transaction despite remaining use');
      add({actor:id,method,route:'intervention',available,reachable,spell:name});
    }""")])
        refresh_runtime_manifests(root)
        manifest=encode(tree(root))
        (root/'manifest.json').write_bytes(manifest)
        child=work/sha(manifest)
        root.rename(child)
        verify_bundle(child,child.name)
        verify_bundle(parent,parent.name)
        return child


def execute(work,parent=None):
    if work.exists() or work.is_relative_to(ROOT):
        raise ValueError('new external directory required')
    work.mkdir(parents=True)
    if parent is None:
        parent=controlled_recheck.build(work)
    child=build(parent,work)
    data=json.loads(REF.read_bytes())
    seeds=data['seeds']
    plan=dict(parent=parent.name,child=child.name,program=sha(WORKER.read_bytes()),seeds=seeds,
              assessor=sha(Path(__file__).read_bytes()),reference=sha(REF.read_bytes()))
    (work/'plan.json').write_bytes(encode(plan))
    result=subprocess.check_output(['node','--v8-pool-size=1',str(WORKER),str(parent),str(child),
                                    encode(seeds).decode()],timeout=1800)
    rows=json.loads(result)
    modes=Counter((r['mode'],r['kit'],r['variant'],r['seed']) for r in rows)
    if (len(rows)!=data['attempts']['6.1']['unimplemented'] or
        modes!=Counter((m,k,v,s) for m in ('independent','joint')
                        for k in ([True,False] if m=='independent' else [False])
                        for v in ('reference','structural') for s in seeds)):
        raise ValueError('history arms do not match parent')
    verify_bundle(parent,parent.name)
    verify_bundle(child,child.name)
    if (plan['program']!=sha(WORKER.read_bytes()) or plan['reference']!=sha(REF.read_bytes()) or
        plan['assessor']!=sha(Path(__file__).read_bytes()) or (work/'plan.json').read_bytes()!=encode(plan)):
        raise ValueError('changed inputs')
    (work/'pairs.json').write_bytes(encode(rows))
    groups=[]
    for variant in ('reference','structural'):
        subset=[r for r in rows if r['variant']==variant]
        for arm in ('unrecorded','unused','spent','unusedDash'):
            groups.append(dict(variant=variant,history=arm,total=len(subset),
                attempts=dict(Counter(r[arm]['attempt'] for r in subset)),
                paid=sum(r[arm]['paid'] for r in subset),dashes=sum(r[arm]['dashes'] for r in subset),
                delivered=sum(r[arm]['delivered'] is True for r in subset),
                unknown=sum(r[arm]['delivered'] is None for r in subset)))
    report=dict(plan=plan,rankEligible=False,paired=len(rows),groups=groups,pairs=sha(encode(rows)))
    (work/'report.json').write_bytes(encode(report))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',required=True,type=Path)
    p.add_argument('--parent',type=Path,help='existing verified recheck edition, otherwise build from scratch')
    args=p.parse_args()
    print(json.dumps(execute(args.work.resolve(),args.parent.resolve() if args.parent else None),indent=2))
