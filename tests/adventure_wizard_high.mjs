// Real Actor/IO and custody/rest transactions. Spell effects, damage and
// reaction triggers are explicitly outside this quiet payment fixture.
import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {readFileSync,writeFileSync} from 'node:fs';
const [dir,mode='standard',selectedPick,evidencePath]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{Dice,Actor},{createCastingInventory},{AdventureSession},{createInformationState,createInformationResolver}]=await Promise.all(['party_source','native','casting_inventory','session_core','information'].map(load));
const packet=JSON.parse(readFileSync(dir+'/packet.json'));
const traces=[];
function fixture({level=20,pick=selectedPick||`Wizard:${level}:0:0:0:0`,materials=[],scroll=false,pouch=true}={}){
  let session;const clock=()=>session?.now??0,at=id=>session?.position(id).at??'study';
  const items=[{id:'book',kind:'spellbook',owner:'w',holder:'w',sourceRef:'fixture:initial-source-book'},
    {id:'friend-book',kind:'spellbook',owner:'friend',holder:'friend',sourceRef:'fixture:helper-book'},
    {id:'gold',kind:'gold',quantity:500,valueCp:100,holder:'w',sourceRef:'fixture:initial-gp'},
    {id:'hands',kind:'plain',holder:'w',hands:2,sourceRef:'fixture:two-hand-load'},
    {id:'onehand',kind:'plain',holder:'w',hands:1,sourceRef:'fixture:one-hand-load'}];
  if(pouch)items.push({id:'pouch',kind:'component-pouch',holder:'w',sourceRef:'fixture:initial-pouch'});
  if(scroll)items.push({id:'scroll',kind:'spell-scroll',uid:'Spell Scroll (Level 2)|XDMG',scrollLevel:2,spellUid:'Shatter|XPHB',holder:'w',sourceRef:'fixture:initial-separate-scroll'});
  for(const [name,count] of materials){const ref=packet.index.spells.find(s=>s.ref.name===name);assert(ref?.components.m?.cost);items.push({id:'material:'+name,kind:'material',holder:'w',quantity:count,valueCp:ref.components.m.cost,componentText:ref.components.m.text,sourceRef:ref.ref.sourceId});}
  const inventory=createCastingInventory({actors:['w','friend'].map(id=>({id,hands:2,canSpeak:true,sourceRef:'fixture:physical-person'})),items,clock,locate:at,
    withinReach:({actorId,at:where})=>at(actorId)===where,accepts:()=>true});
  const party=openParty({clock,dice:new Dice(2),members:[{id:'w',pick,inventory:inventory.forActor('w'),lastLongRestFinished:null,
      scribing:{bookId:'book',workZone:'study',sourceRef:'fixture:dedicated-study'}},
    {id:'friend',pick,inventory:inventory.forActor('friend'),lastLongRestFinished:null,
      scribing:{bookId:'friend-book',workZone:'study',sourceRef:'fixture:helper-desk'}}],
    createInformationState,bindInformation:s=>createInformationResolver({state:s,adapters:{now:clock}})});
  const [w,friend]=party.actors,meta={edition:party.edition,sourceRef:'fixture:payment-and-time-only',testRefs:['tests/adventure_wizard_high.mjs']};
  const cast={...meta,id:'cast',propose:()=>[],precheck(o,d){const member=o.actorId==='w'?w:friend,claim={spell:d.spell,grantId:d.grantId,route:d.route,rank:d.rank};
      const q=member.io.enumerate({claim},member.io.snapshot())[0];assert(q,'no current source-qualified payment');
      assert(!member.actor.con,'this fixture does not bind prior concentration/spell effects');
      return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim}};},begin:()=>({ok:true}),
    resolve:()=>({ok:true,information:[{sourceRef:meta.sourceRef,scope:'Actual source payment and occupied interval only; targets, effect, reaction trigger and long-cast interruption need separate bindings.'}]})};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'study'})),zones:[{id:'study',sourceRef:'fixture:quiet-study'}],
    knowledgeView:()=>[],geometry:{sense:()=>[]},adapters:[cast,...w.scribing.adapters(),...inventory.adapters({...meta,timing:()=>({channel:'main',duration:6})})]});
  inventory.bindSession(session);
  const claim=(name,basis,route,rank)=>{const g=w.sourceInventory.find(x=>x.resource===name&&x.basis===basis);assert(g,`${name}/${basis}`);return {spell:name,grantId:g.grantId,route,rank};};
  const quotes=c=>w.io.enumerate({claim:c},w.io.snapshot());
  const perform=q=>{session.start(q);session.advanceTo(clock()+q.duration);};
  const castNow=c=>perform(session.quotes('w',{adapterId:'cast',...c})[0]);
  const item=(from,kind,itemId,to)=>perform(session.quotes(from,{adapterId:'inventory:'+kind,itemId,...(to?{to}:{})})[0]);
  const lastLong=new Map();
  const rest=(kind='long',owner='w')=>{const previous=lastLong.get(owner);if(kind==='long'&&previous!==undefined&&clock()<previous+57600)session.advanceTo(previous+57600);
    party.rests.begin(owner,kind);session.advanceTo(clock()+(kind==='long'?28800:3600));const e=party.rests.apply(party.rests.finish(owner).recovery).event;
    if(kind==='long')lastLong.set(owner,clock());return e;};
  const copy=()=>perform(session.quotes('w',{adapterId:'wizard:copy-scroll:w',scrollId:'scroll',goldId:'gold'})[0]);
  const capture=label=>traces.push({label,mode,pick,now:clock(),high:w.wizardHigh.view(),access:w.access(),actor:w.io.snapshot(),inventory:inventory.history(),scribing:w.scribing.view(),session:session.audit(),assessment:session.assessment()});
  return {w,friend,party,inventory,session,clock,claim,quotes,castNow,item,rest,copy,capture};
}

