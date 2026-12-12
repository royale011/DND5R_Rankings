// Native transactions in the addressed edition built by the Python test.
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const root=pathToFileURL(process.env.OBSTACLE_EDITION+'/');
const {openObstacles,exampleScene,loadObstacleBinding}=await import(new URL('obstacles.mjs',root));
const {native,picks:[book,list,greater],prints}=JSON.parse(readFileSync(new URL('obstacle.json',root)));
const {Actor}=await import(new URL(`../${native}/adventure/native.mjs`,root));
const wizard={id:'A',pick:book,zone:'gallery',book:true};
const cleric={id:'B',pick:list,zone:'gallery',materials:['soft clay']};
const miracle={id:'C',pick:greater,zone:'gallery',interventionHistory:{remainingLongRests:0,evidence:'authored initial state: no pending intervention recovery'}};
const actor=(h,id)=>h.party.actors.find(a=>a.id===id);
const paths=(h,id,spell,route,target)=>h.view(id).attempts.filter(d=>d.spell===spell && d.route===route && d.target===target);
function use(h,id,d,type='completion'){
  assert.ok(d,'missing proposed declaration');const {actionId,end}=h.start(id,d);h.advanceTo(end);
  const e=h.audit().find(e=>e.actionId===actionId && e.type===type);assert.ok(e,JSON.stringify(h.audit().filter(e=>e.actionId===actionId).map(e=>[e.type,e.reason])));
  assert.equal(h.assessment().executionFaults.length,0);return e;
}
const rest=(h,id)=>use(h,id,{adapterId:'rest',kind:'long'}).actionId;
const swap=(a,n)=>[...a.access().ordinaryPrepared.slice(1),n];
const payments=(h,id)=>h.audit().filter(e=>e.type==='payment' && e.actorId===id && e.accepted);

