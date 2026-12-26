import assert from 'node:assert/strict';
import {resolve,basename} from 'node:path';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const {openRitual,playRitual,times}=await import(pathToFileURL(resolve(process.argv[2],'adventure/ritual.mjs')));
const entry=times['temple-entry'], cutoff=times.cutoff;
// Same printed NPCs at every T3 benchmark level, not a new recommended
// adventure level or a cross-level rating.
if(process.argv[3]){
  const level=Number(process.argv[3]),t=openRitual({variant:'chant'}),refs=t.day.party.slice();
  assert.ok(refs.every(a=>a.p.level===level));
  const r=playRitual(t);assert.deepEqual(r.assessment.executionFaults,[]);
  assert.equal(r.rounds.at(-1).progress,10);assert.equal(r.state.summoned,true);
  assert.equal(r.assessment.parts.find(p=>p.id==='stop').value,false);
  assert.ok(t.party.actors.every((m,i)=>m.actor===refs[i]));
  assert.equal(r.coverage.rankEligible,false);process.exit(0);
}

const values=r=>Object.fromEntries(r.assessment.parts.map(p=>[p.id,p.value]));
const matches=(e,field,value,subject)=>e.effects?.some(o=>o.kind==='observed'&&o.field===field&&o.value===value&&(!subject||o.subject===subject));
function run(params,options){
  const t=openRitual(params),h=t.session.verificationHeader();
  const foes=t.nativeFoes(),members=[...t.day.party],initial=members.map(a=>a.hp);
  assert.equal(t.day.lv,14);
  assert.deepEqual(members.map(a=>[a.p.cls,a.p.level]),[['Wizard',14],['Cleric',14],['Warlock',14],['Rogue',14]]);
  const r=playRitual(t,options),a=t.session.audit();
  assert.deepEqual(r.assessment.executionFaults,[]);
  assert.equal(r.coverage.rankEligible,false);
  assert.equal(r.coverage.complete,false);
  assert.equal(r.assessment.ranking_eligible,false);
  assert.deepEqual(r.assessment.parts.map(p=>p.weight),[[30,1],[60,1],[10,1]]);
  assert.equal(t.session.now,cutoff);
  assert.equal(a.filter(e=>e.type==='deadline').length,1);
  assert.equal(a.find(e=>e.type==='deadline').at,cutoff);
  assert(Math.abs(t.day.hours*3600-cutoff)<1e-8);
  assert.equal(h.groups.officiants.length,10);
  assert.equal(h.groups.npc.length,16);
  assert(h.groups.officiants.every(id=>h.groups.npc.includes(id)&&!h.groups.party.includes(id)));
  assert(h.groups.officiants.includes('rath')&&!h.groups.officiants.includes('severin'));
  assert.equal(h.actors['wizard-1'].state.hp,40);
  assert.equal(h.actors['wizard-8'].state.slots[3],2);
  assert.equal(h.actors.rath.state.hp,71);
  assert.equal(h.actors.severin.state.hp,150);
  assert.deepEqual(foes.map(e=>e.m.name),['Red Wizard','Red Wizard','Red Wizard','Red Wizard','Rath Modar',
    'Red Wizard','Red Wizard','Red Wizard','Red Wizard','Red Wizard','Severin',...Array(5).fill('Dragonclaw')]);
  assert(t.nativeFoes().every((e,i)=>e===foes[i]),'actual native enemies must persist');
  assert(t.party.actors.every((m,i)=>m.actor===members[i]&&t.day.party[i]===members[i]));
  return {t,r,a,h,foes,initial};
}

