import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const load=n=>import(pathToFileURL(process.argv[2]+'/adventure/'+n+'.mjs'));
const {openOutlook}=await load('outlook'),{nextOutlookAction}=await load('outlook_policy');
const ids=['Wizard','Bard','Sorcerer','Rogue'];
function start(h,id,adapterId,details={}){const s=h.seat(id);return s.start(s.quote({adapterId,...details}));}
function act(h,id,op,d){const {key,due}=start(h,id,op,d);h.advance(due);assert.equal(h.audit().findLast(e=>e.actionId===key).type,'completion');}
const step=(h,id,to)=>act(h,id,'step',{to});
const secret=(h,id)=>h.seat(id).view().facts.filter(f=>f.subject==='Malaina-secret');
const enter=(h,id)=>{act(h,id,'cross');act(h,id,'land');};
const cross=h=>{step(h,'Wizard',[0,0]);enter(h,'Wizard');};
const wind=(h,id)=>h.seat(id).view().facts.find(f=>f.value==='howling wind');
const ask=(h,id='Bard',n=12)=>{act(h,id,'ask');h.advance(h.now()+n);};
const objectives=h=>{const {objectives,rankEligible}=h.report();assert.equal(rankEligible,false);assert.equal(objectives.value,null);assert.equal(objectives.executionFaults.length,0);assert(objectives.parts.find(p=>p.id==='pursuit').reasons.some(x=>x.includes('No descent')));};

test('conditional theft, quote/commit/step/threshold/install; milestone is not a deadline',()=>{
  assert.throws(()=>openOutlook({entry:'before-theft'}),/already stolen/);
  const h=openOutlook({litTorch:'Wizard'}),m=h.party.actors.map(x=>[x.id,x.actor,x.io]);
  assert.deepEqual(m.map(x=>x[0]),ids);
  for(const id of ids){assert.equal(h.seat(id).view().own.state.level,18);assert.equal(secret(h,id).length,0);}
  const s=h.seat('Wizard');assert.deepEqual(nextOutlookAction(s.view()),{adapterId:'step',to:[0,0]});
  for(const op of ['promise-pursuit','won-battle','receipt'])assert.throws(()=>s.quote({adapterId:op}),/gap/);
  const q=s.quote({adapterId:'step',to:[0,0]});assert.throws(()=>s.start(JSON.parse(JSON.stringify(q))),/JSON/);
  assert.throws(()=>h.seat('Rogue').start(q),/foreign/);assert.equal(h.report().milestone,null);
  h.advance(1);assert.throws(()=>s.start(q),/stale/);step(h,'Wizard',[0,0]);act(h,'Wizard','cross');
  assert.equal(s.view().visible.position.zone,'Doorway');assert.equal(h.report().milestone,null);
  act(h,'Wizard','land');const r=h.report();assert.equal(r.milestone.at,4);assert.equal(r.windowUsed,0);assert.deepEqual(r.secrets,[]);
  assert.deepEqual(r.milestone.party.Wizard.position,{zone:'Outlook',cell:[0,0],elevationFt:150});assert(wind(h,'Wizard'));assert(!wind(h,'Bard'));
  assert.deepEqual(r.flames,[['travel-torch',false]]);assert.throws(()=>step(h,'Wizard',[0,2]),/gap/);
  assert.equal(r.condition.chime.holder,'unknown');assert.equal(r.condition.rod.pcCustody,false);
  const changes=h.audit().filter(e=>e.changes?.length);assert.deepEqual(changes.map(e=>e.changes[0].at),['Doorway','Outlook']);
  assert(h.audit().find(e=>e.effects?.some(x=>x.value==='stolen-by-Kas')).at<changes[0].at);
  for(const [id,a,io] of m){const same=h.party.actors.find(x=>x.id===id);assert.equal(same.actor,a);assert.equal(same.io,io);assert(h.ownsIO(id,io));
    assert.deepEqual(r.party[id].state,r.initial[id].state);assert.equal(h.inventory.inspect(`pouch:${id}`).holder,id);}
  h.advance(3700);enter(h,'Wizard');assert.equal(s.view().visible.position.zone,'Sanctum');assert.deepEqual(h.report().milestone,r.milestone);objectives(h);
});

