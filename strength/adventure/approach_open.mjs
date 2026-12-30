import assert from 'node:assert/strict';
import {gzipSync} from 'node:zlib';
import {openAmbush,playAmbush} from './ambush.mjs';
import {begin} from './well_dice.mjs';
import {during} from './field_picker.mjs';
const [,mode,requests]=process.argv.slice(2);
function scene(q){
  const {seed,level}=q;begin(seed,mode);
  const t=openAmbush({seed,level,policy:'parley',deal:q,returnMode:'adaptive'});
  const x=playAmbush(t,{finish:false,returnGuide:true});
  assert.deepEqual(x.coverage.executionFaults,[]);
  assert.equal(x.controller.stopped,'response');
  const c=t.referee.registry.custody.observed;
  assert.ok(c.post.first&&!x.battle.h6.started);
  const spent=t.session.audit().filter(e=>e.type==='native-step'&&e.at>=c.post.at)
     .flatMap(e=>e.payments.map(p=>[e.at,p.actorId,p.spell,p.rank]));
  return {q,contact:c.post,look:x.trip.look,verdict:x.trip.verdict,spent,now:x.at,
     start:x.trip.split.start,crew:t.party.actors.map(m=>[m.id,m.actor.hp,!!m.actor.dead,[...m.actor.slots]]),
     rankEligible:false};
}
for(const q of JSON.parse(requests)){
  try{
    const {result,rolls}=during(q.seed,'1A',()=>scene(q));
    console.log(JSON.stringify(gzipSync(JSON.stringify({...result,rolls})).toString('base64')));
  }catch(e){throw Error(JSON.stringify(q)+' '+e.stack)}
}
