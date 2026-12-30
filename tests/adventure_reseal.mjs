import {test} from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const dir=pathToFileURL(resolve(process.argv[2],'adventure')+'/');
const {openReseal}=await import(new URL('reseal.mjs',dir));
const {perform,walkTogether,enterPrison,prepareCollapse,runReseal}=await import(new URL('reseal_policy.mjs',dir));
const {Actor}=await import(new URL('native.mjs',dir));
const ids=['Fighter','Rogue','Cleric','Wizard'];
const readings=(s,subject,field,value)=>s.audit().filter(e=>e.effects?.some(o=>o.subject===subject&&o.field===field&&o.value===value));
const read=(s,kind)=>s.report().notes.filter(n=>n.kind===kind);
const checks=s=>read(s,'check').filter(n=>n.skill==='Athletics');
const paid=s=>s.audit().filter(e=>e.type==='payment'&&e.accepted);
const start=(s,id,adapterId,args={})=>{const p=s.seat(id);return p.start(p.quote({adapterId,...args}));};
const reach=(s,...rooms)=>rooms.forEach(z=>walkTogether(s,z));
const score=(s,value)=>{
  s.finish();const r=s.report();
  assert.equal(r.objectives.status,'verified');assert.equal(r.objectives.level,19);
  assert.equal(r.objectives.value,value);assert.equal(r.rankEligible,false);
  assert.deepEqual(r.objectives.parts.map(p=>p.weight),[[70,1],[30,1]]);
  assert.equal(r.objectives.executionFaults.length,0);
};
function quietPrison(seed){const s=openReseal({seed});reach(s,'Approach');enterPrison(s,{dispel:true});return s;}

test('cold 19th-level Actors/IO, no hidden location or caller-supplied result',()=>{
  assert.throws(()=>openReseal({sealed:true}),/outcome/);
  const s=openReseal();
  for(const {actor,id,io} of s.party.actors){
    assert.ok(actor instanceof Actor);assert.equal(actor.p.level,19);assert.ok(s.ownsIO(id,io));
    const v=s.seat(id).view();assert.equal(v.own.state.level,19);
    assert.equal(v.visible.target,null);assert.deepEqual(v.facts,[]);
    assert.ok(!JSON.stringify(v).includes('Cave of Shattered Reflection'));
  }
  const fighter=s.seat('Fighter'),rogue=s.seat('Rogue');
  assert.throws(()=>fighter.quote({adapterId:'pull-rod',dc:10}),/field/);
  assert.throws(()=>fighter.quote({adapterId:'strike-Kas',count:3}),/reach/);
  assert.throws(()=>fighter.quote({adapterId:'Kas-pleads'}),/unbound/);
  assert.throws(()=>fighter.quote({adapterId:'cut-anchor',anchor:'NE'}),/reach/);
  assert.throws(()=>rogue.quote({adapterId:'walk',to:'F3'}),/unknown/);
  const ticket=fighter.quote({adapterId:'ask-Vaeve'});
  assert.deepEqual(fighter.view().facts,[]);
  assert.throws(()=>rogue.start(ticket),/foreign/);
  assert.throws(()=>fighter.start(structuredClone(ticket)),/serialized/);
  score(s,0);
});

