// Genuine addressed source party, native Session initiative and source IO.
// No HP/stat overrides, mock payments, edited preparations or fabricated rolls.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const [root,mode]=process.argv.slice(2),legacy=mode==='legacy-control';
const {openPartyBattle}=await import(pathToFileURL(root+'/adventure/party_battle.mjs'));
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const ids=['Wizard','Cleric','Warlock','Rogue'],sourceRef='test:observed-courtyard-deadline';
const packet=JSON.parse(readFileSync(root+'/packet.json'));
function trial(rounds,urgent=false){
  let h;const samples=[];
  const members=ids.map(id=>({id,pick:`${id}:13:0:0:0:0`,zone:'arena',lastLongRestFinished:null,
    inventory:{read:()=>({revision:0,canSpeak:true,freeHand:true,wearingArmor:id!=='Wizard',usingShield:false,componentPouch:true,held:[]}),
      armorHistory:()=>({actorId:id,donCount:0}),readableBook:()=>true,
      allows:(_n,c)=>c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp)}}));
  const deadline=urgent?6:60;
  const arena={sourceRef,testRefs:['tests/adventure_combat_horizon.mjs'],turnOffset:b=>Math.floor(6*b.ordinal/b.count),
    sightRef:sourceRef,canSeeAttacker:()=>true,
    certify({boundary,zone,positions,options}){
      if(boundary.kind==='turn'&&boundary.index<4)samples.push({round:boundary.round,index:boundary.index,
        views:ids.map(id=>h.session.view(id)),random:[h.day.r.x,...h.day.rd.map(d=>d.x)]});
      return zone==='arena'&&positions.every(p=>p.at==='arena')&&options.reach===30;
    }};
  h=openPartyBattle({members,seed:17,scene:{zones:[{id:'arena',sourceRef}],adapters:[],
    briefing:{objective:'Protect this visibly threatened courtyard.',urgent,deadline,
      urgencyBasis:urgent?'The observed collapse ends this opportunity at second 6.':'The stated world deadline is second 60; combat duration is unknown.'},
    deadline:{at:deadline,sourceRef},
    geometry:{sense:()=>({visibleEntities:[0,1].map(i=>({id:'foe-'+i,distanceFt:30,appearance:'armored humanoid'}))})}}});
  const originalActors=h.party.actors.map(m=>m.actor),initialSlots=h.party.actors.map(m=>m.actor.slots.slice());
  const before=h.session.view('Wizard'),random=[h.day.r.x,...h.day.rd.map(d=>d.x)];
  for(let n=0;n<3;n++)assert.deepEqual(h.session.view('Wizard'),before);
  assert.deepEqual([h.day.r.x,...h.day.rd.map(d=>d.x)],random);
  assert.deepEqual(h.party.actors.map(m=>m.actor.slots),initialSlots);
  // Both are the actual enrolled source Orog record, not an injected low-HP foe.
  assert.equal(h.day.w.monsters.Orog.hp,42);assert.equal(h.day.w.monsters.Orog.ac,18);
  assert.equal(h.session.startNative({zone:'arena',names:['Orog','Orog'],arena,options:{rounds,reach:30,urgent}}),true);
  h.session.advanceTo(5);assert.deepEqual(h.session.assessment().executionFaults,[]);
  assert.ok(h.party.actors.every((m,i)=>m.actor===originalActors[i]));
  const turns=h.session.audit().filter(e=>e.type==='native-step'&&e.boundary.kind==='turn'&&e.boundary.index<4).map(e=>{
    const observed=samples.find(s=>s.round===e.boundary.round&&s.index===e.boundary.index);
    const actor=ids[e.boundary.index],payments=e.payments.filter(p=>p.actorId===actor);
    for(let i=0;i<e.before[actor].state.slots.length;i++){
      const spent=payments.filter(p=>p.family==='slot'&&p.rank===i+1).length;
      assert.equal(e.after[actor].state.slots[i],e.before[actor].state.slots[i]-spent);
    }
    return {at:e.at,index:e.boundary.index,round:e.boundary.round,views:observed.views,random:observed.random,
      payments:payments.map(p=>({spell:p.spell,family:p.family,rank:p.rank})),
      beforeSlots:e.before[actor].state.slots,afterSlots:e.after[actor].state.slots};
  });
  const wizard=turns.find(t=>t.index===0&&t.round===1);assert.ok(wizard);
  assert.equal(wizard.at,4);assert.ok(wizard.payments.length);
  if(urgent){h.session.advanceTo(60);assert.equal(h.session.now,6,'the actual world deadline is preserved');}
  return {turns,wizard,scope:h.coverage};
}
const short=trial(1),long=trial(4);
assert.deepEqual(short.wizard.views,long.wizard.views,'the current PC observation must not disclose a loop cutoff');
assert.deepEqual(short.wizard.random,long.wizard.random,'no fake/reseeded future roll comparison');
assert.deepEqual(short.wizard.beforeSlots,long.wizard.beforeSlots);
if(legacy){
  assert.notDeepEqual(short.wizard.payments,long.wizard.payments);
  assert.deepEqual(short.wizard.payments,[{spell:'Disintegrate',family:'slot',rank:6}]);
  assert.deepEqual(long.wizard.payments,[{spell:'Fireball',family:'slot',rank:3}]);
}else{
  assert.equal(packet.combatHorizon,'adventure/combat-horizon.json');
  assert.deepEqual(short.turns,long.turns,'pure observation caps cannot change any first-round decision or payment');
  assert.deepEqual(short.wizard.payments,[{spell:'Fireball',family:'slot',rank:3}]);
  const urgentShort=trial(1,true),urgentLong=trial(4,true);
  assert.deepEqual(urgentShort.turns,urgentLong.turns);
  assert.deepEqual(urgentShort.wizard.beforeSlots,short.wizard.beforeSlots);
  assert.deepEqual(urgentShort.wizard.random,short.wizard.random);
  assert.notDeepEqual(urgentShort.wizard.views,short.wizard.views,'the legitimate urgent premise is actually public');
  assert.deepEqual(urgentShort.wizard.payments,[{spell:'Disintegrate',family:'slot',rank:6}]);
  assert.equal(short.scope.rankEligible,false);
  console.log(JSON.stringify({mode:'horizon-corrected',sameObservationKey:hash(short.wizard.views),
    actualTurn:{at:short.wizard.at,round:short.wizard.round},observationCaps:[1,4],
    normal:short.wizard.payments,knownUrgent:urgentShort.wizard.payments,
    sameActorSlotsBefore:short.wizard.beforeSlots,sourceIO:true,rankEligible:false,
    remaining:'Exact enemy HP and defense-aware selection is not addressed.'}));
}
if(legacy)console.log(JSON.stringify({mode:'legacy-control',sameObservationKey:hash(short.wizard.views),
  actualTurn:{at:short.wizard.at,round:short.wizard.round},short:short.wizard.payments,long:long.wizard.payments,sourceIO:true}));