test('real Passwall copying updates current acquisition gaps while retaining initial elective history and physical study access',async()=>{
  const lib=n=>import(new URL(`../${native}/adventure/${n}.mjs`,root));
  const [{openParty},{Dice},{createCastingInventory},{createInformationState,createInformationResolver},{AdventureSession}]=
    await Promise.all(['party_source','native','casting_inventory','information','session_core'].map(lib));
  let session;
  const clock=()=>session?.now??0,zone=id=>session?session.position(id).at:'gallery';
  const inventory=createCastingInventory({actors:[{id:'A',hands:2,canSpeak:true,sourceRef:'fixture:physical-wizard'}],clock,locate:zone,
    withinReach:({actorId,at})=>zone(actorId)===at,accepts:()=>true,items:[
      {id:'book',kind:'spellbook',owner:'A',holder:'A',sourceRef:'fixture:initial-own-book'},
      {id:'gold',kind:'gold',quantity:500,valueCp:100,holder:'A',sourceRef:'fixture:initial-coins'},
      {id:'scroll',kind:'spell-scroll',uid:'Spell Scroll (Level 5)|XDMG',scrollLevel:5,spellUid:'Passwall|XPHB',holder:'A',sourceRef:'fixture:initial-passwall-scroll'}]});
  const members=[{id:'A',pick:book,zone:'gallery',inventory:inventory.forActor('A'),lastLongRestFinished:null,
    scribing:{bookId:'book',workZone:'gallery',sourceRef:'fixture:dedicated-writing-bench'}}];
  const dice=new Dice(2),party=openParty({members,clock,dice,createInformationState,
    bindInformation:s=>createInformationResolver({state:s,adapters:{now:clock}})}),a=party.actors[0],originalActor=a.actor;
  const bind=await loadObstacleBinding();
  // Signature bridge reads the one real owned book. It is not a second
  // custody/hand ledger or a declaration that arbitrary book:true is enough.
  const bookView={readableBook:()=>inventory.forActor('A').readableBook('A',{resource:'Knock'})};
  const binding=bind({party,scene:exampleScene(),members,inventories:new Map([['A',bookView]])});
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:[{id:'A',identity:a.identity,io:a.io,zone:'gallery'}],
    zones:exampleScene().zones.map(id=>({id,sourceRef:'fixture:workshop'})),edges:binding.edges,knowledgeView:()=>[],geometry:{sense:binding.sense},
    adapters:[...binding.adapters,...a.scribing.adapters(),...inventory.adapters({edition:party.edition,
      sourceRef:'fixture:item-interaction',testRefs:['tests/adventure_obstacles.mjs'],timing:()=>({channel:'main',duration:6})})]});
  inventory.bindSession(session);
  const study=()=>binding.study(session.view('A').observation).map(x=>x.spell);
  const current=()=>binding.gaps().filter(g=>g.includes('elective Passwall'));
  const history=()=>binding.acquisitionHistory();
  const state=()=>({now:clock(),dice:dice.x,io:a.io.snapshot(),inventory:inventory.history(),book:a.access().longBook});
  const initialHistory=history(),initialState=state(),prepared=[...a.access().prepared],slots=a.actor.slots.slice();
  assert.deepEqual(study(),['Knock']);assert.equal(current().length,1);
  const pending=a.sourceInventory.find(g=>g.resource==='Passwall'&&g.basis==='spellbook');
  assert(pending?.grantId);assert.equal(a.access().grants.find(g=>g.id===pending.grantId).acquisition,'eligible');
  assert(!a.access().longBook.includes('Passwall')); // same-name prospective grant does not close the gap
  assert(a.access().longBook.includes('Knock')); // an acquired different spell does not close it either
  for(let i=0;i<12;i++){study();current();history();session.view('A');}
  assert.deepEqual(state(),initialState);
  const before={study:study(),current:current(),history:history(),book:a.access().longBook};
  const [q]=session.quotes('A',{adapterId:'wizard:copy-scroll:A',scrollId:'scroll',goldId:'gold'});
  session.start(q);session.advanceTo(q.duration);
  const copied=a.scribing.view().history.at(-1);
  assert.equal(clock(),36000);assert.equal(copied.status,'copied');assert.deepEqual(copied.roll.faces,[15]);
  assert.equal(copied.roll.modifier,9);assert.equal(copied.roll.total,24);assert.equal(copied.roll.dc,15);
  assert.equal(inventory.inspect('gold').quantity,250);assert.equal(inventory.inspect('scroll').alive,false);
  assert.equal(a.actor,originalActor);assert.deepEqual(a.actor.slots,slots);assert.deepEqual(a.access().prepared,prepared);
  assert(a.access().longBook.includes('Passwall'));
  assert.equal(a.access().grants.find(g=>g.id===pending.grantId).acquisition,'acquired');
  assert.deepEqual(study(),['Knock','Passwall']);assert.deepEqual(current(),[]);
  assert.deepEqual(history(),initialHistory);assert(history().some(g=>g.kind==='initial-unverified-elective'&&g.resource==='Passwall'));
  const after={study:study(),current:current(),history:history(),book:a.access().longBook};
  const stable=state();for(let i=0;i<12;i++){study();current();history();session.view('A');}assert.deepEqual(state(),stable);
  const moveBook=kind=>{const [ticket]=session.quotes('A',{adapterId:'inventory:'+kind,itemId:'book'});session.start(ticket);session.advanceTo(clock()+ticket.duration);};
  moveBook('drop');assert.deepEqual(study(),[]);assert.deepEqual(current(),[]);assert.deepEqual(history(),initialHistory);
  const dropped={study:study(),current:current(),history:history()};
  moveBook('take');assert.deepEqual(study(),['Knock','Passwall']);assert.deepEqual(current(),[]);
  assert.deepEqual(history(),initialHistory);assert.equal(session.assessment().scorable,true);
  assert.equal(clock(),36012);assert.equal(inventory.inspect('gold').quantity,250);
  if(process.env.OBSTACLE_ACQUISITION_TRACE)writeFileSync(process.env.OBSTACLE_ACQUISITION_TRACE,JSON.stringify({
    scope:'real same-Actor inventory/copy/study chain; initial fixtures, no module acquisition or spell target effect',
    before,copied,after,dropped,returned:{study:study(),current:current(),history:history()},
    now:clock(),gold:inventory.inspect('gold').quantity,assessment:session.assessment()},null,2)+'\n');
});