if(mode==='standard'){
test('18/19/20 source choices remain separate from ordinary capacity and original Actor identity',()=>{
  for(const level of [18,19,20]){const h=fixture({level});assert(h.w.actor instanceof Actor);
    assert.equal(h.w.access().ordinaryPrepared.length,{18:23,19:24,20:25}[level]);
    assert.equal(h.w.access().alwaysPrepared.length,level===20?4:2);assert.equal(h.w.access().longBook.length,6+2*(level-1));
    assert(!h.w.access().ordinaryPrepared.includes('Magic Missile'));assert(h.w.actor.prepared.has('Magic Missile'));
    assert.equal(h.w.wizardHigh.view().signature.length,level===20?2:0);
    const slots=h.w.actor.slots.slice();h.castNow(h.claim('Magic Missile','spell-mastery','mastery',1));assert.deepEqual(h.w.actor.slots,slots);
    h.capture('initial-'+level);}
});
test('Mastery repeatedly uses real free lowest-rank payment while upcasting spends the original slot',()=>{
  const h=fixture(),a=h.w.actor,initial=a.slots.slice(),free=h.claim('Magic Missile','spell-mastery','mastery',1);
  const snapshot=h.w.io.snapshot(),first=h.quotes(free)[0];assert(first);for(let i=0;i<3;i++)h.quotes(free);assert.deepEqual(h.w.io.snapshot(),snapshot);
  h.castNow(free);h.castNow(free);assert.deepEqual(a.slots,initial);assert.equal(a.spent,0);assert.equal(h.clock(),12);
  assert.equal(h.w.io.commit({claim:free},{...first,expectedVersion:snapshot.version}),false);
  assert.deepEqual(h.quotes({...free,rank:2}),[]);
  h.castNow(h.claim('Magic Missile','spellbook','slot',2));assert.equal(a.slots[1],initial[1]-1);assert.equal(h.w.actor,a);
  assert(h.quotes(free).length,'a slot spent this turn does not impose the old 2014 bonus-spell ban');h.capture('mastery-free-and-slot');
});
test('Mastery keeps actual S/hand requirements even when no slot is spent',()=>{
  const h=fixture(),c=h.claim('Magic Missile','spell-mastery','mastery',1);h.item('w','hold','hands');
  assert.equal(h.w.io.snapshot().state.inventory.freeHand,false);assert.deepEqual(h.quotes(c),[]);
  h.item('w','stow','hands');assert(h.quotes(c).length);
});
test('one real Long Rest replaces one same-level Action Mastery and releases a proven ordinary position',()=>{
  const h=fixture(),e=h.rest(),a=h.w.actor;a.hit(2,new Dice(1));const hp=a.hp,slots=a.slots.slice();
  assert.throws(()=>h.w.wizardHigh.replaceMastery({...e},'Scorching Ray|XPHB','Web|XPHB'),/current Mastery/);
  assert.throws(()=>h.w.wizardHigh.replaceMastery(e,'Magic Missile|XPHB','Web|XPHB'),/same-level/);
  for(const uid of ['Misty Step|XPHB','Shield|XPHB'])assert.throws(()=>h.w.wizardHigh.replaceMastery(e,uid.startsWith('Shield')?'Magic Missile|XPHB':'Scorching Ray|XPHB',uid),/Action/);
  h.w.wizardHigh.replaceMastery(e,'Scorching Ray|XPHB','Web|XPHB');
  assert.equal(h.w.access().ordinaryPrepared.length,24);assert.equal(h.w.access().preparationVacancies,1);
  assert(!h.w.actor.prepared.has('Scorching Ray'));assert(h.w.access().longBook.includes('Scorching Ray'));
  h.w.prepare(e,[...h.w.access().ordinaryPrepared,'Scorching Ray']);
  assert.equal(h.w.access().ordinaryPrepared.length,25);assert.equal(h.w.access().preparationVacancies,0);
  assert.equal(a.hp,hp);assert.deepEqual(a.slots,slots);assert(h.w.actor.prepared.has('Scorching Ray'));
  assert.deepEqual(h.quotes(h.claim('Scorching Ray','spell-mastery','mastery',2)),[]);assert(h.quotes(h.claim('Web','spell-mastery','mastery',2)).length);
  assert.throws(()=>h.w.wizardHigh.replaceMastery(e,'Magic Missile|XPHB','Chromatic Orb|XPHB'),/current Mastery/);h.capture('one-mastery-and-real-vacancy');
});
test('short, foreign, late or unavailable-book windows cannot authorize Mastery changes',()=>{
  const h=fixture(),short=h.rest('short');assert.throws(()=>h.w.wizardHigh.replaceMastery(short,'Scorching Ray|XPHB','Web|XPHB'),/Long Rest/);
  const other=h.rest('long','friend');assert.throws(()=>h.w.wizardHigh.replaceMastery(other,'Scorching Ray|XPHB','Web|XPHB'),/Long Rest/);
  h.item('w','give','book','friend');const e=h.rest();assert.throws(()=>h.w.wizardHigh.replaceMastery(e,'Scorching Ray|XPHB','Web|XPHB'),/readable/);
  h.item('friend','give','book','w');assert.throws(()=>h.w.wizardHigh.replaceMastery(e,'Scorching Ray|XPHB','Web|XPHB'),/Long Rest/);
  const fresh=h.rest();h.w.wizardHigh.replaceMastery(fresh,'Scorching Ray|XPHB','See Invisibility|XPHB');assert(h.w.actor.prepared.has('See Invisibility'));
});
test('changed Mastery persists through later real rests and each new Long Rest supplies only its own window',()=>{
  const h=fixture(),a=h.w.actor,signature=h.w.wizardHigh.view().signature.map(x=>x.uid);
  const first=h.rest();h.w.wizardHigh.replaceMastery(first,'Scorching Ray|XPHB','Web|XPHB');
  const second=h.rest();assert(h.w.wizardHigh.view().mastery.includes('Web|XPHB'));assert(a.p.mastery.has('Web'));
  assert.throws(()=>h.w.wizardHigh.replaceMastery(first,'Magic Missile|XPHB','Chromatic Orb|XPHB'),/Long Rest/);
  h.w.wizardHigh.replaceMastery(second,'Magic Missile|XPHB','Chromatic Orb|XPHB');
  assert.equal(h.w.access().preparationVacancies,2);assert.equal(h.w.access().ordinaryPrepared.length,23);
  h.w.prepare(second,[...h.w.access().ordinaryPrepared,'Scorching Ray','Magic Missile']);
  assert.equal(h.w.access().ordinaryPrepared.length,25);assert.equal(h.w.access().preparationVacancies,0);
  assert.deepEqual(h.w.wizardHigh.view().signature.map(x=>x.uid),signature);assert.equal(h.w.actor,a);h.capture('mastery-through-successive-real-rests');
});
test('a real copied scroll becomes a later Mastery option without automatic ordinary preparation',()=>{
  const h=fixture({scroll:true}),a=h.w.actor;
  assert(!h.w.wizardHigh.view().masteryCandidates.some(x=>x.uid==='Shatter|XPHB'));
  const before=[...h.w.access().ordinaryPrepared];h.copy();assert.equal(h.clock(),14400);
  assert.equal(h.inventory.inspect('gold').quantity,400);assert.equal(h.inventory.inspect('scroll').alive,false);
  assert(h.w.wizardHigh.view().masteryCandidates.some(x=>x.uid==='Shatter|XPHB'));assert(!a.prepared.has('Shatter'));
  const e=h.rest();h.w.wizardHigh.replaceMastery(e,'Scorching Ray|XPHB','Shatter|XPHB');
  assert(a.prepared.has('Shatter'));assert.deepEqual(h.w.access().ordinaryPrepared,before);
  const slots=a.slots.slice();h.castNow(h.claim('Shatter','spell-mastery','mastery',2));assert.deepEqual(a.slots,slots);
  assert.equal(h.w.actor,a);h.capture('copied-book-to-mastery');
});
test('each Signature has its own actual use; real Short/Long Rest recover without allowing reselection',()=>{
  const h=fixture({materials:[['Glyph of Warding',2]]}),a=h.w.actor,initial=a.slots.slice();
  const fire=h.claim('Fireball','signature-spells','free',3),glyph=h.claim('Glyph of Warding','signature-spells','free',3);
  assert.equal(h.quotes(glyph)[0].cost.duration,3600,'Signature has no Action casting-time restriction');
  h.castNow(fire);assert.deepEqual(h.quotes(fire),[]);assert(h.quotes(glyph).length);
  h.castNow(glyph);assert.equal(h.clock(),3606);assert.deepEqual(a.slots,initial);assert.equal(h.inventory.inspect('material:Glyph of Warding').quantity,1);
  assert.equal(h.w.wizardHigh.replaceSignature,undefined);const selected=h.w.wizardHigh.view().signature.map(x=>x.uid);
  h.rest('short');assert(h.quotes(fire).length);assert(h.quotes(glyph).length);
  h.castNow(fire);h.rest('long');assert(h.quotes(fire).length);
  assert.deepEqual(h.w.wizardHigh.view().signature.map(x=>x.uid),selected);assert.equal(h.w.actor,a);h.capture('signature-separate-and-real-recovery');
});
test('Signature higher-rank casting uses a real slot and does not consume its level-three free use',()=>{
  const h=fixture(),a=h.w.actor,old=a.slots.slice(),free=h.claim('Fireball','signature-spells','free',3);
  assert.deepEqual(h.quotes({...free,rank:4}),[]);h.castNow(h.claim('Fireball','spellbook','slot',4));
  assert.equal(a.slots[3],old[3]-1);assert(h.quotes(free).length);h.castNow(free);assert.deepEqual(h.quotes(free),[]);h.capture('signature-high-slot');
});
test('cantrip replacement and both high/ordinary rest operations preserve every current book grant',()=>{
  for(const cantripFirst of [false,true]){const h=fixture(),e=h.rest();
    const cantrip=()=>h.w.replaceCantrip(e,'Fire Bolt|XPHB','Prestidigitation|XPHB');
    if(cantripFirst)cantrip();h.w.wizardHigh.replaceMastery(e,'Scorching Ray|XPHB','Web|XPHB');
    h.w.prepare(e,[...h.w.access().ordinaryPrepared,'Scorching Ray']);if(!cantripFirst)cantrip();
    assert(h.w.access().classCantrips.includes('Prestidigitation'));assert(!h.w.access().classCantrips.includes('Fire Bolt'));
    assert.equal(h.w.access().longBook.length,44);assert(h.w.access().alwaysPrepared.includes('Web'));
    assert(h.quotes(h.claim('Web','spell-mastery','mastery',2)).length);assert(h.quotes(h.claim('Fireball','signature-spells','free',3)).length);}
});
}
if(mode==='components'){
test('Mastery and Signature keep original costly consumed materials and actual occupied casting time',()=>{
  const absent=fixture({pouch:true});assert.deepEqual(absent.quotes(absent.claim('Arcane Lock','spell-mastery','mastery',2)),[]);
  assert.deepEqual(absent.quotes(absent.claim('Glyph of Warding','signature-spells','free',3)),[]);
  const h=fixture({materials:[['Arcane Lock',2],['Glyph of Warding',1]]}),slots=h.w.actor.slots.slice();
  const lock=h.claim('Arcane Lock','spell-mastery','mastery',2),glyph=h.claim('Glyph of Warding','signature-spells','free',3);
  assert.equal(h.quotes(lock)[0].cost.cast.components.materials[0].minCp,2500);
  h.castNow(lock);h.castNow(lock);assert.equal(h.inventory.inspect('material:Arcane Lock').alive,false);assert.deepEqual(h.quotes(lock),[]);
  assert.equal(h.quotes(glyph)[0].cost.cast.components.materials[0].minCp,20000);h.castNow(glyph);
  assert.equal(h.inventory.inspect('material:Glyph of Warding').alive,false);assert.deepEqual(h.w.actor.slots,slots);
  assert.equal(h.clock(),3612);h.capture('free-is-not-material-free');
});
}
if(mode==='overlap'){
test('paid independent always-prepared origins survive withdrawing Mastery without free book learning',()=>{
  const h=fixture({materials:[['Chromatic Orb',1]]}),e=h.rest(),before=h.w.access().longBook.length;
  const independent=h.w.access().grants.filter(g=>h.w.sourceInventory.find(x=>x.grantId===g.id)?.basis==='evocation-adept-always');
  assert(independent.some(g=>g.resource==='Chromatic Orb'));assert(independent.some(g=>g.resource==='Fireball'));
  h.w.wizardHigh.replaceMastery(e,'Chromatic Orb|XPHB','Magic Missile|XPHB');
  assert(h.w.actor.prepared.has('Chromatic Orb'));assert(h.w.access().alwaysPrepared.includes('Chromatic Orb'));
  assert.deepEqual(h.quotes(h.claim('Chromatic Orb','spell-mastery','mastery',1)),[]);
  assert(h.quotes(h.claim('Chromatic Orb','evocation-adept-always','slot',1)).length);
  assert.equal(h.w.access().longBook.length,before);assert.equal(h.w.access().preparationVacancies,1);
  h.w.prepare(e,[...h.w.access().ordinaryPrepared,'Arcane Lock']);assert.equal(h.w.access().ordinaryPrepared.length,25);
  assert.deepEqual(h.w.access().grants.filter(g=>independent.some(i=>i.id===g.id)),independent);
  const slots=h.w.actor.slots.slice();h.castNow(h.claim('Chromatic Orb','evocation-adept-always','slot',1));
  assert.equal(h.w.actor.slots[0],slots[0]-1);assert.equal(h.inventory.inspect('material:Chromatic Orb').quantity,1);
  h.capture('independent-paid-overlap');
});
}
if(mode==='reaction'){
test('reaction Signature remains a legal source choice with an explicit unbound trigger/effect path',()=>{
  const h=fixture();assert(h.w.wizardHigh.view().signature.some(x=>x.uid==='Counterspell|XPHB'));
  assert(h.w.actor.prepared.has('Counterspell'));assert(h.w.actor.p.free.has('Counterspell'));
  assert.deepEqual(h.quotes(h.claim('Counterspell','signature-spells','free',3)),[]);
  assert([...h.party.gaps].some(x=>/reaction|trigger/.test(x)));h.capture('reaction-signature-legality-and-gap');
});
}
if(mode==='focus'){
// This integration mode needs the separately reviewed Wizard-book focus
// dependency. The high-feature slice does not edit casting_inventory itself.
test('held own book supports current Mastery and Signature M grants after real copying and replacement',()=>{
  const h=fixture({pouch:false,scroll:true});h.copy();const e=h.rest();
  h.w.wizardHigh.replaceMastery(e,'Scorching Ray|XPHB','Shatter|XPHB');
  const shatter=h.claim('Shatter','spell-mastery','mastery',2),fire=h.claim('Fireball','signature-spells','free',3);
  assert.deepEqual(h.quotes(shatter),[]);assert.deepEqual(h.quotes(fire),[]);
  h.item('w','hold','book');h.item('w','hold','onehand');assert.equal(h.w.io.snapshot().state.inventory.freeHand,false);
  assert(h.quotes(shatter).length);assert(h.quotes(fire).length);
  assert.deepEqual(h.quotes(h.claim('Magic Missile','spell-mastery','mastery',1)),[],'S-only still needs a free hand');
  assert.deepEqual(h.quotes(h.claim('Glyph of Warding','signature-spells','free',3)),[],'book does not replace costly consumed M');
  const slots=h.w.actor.slots.slice();h.castNow(shatter);h.castNow(fire);assert.deepEqual(h.w.actor.slots,slots);
  assert.equal(h.inventory.inspect('book').alive,true);h.item('w','stow','book');assert.deepEqual(h.quotes(shatter),[]);
  h.item('w','hold','book');h.item('w','give','book','friend');assert.deepEqual(h.quotes(shatter),[]);
  const other=h.friend.sourceInventory.find(g=>g.resource==='Fireball'&&g.basis==='signature-spells');
  assert.deepEqual(h.friend.io.enumerate({claim:{spell:'Fireball',grantId:other.grantId,route:'free',rank:3}},h.friend.io.snapshot()),[]);
  h.capture('current-high-grants-own-book-focus');
});
}
if(mode==='unbound'){
test('a legal acquired printing remains a Mastery study option when its casting effect/payment is unbound',()=>{
  const h=fixture(),uid='Borrowed Knowledge|SCC';
  const option=()=>h.w.wizardHigh.view().masteryCandidates.find(x=>x.uid===uid);
  assert(option());assert.equal(option().castingBound,false);assert(h.w.access().longBook.includes('Borrowed Knowledge'));
  const first=h.rest();h.w.wizardHigh.replaceMastery(first,uid,'Arcane Lock|XPHB');
  const second=h.rest();h.w.wizardHigh.replaceMastery(second,'Arcane Lock|XPHB',uid);
  assert(h.w.actor.prepared.has('Borrowed Knowledge'));assert(option().currentlySelected);
  assert.deepEqual(h.quotes(h.claim('Borrowed Knowledge','spell-mastery','mastery',2)),[]);
  assert([...h.party.gaps].some(x=>x.includes('Borrowed Knowledge')&&x.includes('unbound')));
  h.capture('source-acquired-is-not-native-effect-coverage');
});
}
process.on('exit',()=>{if(evidencePath)writeFileSync(evidencePath,JSON.stringify(traces,null,2)+'\n');});
