import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
const load=n=>import(pathToFileURL(process.argv[2]+'/adventure/'+n+'.mjs'));
const {openPlague}=await load('plague');
const {runLogisticsReference,reachPlagueBase}=await load('plague_policy');
const ids=['Wizard','Cleric','Warlock','Rogue'];
const patients={seed:1,medicalDemand:'patients',medicineDoses:0};
const events=(h,k)=>h.report().records.filter(e=>e.kind===k);
const who=(h,id)=>h.party.actors.find(m=>m.id===id);
const ok=h=>{assert.deepEqual(h.report().sessionAssessment.executionFaults,[]);assert.deepEqual(h.report().executionGaps,[]);assert.equal(h.report().rankEligible,false);};
const travel=(h,group,to)=>{const a=group.map(id=>h.start(id,{adapterId:'plague:travel',to,pace:'normal'}));h.session.advanceTo(Math.max(...a.map(x=>x.due)));};
const item=(h,actor,op,itemId,options={})=>h.act(actor,{adapterId:'inventory:'+op,itemId,...options});
const cast=(h,id,spell,details={},payment={})=>h.act(id,{adapterId:'plague:cast',...h.claim(id,spell,payment),...details});
const inspect=(h,id)=>h.inventory.inspect(id).contents;

test('original seed-1 reserve itinerary: real read, sleep, preparation, four PCs, clean boundary and both actual receipts',()=>{
  const h=openPlague({seed:1}),members=h.party.actors.map(({id,actor,io})=>({id,actor,io}));
  assert.deepEqual(members.map(x=>x.id),ids);
  const cleric=who(h,'Cleric'),initial=cleric.access().ordinaryPrepared;
  assert(initial.includes('Raise Dead'));assert(!initial.includes('Resurrection'));assert(!initial.includes('Purify Food and Drink'));
  assert.throws(()=>h.prepare('Cleric',{},h.choices.preparation.Cleric),/actually read/);
  assert.throws(()=>h.party.rests.apply(Object.freeze({})),/foreign/);
  const slots=Object.fromEntries(members.map(m=>[m.id,m.actor.slots.slice()]));
  // Observe the original counterexample exactly at resolution, before pickups.
  const trace={...h,act(id,d){const result=h.act(id,d);if(d.spell==='Purify Food and Drink'){
    assert.deepEqual(result,{actionId:'a17',at:45606,status:'completion'});
    for(const actor of ids){assert.deepEqual(h.position('food:'+actor).point,[0,0]);assert.equal(h.inventory.inspect('food:'+actor).holder,null);
      const pos=h.position('personal-food:'+actor);assert.equal(Math.hypot(...pos.point),5);}
    assert.deepEqual(h.position('medicine:0').point,[0,5]);assert.equal(inspect(h,'medicine:0').amount,1);
    assert.deepEqual(events(h,'food-purified')[0].items,[]);assert.deepEqual(h.stock.history(),[]);
  }return result;}};
  runLogisticsReference(trace,{});ok(h);assert.equal(h.session.now,49230);
  for(const m of members){assert.equal(who(h,m.id).actor,m.actor);assert.equal(who(h,m.id).io,m.io);assert(h.session.ownsActorIO(m.id,m.io));
    assert.deepEqual(m.actor.slots,slots[m.id]);const period=h.party.rests.history().find(x=>x.actorId===m.id&&x.type==='period-finished');
    assert.deepEqual([period.at,period.slept,period.light],[30600,21600,7200]);assert.equal(events(h,'book-read').find(e=>e.actorId===m.id).at,1800);
    assert.equal(events(h,'stood').find(e=>e.actorId===m.id).at,23403);}
  assert(cleric.access().ordinaryPrepared.includes('Purify Food and Drink'));assert(cleric.access().ordinaryPrepared.includes('Raise Dead'));
  assert.throws(()=>h.prepare('Cleric',h.lastRestEvent('Cleric'),h.choices.preparation.Cleric));
  const warlock=who(h,'Warlock');assert(warlock.tome.view().book);assert.throws(()=>warlock.tome.conjure(h.lastRestEvent('Warlock'),h.choices.tome));
  assert.deepEqual(h.report().receipts.map(e=>[e.at,e.qualifiedUnits]),[[48024,1],[48024,1],...[1,2,3,4].map(()=>[49230,30])]);
  assert.equal(h.report().partial.currentPatientsTreated,false);assert(h.report().partial.medicineReserve);
});
for(const approach of ['ranged-heal','touch-lesser'])test('original seed-1 current-patients: '+approach,()=>{
  const h=openPlague(patients),before=h.body('Cleric').slots.slice();runLogisticsReference(h,{purifyCargo:false,medicalApproach:approach});ok(h);
  const r=h.report(),touch=approach==='touch-lesser',paid=events(h,'spell-paid');
  assert.equal(r.now,touch?48640:48612);assert.equal(r.partial.medicineReserve,false);assert.equal(r.partial.medicineReserveUnits,0);
  assert(r.partial.currentPatientsTreated&&r.partial.provisions);assert.equal(r.medicalCures.length,2);
  assert.deepEqual(r.medicalCures.map(e=>[e.subject,e.token,e.at,e.method]),['patient-a','patient-b'].map((id,i)=>[id,'infection-'+(i+1),(touch?47412:47400)+6*i,touch?'Lesser Restoration':'Heal']));
  assert.deepEqual(paid.map(e=>[e.at,e.claim.rank]),touch?[[47412,2],[47418,2],[47424,2]]:[[47400,6],[47406,7]]);
  for(const {claim} of paid)before[claim.rank-1]--;assert.deepEqual(h.body('Cleric').slots,before);
  for(const id of ['patient-a','patient-b']){assert.equal(h.body(id).hp,touch?2:4);assert.equal(h.body(id).exhaust,1);assert.equal(h.disease.actual(id).infection,null);}
  if(touch){assert.equal(events(h,'lesser-restoration').at(-1).target,'Cleric');assert(r.disease.some(e=>e.subject==='Cleric'&&e.kind==='exposure-save'));
    assert.equal(events(h,'local-movement-paid').filter(e=>e.actorId==='Cleric').length,6);}
  assert(r.unbound.some(x=>x.includes('regional severance')));
});

