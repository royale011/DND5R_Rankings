// The dispatcher cannot see the referee's score. Keep actors in the same
// Session through the regroup, hostage negotiation and physical return.
import assert from 'node:assert/strict';
import {gzipSync} from 'node:zlib';
import {openAmbush,playAmbush,times} from './ambush.mjs';
import {begin} from './well_dice.mjs';
import {during} from './field_picker.mjs';
const [,mode,requests]=process.argv.slice(2);
function scene(q){
  const {seed,level}=q;begin(seed,mode);
  const t=openAmbush({seed,level,policy:'parley',deal:q,returnMode:'adaptive'});
  const x=playAmbush(t,{finish:false,returnGuide:true});
  assert.deepEqual(x.coverage.executionFaults,[]);
  const c=t.referee.registry.custody.observed;
  assert.ok(c.post.first);
  const stop=x.controller.stopped;
  const branch=x.trip.h6?t.referee.negotiate():null;
  const ending=t.result();
  const audit=t.session.audit();
  const receipts=audit.filter(e=>e.type==='native-step'&&e.at>=c.post.at);
  const spent=receipts.filter(e=>e.at<x.trip.exit.at).flatMap(e=>e.payments.map(p=>[e.at,p.actorId,p.spell,p.rank]));
  const move=audit.filter(e=>e.detail?.action==='dispatch').map(e=>[e.at,e.detail.id,e.detail.from,e.detail.to,e.detail.why]);
  const crew=t.party.actors.map(m=>[m.id,m.actor.hp,!!m.actor.dead,[...m.actor.slots]]);
  const cut=ending.at;
  // Only observe the independent freight receipt during the remaining
  // horizon. Do not infer a rescue or a recovery past an unresolved fight.
  t.player.wait(times.horizon);
  const end=t.result();
  assert.deepEqual(end.coverage.executionFaults,[]);
  const guide=ending.guide;
  const delivered=guide.at==='village'&&!guide.dead;
  assert.equal(end.score.parts[1].value===true,delivered);
  assert.equal(end.score.parts[0].value===true,!!end.trip.received);
  return {q,objectives:end.score.parts.map(p=>[p.id,p.weight,p.value,p.reasons]),contact:c.post,look:x.trip.look,spent,move,cut,crew,stop,cargo:end.trip.received,
    start:x.trip.split.start,rankEligible:false,exit:x.trip.exit,meeting:x.trip.meeting??null,legs:ending.trip.legs,
    receipts:end.trip.receipts,rest:ending.trip.rests.map(r=>[r.place,r.from,r.to,r.stockBefore,r.after]),
    h6:x.trip.h6??null,opponents:x.trip.beforeH6??[],parley:branch?.reason??null,
    after:branch?.log?.map(e=>[e.type,e.at])??[],guide,delivered,
    stages:audit.filter(e=>e.detail?.action==='encounter-start'||e.detail?.action==='parley-unbound'||e.detail?.action==='push-guide')
     .map(e=>[e.at,e.detail]),h8:ending.battle.h8?.started??false,
    dispatchState:t.referee.registry.status().enemies.map(v=>[v.id,v.zone,v.hp])};
}
for(const q of JSON.parse(requests)){
 try{const {result}=during(q.seed,'1A',()=>scene(q));
   console.log(JSON.stringify(gzipSync(JSON.stringify(result)).toString('base64')));
 }catch(e){throw Error(q.seed+' '+e.stack)}
}