test('actual question and reply interval; separated, departing and language-impaired listeners; reports',()=>{
  const h=openOutlook({unsharedLanguage:['Sorcerer'],replySeconds:24});cross(h);assert.throws(()=>start(h,'Wizard','ask'));
  const v=h.seat('Rogue').view();assert(!JSON.stringify(v).includes('cruel'));assert.deepEqual(nextOutlookAction(v,{ask:true}),{adapterId:'ask'});
  act(h,'Rogue','ask');step(h,'Bard',[-1,1]);step(h,'Bard',[0,1]);step(h,'Bard',[-1,1]);h.advance(h.now()+24);
  assert.deepEqual(ids.map(id=>secret(h,id).length),[0,0,0,1]);assert.match(secret(h,'Rogue')[0].value,/cruel/);
  assert.throws(()=>start(h,'Rogue','tell',{to:'Wizard',yell:true}),/acoustics/);
  step(h,'Bard',[-2,1]);act(h,'Rogue','tell',{to:'Bard',yell:false});assert.equal(secret(h,'Bard')[0].provenance.from,'Rogue');
  ask(h,'Bard',24);assert.equal(secret(h,'Bard').length,1);assert.deepEqual(h.report().secrets,['Malaina-secret']);
  const readings=h.audit().flatMap(e=>e.effects??[]).filter(e=>e.subject==='Malaina-secret');assert.equal(readings.length,1);objectives(h);
});

test('all four may ask without a check or healing; actual deafness differs from lack of voice',()=>{
  for(const id of ids){const h=openOutlook({replySeconds:6});ask(h,id,6);for(const k of ids)assert.equal(secret(h,k).length,1);assert.equal(h.now(),7);}
  const h=openOutlook({silent:['Bard'],deaf:['Rogue']});assert.throws(()=>start(h,'Bard','ask'));ask(h,'Wizard');
  assert.equal(secret(h,'Bard').length,1);assert.equal(secret(h,'Rogue').length,0);assert.throws(()=>start(h,'Bard','tell',{to:'Wizard',yell:false}));
  const d=openOutlook({deaf:ids});ask(d,'Bard');assert(d.report().notes.some(e=>e.kind==='answered'));assert.deepEqual(d.report().secrets,[]);
});

test('extra hour is elapsed world time, not a grant; real rest interruption/completion and per-class windows',()=>{
  const h=openOutlook({extraSeconds:3600});for(const id of ids)start(h,id,'short-rest');h.advance(45);h.seat('Rogue').stopRest();
  ask(h,'Rogue');h.advance(3600);const r=h.report();assert.equal(r.windowUsed,3600);assert.equal(r.firstDeparture,null);assert.equal(r.milestone,null);
  assert.equal(r.rests.filter(e=>e.type==='recovery-applied').length,3);assert.equal(r.rests.find(e=>e.type==='interrupted').rested,45);
  for(const id of ids){assert.deepEqual(r.party[id].state.slots,r.initial[id].state.slots);assert.deepEqual(r.party[id].state.prepared,r.initial[id].state.prepared);}
  assert.deepEqual(r.party.Wizard.state.used,r.initial.Wizard.state.used);assert.equal(r.party.Bard.state.resources.inspire,r.initial.Bard.state.resources.inspire+1);
  for(const id of ['Bard','Sorcerer','Rogue'])assert.throws(()=>h.seat(id).prepare([]));
  const wiz=h.party.actors[0],old=wiz.access().ordinaryPrepared;
  assert.throws(()=>h.seat('Wizard').prepare([...old.slice(2),'Arcane Eye','Knock']),/at most one/);
  const chosen=[...old.slice(1),'Arcane Eye'];h.seat('Wizard').prepare(chosen);assert(wiz.actor.prepared.has('Arcane Eye'));
  assert.throws(()=>h.seat('Wizard').prepare(old));cross(h);assert.equal(h.report().milestone.at,3603);objectives(h);
});

