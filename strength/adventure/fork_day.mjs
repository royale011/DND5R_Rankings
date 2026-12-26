// Observe at the last real decision before separately closing the freight clock.
import assert from 'node:assert/strict';
import {gzipSync} from 'node:zlib';
import {openAmbush,playAmbush,times} from './ambush.mjs';
import {begin} from './well_dice.mjs';
import {during} from './field_picker.mjs';
const [,mode,requests]=process.argv.slice(2);
function run(q){
  const {seed,level}=q;
  begin(seed,mode);
  const t=openAmbush({seed,level,policy:'parley',deal:q,returnMode:'adaptive'});
  const head=playAmbush(t,{finish:false,returnGuide:true});
  const stop=head.controller.stopped;
  const branch=head.trip.h6&&head.guide.at!=='village'?t.referee.negotiate():null;
  t.player.mark('last');
  const at=t.result(),trip=at.trip;
  const state=t.referee.registry.custody.observed;
  const log=t.session.audit(),cost=log.filter(e=>e.type==='native-step').flatMap(e=>
      e.payments.map(p=>[e.at,p.actorId,p.spell,p.rank]));
  const post=state.post??null;
  const roomLog=log.flatMap(e=>e.detail?.room&&['encounter-start','inner-entry','inner-move','emerge'].includes(e.detail.action)?[[e.at,e.detail]]:[]);
  const taken=log.filter(e=>e.detail?.action==='dispatch').map(e=>[e.at,e.detail.id,e.detail.from,e.detail.to,e.detail.why]);
  const crew=t.party.actors.map(m=>[m.id,m.actor.hp,!!m.actor.dead,[...m.actor.slots],!!m.actor.stable]);
  const guide=at.guide,delivered=guide.at==='village'&&!guide.dead;
  t.player.wait(times.horizon);
  t.player.mark('horizon');
  const end=t.result();
  assert.deepEqual(end.coverage.executionFaults,[]);
  assert.equal(end.score.parts[1].value===true,delivered);
  assert.equal(end.score.parts[0].value===true,!!end.trip.received);
  const b=at.battle;
  return {q,rankEligible:false,cut:at.at,crew,stop,contact:post,move:taken,look:trip.look??null,
    exit:trip.exit??null,west:trip.west??null,legs:trip.legs,meeting:trip.meeting??null,start:trip.split?.start??null,
    h6:trip.h6??null,opponents:trip.beforeH6??[],chief:t.referee.registry.interior().entry??null,
    cargo:end.trip.received,receipts:end.trip.receipts,guide,delivered,parley:branch?.reason??null,
    rest:trip.rests.map(r=>[r.place,r.from,r.to,r.stockBefore,r.after]),
    roomLog,cost,trace:branch?.log??[],h6state:b.h6,road:b.road,site:trip.site,ready:trip.ready??null,
    obstacles:[state.snare??null,state.pit??null],roadFacts:{clear:state.clear,location:state.location,escort:state.escort,tracks:state.tracks},
    chiefState:t.referee.registry.interior(),retreat:trip.retreat??null,marks:end.trip.marks??[],h6last:head.battle.h6,
    objectives:end.score.parts.map(p=>[p.id,p.weight,p.value,p.reasons])};
}
for(const q of JSON.parse(requests)){
  try{const {result}=during(q.seed,'1A',()=>run(q));
    console.log(JSON.stringify(gzipSync(JSON.stringify(result)).toString('base64')));
  }catch(e){throw Error(q.seed+' '+q.route+' '+q.grid+' '+e.stack)}
}