const offer=(h,id,line,items)=>h.act(id,{adapterId:'plague:offer',line,items});
const step=(h,id,point)=>h.act(id,{adapterId:'plague:step',point});
const walk=(h,id,to)=>{h.act(id,{adapterId:'plague:walk',to});h.settle(id);};
const pfd=(h,point)=>cast(h,'Cleric','Purify Food and Drink',{point});
function exposed(){const h=openPlague({seed:1,contaminatedFood:true});reachPlagueBase(h);
  for(const id of ids){assert(inspect(h,'food:'+id).infected);if(id!=='Rogue')item(h,id,'drop','food:'+id,{point:[0,0]});}return h;}
test('dirty boundary: paid slot, commit the three determined packs, explicit unresolved fourth; stale decay never undoes purification',()=>{
  const h=exposed(),slot=h.body('Cleric').slots[0],pack=inspect(h,'food:Rogue');
  const r=pfd(h,[0,0]);assert.equal(r.status,'failure');assert.equal(h.body('Cleric').slots[0],slot-1);
  const e=events(h,'food-purified')[0];assert.deepEqual(e.items,ids.slice(0,3).map(id=>'food:'+id));
  assert.deepEqual(e.unresolved,[{id:'food:Rogue',reason:'partial bundle coverage'}]);assert.equal(e.actionId,r.actionId);
  assert.equal(h.report().executionGaps[0].paymentRetained,true);assert(!h.session.assessment().scorable);
  assert.deepEqual(inspect(h,'food:Rogue'),pack);
  for(const id of ids.slice(0,3)){const c=inspect(h,'food:'+id);assert(!c.infected);assert.equal(c.amount,480);assert.equal(c.decayAt,null);}
  h.session.advanceTo(Math.max(...events(h,'road-arrived').map(e=>e.at),pack.decayAt,45000+24*3600));
  assert.equal(inspect(h,'food:Rogue').state,'fungal-mass');assert.equal(inspect(h,'food:Wizard').state,'fresh');
});
test('same dirty input: actual move of carried fourth pack, in-range offset center covers all four',()=>{
  const h=exposed(),start=h.session.now;
  step(h,'Rogue',[0,0]);assert.equal(h.session.now,start+1);assert.deepEqual(h.position('food:Rogue').point,[0,0]);
  h.settle('Cleric');assert.equal(h.session.now,start+6);
  assert.equal(pfd(h,[0,-2]).status,'completion');ok(h);assert.deepEqual(events(h,'food-purified')[0].items.sort(),ids.map(x=>'food:'+x).sort());
  assert.equal(inspect(h,'medicine:0').uid,'Elixir of Health|XDMG');assert.equal(h.report().receipts.length,0);
});
test('separate clinics, actual transfer and split travel; NPC inspects for six seconds even when offerer becomes incapacitated',()=>{
  const h=openPlague({layout:'split-line'});reachPlagueBase(h);
  step(h,'Cleric',[5,5]);h.settle('Cleric');item(h,'Cleric','give','food:Cleric',{to:'Warlock'});assert.equal(h.inventory.inspect('food:Cleric').holder,'Warlock');
  item(h,'Warlock','stow','food:Cleric');h.settle('Warlock');
  const grain=['Wizard','Warlock','Rogue'],out=grain.map(id=>h.start(id,{adapterId:'plague:travel',to:'granary',pace:'fast'}));
  travel(h,['Cleric'],'clinic');const clinic=h.publicView('Cleric').briefing.sites.clinic;
  for(const id of ['medicine:0','medicine:1'])item(h,'Cleric','drop',id,{point:clinic});
  const intake=h.start('Cleric',{adapterId:'plague:offer',line:'medicine',items:['medicine:0','medicine:1']});
  h.body('Cleric').incapacitated=true;h.session.advanceTo(intake.due-1);assert(!h.report().partial.medicineReserve);
  h.session.advanceTo(intake.due);assert(h.report().partial.medicineReserve);assert.equal(h.report().partial.nourishmentUnits,0);
  h.session.advanceTo(Math.max(...out.map(a=>a.due)));const granary=h.publicView('Wizard').briefing.sites.granary;
  for(const id of ids)item(h,id==='Cleric'?'Warlock':id,'drop','food:'+id,{point:granary});
  offer(h,'Wizard','provisions',ids.map(id=>'food:'+id));ok(h);assert.equal(h.report().partial.nourishmentUnits,120);
  assert.deepEqual(h.position('food:Cleric').point,granary);assert(!h.publicView('Cleric').received.some(e=>e.line==='provisions'));
});
test('exact close is too late at BOTH counters, though NPC receives the actual later cargo',()=>{
  const h=openPlague();reachPlagueBase(h);travel(h,ids,'clinic');
  for(const id of ['medicine:0','medicine:1'])item(h,'Cleric','drop',id,{point:h.position('clinic-intake').point});
  h.session.advanceTo(48600-6);offer(h,'Cleric','medicine',['medicine:0','medicine:1']);travel(h,ids,'granary');
  for(const id of ids)item(h,id,'drop','food:'+id,{point:h.position('granary-intake').point});
  h.session.advanceTo(55800-6);offer(h,'Rogue','provisions',ids.map(id=>'food:'+id));ok(h);
  assert.deepEqual(events(h,'supply-window-closed').map(e=>e.at),[48600,55800]);assert.deepEqual(h.report().receipts.map(e=>e.at),[48600,48600,55800,55800,55800,55800]);
  assert(h.report().receipts.every(e=>!e.inTime));assert(!h.report().partial.supplyLine);
});
test('no invisible rest or refresh from repeated views/quotes; actual moving touch target lost after real payment',()=>{
  // Under elapsed work the same target can leave between payment and resolution.
  for(const actionTiming of ['elapsed-work','turn-point']){
  const h=openPlague({actionTiming});reachPlagueBase(h);step(h,'Wizard',[0,0]);h.ownTurn('Cleric');
  const d={adapterId:'plague:cast',...h.claim('Cleric','Lesser Restoration'),target:'Wizard',mode:'plague'};
  const state=()=>[h.session.now,h.body('Cleric').slots.slice(),h.session.currentTurn('Cleric'),who(h,'Cleric').io.snapshot().version,h.report().records.length,h.inventory.history().length];
  const initial=state();for(let i=0;i<3;i++){assert(h.session.quotes('Cleric',d).length);h.publicView('Wizard');h.report();}assert.deepEqual(state(),initial);
  const r=h.start('Cleric',d),w=h.start('Wizard',{adapterId:'plague:travel',to:'granary',pace:'normal'});h.session.advanceTo(r.due);ok(h);
  assert.equal(h.body('Cleric').slots[1],initial[1][1]-1);assert.equal(h.report().medicalCures.length,0);
  if(actionTiming==='elapsed-work')assert.equal(events(h,'spell-target-lost')[0].actionId,r.actionId);
  else{assert.equal(r.due,initial[0]);assert.equal(events(h,'lesser-restoration')[0].actionId,r.actionId);assert.deepEqual(events(h,'spell-target-lost'),[]);}
  h.session.advanceTo(w.due);assert.equal(h.position('Wizard').zone,'granary');
  }
});
test('optional fifth source in its own world: ten real berries, consumption, finite food/water, receipt before expiry survives later loss',()=>{
  const h=openPlague({includeNutritionWitness:true});assert.deepEqual(h.party.actors.map(m=>m.id),[...ids,'Druid']);reachPlagueBase(h);
  cast(h,'Druid','Goodberry');const [berry]=events(h,'food-created')[0].items,c=inspect(h,berry);assert.equal(c.amount,10);assert.equal(c.expiresAt-c.createdAt,86400);
  h.act('Druid',{adapterId:'plague:eat-berry',itemId:berry});assert.equal(inspect(h,berry).amount,9);assert.equal(h.publicView('Druid').ownMeal.food,1);
  travel(h,['Druid','Cleric'],'granary');const point=h.position('granary-intake').point;
  cast(h,'Cleric','Create Food and Water',{at:'granary',point});const [food,water]=events(h,'food-created')[1].items;
  assert.equal(inspect(h,food).amount,720);assert.equal(inspect(h,water).amount,30*8);assert.equal(h.report().partial.nourishmentUnits,0);
  step(h,'Druid',[point[0]+5,point[1]]);h.settle('Druid');item(h,'Druid','drop',berry,{point});offer(h,'Cleric','provisions',[berry,food]);
  const rec=h.report().receipts;assert.deepEqual(rec.map(x=>x.qualifiedUnits),[9,45]);assert(!h.report().partial.provisions);
  h.session.advanceTo(c.expiresAt-1);assert.equal(inspect(h,berry).amount,9);h.session.advanceTo(c.expiresAt);assert.equal(inspect(h,berry).amount,0);
  const end=inspect(h,food).expiresAt;assert.equal(end-inspect(h,food).createdAt,86400);h.session.advanceTo(end);assert.equal(inspect(h,food).state,'spoiled');assert.equal(inspect(h,water).state,'fresh');
  assert.deepEqual(h.report().receipts,rec);assert.equal(h.report().partial.nourishmentUnits,54);ok(h);
});
test('dehydration on the calendar is not disease: even a real subsequent long rest cannot remove the locked level',()=>{
  const h=openPlague();reachPlagueBase(h);h.session.advanceTo(100800);const id='Wizard';assert.equal(h.publicView(id).ownMeal.waterLocked,1);
  assert.equal(h.body(id).exhaust,1);h.party.rests.begin(id,'long');h.session.advanceTo(129600);
  const receipt=h.party.rests.finish(id).recovery;assert(receipt);assert.equal(h.party.rests.apply(receipt).status,'applied');assert.equal(h.body(id).exhaust,1);
  assert.throws(()=>h.party.rests.apply(receipt),/foreign|already/);assert.equal(h.disease.actual(id).infection,null);ok(h);
});
test('timely cures of the two original cases persist through actual new exposures and a later cure of a different episode',()=>{
  const h=openPlague({...patients,seed:2});reachPlagueBase(h);travel(h,['Cleric','Wizard'],'clinic');
  walk(h,'Wizard','clinic-mid');walk(h,'Wizard','ward');walk(h,'Wizard','clinic-mid');
  assert(h.disease.actual('Wizard').infection);
  for(const target of ['patient-a','patient-b']){cast(h,'Cleric','Heal',{target});h.settle('Cleric');}assert(h.report().partial.currentPatientsTreated);
  const first=h.report().medicalCures;h.session.advanceTo(48600);walk(h,'Wizard','ward');
  for(const e of first){const i=h.disease.actual(e.subject).infection;assert(i);assert.notEqual(i.token,e.token);assert(i.exposedAt>=48600);}
  assert(h.report().partial.currentPatientsTreated);cast(h,'Cleric','Heal',{target:'patient-a'});assert.equal(h.report().medicalCures.length,3);
  assert.deepEqual(h.report().medicalCures.slice(0,2),first);assert(h.report().partial.currentPatientsTreated);assert(!h.report().partial.medicineReserve);ok(h);
});
test('cure at closure does not backfill earlier need even when everyone is now alive and uninfected',()=>{
  for(const [mode,at,done] of [['elapsed-work',48594,48600],['turn-point',48594,48594],['turn-point',48600,48600]]){
    const h=openPlague({...patients,actionTiming:mode});reachPlagueBase(h);travel(h,['Cleric'],'clinic');cast(h,'Cleric','Heal',{target:'patient-a'});
    h.session.advanceTo(at);cast(h,'Cleric','Heal',{target:'patient-b'});assert.equal(h.report().medicalCures[1].at,done);
    if(done===48600)assert(h.records.indexOf(eventsAt('supply-window-closed'))<h.records.indexOf(eventsAt('individual-cure')));
    function eventsAt(k){const e=h.records.find(e=>e.at===done&&e.kind===k);assert(e);return e;}
    assert.equal(h.disease.actual('patient-b').infection,null);assert.equal(h.report().partial.currentPatientsTreated,done<48600);ok(h);
  }
});
test('untreated progression: rolled symptoms, 24h agency gap and next physical exhaustion, no fictional travel or regional cure',()=>{
  const h=openPlague(patients),i=h.disease.actual('patient-a').infection;assert(i.firstSymptomsAt>=3600&&i.firstSymptomsAt<=14400);
  h.session.advanceTo(i.firstSymptomsAt-1);assert.equal(h.body('patient-a').exhaust,0);h.session.advanceTo(i.firstSymptomsAt);assert.equal(h.body('patient-a').exhaust,1);
  h.session.advanceTo(86400);assert(h.disease.actual('patient-a').infection.compelled);assert(!h.position('patient-a').known);assert(!h.body('patient-a').incapacitated);
  h.session.advanceTo(i.firstSymptomsAt+86400);assert.equal(h.body('patient-a').exhaust,2);assert.equal(h.body('patient-a').hp,2);assert(!h.report().partial.currentPatientsTreated);
  assert(h.report().executionGaps.some(x=>x.subject==='patient-a'&&x.reason.includes('agency')));assert.deepEqual(h.session.assessment().executionFaults,[]);
});
test('actual held Elixir consumed on same inventory; cannot be both administered and a future reserve',()=>{
  const h=openPlague({...patients,medicineDoses:1});reachPlagueBase(h);travel(h,['Cleric'],'clinic');
  walk(h,'Cleric','clinic-mid');walk(h,'Cleric','ward');step(h,'Cleric',[h.position('patient-a').point[0]+5,40]);h.settle('Cleric');
  item(h,'Cleric','hold','medicine:0');h.act('Cleric',{adapterId:'plague:administer',itemId:'medicine:0',target:'patient-a'});
  assert.equal(h.report().medicalCures[0].method,'Elixir of Health');assert.equal(inspect(h,'medicine:0').amount,0);assert(h.inventory.inspect('medicine:0').alive);
  assert.equal(h.body('patient-a').hp,2);assert.equal(h.body('patient-a').exhaust,1);assert.equal(h.report().partial.medicineReserveUnits,0);assert(!h.report().partial.currentPatientsTreated);ok(h);
});