test('owned Wizard book: one paid Knock unlocks and suppresses on a mixed door; actual noise, manual open, authored close and ten-minute expiry',async()=>{
  const scene=exampleScene();scene.events.push({kind:'shut',target:'leaf',at:29000,sourceRef:'authored:closer#leaf'});
  const h=await openObstacles({scene,members:[wizard,{...cleric,zone:'court'}]});
  const a=actor(h,'A'),access=a.access();assert.ok(a.actor instanceof Actor);assert.ok(access.longBook.includes('Knock'));
  assert.ok(!access.longBook.includes('Passwall'));assert.ok(h.gaps().some(g=>g.includes('elective Passwall')));
  assert.deepEqual(paths(h,'A','Knock','slot','leaf'),[]);assert.deepEqual(h.study('A').map(p=>p.spell),['Knock']);
  for(const spell of ['Passwall','Stone Shape']){
    const pending=a.sourceInventory.find(g=>g.resource===spell && g.basis==='spellbook');
    assert(pending?.grantId,'keep possible future copying in the source inventory');
    assert.equal(access.grants.find(g=>g.id===pending.grantId).acquisition,'eligible');
    assert(!access.longBook.includes(spell),'a prospective scroll is not an acquired book entry');
    assert(!h.study('A').some(p=>p.spell===spell));
  }
  assert.throws(()=>h.prepare('A','missing',swap(a,'Knock')));
  const token=use(h,'A',h.view('A').attempts.find(d=>d.adapterId==='rest')).actionId;assert.equal(h.now(),28800);
  assert.throws(()=>h.prepare('A',token,swap(a,'Passwall')));h.prepare('A',token,swap(a,'Knock'));assert.equal(a.actor.prepared.has('Knock'),true);
  assert.throws(()=>h.prepare('A',token,swap(a,'Knock')));const slots=a.actor.slots.slice();
  const q=paths(h,'A','Knock','slot','leaf');assert.deepEqual(q.map(p=>p.rank),slots.flatMap((v,i)=>v && i>=1?[i+1]:[]));
  assert.throws(()=>h.quotes('A',{...q[0],grantId:'foreign'}));assert.throws(()=>h.quotes('A',{...q[0],route:'grand'}));
  const e=use(h,'A',q[0]);assert.equal(e.payment.cost.slotRank,2);assert.equal(e.sourceRef,prints.Knock.ref.sourceId);
  assert.equal(a.actor.slots[1],slots[1]-1);assert.deepEqual(h.barrier('leaf').locks.map(l=>l.engaged),[false,true]);
  const expiry=e.at+600;assert.equal(h.barrier('leaf').locks[1].until,expiry);
  assert.equal(h.barrier('leaf').open,false);assert.equal(h.position('A').at,'gallery');assert.deepEqual(e.delivered,[]);
  const heard=h.view('B').observation.facts;assert.deepEqual(heard,[{kind:'knock',origin:'leaf',feet:300,sourceRef:prints.Knock.ref.sourceId,at:e.at}]);
  const open={adapterId:'open-object',target:'leaf'};use(h,'A',open);assert.equal(h.barrier('leaf').open,true);
  h.advanceTo(29000);assert.equal(h.barrier('leaf').open,false);h.advanceTo(expiry-1);assert.equal(h.barrier('leaf').locks[1].until,expiry);
  h.advanceTo(expiry);assert.equal(h.barrier('leaf').locks[1].engaged,true);assert.equal(h.barrier('leaf').locks[1].until,0);
  use(h,'A',open,'failure');assert.equal(payments(h,'A').length,1);assert.equal(a.actor.slots[1],slots[1]-1);
});