test('Vaeve testimony, split hearing, actual report and source Investigation',()=>{
  const s=openReseal({seed:1,noHearing:['Wizard']});
  walkTogether(s,'Approach',['Cleric']);
  perform(s,'Rogue','ask-Vaeve');
  const fact=s.seat('Rogue').view().facts.find(f=>f.predicate==='redoubt');
  assert.ok(fact);assert.deepEqual(s.seat('Cleric').view().facts,[]);
  assert.deepEqual(s.seat('Wizard').view().facts,[]);
  assert.throws(()=>s.seat('Rogue').quote({adapterId:'tell',to:'Cleric',factId:fact.id}),/place/);
  walkTogether(s,'Approach',['Rogue']);
  s.seat('Rogue').quote({adapterId:'tell',to:'Cleric',factId:fact.id});
  assert(!s.seat('Rogue').view().facts.some(f=>f.subject==='Cleric'));
  perform(s,'Rogue','tell',{to:'Cleric',factId:fact.id});
  assert.ok(s.seat('Rogue').view().facts.some(f=>f.subject==='Cleric'&&f.predicate==='identity'&&f.value));
  assert.ok(s.seat('Cleric').view().facts.some(f=>f.predicate==='redoubt'&&f.provenance.via==='speech'));
  walkTogether(s,'Beach',['Rogue','Cleric']);
  walkTogether(s,'F2',['Rogue','Cleric']);
  perform(s,'Rogue','inspect-vents');
  const [c]=read(s,'check');assert.equal(c.skill,'Investigation');assert.equal(c.dc,20);
  assert.equal(c.modifier,16);assert.equal(c.floor,10);assert.equal(c.total,Math.max(c.natural,10)+16);
  assert.ok(c.sourceRefs.some(r=>r.endsWith('/classFeature/38')));
  assert.ok(s.seat('Rogue').view().facts.some(f=>f.predicate==='vent'));
  assert.ok(!s.seat('Cleric').view().facts.some(f=>f.predicate==='vent'));
  assert.equal(readings(s,'Kas','contact','located').length,0);
});

test('waiting is not recovery; real undisturbed hour, and a late start interrupted by Kas',()=>{
  const idle=openReseal();idle.advance(3600);
  assert.equal(idle.report().party.Fighter.resources.wind,idle.report().initial.Fighter.resources.wind);
  const calm=quietPrison(4);
  perform(calm,'Fighter','pull-rod',{tacticalMind:true});
  const initial=calm.report();assert.equal(initial.prison.apertureFt,0);
  const rests=ids.map(id=>start(calm,id,'short-rest'));
  const end=rests[0].due;assert.equal(end-initial.now,3600);
  calm.advance(end-1);assert.ok(!calm.report().rests.some(e=>e.type==='recovery-applied'));
  assert.throws(()=>start(calm,'Fighter','walk',{to:'Y7-door'}),/occupied/);
  calm.advance(end);
  assert.equal(calm.report().rests.filter(e=>e.type==='recovery-applied'&&e.at===end).length,4);
  assert.equal(calm.report().party.Fighter.resources.wind,initial.party.Fighter.resources.wind+1);
  assert.deepEqual(calm.report().party.Wizard.slots,initial.party.Wizard.slots);
  assert.equal(read(calm,'Kas-arrived').length,0);
  calm.advance(end+6);assert.equal(read(calm,'Kas-arrived')[0].to,'Y7');
  assert.ok(readings(calm,'Kas','contact','located').length);

  const late=quietPrison(4);perform(late,'Fighter','pull-rod',{tacticalMind:true});
  const seal=late.now();late.advance(seal+12);start(late,'Fighter','short-rest');late.advance(seal+3606);
  const interrupted=late.report().rests.find(e=>e.type==='interrupted');
  assert.equal(interrupted.rested,3594);assert.equal(interrupted.reason,'initiative');
  assert.equal(late.report().rests.some(e=>e.type==='recovery-applied'),false);
  assert.equal(late.report().party.Fighter.resources.wind,1);
});