const focused=run({variant:'chant'});
const diverted=run({variant:'divert'});
{
  // Same source roster and initiative; a living mage spending its main on
  // something else is not a ritual payment, even though the mask is in place.
  assert.deepEqual(focused.h.groups,diverted.h.groups);
  assert.deepEqual(focused.h.actors,diverted.h.actors);
  assert.deepEqual(values(focused.r),{prisoners:true,stop:false,reinforcement:true});
  assert.deepEqual(focused.r.rounds.map(x=>x.progress),[1,2,3,4,5,6,7,8,9,10]);
  assert.deepEqual(diverted.r.rounds.map(x=>x.progress),Array(20).fill(0));
  assert(diverted.r.rounds.every(x=>x.potential===10));
  assert.equal(diverted.r.rounds.at(-1).at,cutoff-1);
  assert.equal(diverted.r.state.lost,false);
  assert.equal(values(diverted.r).stop,null);
  assert.match(diverted.r.assessment.parts[1].reasons[0],/no lasting interruption/);
  const readers=focused.a.filter(e=>matches(e,'ritual-action','chant'));
  const steps=new Map(focused.a.filter(e=>e.type==='native-step').map(e=>[e.id,e]));
  assert.equal(readers.length,50);
  for(const e of readers){
    assert.equal(e.type,'completion');assert.equal(e.channel,'main');assert.equal(e.startedAt,e.at);
    assert(e.effects.some(o=>o.subject===e.actorId));
    assert.equal(e.payment.claim,'ritual-own-turn');assert.equal(e.payment.paid,true);assert.deepEqual(e.payment.cost,{main:1});
    assert.match(e.payment.path,/adventure-rot/);
    const step=steps.get(e.nativeStep);
    assert.equal(step.at,e.at);assert.deepEqual(step.boundary,e.boundary);
    assert.equal(e.boundary.kind,'turn');assert(e.boundary.index>=16);
  }
  assert.equal(new Set(readers.map(e=>`${e.boundary.round}/${e.actorId}`)).size,readers.length);
  assert(!readers.some(e=>['rath','severin'].includes(e.actorId)));
  const rath=focused.a.find(e=>e.actorId==='rath'&&matches(e,'ritual-action','other-action'));
  assert.equal(rath.payment.claim,'Fire Bolt');
  assert.equal(rath.channel,'main');
  assert(diverted.a.some(e=>e.payment?.claim==='Dash'&&matches(e,'ritual-action','other-action')));
  for(const round of focused.r.rounds){
    assert.equal(round.chants.length,5);
    const close=focused.a.find(e=>e.boundary?.round===round.round&&matches(e,'initiative','round-ended'));
    assert.equal(close.at,entry+6*(round.round-1)+5);
    assert.equal(steps.get(close.nativeStep).boundary.kind,'round-end');
    assert(readers.filter(e=>e.boundary.round===round.round).every(e=>Number(e.id.slice(1))<Number(close.id.slice(1))));
  }
  assert.equal(focused.r.rounds.at(-1).summoned,true);
  assert.equal(focused.r.rounds.at(-1).at,entry+59);
}
{
  const {r,a}=run({variant:'restart'});
  assert.deepEqual(r.rounds.map(x=>x.progress),[1,2,2,0,1,2,3,4,5,6,7,8,9,10]);
  assert.deepEqual(r.rounds.slice(2,5).map(x=>x.chants.length),[4,4,5]);
  assert.equal(a.filter(e=>matches(e,'site','irrecoverable')).length,0);
  assert.equal(values(r).stop,false);
}
{
  const {t,r,a}=run({variant:'halt',seed:2});
  const halt=a.find(e=>matches(e,'control','Halt','wizard-11'));
  const native=a.find(e=>e.id===halt.nativeStep),caster=t.player.ids[1];
  assert(native.payments.some(p=>p.actorId===caster&&p.spell==='Command'));
  assert.equal(native.before[caster].state.slots[0]-native.after[caster].state.slots[0],1);
  const lost=a.filter(e=>matches(e,'ritual-action','lost-turn','wizard-11'));
  assert.equal(lost.length,1);assert.equal(lost[0].detail.reason,'command-halt');assert.equal(lost[0].payment,null);
  assert.equal(lost[0].before['wizard-11'].state.hp,lost[0].after['wizard-11'].state.hp);
  assert.equal(lost[0].after['wizard-11'].state.stopped,0);
  const resumed=a.find(e=>e.boundary?.round===lost[0].boundary.round+1&&matches(e,'ritual-action','chant','wizard-11'));
  assert.equal(resumed.payment.claim,'ritual-own-turn');
  assert.deepEqual(r.rounds.slice(0,3).map(x=>x.chants.length),[5,4,5]);
  assert.equal(values(r).stop,false);
}
{
  const {t,r,a,h,initial}=run({variant:'assault'});
  assert.equal(r.coverage.routeVerified,true);
  assert.deepEqual(values(r),{prisoners:true,stop:true,reinforcement:true});
  const permanent=a.find(e=>matches(e,'site','irrecoverable'));
  assert(permanent.at<cutoff);
  assert(h.groups.officiants.filter(id=>!permanent.after[id].state.dead).length<5);
  assert(a.some(e=>matches(e,'flight','ended')));
  const arrived=a.find(e=>matches(e,'custody','admitted-at-safety','commoner-1'));
  assert.equal(arrived.changes.filter(p=>h.groups.prisoners.includes(p.id)&&p.at==='safe'&&p.from==='exit-tunnel').length,10);
  const handed=a.find(e=>e.adapterId==='deliver-intelligence'&&matches(e,'received','intelligence'));
  assert(handed.at<entry);assert(handed.changes.some(p=>p.id==='intel'&&p.holder==='allies'&&p.oldHolder===t.player.ids[0]));
  const reserve=a.find(e=>matches(e,'engagement','reinforcements'));
  const column=a.find(e=>matches(e,'engagement','column-at-junction'));
  const deploy=a.find(e=>matches(e,'deployment','at-junction'));
  assert(deploy.at<=reserve.at&&handed.at<reserve.at&&column.at<reserve.at);
  assert.equal(column.changes.length,8);
  assert.equal(reserve.at-a.find(e=>e.type==='native-reservation').at,12);
  assert.equal(t.session.position('dragonfang').at,'junction');
  assert.equal(t.session.position('harper-detachment').at,'junction');
  const first=a.find(e=>e.type==='native-step'&&e.at===entry&&e.boundary.kind==='encounter');
  const lastEscort=a.filter(e=>e.type==='native-step'&&e.at<entry).at(-1);
  for(const [i,id] of t.player.ids.entries()){
    for(const key of ['hp','slots','arcanum','pact'])assert.deepEqual(first.before[id].state[key],lastEscort.after[id].state[key]);
    assert.equal(first.before[id].state.hp<=initial[i],true);
  }
  assert(t.player.ids.some((id,i)=>first.before[id].state.hp<initial[i]));
  assert(t.player.ids.some(id=>JSON.stringify(first.before[id].state.slots)!==JSON.stringify(h.actors[id].state.slots)));
  const turns=a.filter(e=>e.type==='native-step'&&e.at>=entry&&e.boundary.kind==='turn');
  const order=round=>turns.filter(e=>e.boundary.round===round).map(e=>e.boundary.index);
  assert.equal(order(1).length,15);
  for(let round=2;round<=20;round++)assert.deepEqual(order(round),order(1));
  for(const id of h.groups.officiants){
    const states=turns.map(e=>e.before[id].state);
    assert.equal(new Set(states.map(s=>s.initiative)).size,1);
    for(let i=1;i<states.length;i++)assert(states[i].hp<=states[i-1].hp,'enemy HP must not reset');
  }
}
{
  const none=run({variant:'chant'},{escort:false});
  assert.equal(none.r.state.escortDefeated,true);
  assert.equal(none.t.session.position('commoner-1').holder,'cult-custody');
  assert.equal(values(none.r).prisoners,false);
  const late=run({variant:'chant',evacuation:'far'});
  assert.equal(late.r.state.released,true);
  assert.equal(late.t.session.position('commoner-1').at,'safe');
  assert(late.a.find(e=>matches(e,'custody','admitted-at-safety')).at>late.r.rounds.at(-1).at);
  assert.equal(values(late.r).prisoners,false);
  const unreported=run({variant:'chant'},{deliver:false});
  assert.equal(unreported.t.session.position('dragonfang').at,'pens');
  assert.equal(values(unreported.r).reinforcement,false);
  assert.equal(values(unreported.r).prisoners,null); // unbound collision, not charged as a failed rescue
  assert.equal(unreported.r.state.engaged,false);
}
{
  // Negative authority-side native state probe. Not used as evidence of a
  // legal cast; an old native flag is deliberately provided without its geometry.
  const t=openRitual({variant:'chant'}),spire=t.nativeFoes()[6];
  spire.stopped=2;spire.spell='Web';
  const r=playRitual(t),a=t.session.audit();
  assert(r.state.everUnknown);
  assert(a.some(e=>matches(e,'ritual-action','unresolved','wizard-9')));
  assert(!a.some(e=>matches(e,'ritual-action','lost-turn','wizard-9')||matches(e,'ritual-action','chant','wizard-9')));
  assert.equal(values(r).stop,null);
  assert.match(r.assessment.parts[1].reasons.join(' '),/unverified NPC action/);
}
{
  const t=openRitual({variant:'chant'});
  assert.throws(()=>t.player.start(t.player.ids[0],{adapterId:'3e-native-reading',claim:'ritual-own-turn'}),/not a legal/);
  assert.throws(()=>t.player.view('wizard-1'),/only party/);
  assert.equal(t.session.startNative({zone:'temple',npcOperationId:'3e-temple',enemyAction:()=>true}),false);
  assert(!t.session.audit().some(e=>e.payment?.claim==='ritual-own-turn'));
}