test('same silhouette/quotes, paid ordinary Stone Shape: actual section vs hidden iron vs target ward; no rank four left',async()=>{
  async function trial(variant){
    const scene=exampleScene(),wall=scene.barriers[1];wall.id='east-face';
    if(variant==='metal')wall.material='iron';
    if(variant==='protected')wall.restrictions=[{spells:['reshape'],from:28800,until:29100,sourceRef:'fixture:protected-stone#reshape'}];
    const h=await openObstacles({scene,members:[cleric]}),a=actor(h,'B');
    assert.ok(a.actor instanceof Actor);assert.deepEqual(paths(h,'B','Stone Shape','slot',wall.id),[]);
    assert.ok(h.study('B').some(s=>s.basis==='class-list' && s.spell==='Stone Shape'));
    h.prepare('B',rest(h,'B'),swap(a,'Stone Shape'));const before=h.view('B');const [d]=paths(h,'B','Stone Shape','slot',wall.id);
    assert.ok(d);assert.equal(d.rank,4);const qs=h.quotes('B',d);assert.equal(qs.length,1);assert.equal(qs[0].cost.cast.components.materials[0].text,'soft clay');
    const n=a.actor.slots[3];const e=use(h,'B',d,variant==='stone'?'completion':'failure');assert.equal(a.actor.slots[3],n-1);
    assert.equal(e.payment.paid,true);assert.equal(payments(h,'B').length,1);assert.deepEqual(paths(h,'B','Stone Shape','slot',wall.id),[]);
    assert.throws(()=>h.quotes('B',d));assert.deepEqual(e.delivered,[]);assert.equal(h.position('B').at,'gallery');
    h.advanceTo(90000);assert.equal(!!h.barrier(wall.id).opening,variant==='stone');
    return {before,qs};
  }
  const stone=await trial('stone');for(const variant of ['metal','protected'])assert.deepEqual(await trial(variant),stone);
});

test('paid unsupported composite Stone Shape is an execution coverage fault, not a scorable refusal',async()=>{
  const scene=exampleScene(),b=scene.barriers[0];Object.assign(b,{material:'stone',form:'object',size:'Medium'});
  const h=await openObstacles({scene,members:[cleric]}),a=actor(h,'B');h.prepare('B',rest(h,'B'),swap(a,'Stone Shape'));
  const d=paths(h,'B','Stone Shape','slot',b.id).find(d=>d.design.kind==='coffer');assert.ok(d);
  const slots=a.actor.slots[3],{actionId,end}=h.start('B',d);h.advanceTo(end);
  const [fault]=h.assessment().executionFaults;assert.equal(h.assessment().scorable,false);
  assert.equal(fault.actionId,actionId);assert.equal(fault.sourceRef,prints['Stone Shape'].ref.sourceId);assert.match(fault.reason,/unsupported obstacle interaction.*composite locked object/);
  assert.ok(h.gaps().includes(fault.reason));const failure=h.audit().find(e=>e.type==='failure' && e.actionId===actionId);
  assert.equal(failure.modelError,true);assert.equal(failure.payment.paid,true);assert.equal(payments(h,'B').length,1);
  assert.equal(a.actor.slots[3],slots-1);assert.deepEqual(h.barrier(b.id),b);assert.equal(h.position('B').at,'gallery');
});

test('no readable book or material does not mint a cast; interrupted rest is not a preparation receipt',async()=>{
  const h=await openObstacles({members:[{...wizard,book:false},{...cleric,materials:[]}]});
  const a=actor(h,'A'),b=actor(h,'B');const r=h.start('A',{adapterId:'rest',kind:'long'});h.advanceTo(60);assert.ok(h.interrupt('A','evacuate the room'));
  assert.throws(()=>h.prepare('A',r.actionId,swap(a,'Knock')));
  assert.throws(()=>h.prepare('A',rest(h,'A'),swap(a,'Knock')),/study actual book/);assert.ok(!a.actor.prepared.has('Knock'));
  h.prepare('B',rest(h,'B'),swap(b,'Stone Shape'));assert.ok(b.actor.prepared.has('Stone Shape'));
  assert.deepEqual(paths(h,'B','Stone Shape','slot','panel'),[]);assert.equal(b.actor.slots[3],b.actor.p.slots[3]);
  assert.equal(payments(h,'B').length,0);assert.equal(payments(h,'A').length,0);
});

