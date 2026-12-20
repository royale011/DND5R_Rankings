// Calibration for the 3E single-target lane. Both child policies get
// identical per-attacker candidates at a common decision boundary.
import assert from 'node:assert/strict';
import {chooseTarget} from './target_draw.mjs';
import {face} from './outpost_gate.mjs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const [original,child,jobs]=process.argv.slice(2);
const load=folder=>import(pathToFileURL(resolve(folder,'adventure/ritual.mjs')));
const versions=[await load(original),await load(child)];
function replay(q,mode){
  const {openRitual,playRitual}=versions[Number(mode!=='original')];
  const g=openRitual(q);
  const events=[],seen=new Set();
  if(mode!=='original')g.day.selectDefender=(id,round,options,d)=>{
    const tag=JSON.stringify([id,round]);
    assert.ok(typeof id==='string'&&id.length>0&&!seen.has(tag));
    seen.add(tag);
    const live=options.map(String);
    const [a,b]=mode==='record'?[d.uniform(),options.includes(1)?d.uniform():null]:[null,null];
    let pick,override;
    if(mode==='record'){
      pick=options[Math.floor(a*options.length)];override=b!==null&&b<0.38;
    }else{
      const key=['3E',id,round,'attack'];
      pick=Number(chooseTarget(q.seed,key,live.map(id=>({id,rank:[0]}))).target);
      override=mode==='weighted'&&options.includes(1)&&face(q.seed,100,'old-preference',...key)<=38;
    }
    const selected=override?1:pick;
    events.push([id,round,options,pick,override,selected]);
    return selected;
  };
  const r=playRitual(g);
  assert.deepEqual(r.assessment.executionFaults,[]);
  assert.ok(!r.coverage.rankEligible&&!r.assessment.ranking_eligible);
  return {events,record:{end:r.state,rounds:r.rounds,score:r.assessment.parts.map(x=>[x.id,x.value]),
    party:g.day.party.map(a=>[a.hp,!!a.dead,a.slots]),enemies:g.nativeFoes().map(u=>u.hp)}};
}
for(const q of JSON.parse(jobs)){
  const base=replay(q,'record');
  assert.deepEqual(base.record,replay(q,'original').record);
  console.log(JSON.stringify({q,base,weighted:replay(q,'weighted'),draw:replay(q,'draw')}));
}
