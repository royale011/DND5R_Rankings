import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const module=name=>import(pathToFileURL(join(process.argv[2],'adventure',name)));
const {openAlliesFleet}=await module('allies_fleet.mjs');
const {Actor,Dice}=await module('native.mjs');
const {TARGETS}=await module('allies_fleet_policy.mjs');
const ids=['wizard','cleric','warlock','rogue'];
const HR=3600;
const W='wizard', H='Ala Harbor', MOUTH='Mouth of Despair', B4='B4 private audience', B5='B5 berth', B1='B1 west beach';
const to=z=>h=>h.to===z, ship=i=>h=>h.ship===i;

function scenario(opts={}){
  const x=openAlliesFleet({seed:2026,...opts}),a=x.authority,s=a.session;
  const c=Object.fromEntries(ids.map(id=>[id,x.control(id)]));
  const {open,close,deadline}=a.conditions();
  const end=t=>c[W].advance(t), wait=t=>end(t+s.now), pos=id=>s.position(id).at;
  const find=(id,action,p=()=>true)=>c[id].candidates().find(h=>h.adapterId===action&&p(h));
  const act=(id,action,p)=>{const h=find(id,action,p);assert.ok(h,`${id} no ${action} at ${pos(id)} t=${s.now}`);return c[id].execute(h);};
  const step=(id,action,dt,p)=>{
    const t=s.now,r=act(id,action,p);
    assert.equal(r.status,dt?'begin':'completion',JSON.stringify(r));
    if(dt){wait(dt); const e=s.audit().findLast(e=>e.actorId===id&&e.adapterId===action);assert.equal(e.type,'completion',JSON.stringify(e.reason));assert.equal(e.at,t+dt);return e;}
  };
  function goHarbor(id=W){step(id,'road',1800);step(id,'trade-gate',6);}
  function book(){step(W,'hire-keelboat',60);step(W,'board-keelboat',6);step(W,'hire-cove-passage',60);}
  function approach(){step(W,'sail-keelboat',30*HR);step(W,'disembark',6);assert.equal(pos(W),B1);}
  function meet(){c[W].openTurn();const e=step(W,'parley-lookout',6);assert.ok(e.information[0].total>=15);
    step(W,'cove-walk',60,to(B4));step(W,'meet-sharlei',60);step(W,'explain-mission',60);}
  function goods(){step(W,'cove-walk',60,to('B9 secured exit'));
    step(W,'take-cove-property',60,h=>h.item.includes('map'));step(W,'take-cove-property',60,h=>h.item.includes('cart'));
    step(W,'cove-walk',60,to(B4));}
  function settle(){step(W,'settle-cove-bargain',60);}
  function issue(indices){for(const i of indices)step(W,'issue-sealed-order',60,ship(i));}
  function deliver(indices){step(W,'cove-walk',60,to(B5));for(const i of indices)step(W,'deliver-sealed-order',60,ship(i));}
  function comeBack(){if(pos(W)===B5)step(W,'cove-walk',60,to(B4));step(W,'cove-walk',60,to(B1));
    step(W,'board-keelboat',6);step(W,'sail-keelboat',30*HR);step(W,'disembark',6);step(W,'trade-gate',6);step(W,'road',1800);assert.equal(pos(W),'V4');}
  const ritual=()=>{step(W,'request-ritual',0);wait(599);assert.equal(pos(W),'V4');wait(1);assert.ok(ids.every(id=>pos(id)===MOUTH));};
  const marks=()=>s.audit().flatMap(e=>e.effects?.filter(d=>d.kind==='observed').map(d=>[d.subject,d.value,e.at])??[]);
  const finish=points=>{end(deadline);const r=a.outcome();assert.deepEqual(r.executionFaults,[]);assert.equal(r.value,points/100,JSON.stringify(r));
    assert.deepEqual(r.parts.map(p=>[p.id,p.weight]),[['route',[50,1]],['ship1',[25,1]],['ship2',[25,1]]]);return r;};
  return {x,a,s,c,end,wait,pos,find,act,step,goHarbor,book,approach,meet,goods,settle,issue,deliver,comeBack,ritual,marks,finish,open,close,deadline};
}