// Exercise the internal provider lane before the plague scene claims it. Use
// two independently built worlds with actual Actor/IO and the very same service
// that owns the physical item. Proof/definition here stand for test-provider
// authority, not player declarations or a second source inventory.
const {openParty}=await load('party_source'),{Dice}=await load('native');
test('touch itinerary also pays for self care on a failed private save; no decision on the roll',()=>{
  const h=openPlague({...patients,seed:2});runLogisticsReference(h,{purifyCargo:false,medicalApproach:'touch-lesser'});ok(h);
  assert.deepEqual(events(h,'spell-paid').map(e=>[e.at,e.claim.rank]),[[47412,2],[47418,2],[47424,2]]);
  assert.deepEqual(h.report().medicalCures.map(e=>e.subject),['patient-a','patient-b','Cleric']);
  assert.equal(h.report().medicalCures.at(-1).token,h.disease.history().find(e=>e.kind==='infected'&&e.subject==='Cleric').token);
});
test('native wound healing and material-paid exhaustion treatment are not infection cures',()=>{
  const h=openPlague(patients);reachPlagueBase(h);travel(h,['Cleric'],'clinic');walk(h,'Cleric','clinic-mid');walk(h,'Cleric','ward');
  const target='patient-a',token=h.disease.actual(target).infection.token,dust=h.inventory.inspect('diamond-dust').quantity;
  cast(h,'Cleric','Cure Wounds',{target});assert.equal(h.body(target).hp,4);assert.equal(h.body(target).exhaust,1);assert.equal(h.disease.actual(target).infection.token,token);
  const before=h.body('Cleric').slots[4];assert.equal(dust,4);h.settle('Cleric');
  cast(h,'Cleric','Greater Restoration',{target,mode:'exhaustion'});assert.equal(h.inventory.inspect('diamond-dust').quantity,dust-1);
  assert.equal(h.body('Cleric').slots[4],before-1);assert.equal(events(h,'spell-paid').at(-1).at,47418);
  assert.equal(h.body(target).exhaust,0);assert.equal(h.disease.actual(target).infection.token,token);assert(!h.report().partial.currentPatientsTreated);ok(h);
});
test('actual meal unlocks nutrition, does not itself remove Exhaustion; refill draws finite base water',()=>{
  const h=openPlague();reachPlagueBase(h);h.session.advanceTo(100800);
  const id='Wizard',food='personal-food:Wizard',waters=['water:Wizard:1','water:Wizard:2'];
  const before=inspect(h,'base-water').amount,meal=h.start(id,{adapterId:'plague:meal',foodId:food,waterIds:waters});
  assert.equal(meal.duration,1200);assert.equal(inspect(h,food).reservedBy,meal.actionId);h.session.advanceTo(meal.due);
  assert.equal(inspect(h,food).amount,48);assert.deepEqual(waters.map(x=>inspect(h,x).amount),[0,0]);assert.equal(h.publicView(id).ownMeal.waterLocked,0);assert.equal(h.body(id).exhaust,1);
  h.act(id,{adapterId:'plague:refill',itemId:waters[0]});assert.equal(inspect(h,'base-water').amount,before-4);assert.equal(inspect(h,waters[0]).amount,4);
  h.party.rests.begin(id,'long');h.session.advanceTo(h.session.now+28800);h.party.rests.apply(h.party.rests.finish(id).recovery);assert.equal(h.body(id).exhaust,0);ok(h);
});
const {createCastingInventory,bindSupplyInventory}=await load('casting_inventory');
const {AdventureSession}=await load('plague-session');
const {createInformationState,createInformationResolver}=await load('information');
function ticketFixture(){
  let session;const clock=()=>session?.now??0,id='Rogue',ref='P2:ticket-test',uid='Rations|XPHB';
  const contents={uid,amount:16,unit:'ounce',unitWeightLb:1/16,sourceRef:ref};
  const inventory=createCastingInventory({actors:[{id,hands:2,canSpeak:true,sourceRef:ref}],items:[{id:'bag',kind:'plain',holder:id,sourceRef:ref,contents}],clock,locate:()=>'base',withinReach:()=>true,accepts:()=>true});
  const view=inventory.forActor(id),party=openParty({clock,dice:new Dice(1),members:[{id,pick:'Rogue:16:0:0:0:0',inventory:view,lastLongRestFinished:null}],
    createInformationState,bindInformation:s=>createInformationResolver({state:s,adapters:{now:clock}})}),m=party.actors[0];
  session=new AdventureSession({actors:[{id,identity:id,io:m.io,zone:'base'}],zones:[{id:'base',sourceRef:ref}],sourceSnapshot:party.sourceSnapshot,
    knowledgeView:()=>[],geometry:{sense:()=>[]},adapters:inventory.adapters({edition:party.edition,sourceRef:ref,testRefs:['tests/adventure_plague.mjs'],timing:()=>({channel:'main',duration:6})})});
  inventory.bindSession(session);const proof=Object.freeze({}),definition={authority:Object.freeze({}),uids:[uid],sourceRefs:[ref],authorize:p=>p===proof};
  const args={inventory:view,actor:m.actor,session,definition},lane=bindSupplyInventory(args);
  const change={actionId:'actual-test-event',reason:'consume',create:[],updates:[{id:'bag',contents:{...contents,amount:0}}]};
  return {args,proof,lane,change,inventory,session};
}
test('one content authority; copied/foreign/stale tickets and invalid batches cannot spend; zero leaves the real container',()=>{
  const a=ticketFixture(),b=ticketFixture(),{args,proof,lane,change}=a;
  assert.throws(()=>bindSupplyInventory({...args,definition:{...args.definition,authority:Object.freeze({})}}),/different supply-content authority/);
  assert.throws(()=>bindSupplyInventory({...args,actor:b.args.actor}),/original Actor/);
  assert.throws(()=>bindSupplyInventory({...args,session:b.session}),/original Actor/);
  assert.equal(lane.prepare({...proof},change),null);
  const bad=structuredClone(change);bad.updates.push({...bad.updates[0],id:'absent'});assert.equal(lane.prepare(proof,bad),null);
  const foreignSource=structuredClone(change);foreignSource.updates[0].contents.sourceRef='outside provider definition';assert.equal(lane.prepare(proof,foreignSource),null);
  const t=lane.prepare(proof,change);assert(t);assert.equal(lane.commit({...t}),false);assert.equal(b.lane.commit(t),false);
  a.session.advanceTo(1);assert.equal(lane.commit(t),false);assert.equal(a.inventory.inspect('bag').contents.amount,16);
  const t2=lane.prepare(proof,change),t3=lane.prepare(proof,change);assert(lane.commit(t2));assert(!lane.commit(t2));assert(!lane.commit(t3));
  assert(a.inventory.inspect('bag').alive);assert.equal(a.inventory.inspect('bag').contents.amount,0);assert.equal(b.inventory.inspect('bag').contents.amount,16);
});

