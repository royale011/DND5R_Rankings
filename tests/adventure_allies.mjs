import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
const load=n=>import(pathToFileURL(process.argv[2]+'/adventure/'+n+'.mjs'));
const {openAlliesTransit}=await load('allies'),{Actor,Dice}=await load('native');
const MOUTH='Mouth of Despair',ids=['wizard','cleric','warlock','rogue'];
function setup(options={}){
  const ep=openAlliesTransit(options),a=ep.authority,s=a.session,c=Object.fromEntries(ids.map(id=>[id,ep.control(id)]));
  const ticket=(id,k,filter=()=>true)=>c[id].candidates().find(d=>d.adapterId===k&&filter(d));
  const run=(id,k,filter)=>{const t=ticket(id,k,filter);assert.ok(t,id+':'+k);return c[id].execute(t);};
  const ok=(id,k,filter)=>assert.equal(run(id,k,filter).status,'completion');
  const pos=id=>s.position(id).at,member=id=>a.party.actors.find(m=>m.id===id),trace=()=>s.audit();
  assert.equal(ep.rankEligible,false);assert.equal(a.party.clock(),s.now);
  return {a,s,c,ticket,run,ok,pos,member,trace,advance:c.wizard.advance};
}
function debit(m){const before=m.io.snapshot();for(const g of m.sourceInventory.filter(g=>g.families?.includes('slot'))){
  const req={claim:{spell:g.resource,grantId:g.grantId,route:'slot'}},[q]=m.io.enumerate(req,before);if(!q)continue;
  const slots=[...m.actor.slots];assert.ok(m.io.commit(req,{...q,expectedVersion:before.version}));
  assert.equal(m.actor.slots[q.cost.slotRank-1],slots[q.cost.slotRank-1]-1);return;
}assert.fail('actual grant/slot transaction missing');}
const resource=m=>({hp:m.actor.hp,temp:m.actor.temp,slots:[...m.actor.slots],used:[...m.actor.used],spent:m.actor.spent});
const method=c=>c.view().facts.filter(f=>f.predicate==='identified-method');
const bed=Object.fromEntries(ids.map(id=>[id,'V5e']));
function notes(options={}){return setup({route:'notes',...options});}
function seedFor(face){for(let i=1;i<10000;i++)if(new Dice(i).die(20)===face)return i;assert.fail('missing fixture face');}

test('four original PCs, five distinct operators, nonlethal interruption is not Concentration',()=>{
  const {a,s,c,ok,advance,pos,trace,member}=setup({events:[{at:120,target:'Darvyn Yev',damage:12,incapacitate:false}]});
  const enrolled=[...a.party.actors,...a.magi];assert.equal(new Set(enrolled.map(m=>m.io)).size,9);
  for(const m of enrolled)assert.ok(s.ownsActorIO(m.id,m.io));for(const m of a.party.actors)assert.ok(m.actor instanceof Actor);
  assert.deepEqual(new Set(a.magi.map(m=>m.id)),new Set(['Abadesh','Darvyn Yev','Iorru','Sabinia Dau','Zeil']));
  const w=member('wizard');debit(w);w.actor.hit(8,new Dice(4));w.actor.temp=3;
  const states=ids.map(id=>resource(member(id))),history=a.inventory.history(),knowledge=c.wizard.view().facts;
  ok('wizard','request-ritual');assert.equal(a.ritual().phase,'working');advance(599);
  const count=trace().length,leases=ids.map(id=>s.lastOwnTurn(id));for(let i=0;i<4;i++){c.wizard.view();c.wizard.candidates();}
  assert.equal(trace().length,count);assert.deepEqual(ids.map(id=>s.lastOwnTurn(id)),leases);assert.deepEqual(c.wizard.view().facts,knowledge);
  assert.ok(ids.every(id=>pos(id)==='V4'));advance(600);assert.equal(a.ritual().phase,'arrived');
  assert.ok(ids.every(id=>pos(id)===MOUTH));assert.ok(a.magi.every(m=>pos(m.id)==='V4'));
  assert.equal(a.magi.find(m=>m.id==='Darvyn Yev').body.hp,158);
  assert.deepEqual(ids.map(id=>resource(member(id))),states);assert.deepEqual(a.inventory.history(),history);
  for(const id of ids)assert.equal(a.inventory.inspect(id+'-pack').holder,id);
  assert.equal(trace().filter(e=>e.adapterId==='mage-work'&&e.type==='completion'&&e.elapsed===600&&e.channel==='exclusive').length,5);
  assert.deepEqual(s.assessment().executionFaults,[]);
});

