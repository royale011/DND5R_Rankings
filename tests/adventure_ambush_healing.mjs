import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const address=process.argv[2];assert(address,'expected an addressed source edition');
const url=name=>pathToFileURL(address+'/adventure/'+name);
const {openAmbush}=await import(url('ambush.mjs'));
const {chooseHealing,chooseRecovery}=await import(url('ambush_policy.mjs'));
const binding=JSON.parse(readFileSync(address+'/adventure/ambush-binding.json'));
const state=(t,id)=>t.player.view(id).observation.own.state;
const views=t=>t.player.ids.map(id=>({id,...t.player.view(id)}));
const choice=(t,id,adapter,target)=>t.player.view(id).attempts.find(d=>d.adapterId===adapter&&(target===undefined||d.target===target));
const audit=t=>t.session.audit();
const clean=t=>assert.deepEqual(t.result().coverage.executionFaults,[]);
function act(t,id,adapter,match=()=>true){
  const d=t.player.view(id).attempts.find(d=>d.adapterId===adapter&&match(d));assert(d);
  const n=t.player.start(id,d);t.player.wait(t.player.now()+n);
  return audit(t).findLast(e=>e.type==='completion'&&e.actorId===id&&e.adapterId===adapter);
}
function road(t){
  act(t,'rogue','travel-party',d=>d.to==='junction');act(t,'rogue','inspect-road');
  t.player.enter('road');while(t.player.inCombat())t.player.wait(t.player.now()+1);
}

test('already prepared Cure Wounds uses real touch, a main action, a slot and the XPHB 2d8 roll',()=>{
  const t=openAmbush({level:2,seed:12});road(t);
  const caster=t.party.actors[1],patient=t.party.actors[3],before=state(t,'rogue'),slots=state(t,'cleric').slots[0];
  assert(state(t,'cleric').prepared.includes('Cure Wounds'));
  assert(t.referee.registry.adjacent('cleric','rogue'));
  const e=act(t,'cleric','cure-wounds',d=>d.target==='rogue'),proof=e.information[0];
  assert.equal(e.channel,'main');assert.equal(e.at-e.startedAt,6);
  assert.equal(proof.sourceRef,binding.refs['Cure Wounds'].ref);assert.equal(proof.spell,'Cure Wounds');
  assert.equal(proof.rank,1);assert.equal(proof.sides,8);assert.equal(proof.faces.length,2);
  assert(proof.faces.every(f=>Number.isInteger(f)&&f>=1&&f<=8));
  assert.equal(proof.points,proof.faces.reduce((a,b)=>a+b,0)+caster.actor.p.prime);
  assert.equal(state(t,'cleric').slots[0],slots-1);
  assert.equal(patient.actor.hp,Math.min(before.maxHp,before.hp+proof.points));
  assert.equal(t.party.actors[1],caster);assert.equal(t.party.actors[3],patient);clean(t);
});

test('a known injured ally beyond touch remains a Healing Word target, not a Cure Wounds target',()=>{
  const t=openAmbush({level:1,seed:7});road(t);
  assert.equal(state(t,'warlock').hp,1);assert(t.referee.registry.knockout('warlock'));
  assert(!t.referee.registry.adjacent('cleric','warlock'));
  assert(choice(t,'cleric','heal','warlock'));assert(!choice(t,'cleric','cure-wounds','warlock'));
  const before=state(t,'cleric').slots.slice(),at=t.player.now();
  assert.throws(()=>t.player.start('cleric',{adapterId:'cure-wounds',target:'warlock'}),/not an observed/);
  assert.deepEqual(state(t,'cleric').slots,before);assert.equal(t.player.now(),at);clean(t);
});

test('natural KO can end through paid touch healing without standing up, returning equipment or curing unrelated incapacity',()=>{
  for(const independent of [false,true]){
    const t=openAmbush({level:1,seed:20});road(t);const a=t.day.party[3];
    assert.equal(a.hp,1);assert(t.referee.registry.knockout('rogue'));assert(t.referee.registry.prone.has('rogue'));
    const dropped=['Shortbow','Rapier'].filter(name=>t.session.position(name).holder===null);
    assert(dropped.length>0,'the weapon actually held at this knockout was dropped');
    // Explicit independent-condition boundary on a naturally knocked-out Actor.
    if(independent)a.special.incapacitated=true;
    const slots=state(t,'cleric').slots[0];act(t,'cleric','cure-wounds',d=>d.target==='rogue');
    assert(a.hp>1);assert.equal(state(t,'cleric').slots[0],slots-1);assert(!t.referee.registry.knockout('rogue'));
    assert.equal(state(t,'rogue').incapacitated,independent);assert(t.referee.registry.prone.has('rogue'));
    for(const name of dropped){assert.equal(t.session.position(name).holder,null);assert.equal(t.session.position(name).at,'junction');}
    clean(t);
  }
});

