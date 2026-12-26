// Same four PCs and earlier dice. Stop the optional parley at the last
// printed choice that the encounter can actually adjudicate.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const [folder,requests]=process.argv.slice(2);
const load=name=>import(pathToFileURL(resolve(folder,name+'.mjs')));
const {openAmbush,playAmbush}=await load('ambush');
const {during}=await load('field_picker');
const seats=['wizard','cleric','warlock','rogue'];
const stamp=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
function team(states){
  return seats.map(id=>{
    if(!states?.[id])return null;
    const z=states[id].state;
    return [z.hp,!!z.dead,z.slots];
  });
}
function run(q,policy){
  const {result,rolls}=during(q.seed,'1A',()=>{
    const t=openAmbush({...q,policy});
    const r=playAmbush(t),a=t.session.audit();
    assert.deepEqual(r.coverage.executionFaults,[]);
    const action=e=>e.detail?.action;
    const end=a.findLast(e=>e.type==='native-step');
    const threat=a.find(e=>action(e)==='Threaten hostage');
    const i=a.findIndex(e=>['refuse-parley','parley-unbound'].includes(action(e)));
    const answer=i<0?null:a[i],push=a.find(e=>action(e)==='Push Sildar');
    if(answer)assert.ok(threat&&answer.at>=threat.at);
    // The native step already includes the whole answering turn, including
    // subsequent healing/attacks. Compare up to its BEFORE snapshot.
    const step=i<0?-1:a.slice(0,i).findLastIndex(e=>e.type==='native-step');
    if(answer){
      assert.ok(step>=0&&a[step].at===answer.at&&team(answer.before).every(Boolean));
      assert.deepEqual(team(a[step].before),team(answer.before));
    }
    const fate=r.score.parts.find(p=>p.id==='guide');
    const g=r.battle;
    return {
      prefix:answer?stamp(a.slice(0,step).map(e=>[e.type,e.at,e.actorId,action(e),e.detail?.target,
        e.after&&team(e.after)])):null,
      threat:threat?.at??null, answer:answer?.at??null,decision:answer?action(answer):null,
      turnStart:answer?team(answer.before):null,
      speaker:answer?.detail.id??null,
      answerState:answer&&policy==='parley'?team(answer.after):null,
      recovered:!!answer&&a.some(e=>e.at===answer.at&&action(e)==='native-death-save'&&
        e.detail.id===answer.detail.id&&e.detail.before.hp===0&&e.detail.after.hp>0),
      pushed:push?.at??null, last:end.at,end:team(end.after),
      final:t.party.actors.map(m=>[m.actor.hp,!!m.actor.dead,m.actor.slots]),
      lost:!!g.h6.lost, reached:g.h6.started, roadLoss:!!g.road.lost,
      enemies:g.active.length, hostageDead:r.guide.dead, bound:r.guide.bound,
      ye:!!g.enemies.find(x=>x.id==='Yeemik'&&x.alive),
      unknown:fate.value===null, guide:fate.value,reason:fate.reasons,
      group:r.controller.stopped??'',rankEligible:r.coverage.rankEligible};
  });
  return {result,rolls};
}
for(const q of JSON.parse(requests)){
  const {result:a,rolls}=run(q,'refuse');
  const {result:b}=run(q,'parley');
  assert.equal(a.prefix,b.prefix);
  assert.equal(a.answer,b.answer);
  assert.deepEqual(a.turnStart,b.turnStart);
  if(a.answer!==null){
    assert.equal(a.decision,'refuse-parley');
    assert.equal(b.decision,'parley-unbound');
    assert.equal(b.pushed,null);
    assert.equal(b.guide,null);
    assert.equal(a.speaker,b.speaker);
    const seat=seats.indexOf(b.speaker);
    // The accepting turn ends immediately. No later attack or healing
    // rolls belong to this checkpoint. A real 20 may have woken the PC.
    assert.ok(seat>=0&&b.answerState[seat][0]>0);
    if(!b.turnStart[seat][0])assert.ok(b.recovered);
    assert.deepEqual(b.turnStart.filter((_,i)=>i!==seat),b.answerState.filter((_,i)=>i!==seat));
  }else assert.deepEqual(a,b);
  console.log(JSON.stringify({q,a,b,rolls}));
}