test('separate operators continue from the first landing; shout, distance and full delivery interval on 150ft shelf',()=>{
  const h=openOutlook();cross(h);const first=h.report().milestone;ask(h,'Bard');assert.equal(secret(h,'Wizard').length,0);
  step(h,'Bard',[-1,1]);step(h,'Bard',[0,1]);step(h,'Bard',[0,0]);assert.throws(()=>start(h,'Bard','cross'),/occupied/);
  for(const p of [[0,1],[-1,1],[-2,1]])step(h,'Wizard',p);enter(h,'Bard');step(h,'Bard',[0,1]);
  assert.throws(()=>start(h,'Bard','tell',{to:'Wizard',yell:false}),/audible/);
  const a=start(h,'Bard','tell',{to:'Wizard',yell:true});step(h,'Wizard',[-3,1]);step(h,'Wizard',[-2,1]);h.advance(a.due);assert.equal(secret(h,'Wizard').length,0);
  step(h,'Wizard',[-3,1]);assert.throws(()=>start(h,'Bard','tell',{to:'Wizard',yell:true}),/audible/);
  step(h,'Wizard',[-2,1]);act(h,'Bard','tell',{to:'Wizard',yell:true});assert.equal(secret(h,'Wizard')[0].provenance.from,'Bard');
  step(h,'Bard',[1,1]);step(h,'Rogue',[-1,-1]);step(h,'Rogue',[0,-1]);step(h,'Rogue',[0,0]);enter(h,'Rogue');step(h,'Rogue',[0,1]);step(h,'Rogue',[-1,1]);
  for(const p of [[-3,-1],[-2,-1],[-1,-1],[0,-1],[0,0]])step(h,'Sorcerer',p);enter(h,'Sorcerer');
  assert.deepEqual(h.report().milestone,first);for(const id of ids)assert.equal(h.seat(id).view().visible.position.elevationFt,150);objectives(h);
});

test('care and a conversation during the actual hour, without any automatic rest/recovery',()=>{
  const h=openOutlook({extraSeconds:3600});act(h,'Bard','assist');ask(h);h.advance(3600);cross(h);
  const r=h.report();assert.equal(r.milestone.windowUsed,3600);assert.deepEqual(r.rests,[]);
  for(const id of ids)assert.deepEqual(r.party[id].state,r.initial[id].state);
  assert.equal(r.notes.filter(e=>e.kind==='passed-sanctum-supplies').length,1);objectives(h);
});

const W='Wizard', B='Bard', torchRef='PHB:5etools-src/data/items.json#/item/2415';
const fireNotes=h=>h.report().notes.filter(n=>['torch-burned-out','flame-extinguished','flame-gap'].includes(n.kind));
const fuel=(h,id='travel-torch')=>h.report().torchFuel.find(f=>f.item===id);

test('PHB p.153: waiting or really resting, same physical unit goes dark at 3600 in the sanctum',()=>{
  for(const rest of [false,true]){
    const h=openOutlook({extraSeconds:3600,litTorch:W}),inv=h.inventory,id='travel-torch';
    const token=inv.evidenceIdentity(id),item=inv.inspect(id),{actor,io}=h.party.actors[0];
    assert.equal(item.uid,'Torch|PHB');assert.equal(item.sourceRef,torchRef);assert.equal(item.quantity,1);
    assert.deepEqual([item.initialBurn.at,item.initialBurn.remainingSeconds,item.initialBurn.lit],[0,3600,true]);
    if(rest)start(h,W,'short-rest');h.advance(3599);
    assert.deepEqual([fuel(h).lit,fuel(h).remainingSeconds],[true,1]);assert.deepEqual(fireNotes(h),[]);
    for(const t of [3600,3660]){h.advance(t);assert.deepEqual([fuel(h).lit,fuel(h).remainingSeconds],[false,0]);}
    assert.equal(h.report().rests.filter(e=>e.type==='recovery-applied').length,rest?1:0);
    cross(h);assert.equal(h.report().milestone.at,3663);enter(h,W);enter(h,W);
    assert.deepEqual(fireNotes(h).map(n=>[n.kind,n.at,n.item,n.sourceRef]),[['torch-burned-out',3600,id,torchRef]]);
    assert.equal(h.inventory,inv);assert.equal(inv.evidenceIdentity(id),token);assert.deepEqual(inv.inspect(id),item);
    assert.equal(inv.forActor(W).read().onPerson.filter(i=>i.id===id&&i.quantity===1).length,1);
    assert.equal(h.party.actors[0].actor,actor);assert(h.ownsIO(W,io));assert.throws(()=>start(h,W,'relight',{item:id}),/gap/);objectives(h);
  }
});

test('landing before or exactly at expiry: wind and burnout are exclusive and do not recur',()=>{
  for(const at of [3599,3600]){
    const h=openOutlook({litTorch:W});h.advance(at-3);step(h,W,[0,0]);act(h,W,'cross');
    assert.equal(fuel(h).lit,true);assert.deepEqual(fireNotes(h),[]);act(h,W,'land');
    assert.deepEqual(h.report().milestone.flames,[['travel-torch',false]]);
    if(at===3600)assert.deepEqual(h.audit().filter(e=>e.at===3600&&['world','completion'].includes(e.type)).map(e=>e.adapterId),['check-torch-fuel','land']);
    enter(h,W);enter(h,W);h.advance(4000);assert.deepEqual(fireNotes(h).map(n=>[n.kind,n.at]),[[at===3599?'flame-extinguished':'torch-burned-out',at]]);
    assert.equal(fuel(h).remainingSeconds,3600-at);objectives(h);
  }
});