test('independent audiences and actual transports before/after five original archmages',()=>{
  const q=scenario({knownIntel:TARGETS});
  for(const m of q.a.party.actors){assert.ok(m.actor instanceof Actor);assert.ok(q.s.ownsActorIO(m.id,m.io));}
  assert.equal(q.act(W,'request-ritual').status,'failure');
  q.goHarbor();q.step('cleric','meet-yev',60);
  q.book();q.approach();q.meet();q.goods();q.settle();
  assert.ok(!q.marks().some(([,v])=>v==='intercepted'));
  assert.equal(q.s.position('18 GP rental purse').holder,'Rensha Voll');
  assert.equal(q.s.position('150 GP cove purse').holder,'Moira');
  assert.equal(q.s.position('Zultan’s gold cart').holder,'Sharlei');
  assert.equal(q.s.position('Zultan’s map').holder,'Sharlei');
  q.issue([0,1]);assert.deepEqual(q.a.fleet().map(v=>v.receipt),[null,null]);
  q.deliver([0,1]);const receipts=q.a.fleet().map(v=>v.receipt);
  assert.notEqual(receipts[0].actionId,receipts[1].actionId);
  for(const r of receipts)assert.ok(q.s.audit().some(e=>e.actionId===r.actionId&&e.type==='completion'&&e.actorId===r.courier));
  q.comeBack();q.ritual();const arrival=q.marks().find(([,v])=>v==='opened-for-party')[2];
  assert.ok(q.open[0]+600<arrival&&arrival<q.open[1]);
  q.finish(100);
  assert.deepEqual(q.marks().filter(([,v])=>v==='intercepted'),q.open.map((t,i)=>[`transport${i+1}`,'intercepted',t+600]));
  for(const [i,v] of q.a.fleet().entries()){
    assert.equal(v.shipZone,`Guarded anchorage ${i+1}`);assert.equal(v.cargo.holder,'Bitterstem');
  }
  for(const m of q.a.magi)assert.equal(q.pos(m.id),'V4');
});

test('overnight really recovers; it costs enough time that only the second window remains',()=>{
  const q=scenario({knownIntel:[TARGETS[1]]});
  const m=q.a.party.actors.find(m=>m.id===W),a=m.actor;
  const g=m.sourceInventory.find(g=>g.resource==='Magic Missile'&&g.families?.includes('slot'));
  const req={claim:{spell:g.resource,grantId:g.grantId,route:'slot'}},snapshot=m.io.snapshot();
  const [option]=m.io.enumerate(req,snapshot);assert.ok(m.io.commit(req,{...option,expectedVersion:snapshot.version}));
  const rank=option.cost.slotRank-1,remaining=a.slots[rank];a.hit(9,new Dice(1));a.exhaust=1;
  q.step('cleric','meet-yev',60);q.goHarbor();
  assert.equal(q.act(W,'overnight').status,'begin');const start=q.s.now;
  assert.deepEqual(q.c.wizard.view().visible,{zone:null,people:[],objects:[]});assert.deepEqual(q.c.wizard.candidates(),[]);
  q.wait(8*HR-1);assert.equal(q.a.restReceipt(W),null);assert.equal(a.slots[rank],remaining);assert.equal(a.hp,a.p.hp-9);
  const access=m.access();
  const old=access.ordinaryPrepared;
  const replacement=access.grants.find(g=>g.acquisition==='acquired'&&g.route==='prepared'&&!a.prepared.has(g.resource));
  const revised=old.map(n=>n==='Magic Missile'?replacement.resource:n);
  assert.throws(()=>q.c.wizard.prepare(revised));
  q.wait(1);assert.equal(q.a.restReceipt(W).at,start+8*HR);assert.equal(a.slots[rank],remaining+1);assert.equal(a.hp,a.p.hp);assert.equal(a.exhaust,0);
  q.c.wizard.prepare(revised);assert.ok(a.prepared.has(replacement.resource));assert.ok(!a.prepared.has('Magic Missile'));
  assert.throws(()=>q.c.wizard.prepare(old));
  assert.ok(!q.find(W,'overnight'));assert.ok(q.find(W,'hire-keelboat'));
  q.book();q.approach();assert.ok(q.s.now>q.close[0]);
  q.meet();q.goods();q.settle();assert.ok(!q.find(W,'issue-sealed-order',ship(0)));q.issue([1]);q.deliver([1]);
  q.comeBack();q.ritual();const result=q.finish(75);
  assert.deepEqual(result.parts.map(p=>p.value),[true,false,true]);
  assert.deepEqual(q.marks().filter(([,v])=>['missed','intercepted'].includes(v)),[
    ['transport1','missed',q.close[0]],['transport2','intercepted',q.open[1]+600]]);
});