test('existing care is not a donation after an actual round trip; a mixed offer can still deliver personal rations once',()=>{
  const h=openPlague({foodPounds:118,medicineDoses:0}),id='Rogue',care='care-food:granary-intake',personal='personal-food:'+id;
  reachPlagueBase(h);travel(h,ids,'granary');const point=h.position('granary-intake').point;
  for(const actor of ids)item(h,actor,'drop','food:'+actor,{point});
  offer(h,id,'provisions',ids.map(a=>'food:'+a));offer(h,id,'provisions',[care]);
  assert.equal(h.report().partial.nourishmentUnits,118);assert(!h.report().partial.supplyLine);
  item(h,id,'take',care);travel(h,[id],'clinic');assert.equal(h.position(care).zone,'clinic');travel(h,[id],'granary');
  item(h,id,'drop',care,{point});item(h,id,'drop',personal,{point});offer(h,id,'provisions',[care,personal]);
  offer(h,id,'provisions',[personal]);assert.equal(h.report().partial.nourishmentUnits,122);
  assert.equal(h.report().receipts.filter(r=>r.itemId===personal).length,1);assert(!h.report().receipts.some(r=>r.itemId===care));ok(h);
});
test('actual off-axis route can be split across two paid windows; occupied finish and too-long first segment rejected',()=>{
  const h=openPlague(),id='Cleric',walk={adapterId:'plague:walk',to:'clinic-mid'};reachPlagueBase(h);travel(h,[id],'clinic');
  step(h,id,[10580,-15]);h.settle(id);const t=h.session.now;
  assert.throws(()=>h.start(id,walk),/movement/);assert.throws(()=>step(h,id,[10560,0]),/space/);
  step(h,id,[10570,5]);assert.equal(h.session.now,t+5);assert.throws(()=>h.start(id,walk),/movement/);h.settle(id);
  const r=h.start(id,walk);assert.equal(r.duration,5);h.session.advanceTo(r.due-1);assert.deepEqual(h.position(id).point,[10562,21]);
  h.session.advanceTo(r.due);assert.deepEqual(h.position(id).point,[10560,25]);assert.equal(r.due,t+11);
  const paid=events(h,'local-movement-paid').slice(-2);assert.notEqual(paid[0].turn,paid[1].turn);
  for(const p of paid)assert(Math.abs(p.movementCost-Math.sqrt(500))<1e-7);ok(h);
});
test('a berry is eaten only on the eater’s Bonus Action; HP and nutrition resolve together, not on interrupt or on a dead eater',()=>{
  const h=openPlague({includeNutritionWitness:true}),id='Druid',a=h.body(id);reachPlagueBase(h);cast(h,id,'Goodberry');
  const [itemId]=events(h,'food-created')[0].items,bite={adapterId:'plague:eat-berry',itemId},count=()=>inspect(h,itemId).amount;
  const n=h.publicView(id).ownMeal.food,full=a.p.hp;a.hp=full-1; // staged wound on actual Actor, not damage evidence
  assert.throws(()=>h.start(id,{adapterId:'plague:meal',foodId:itemId,waterIds:['water:Druid:1','water:Druid:2']}),/Bonus Action/);
  assert.throws(()=>h.start(id,{...bite,target:'Rogue'}),/eater/);
  const turn=h.session.currentTurn(id),r=h.start(id,bite);assert.equal(r.duration,0);assert(!a.bonus);assert.equal(count(),10);
  assert.equal(turn,h.session.currentTurn(id));assert.equal(turn.at,h.session.now);
  h.session.advanceTo(r.due);assert.throws(()=>h.start(id,bite));assert.equal(h.session.currentTurn(id),turn);
  assert.equal(a.hp,full);assert.equal(count(),9);assert.equal(h.publicView(id).ownMeal.food,n+1);
  h.settle(id);h.act(id,bite);assert.equal(a.hp,full);assert.equal(count(),8);assert.equal(events(h,'berry-eaten').at(-1).healed,0);
  h.settle(id);const stopped=h.start(id,bite);a.incapacitated=true;h.session.advanceTo(stopped.due);
  assert.equal(count(),8);assert.equal(h.publicView(id).ownMeal.food,n+2);a.incapacitated=false;a.hp=0;a.dead=true;
  assert.throws(()=>h.start(id,bite));assert.equal(count(),8);assert.equal(a.hp,0);ok(h);
});
test('hourly extended travel uses actual saves and current Exhaustion; slower-traveler threshold preserves the walked prefix',()=>{
  for(const dest of ['base','granary']){
    const h=openPlague({seed:1}),id='Rogue';reachPlagueBase(h);travel(h,[id],'archive');assert.equal(h.session.now,59400);
    travel(h,[id],dest);const saves=events(h,'extended-travel-save');
    assert.deepEqual(saves.map(x=>[x.actorId,x.at,x.dc,x.exhaustion,x.success]),[[63000,11,0,false],[66600,12,1,true],[70200,13,1,false],[73800,14,2,false]].map(r=>[id,...r]));
    assert.equal(h.body(id).exhaust,3);assert.equal(h.body('Wizard').exhaust,0);
    if(dest==='base'){ok(h);assert.equal(h.position(id).zone,dest);assert.throws(()=>travel(h,[id],'archive'),/Slow pace/);}
    else{const [g]=h.report().executionGaps;assert.equal(g.at,73800);assert.equal(g.elapsed,14400);assert.equal(g.milesWalked,12);
      assert.deepEqual(g.lastConfirmedPoint,[0,-5]);assert.equal(h.position(id).zone,'road:archive>granary');
      assert(!events(h,'road-arrived').some(e=>e.to===dest));assert.deepEqual(h.session.assessment().executionFaults,[]);}
  }
});