test('agreement is not readiness, starting is not arrival',()=>{
  const x=setup({readyAt:86400});assert.equal(x.a.ritual().agreement,true);assert.equal(x.run('wizard','request-ritual').status,'failure');
  x.advance(86400);x.ok('wizard','request-ritual');x.advance(86999);assert.equal(x.pos('wizard'),'V4');x.advance(87000);assert.equal(x.pos('wizard'),MOUTH);
});
test('absent participant vs departure during the work',()=>{
  let x=setup({startZones:{rogue:'V5e'}});assert.equal(x.run('wizard','request-ritual').status,'failure');assert.equal(x.a.ritual().jobs.length,0);
  x=setup();x.ok('wizard','request-ritual');x.advance(12);x.ok('rogue','walk');x.advance(600);
  assert.equal(x.pos('wizard'),'V4');assert.equal(x.pos('rogue'),'V5e');assert.equal(x.a.ritual().log[0].elapsed,12);
  assert.equal(x.a.ritual().phase,'gap');assert.equal(x.trace().filter(e=>e.adapterId==='mage-work'&&e.type==='completion').length,0);
});
for(const stop of ['during','tie','deadline'])test('actual interruption: '+stop,()=>{
  const t=stop==='during'?300:600;
  const x=setup(stop==='deadline'?{deadline:t}:{events:[{at:t,target:'Zeil',damage:0,incapacitate:true}]});
  x.ok('cleric','request-ritual');x.advance(600);assert.ok(ids.every(id=>x.pos(id)==='V4'));
  assert.equal(x.a.ritual().phase,'gap');assert.equal(x.a.ritual().log[0].elapsed,t);
  if(stop!=='deadline')assert.ok(x.a.magi.find(m=>m.id==='Zeil').io.snapshot().state.incapacitated);
  assert.ok(x.trace().some(e=>e.type==='interruption'&&e.adapterId==='mage-work'&&e.at===t));
});

test('seed 2026 continuous four-person trace; both check outcomes reach central Thaymount',()=>{
  const x=notes(),{a,c,s,member,pos}=x,expected=[24,43,43,38],rolls=[26,9,8,19];
  const w=member('wizard');debit(w);w.actor.hit(9,new Dice(1));w.actor.temp=4;
  const states=ids.map(id=>resource(member(id)));
  for(const [i,id] of ids.entries()){
    assert.equal(method(c[id]).length,0);x.ok(id,'walk');x.ok(id,'follow-notes');
    assert.equal(pos(id),MOUTH);assert.equal(c[id].view().visible.people.includes('Darvyn Yev'),false);
    const h=a.notes().at(-1);assert.equal(h.id,id);assert.equal(h.roll.total,rolls[i]);
    assert.equal(h.damageDice.length,h.roll.success?5:10);assert.equal(h.damageDice.reduce((a,b)=>a+b),expected[i]);
    const m=member(id);assert.equal(m.actor.hp,states[i].hp-expected[i]+states[i].temp);assert.equal(m.actor.temp,0);
    assert.deepEqual(m.actor.slots,states[i].slots);assert.deepEqual([...m.actor.used],states[i].used);
    assert.equal(a.inventory.inspect(id+'-pack').holder,id);assert.equal(a.inventory.inspect('bed-notes').zone,'V5e');
    assert.equal(a.inventory.inspect('bed-components').quantity,1);
  }
  assert.equal(s.audit().filter(e=>e.adapterId==='follow-notes'&&e.type==='completion'&&e.channel==='main').length,4);
  assert.deepEqual(s.assessment().executionFaults,[]);console.log('seed=2026 Arcana totals',rolls,'Force',expected,'HP',ids.map(id=>member(id).actor.hp));
});