test('hard pull: a natural 20 fails, Tactical Mind only spends on rescue, same rod is recovered',()=>{
  const natural=quietPrison(3);perform(natural,'Fighter','pull-rod');
  const [r]=checks(natural);assert.equal(r.natural,20);assert.equal(r.dc,25);assert.equal(r.success,false);
  assert.equal(natural.report().prison.apertureFt,5);assert.equal(natural.report().prison.rod.holder,null);
  assert.ok(read(natural,'Miska-Howl').length);
  const fail=quietPrison(1);perform(fail,'Fighter','pull-rod',{tacticalMind:true});
  assert.ok(checks(fail)[0].extra>0);assert.equal(checks(fail)[0].spent,0);assert.equal(fail.report().party.Fighter.resources.wind,2);
  score(fail,0);
  const win=quietPrison(4);perform(win,'Fighter','pull-rod',{tacticalMind:true});
  const [check]=checks(win);assert.equal(check.dc,25);assert.equal(check.total,check.base+check.extra);
  assert.ok(check.base<25&&check.total>=25);assert.equal(check.spent,1);assert.equal(win.report().party.Fighter.resources.wind,1);
  const [seal]=readings(win,'Miska','binding','resealed');assert.equal(seal.payment,null);
  assert.deepEqual(seal.changes,[{id:'rod',at:'Y7',from:'Y7',oldHolder:null,holder:'Fighter'}]);
  assert.throws(()=>win.seat('Rogue').quote({adapterId:'pull-rod'}),/wedged/);
  assert.equal(readings(win,'party','knowledge','ritual-location').length,0);
  score(win,0.3);
});

test('six anchors, backlash, one-minute escape, impact cannot grant a seal',()=>{
  const s=openReseal({seed:2});reach(s,'Approach');
  walkTogether(s,'X1',['Wizard']);walkTogether(s,'X2',['Wizard']);
  prepareCollapse(s,{evacuate:false});
  const r=s.report();assert.deepEqual(Object.values(r.tower.anchorHP),[0,0,0,0,0,0]);
  assert.equal(r.tower.impactAt,null);assert.equal(r.tower.collapseDue-s.now(),60);
  assert.ok(read(s,'damage').some(n=>n.type==='psychic'&&n.id==='Fighter'));
  start(s,'Wizard','short-rest');
  walkTogether(s,'X1',['Fighter']);walkTogether(s,'Approach',['Fighter']);
  s.advance(r.tower.collapseDue);
  assert.equal(s.report().tower.impactAt,r.tower.collapseDue);
  const [fall]=read(s,'damage').filter(n=>n.type==='bludgeoning');
  assert.equal(fall.id,'Wizard');assert.ok(fall.amount>=20&&fall.amount<=120);
  assert.equal(s.report().rests.find(e=>e.type==='interrupted').reason,'damage');
  assert.equal(s.report().prison.apertureFt,5);assert.equal(readings(s,'Miska','binding','resealed').length,0);
  s.advance(r.tower.collapseDue+179);assert.equal(s.seat('Wizard').view().visible.target,null);
  s.advance(r.tower.collapseDue+180);assert.equal(s.seat('Wizard').view().visible.target?.identity,'Kas the Betrayer');
  assert.equal(read(s,'Kas-arrived')[0].to,'X2');
});

test('DC is resolved at the actual attempt; early failure does not lock out repair',()=>{
  const s=openReseal({seed:2});reach(s,'Approach');
  for(const to of ['Beach','Y7-door'])walkTogether(s,to,['Rogue','Cleric']);
  perform(s,'Cleric','dispel-glyph');perform(s,'Rogue','open-Y7');walkTogether(s,'Y7',['Rogue','Cleric']);
  prepareCollapse(s);
  const due=s.report().tower.collapseDue;
  perform(s,'Rogue','pull-rod');
  assert.equal(checks(s)[0].dc,25);assert.equal(checks(s)[0].success,false);
  assert.equal(s.report().prison.apertureFt,5);s.advance(due);
  // This is a sequence of ordinary actions and genuine checks, not a retry
  // token or a lower DC attached to the earlier roll.
  for(let i=0;i<4&&s.seat('Rogue').view().visible.portal==='wedged open';i++)perform(s,'Rogue','pull-rod');
  const attempts=checks(s);assert.ok(attempts.length>=2);assert.ok(attempts.slice(1).every(c=>c.dc===10));
  assert.equal(s.report().prison.rod.holder,'Rogue');
  assert.equal(s.report().prison.apertureFt,0);
});