test('a post-combat healing intention waits for the actual next own turn; observing or quoting never refreshes flags',()=>{
  const t=openAmbush({level:1,seed:4});road(t);const m=t.party.actors[1],p=t.player;
  const before=m.io.snapshot(),now=p.now(),next=t.session.nextOwnTurnAt('cleric');
  assert.equal(now,24);assert.equal(next,27);assert(before.state.slotTurn);assert.equal(before.state.slots[0],1);
  const d=choice(t,'cleric','cure-wounds','cleric');assert(d);
  for(let i=0;i<4;i++){
    p.view('cleric');assert.deepEqual(t.session.quotes('cleric',d),[]);
    assert.deepEqual(m.io.snapshot(),before);assert.equal(p.now(),now);
  }
  const n=p.start('cleric',d);assert.equal(p.now(),next);assert.equal(m.actor.slots[0],0);
  p.wait(p.now()+n);assert.equal(p.now(),33);assert.equal(m.actor.hp,10);
  const turn=audit(t).findLast(e=>e.type==='own-turn-start'&&e.actorId==='cleric');
  assert.equal(turn.at,27);assert(turn.before.state.slotTurn);assert(!turn.after.state.slotTurn);
  assert.deepEqual(turn.before.state.slots,turn.after.state.slots,'a turn never refills spell slots');clean(t);
});

test('Cure Wounds main and Healing Word bonus cannot spend two slots on the same turn, including prefetched tickets',()=>{
  const t=openAmbush({level:2,seed:12});road(t);const p=t.player,s=t.session;
  // The same trusted source scheduling used by player.start, with a concrete
  // spell about to be declared; no direct Actor.round or resource assignment.
  const at=s.nextOwnTurnAt('cleric');s.scheduleOwnTurn({actorId:'cleric',at,sourceRef:binding.refs['Cure Wounds'].ref});p.wait(at);
  const d=choice(t,'cleric','cure-wounds','rogue'),word=choice(t,'cleric','heal','warlock');assert(d&&word);
  const [q]=s.quotes('cleric',d),[oldWord]=s.quotes('cleric',word);assert(q&&oldWord);
  assert.equal(q.cost.cast.components.verbal,true);assert.equal(q.cost.cast.components.somatic,true);
  assert.equal(oldWord.cost.cast.components.verbal,true);assert.equal(oldWord.cost.cast.components.somatic,false);
  assert.equal(state(t,'cleric').inventory.freeHand,true,'the qualified loan condition supplies a free casting hand');
  const slots=state(t,'cleric').slots[0];s.start(q);
  assert.equal(state(t,'cleric').slots[0],slots-1);assert.equal(state(t,'cleric').bonus,true);
  assert.throws(()=>s.start(oldWord),/stale/);assert(!choice(t,'cleric','heal','warlock'));
  assert.equal(p.now(),at);assert.equal(state(t,'cleric').slots[0],slots-1);
  p.wait(at+6);assert(choice(t,'cleric','heal','warlock'));
  act(t,'cleric','heal',d=>d.target==='warlock');assert.equal(state(t,'cleric').slots[0],slots-2);clean(t);
});

test('interrupted Cure Wounds keeps its real slot and main-action cost without healing or immediate retry',()=>{
  const t=openAmbush({level:2,seed:12});road(t);const p=t.player;
  const hp=state(t,'rogue').hp,slots=state(t,'cleric').slots[0],d=choice(t,'cleric','cure-wounds','rogue');assert(d);
  const n=p.start('cleric',d),at=p.now();assert.equal(state(t,'cleric').slots[0],slots-1);
  assert(t.session.interrupt('cleric','explicit interruption boundary','test:1A-Cure-Wounds-interruption'));
  assert.equal(p.lastAction('cleric').status,'interruption');assert.equal(state(t,'rogue').hp,hp);
  assert(!choice(t,'cleric','cure-wounds','rogue'));assert(!choice(t,'cleric','heal','warlock'));
  p.wait(at+n);assert.equal(state(t,'cleric').slots[0],slots-1);assert.equal(state(t,'rogue').hp,hp);
  act(t,'cleric','cure-wounds',d=>d.target==='rogue');assert.equal(state(t,'cleric').slots[0],slots-2);clean(t);
});

test('zero actual slots, incapacitated casters and absent prepared access never become deferred healing permissions',()=>{
  for(const seed of [12,24]){
    const t=openAmbush({level:1,seed});road(t);const before=t.party.actors[1].io.snapshot(),at=t.player.now();
    if(seed===12)assert.equal(before.state.slots[0],0);else assert(before.state.incapacitated);
    assert(!choice(t,'cleric','cure-wounds'));assert(!choice(t,'wizard','cure-wounds'));
    assert.throws(()=>t.player.start('cleric',{adapterId:'cure-wounds',target:'rogue'}),/not an observed/);
    assert.equal(t.player.now(),at);assert.deepEqual(t.party.actors[1].io.snapshot(),before);clean(t);
  }
});

test('cleared-site healing selection uses the offered touch route or ranged route while keeping ordinary KO first aid',()=>{
  const t=openAmbush({level:2,seed:12});road(t);const v=views(t);
  assert.equal(chooseHealing(v,d=>d.target==='rogue').declaration.adapterId,'cure-wounds');
  assert.equal(chooseHealing(v,d=>d.target==='warlock').declaration.adapterId,'heal');
  const u=openAmbush({level:1,seed:7});road(u);
  assert.equal(chooseRecovery(views(u)).declaration.adapterId,'first-aid');clean(t);clean(u);
});