test('Passwall via actual Greater Divine Intervention/Wish: one use, 2d4 cooldown, separate walking and hour-end ejection',async()=>{
  const scene=exampleScene();scene.entities=[{kind:'passenger',id:'guard',zone:'landing-A'}];
  const h=await openObstacles({scene,members:[miracle,{...cleric,id:'walker'}]});const a=actor(h,'C'),slots=a.actor.slots.slice();
  const paths0=paths(h,'C','Passwall','grand','panel');assert.equal(paths0.length,1);const [d]=paths0;
  assert.equal(paths(h,'C','Passwall','slot','panel').length,0);
  assert.ok(a.sourceInventory.some(b=>b.grantId===d.grantId && b.basis==='grand' && b.ruleRef.name==='Greater Divine Intervention'));
  assert.equal(a.actor.prepared.has('Passwall'),false);const e=use(h,'C',d);assert.equal(e.payment.paid,true);
  assert.deepEqual(a.actor.slots,slots);assert.equal(a.actor.di,false);assert.deepEqual(e.payment.cost.cast.castingSourceRefs.map(r=>r.name),['Divine Intervention','Wish','Greater Divine Intervention']);
  const s=a.io.snapshot().state;assert.ok(s.diLongRests>=2 && s.diLongRests<=8);assert.deepEqual(paths(h,'C','Passwall','grand','leaf'),[]);
  assert.deepEqual(e.effects,[]);assert.deepEqual(e.delivered,[]);assert.equal(h.position('C').at,'gallery');assert.equal(h.position('walker').at,'gallery');
  const item=actor(h,'walker').io.snapshot().state.inventory.held[0].id,until=e.at+3600;
  assert.deepEqual(h.barrier('panel').opening,{actionId:e.actionId,depth:4,expires:until,height:8,origin:'gallery',through:true,width:5});
  const walk=id=>h.view(id).attempts.find(d=>d.adapterId==='walk-passage' && d.target==='panel');
  use(h,'walker',walk('walker'));assert.equal(h.position('walker').at,'panel-inside');assert.equal(h.position(item).at,'panel-inside');
  use(h,'C',walk('C'));use(h,'C',h.view('C').attempts.find(d=>d.to==='court'));assert.equal(h.position('C').at,'court');
  h.advanceTo(until-1);assert.ok(h.barrier('panel').opening);h.advanceTo(until);assert.equal(h.barrier('panel').opening,null);
  assert.equal(h.position('C').at,'court');assert.equal(h.position('walker').at,'landing-B');assert.equal(h.position(item).holder,'walker');assert.equal(h.position(item).at,'landing-B');
  assert.equal(payments(h,'C').length,1);assert.equal(h.assessment().executionFaults.length,0);
});

test('hidden Passwall material, length and opening size change actual paid result, never initial proposals or quotes',async()=>{
  async function trial(material,depth){const scene=exampleScene();Object.assign(scene.barriers[1],{material,depth});
    const h=await openObstacles({scene,members:[miracle]});const initial=h.view('C');const [d]=paths(h,'C','Passwall','grand','panel');
    const chosen={...d,design:{kind:'passage',width:2,height:4,depth:12}};assert.throws(()=>h.quotes('C',{...chosen,design:{...chosen.design,width:6}}));
    const quotes=h.quotes('C',chosen);use(h,'C',chosen,material==='iron'?'failure':'completion');
    assert.equal(actor(h,'C').actor.di,false);const opening=h.barrier('panel').opening;
    if(material==='iron')assert.ok(!opening);else{assert.equal(opening.through,depth<=12);assert.equal(opening.depth,Math.min(depth,12));
      use(h,'C',h.view('C').attempts.find(p=>p.adapterId==='walk-passage'),'failure');assert.equal(h.position('C').at,'gallery');}
    return {initial,quotes};}
  const ok=await trial('wood',10);assert.deepEqual(await trial('plaster',21),ok);assert.deepEqual(await trial('iron',8),ok);
});