test('known list does not reveal sailings or the private host; briefings have actual listeners',()=>{
  const q=scenario();const predicates=id=>q.c[id].view().facts.map(f=>f.predicate);
  assert.ok(predicates(W).includes('listed-focus-transport'));assert.ok(!predicates(W).includes('published-sailing'));
  assert.ok(!predicates('cleric').includes('listed-focus-transport'));q.goHarbor();
  q.step(W,'read-manifest',60,ship(0));assert.ok(!q.find(W,'brief-companion',h=>h.to==='cleric'));
  q.goHarbor('cleric');assert.equal(q.act(W,'brief-companion',h=>h.to==='cleric').status,'begin');
  q.wait(5);assert.ok(!predicates('cleric').includes('published-sailing'));q.wait(1);
  assert.ok(predicates('cleric').includes('published-sailing'));assert.ok(!predicates('warlock').includes('published-sailing'));
  q.book();q.approach();q.c.wizard.openTurn();q.step(W,'parley-lookout',6);q.step(W,'cove-walk',60,to(B4));
  assert.ok(q.c.wizard.view().visible.people.includes('private host'));assert.ok(!q.c.wizard.view().visible.people.includes('Sharlei'));
  assert.ok(!q.find(W,'explain-mission'));const old=q.c.wizard.view();q.c.wizard.candidates();assert.deepEqual(q.c.wizard.view(),old);
  q.step(W,'meet-sharlei',60);assert.ok(predicates(W).includes('pirate-identity'));assert.ok(!predicates('cleric').includes('pirate-identity'));
  q.step(W,'explain-mission',60);q.goods();q.settle();assert.ok(q.find(W,'issue-sealed-order',ship(0)));
  assert.ok(!q.find(W,'issue-sealed-order',ship(1)));q.issue([0]);q.finish(0);
});

test('receipt too late for first departure; second is independent; exact-cutoff diversion does not count',()=>{
  const q=scenario({knownIntel:TARGETS,windows:{open:[114000,236000],close:[115800,236600]}});
  q.goHarbor();q.book();q.approach();q.meet();q.goods();q.settle();q.issue([0,1]);
  q.step(W,'cove-walk',60,to(B5));q.end(q.open[0]-1200-60);
  q.step(W,'deliver-sealed-order',60,ship(0));
  q.step(W,'deliver-sealed-order',60,ship(1));q.finish(0);
  assert.equal(q.a.fleet()[0].receipt.at,q.open[0]-1200);
  assert.ok(q.marks().some(([s,v])=>s==='transport2'&&v==='heaved-to'));
  assert.deepEqual(q.marks().filter(([,v])=>v==='missed').map(r=>r[2]),q.close);
});

