// Independent contracts: an assertion failure is a review finding, not a card score.
// Run against the path returned by plague_edition.build in the same tempdir lifetime.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const adv=resolve(process.argv[2],'adventure');
const mod=n=>import(pathToFileURL(resolve(adv,n+'.mjs')));
const {openPlague}=await mod('plague'),{reachPlagueBase}=await mod('plague_policy');
const pcs=['Wizard','Cleric','Warlock','Rogue'], C='Cleric';
const base=opts=>{const h=openPlague(opts);reachPlagueBase(h);return h;};
const road=(h,id,to)=>h.act(id,{adapterId:'plague:travel',to,pace:'normal'});
const move=(h,id,point)=>h.act(id,{adapterId:'plague:step',point});
const manipulate=(h,id,op,itemId,extra={})=>h.act(id,{adapterId:'inventory:'+op,itemId,...extra});
const attempt=(h,spell,terms={},payment={})=>({adapterId:'plague:cast',...h.claim(C,spell,payment),...terms});
const last=(h,kind)=>h.records.findLast(x=>x.kind===kind);
const sha=b=>createHash('sha256').update(b).digest('hex');
const read=p=>JSON.parse(readFileSync(p));
const stable=x=>Array.isArray(x)?x.map(stable):x!==null&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])])):x;

test('pins: dereference actual public documents, not matching labels from another print',()=>{
  const docs=new Map();
  for(const [file,count] of [['plague-rules.json',38],['custody-event-rules.json',8]]){
    const rows=Object.values(read(resolve(adv,file)).rules);assert.equal(rows.length,count);
    for(const {ref,objectSha256} of rows){
      assert(ref.path.startsWith('5etools-src/data/')&&!ref.path.includes('..'));
      if(!docs.has(ref.path)){const raw=readFileSync(ref.path);docs.set(ref.path,{doc:JSON.parse(raw),hash:sha(raw)});}
      const {doc,hash}=docs.get(ref.path);assert.equal(hash,ref.sha256);
      const obj=ref.pointer.slice(1).split('/').reduce((x,k)=>x[k.replaceAll('~1','/').replaceAll('~0','~')],doc);
      assert.equal(sha(JSON.stringify(stable(obj))),objectSha256,ref.sourceId);
    }
  }
  const print=src=>read(`5etools-src/data/spells/spells-${src}.json`).spell.find(s=>s.name==='Lesser Restoration');
  assert.deepEqual([print('phb').time[0].unit,print('xphb').time[0].unit],['action','bonus']);
});

test('four real GR packets: hands, chosen rank, one slotted cast per turn, fifth payment, separate Divine Intervention',()=>{
  const h=base(),a=h.body(C),stock=()=>h.inventory.inspect('diamond-dust'),terms={target:C,mode:'exhaustion'};
  assert.deepEqual(h.party.actors.map(m=>m.id),pcs);assert.equal(stock().quantity,4);
  const m=h.party.actors.find(m=>m.id===C);assert(h.session.ownsActorIO(C,m.io));
  const gr=(p={})=>attempt(h,'Greater Restoration',terms,p);
  manipulate(h,C,'hold','medicine:0');const initial=a.slots.slice();
  assert.throws(()=>h.start(C,gr()),/payment|executable/);assert.deepEqual(a.slots,initial);
  manipulate(h,C,'stow','medicine:0');h.settle(C);
  const before=a.slots.slice();let n=4;
  for(const rank of [5,6,7,8]){
    const r=h.start(C,gr({rank}));before[rank-1]--;assert.deepEqual(a.slots,before);assert.equal(stock().quantity,--n);
    assert.throws(()=>h.start(C,attempt(h,'Healing Word',{target:C})),/payment|executable/);
    h.session.advanceTo(r.due);assert.equal(last(h,'exhaustion-treated').actionId,r.actionId);
    h.settle(C); // the next ranked test is another main and another slot
  }
  assert.throws(()=>h.start(C,gr({rank:5})),/payment|executable/);assert.deepEqual(a.slots,before);
  const di=gr({route:'intervention'});assert.equal(h.act(C,di).status,'completion');assert.deepEqual(a.slots,before);assert.equal(stock().quantity,0);
  assert.throws(()=>h.start(C,di),/payment|executable/);assert.deepEqual(h.report().executionGaps,[]);
});