test('tower route joins two actual outcomes; paid spells and shortened rest use the same clocks',()=>{
  const s=runReseal({seed:2});const r=s.report();
  assert.equal(r.prison.apertureFt,0);assert.equal(r.Kas.yielded,true);
  assert.deepEqual(read(s,'Kas-arrived').map(e=>e.to),['X2','Y7']);
  assert.ok(r.rests.some(e=>e.type==='interrupted'&&e.reason==='initiative'&&e.rested<3600));
  const contact=readings(s,'Kas','contact','located')[0], weak=readings(s,'Kas','condition','banishable')[0], story=readings(s,'party','knowledge','ritual-location')[0];
  assert.ok(contact.at<=weak.at&&weak.at<story.at);
  assert.ok(read(s,'Kas-damage').some(e=>e.before>e.after&&e.after>0&&e.after<=50));
  assert.ok(read(s,'Kas-spoke')[0].listeners.length>0);
  assert.ok(read(s,'healed').some(n=>n.after>n.before));
  assert.ok(read(s,'second-wind').length);
  for(const p of paid(s)){
    const {slotRank,printRef}=p.payment.cost, before=p.before[p.actorId].state.slots, after=p.after[p.actorId].state.slots;
    assert.ok(printRef.sha256);assert.deepEqual(after,before.map((n,i)=>n-Number(i+1===slotRank)));
  }
  assert.ok(paid(s).some(e=>e.payment.cost.spell==='Magic Missile'));
  assert.ok(paid(s).some(e=>e.payment.cost.spell==='Dispel Magic'));
  assert.ok(!paid(s).some(e=>JSON.stringify(e.payment).includes('chime')));
  assert.ok(!read(s,'Y7-glyph').length);
  score(s,1);
});

test('redoubt can earn 70 on its own; earning it first does not lock the seal',()=>{
  const direct=runReseal({route:'redoubt',seed:1});
  assert.equal(direct.report().Kas.zone,'F3');assert.equal(direct.report().prison.apertureFt,5);
  score(direct,0.7);
  const reverse=runReseal({route:'redoubt',seed:6});const receipt=read(reverse,'Kas-spoke')[0];assert.ok(receipt.listeners.length);
  reach(reverse,'F2','Beach');enterPrison(reverse,{from:'Beach'});
  for(let i=0;i<12&&reverse.seat('Fighter').view().visible.portal==='wedged open';i++)perform(reverse,'Fighter','pull-rod',{tacticalMind:true});
  assert.ok(reverse.report().prison.sealedAt>receipt.at);
  assert.ok(checks(reverse).every(c=>c.dc===25));
  score(reverse,1);
});

test('a banishable Kas is not a location receipt if no one hears or he is destroyed',()=>{
  const silent=runReseal({seed:2,noHearing:ids});
  assert.ok(readings(silent,'Kas','condition','banishable').length);
  assert.deepEqual(read(silent,'Kas-spoke')[0].listeners,[]);
  assert.equal(readings(silent,'party','knowledge','ritual-location').length,0);
  assert.ok(ids.every(id=>!silent.seat(id).view().facts.some(f=>f.predicate==='ritual-location')));
  score(silent,0.3);
  const dead=runReseal({seed:6});assert.equal(dead.report().Kas.hp,0);
  assert.equal(read(dead,'Kas-spoke').length,0);score(dead,0.3);
});

test('ordinary weapon damage does not bypass the printed Kas immunity',()=>{
  const s=openReseal({seed:1,mundaneWeapons:true});perform(s,'Rogue','ask-Vaeve');reach(s,'Approach','Beach','F2','F3');
  for(let i=0;i<12;i++){
    const id=['Fighter','Rogue'].find(id=>s.seat(id).view().visible.ownTurn&&!s.seat(id).view().own.state.incapacitated);
    if(id)perform(s,id,'strike-Kas',{count:id==='Fighter'?3:1});
    s.advance(s.now()+1);
  }
  const hits=read(s,'Kas-damage').filter(e=>e.raw>0);
  assert.ok(hits.length>0);assert.ok(hits.every(e=>e.amount===0&&e.before===e.after&&e.magic===false));
  assert.equal(s.report().Kas.hp,315);
});