test('Study belongs to its observer; a completed spoken explanation has a real receiver',()=>{
  const x=notes({startZones:bed,seed:seedFor(18)});const old=x.ticket('wizard','follow-notes');
  assert.ok(x.run('wizard','study').identified);assert.equal(method(x.c.wizard).length,1);assert.equal(method(x.c.cleric).length,0);
  assert.equal(x.ticket('wizard','follow-notes'),undefined);assert.throws(()=>x.c.wizard.execute(old));assert.equal(x.pos('wizard'),'V5e');
  x.advance(6);assert.equal(x.run('wizard','explain',d=>d.to==='cleric').status,'begin');x.advance(11);assert.equal(method(x.c.cleric).length,0);
  x.advance(12);assert.equal(method(x.c.cleric).length,1);assert.equal(method(x.c.rogue).length,0);assert.equal(x.a.notes()[0].received.status,'received');
  x.ok('cleric','follow-notes');assert.equal(x.pos('cleric'),MOUTH);
});
test('failed Study does not lock the notes; natural 20 with Exhaustion need not reach DC20',()=>{
  let x=notes({startZones:bed,seed:seedFor(1)});assert.equal(x.run('cleric','study').identified,false);assert.equal(method(x.c.cleric).length,0);
  x.advance(6);x.ok('cleric','follow-notes');assert.equal(x.pos('cleric'),MOUTH);
  x=notes({startZones:bed,seed:seedFor(20)});x.member('cleric').actor.exhaust=2;x.ok('cleric','follow-notes');
  const r=x.a.notes()[0];assert.deepEqual(r.roll.faces,[20]);assert.equal(r.roll.modifier,1);assert.equal(r.roll.total,17);assert.equal(r.damageDice.length,10);
});
test('real bed objects, actual handoff and renewed access; cannot read at a distance',()=>{
  const x=notes({startZones:bed,unreadable:['warlock']});assert.equal(x.ticket('warlock','study'),undefined);assert.equal(x.ticket('warlock','follow-notes'),undefined);
  const stale=x.ticket('cleric','follow-notes'),kit=d=>d.itemId==='bed-components';x.ok('rogue','inventory:take',kit);
  assert.throws(()=>x.c.cleric.execute(stale));assert.equal(x.ticket('cleric','follow-notes'),undefined);assert.ok(x.ticket('cleric','inventory:take',d=>d.itemId==='bed-notes'));
  x.advance(6);x.ok('rogue','inventory:give',d=>kit(d)&&d.to==='cleric');assert.equal(x.a.inventory.inspect('bed-components').holder,'cleric');
  x.ok('cleric','walk');assert.equal(x.ticket('cleric','follow-notes'),undefined);x.advance(12);x.ok('cleric','walk');x.ok('cleric','inventory:drop',kit);
  assert.equal(x.a.inventory.inspect('bed-components').zone,'V5e');x.ok('wizard','follow-notes');assert.equal(x.pos('wizard'),MOUTH);
});
test('foreign, replay, copied, stale-clock and stale-IO handles spend no main',()=>{
  const x=notes({startZones:bed}),t=x.ticket('wizard','follow-notes');assert.throws(()=>x.c.cleric.execute(t));assert.throws(()=>x.c.wizard.execute(JSON.parse(JSON.stringify(t))));
  debit(x.member('wizard'));assert.throws(()=>x.c.wizard.execute(t));const expired=x.ticket('wizard','follow-notes');x.advance(1);assert.throws(()=>x.c.wizard.execute(expired));
  assert.equal(x.a.notes().length,0);const fresh=x.ticket('wizard','follow-notes');assert.equal(x.c.wizard.execute(fresh).status,'completion');assert.throws(()=>x.c.wizard.execute(fresh));
});
test('KO retains arrival, loose held item drops at the installed destination; next life turn is not reset',()=>{
  const x=notes({startZones:bed}),id='rogue',a=x.member(id).actor;x.ok(id,'inventory:hold',d=>d.itemId===id+'-pack');x.advance(6);
  a.hit(a.hp-1,new Dice(2));a.temp=2;x.ok(id,'follow-notes');const r=x.a.notes().at(-1);assert.equal(r.before.hp,1);assert.equal(r.before.temp,2);
  assert.equal(a.hp,0);assert.equal(r.drop.status,'dropped');assert.equal(x.pos(id),MOUTH);assert.equal(r.zone,r.drop.zone);assert.equal(r.drop.at,r.at);
  assert.deepEqual(r.drop.ids,[id+'-pack']);assert.equal(x.a.inventory.inspect(id+'-pack').zone,MOUTH);assert.equal(x.a.inventory.history().at(-1).automatic,true);
  const trace=x.trace();assert.ok(trace.findIndex(e=>e.actionId===r.origin&&e.type==='completion')<trace.findIndex(e=>e.adapterId==='arrival-force'&&e.type==='world'));
  assert.equal(x.c.rogue.candidates().length,0);x.advance(12);assert.ok(a.successes+a.failures>0||a.hp===1);assert.notEqual(a.hp,a.p.hp);assert.equal(x.pos(id),MOUTH);
});