test('receiver cannot fill a two-day shortfall by inspecting its own untouched care portion',()=>{
  const h=base({foodPounds:118,medicineDoses:0}),intake='granary-intake',care='care-food:'+intake,point=h.position(intake).point;
  const initial=h.inventory.inspect(care);assert.equal(initial.ownerNpc,intake);assert.deepEqual(h.position(care).point,point);
  const trips=pcs.map(id=>h.start(id,{adapterId:'plague:travel',to:'granary',pace:'normal'}));h.session.advanceTo(Math.max(...trips.map(x=>x.due)));
  const delivered=pcs.map(id=>'food:'+id);for(const id of pcs)manipulate(h,id,'drop','food:'+id,{point});
  h.act(C,{adapterId:'plague:offer',line:'provisions',items:delivered});assert.equal(h.report().partial.nourishmentUnits,118);
  try{h.act(C,{adapterId:'plague:offer',line:'provisions',items:[care]});}catch(e){if(!/care|accept|deposit|offer|stock|eligible|executable/i.test(e.message))throw e;}
  assert.deepEqual(h.inventory.inspect(care),initial);const r=h.report();
  assert.equal(r.partial.nourishmentUnits,118,JSON.stringify({receipt:r.receipts.find(x=>x.itemId===care),partial:r.partial}));
});

test('walk from an off-axis actual position must not traverse beyond Speed for a flat edge price',()=>{
  const h=base();road(h,C,'clinic');move(h,C,[10580,-15]);h.settle(C);
  const from=h.position(C).point,v=h.body(C).p.speed,start=h.session.now;
  let result;try{result=h.act(C,{adapterId:'plague:walk',to:'clinic-mid'});}catch(e){if(!/route|movement|position|waypoint|executable|distance|gap/i.test(e.message))throw e;return;}
  const to=h.position(C).point,d=Math.hypot(to[0]-from[0],to[1]-from[1]),paid=last(h,'local-movement-paid');
  if(result.status==='completion')assert(d<=paid.movementCost+1e-7&&d<=v+1e-7,JSON.stringify({from,to,d,v,elapsed:h.session.now-start,paid}));
});

test('using a real Goodberry as meal food must not keep its nourishment but silently lose its healing',()=>{
  const h=base({includeNutritionWitness:true}),id='Druid'; // separate witness world, never the four-PC policy
  const a=h.body(id);a.hp-=1; // staged nonlethal wound on the enrolled Actor; NOT a source damage event
  const before=a.hp,food0=h.publicView(id).ownMeal.food;
  const cast=h.act(id,{adapterId:'plague:cast',...h.claim(id,'Goodberry')});assert.equal(cast.status,'completion');
  const [foodId]=last(h,'food-created').items;assert.equal(h.inventory.inspect(foodId).contents.amount,10);
  const d={adapterId:'plague:meal',foodId,waterIds:[`water:${id}:1`,`water:${id}:2`]};
  try{h.act(id,d);}catch(e){if(!/berry|meal|hand|execution gap|executable/i.test(e.message))throw e;}
  const n=h.inventory.inspect(foodId).contents.amount;
  if(n===10){assert.equal(h.publicView(id).ownMeal.food,food0);return;} // may require the dedicated Bonus Action path
  assert.equal(n,9);assert.equal(h.publicView(id).ownMeal.food,food0+1);
  assert.equal(a.hp,before+1,JSON.stringify({before,after:a.hp,n,meal:last(h,'actual-meal'),at:h.session.now}));
});

test('same civil day, 4h+4h+4h road: extended-travel rolls or explicit unresolved travel, not an unconditional arrival',()=>{
  const h=base(),id='Rogue';road(h,id,'archive');assert.equal(h.session.now,59400);
  try{road(h,id,'base');}catch(e){if(!/extended|travel|bound|gap/i.test(e.message))throw e;return;}
  const r=h.report(),rolls=r.records.filter(e=>e.kind==='constitution-save'&&e.actorId===id&&e.at>59400);
  const trace={at:r.now,zone:h.position(id).zone,rolls:rolls.map(e=>[e.at,e.dc]),exhaust:h.body(id).exhaust,gaps:r.executionGaps,faults:r.sessionAssessment.executionFaults};
  if(!trace.gaps.length&&!trace.faults.length&&trace.zone==='base')assert.deepEqual(trace.rolls,[[63000,11],[66600,12],[70200,13],[73800,14]],JSON.stringify(trace));
});