// Actual registered NPC occupancy must be checked before a native lease.
{
  const {openPartyBattle}=await import(pathToFileURL(resolve(process.argv[2],'adventure/party_battle.mjs')));
  const {stations}=await import(pathToFileURL(resolve(process.argv[2],'adventure/ritual_turns.mjs')));
  const binding=JSON.parse(readFileSync(resolve(process.argv[2],'adventure/ritual-binding.json')));
  const sourceRef='test:npc-main-action-before-initiative',edition=basename(process.argv[2]);
  const members=binding.picks.map((pick,i)=>({pick,id:'pc-'+i,zone:'pens',lastLongRestFinished:null,
    inventory:{read:()=>({revision:0,canSpeak:true,freeHand:true,wearingArmor:false,usingShield:false,componentPouch:true}),
      readableBook:()=>false,allows:(_n,c)=>c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp)}}));
  const busy={id:'busy-npc',sourceRef,edition,testRefs:['tests/adventure_ritual.mjs'],
    propose:o=>o.actorId==='escort-1'?[{}]:[],precheck:()=>({channel:'main',duration:6,payment:null}),
    begin:()=>({ok:true}),resolve:()=>({ok:true})};
  const h=openPartyBattle({members,seed:1,ritual:{variant:'chant',edition},scene:{
    zones:[...new Set(['pens',...stations.map(s=>s.zone)])].map(id=>({id,sourceRef})),
    geometry:{sense:()=>({})},adapters:[busy],verification:{sourceRef}}});
  const [q]=h.session.quotes('escort-1',{adapterId:'busy-npc'});h.session.start(q);
  const initial=h.day.r.x;
  assert.equal(h.session.startNative({zone:'pens',npcOperationId:'3e-escort'}),false);
  assert.equal(h.npcRegistry.state().escortStarted,false);assert.equal(h.day.r.x,initial);
  assert.ok(h.session.assessment().executionFaults.some(e=>e.reason.includes('joint action timing')));
}