test('separate physical fuel histories; unlit torch and magical pouch light are not open mundane flames',()=>{
  const torches=[{holder:W,lit:false,remainingSeconds:37},{holder:B,lit:true,remainingSeconds:5},{holder:'Rogue',lit:true,remainingSeconds:9}];
  const h=openOutlook({torches,continualFlameOnPouch:W});torches[1].remainingSeconds=3600; // caller has no live balance capability
  const pouch=h.inventory.inspect('pouch:Wizard');assert.equal(pouch.entryLight,'PHB:5etools-src/data/spells/spells-phb.json#/spell/73');
  cross(h);assert.deepEqual(fireNotes(h),[]);h.advance(6);
  assert.deepEqual(h.report().flames,[['travel-torch:Wizard',false],['travel-torch:Bard',false],['travel-torch:Rogue',true],['pouch:Wizard',true]]);
  enter(h,W);enter(h,W);h.advance(4000);assert.equal(fuel(h,'travel-torch:Wizard').remainingSeconds,37);
  assert.deepEqual(fireNotes(h).map(n=>[n.item,n.kind,n.at]),[['travel-torch:Bard','torch-burned-out',5],['travel-torch:Rogue','torch-burned-out',9]]);
  assert.deepEqual(h.inventory.inspect(pouch.id),pouch);assert.deepEqual(h.report().flames.at(-1),[pouch.id,true]);objectives(h);
  for(const remainingSeconds of [3601,-1,0,0.5,'60'])assert.throws(()=>openOutlook({torches:[{holder:W,lit:true,remainingSeconds}]}),/fuel balance/);
  for(const extra of [{quantity:2},{id:'personal-spellbook'},{token:h.inventory.evidenceIdentity('travel-torch:Bard')}]){
    assert.throws(()=>openOutlook({torches:[{holder:B,lit:true,...extra}]}),/unbound field/);
  }
});

test('unknown history: no affirmative continued light or extinction without evidence',()=>{
  const trial=()=>openOutlook({torches:[{holder:W,lit:true}]});
  const h=trial(),id='travel-torch:Wizard';assert.equal(fuel(h,id).lit,true);h.advance(1);assert.equal(fuel(h,id).lit,null);assert.match(fuel(h,id).gap,/unknown/);
  cross(h);enter(h,W);enter(h,W);assert.deepEqual(fireNotes(h).map(n=>[n.kind,n.at]),[['flame-gap',4]]);assert.equal(fuel(h,id).lit,false);objectives(h);
  const g=trial();g.advance(3599);assert.equal(fuel(g,id).lit,null);g.advance(3600);assert.equal(fuel(g,id).lit,false);
  cross(g);assert.deepEqual(fireNotes(g),[]);objectives(g); // no invented exact burnout second
});

test('one account with both personal receipts: missed re-answer cannot confer firsthand evidence',()=>{
  const h=openOutlook({deaf:['Sorcerer','Rogue'],replySeconds:6});step(h,W,[0,0]);step(h,W,[0,1]);ask(h,'Rogue',6);
  assert.deepEqual(ids.map(id=>secret(h,id).length),[0,1,0,0]);step(h,W,[-1,1]);act(h,B,'tell',{to:W,yell:false});
  const first=secret(h,W)[0];assert.equal(first.provenance.from,B);
  act(h,W,'ask');step(h,W,[0,1]);step(h,W,[-1,1]);h.advance(23);assert.deepEqual(secret(h,W),[first]);
  act(h,W,'ask');h.advance(29);assert.deepEqual(secret(h,W),[first]);h.advance(30);
  const [account]=secret(h,W);assert.equal(account.id,first.id);assert.deepEqual(account.sources[0],first.sources[0]);
  assert.deepEqual(account.sources.map(s=>[s.via,s.speaker,s.from,s.at]),[['speech',B,10,16],['observation','Malaina',24,30]]);
  assert.notEqual(account.sources[1].factId,first.id);ask(h,W,6);assert.deepEqual(secret(h,W),[account]);
  assert.deepEqual(ids.map(id=>secret(h,id).length),[1,1,0,0]);assert.deepEqual(h.report().secrets,['Malaina-secret']);
  assert.equal(h.audit().flatMap(e=>e.effects??[]).filter(e=>e.subject==='Malaina-secret').length,1);objectives(h);
});