test('gate ticket is exclusive, unpaid boat cannot be boarded and in-flight boat cannot take new passengers',()=>{
  const q=scenario();
  assert.equal(q.act(W,'road').status,'begin');assert.equal(q.act('rogue','road').status,'begin');q.wait(1800);
  const old=q.find('rogue','trade-gate');assert.equal(q.act(W,'trade-gate').status,'begin');
  assert.throws(()=>q.c.rogue.execute(old));assert.equal(q.pos('rogue'),'Trade portal west');
  q.wait(6);q.step('rogue','trade-gate',6);assert.ok(!q.find('rogue','board-keelboat'));
  q.step(W,'hire-keelboat',60);q.step(W,'board-keelboat',6);assert.ok(!q.find(W,'sail-keelboat'));
  q.step(W,'hire-cove-passage',60);const embark=q.find('rogue','board-keelboat');assert.ok(embark);
  assert.equal(q.act(W,'sail-keelboat').status,'begin');assert.ok(!q.find('rogue','board-keelboat'));
  assert.throws(()=>q.c.rogue.execute(embark));q.wait(30*HR-1);assert.match(q.pos(W),/Ala Harbor/);
  q.wait(1);assert.match(q.pos(W),/Blackrock/);assert.equal(q.pos('rogue'),H);
  const unfunded=scenario({funded:false});unfunded.goHarbor();assert.ok(!unfunded.find(W,'hire-keelboat'));unfunded.finish(0);
});

test('a bargained order needs actual crew commitment; disclosure changes the next private audience',()=>{
  const q=scenario({knownIntel:TARGETS,windows:{crewUntil:130000}});
  q.goHarbor();q.book();q.approach();q.meet();
  q.step(W,'cove-walk',60,to(B1));q.step(W,'board-keelboat',6);
  const report=q.step(W,'disclose-to-moira',6);assert.equal(report.information[0].recipient,'Moira');
  q.step(W,'disembark',6);q.step(W,'cove-walk',60,to(B4));q.goods();
  q.act(W,'settle-cove-bargain');q.wait(60);assert.equal(q.s.audit().at(-1).type,'failure');
  assert.equal(q.s.position('Zultan’s gold cart').holder,W);
  q.step(W,'reconfirm-privacy',120);q.settle();q.issue([0,1]);q.deliver([0,1]);q.finish(25);
  assert.ok(q.a.fleet()[1].receipt);assert.deepEqual(q.marks().filter(([,v])=>v==='intercepted'),[['transport1','intercepted',q.open[0]+600]]);
});

test('the notes and the accepted ritual each convey the party and its actual carried briefing',()=>{
  const q=scenario({route:'notes'});
  assert.ok(!q.find(W,'meet-yev'));
  for(const id of ids){q.step(id,'walk',0);q.step(id,'follow-notes',0);assert.equal(q.pos(id),MOUTH);q.wait(6);}
  assert.equal(q.s.position('Thrul’s parchment').at,MOUTH);
  assert.equal(q.a.notes().filter(e=>e.before&&e.after.hp<e.before.hp).length,4);
  q.finish(50);
  const ready=scenario();ready.step(W,'meet-yev',60);ready.ritual();
  assert.equal(ready.s.position('18 GP rental purse').at,MOUTH);ready.finish(50);
});

test('five-person transit can be denied without giving fleet credit',()=>{
  const q=scenario({events:[{at:660,target:'Zeil',damage:0,incapacitate:true}]});
  q.step(W,'meet-yev',60);q.step(W,'request-ritual',0);q.wait(600);assert.equal(q.pos(W),'V4');
  assert.equal(q.a.ritual().phase,'gap');q.finish(0);
});

test('a failed lookout check stops that unimplemented encounter instead of grading it as a defeat',()=>{
  const q=scenario({seed:1});q.goHarbor();q.book();q.approach();q.c.wizard.openTurn();
  const e=q.step(W,'parley-lookout',6);assert.ok(e.information[0].total<15);
  assert.ok(!q.find(W,'cove-walk'));q.end(q.deadline);
  const result=q.a.outcome();assert.equal(result.status,'incomplete');assert.equal(result.value,null);
});