// W1–W5 inputs from the frozen independent characterization; assert the rule,
// not the old observed discrepancy. Controls use the same Cold actors and IO.
const unseen={zone:null,people:[],objects:[]};
test('W1: no live surroundings at zero; memory remains, waking restores observation',()=>{
  for(const seed of [2026,3]){
    const x=notes({startZones:seed===2026?{rogue:'V5e',cleric:'V5e'}:{rogue:'V5e'},seed});
    const r=x.c.rogue,a=x.member('rogue').actor,prior=r.view().facts;
    a.hit(a.hp-1,new Dice(1));x.ok('rogue','follow-notes');assert.equal(a.hp,0);assert.equal(a.dead,false);
    assert.deepEqual(r.view().visible,unseen);if(seed===3)x.ok('cleric','walk');x.ok('cleric','follow-notes');
    assert.deepEqual(r.view().visible,unseen);assert.deepEqual(r.view().facts,prior);assert.deepEqual(r.candidates(),[]);
    if(seed===3){x.advance(6);assert.equal(a.hp,1);assert.ok(r.view().visible.people.includes('cleric'));
      assert.ok(!prior.some(f=>f.subject==='cleric'));assert.ok(r.view().facts.some(f=>f.subject==='cleric'));}
    else assert.ok(prior.some(f=>f.subject==='cleric'));
  }
});
test('W1 control: positive HP incapacity alone is not Unaware; death is not sight',()=>{
  for(const lethal of [false,true]){
    const x=notes({startZones:{rogue:'V5e'}}),a=x.member('rogue').actor,r=x.c.rogue;
    if(lethal)a.hit(a.hp+a.p.hp,new Dice(1));else a.incapacitated=true;
    const old=r.view().facts;x.ok('cleric','walk');assert.deepEqual(r.candidates(),[]);
    if(lethal){assert.ok(a.dead);assert.deepEqual(r.view().visible,unseen);assert.deepEqual(r.view().facts,old);}
    else {assert.ok(a.hp>0);assert.ok(r.view().visible.people.includes('cleric'));assert.ok(r.view().facts.some(f=>f.subject==='cleric'));}
  }
});
test('W2: paid Silence; the actual post-arrival damage save includes current Exhaustion',()=>{
  for(const exhaust of [2,0]){
    const x=notes({seed:10,startZones:{cleric:'V5e'}}),m=x.member('cleric'),a=m.actor,c=x.c.cleric;
    const g=m.sourceInventory.find(g=>g.resource==='Silence'&&g.families?.includes('slot'));
    const req={claim:{spell:'Silence',grantId:g.grantId,route:'slot'}},s=m.io.snapshot(),[q]=m.io.enumerate(req,s);
    const slot=q.cost.slotRank-1,before=a.slots[slot];assert.ok(m.io.commit(req,{...q,expectedVersion:s.version}));
    assert.equal(a.slots[slot],before-1);assert.equal(a.con,'Silence');x.advance(6);
    const h=x.ticket('cleric','follow-notes');a.exhaust=exhaust;
    if(exhaust){assert.equal(c.view().own.state.exhaust,2);assert.throws(()=>c.execute(h),/stale quote version/);assert.equal(x.a.notes().length,0);}
    x.ok('cleric','follow-notes');const [row]=x.a.notes(),d=new Dice(10);
    assert.deepEqual(row.roll.faces,[d.die(20)]);assert.equal(row.roll.total,11-2*exhaust);
    assert.deepEqual(row.damageDice,Array.from({length:10},()=>d.die(8)));assert.equal(row.damageDice.reduce((a,b)=>a+b),36);
    assert.equal(d.die(20),18);assert.equal(a.p.save[2],3);assert.equal(row.zone,MOUTH);
    assert.equal(row.before.con,'Silence');assert.equal(a.con,exhaust?'':'Silence');assert.equal(a.hp,87);
    assert.equal(a.slots[slot],before-1);assert.deepEqual(x.s.assessment().executionFaults,[]);
  }
});
test('W3: an off-room pack cannot invalidate a Study or identify the global action sequence',()=>{
  function compare(hidden){const x=notes({startZones:{wizard:'V5e'}}),w=x.c.wizard,h=x.ticket('wizard','study'),before=w.view();
    if(hidden)x.ok('rogue','inventory:hold',d=>d.itemId==='rogue-pack');assert.deepEqual(w.view(),before);
    const result=w.execute(h);assert.equal(result.status,'completion');assert.ok(!Object.hasOwn(result,'actionId'));
    return [result,w.view()];}
  assert.deepEqual(compare(true),compare(false));
});
test('W4: re-quote after return; same turn still has its main',()=>{
  const x=notes({startZones:{wizard:'V5e'}}),w=x.c.wizard,h=x.ticket('wizard','follow-notes');
  x.ok('wizard','walk');assert.equal(x.pos('wizard'),'V4');assert.ok(!x.ticket('wizard','follow-notes'));
  x.ok('wizard','walk');assert.equal(x.pos('wizard'),'V5e');assert.throws(()=>w.execute(h),/stale location/);
  assert.equal(x.a.notes().length,0);assert.equal(w.view().now,0);x.ok('wizard','follow-notes');
  assert.equal(x.pos('wizard'),MOUTH);assert.equal(w.view().now,0);assert.equal(x.a.notes().length,1);
});
test('W5: incomplete event rejected at admission; actual zero-damage incapacity interrupts',()=>{
  const ev={at:600,target:'Abadesh',incapacitate:true};assert.throws(()=>setup({events:[ev]}),/incomplete NPC event/);
  const x=setup({events:[{...ev,damage:0}]});x.ok('wizard','request-ritual');x.advance(600);
  assert.equal(x.a.ritual().phase,'gap');assert.ok(ids.every(id=>x.pos(id)==='V4'));
  assert.ok(x.trace().some(e=>e.type==='interruption'&&e.actorId==='Abadesh'&&e.elapsed===600));
  assert.deepEqual(x.s.assessment().executionFaults,[]);
  // Lower-level host scheduling, bypassing episode admission, must not turn a
  // recorded world-failure into a real delivery either.
  const y=setup();y.ok('wizard','request-ritual');y.s.schedule({...ev,adapterId:'external',sourceRef:'project:fault-control'});y.advance(600);
  assert.equal(y.s.assessment().executionFaults[0].reason,'unbound external change');assert.equal(y.a.ritual().phase,'gap');
  assert.ok(ids.every(id=>y.pos(id)==='V4'));
});
