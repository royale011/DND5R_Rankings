// Cold, addressed source picks only. The arena is a regression fixture, not an adventure card.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir,mode]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openPartyBattle}=await load('party_battle'),{Actor,Day,Dice,observeDuring}=await load('native-battle');
const {RestAuthority}=await load('rest');
const {baseACRule}=await load('operation_rules');
const classes=['Wizard','Cleric','Warlock','Rogue'];
const pick=(cls,lv)=>`${cls}:${lv}:0:0:0:0`;
function members(lv){return classes.map(id=>({id,pick:pick(id,lv),zone:'hall',lastLongRestFinished:null,
  ...(lv===20 && id==='Cleric' && {interventionHistory:{remainingLongRests:1,evidence:'test:prior greater intervention'}}),
  inventory:custody()}));}
function custody(){
  let revision=0,powder=1;
  return {read:()=>({revision,canSpeak:true,freeHand:true,wearingArmor:false,usingShield:false}),readableBook:()=>true,
    allows:(spell,c)=>c.materials.every(m=>m.focusOrPouchAllowed || spell==='True Seeing' && m.consumed && powder===1),
    spend:(r,charge)=>{if(r.expectedRevision!==revision || r.spell!=='True Seeing' || powder!==1 || !charge())return false;
      powder--;revision++;return true;}};
}
const scene={zones:[{id:'hall',sourceRef:'test:bounded-open-hall'}],geometry:{sense:()=>[]}};
const arena={sourceRef:scene.zones[0].sourceRef,testRefs:['tests/adventure_party_battle_levels.mjs'],
  certify:({options,positions})=>options.reach===15 && positions.every(p=>p.at==='hall'),turnOffset:e=>e.ordinal===0?1:4};
const open=(members,opts={})=>openPartyBattle({members,seed:821,scene,...opts});
if(mode==='tampered'){
  assert.throws(()=>open(members(1)),/changed edition member: adventure\/battle-levels.json/);
  process.exit(0);
}
const mixed=members(1);mixed[3].pick=pick('Rogue',4);
assert.throws(()=>open(mixed),/mixed levels/);
const missing=members(1);missing[3].pick='Rogue:1:0:0:9:0';
assert.throws(()=>open(missing),/missing selection/);
const foreign=members(1);foreign[1].grants=[{spell:'Wish'}];
assert.throws(()=>open(foreign),/foreign grant/);
const noHistory=members(20);delete noHistory[1].interventionHistory;
assert.throws(()=>open(noHistory),/explicit intervention history/);

const slots=m=>m.actor.slots.slice();
function quote(m,spell,route,rank){
  const snap=m.io.snapshot();
  for(const g of m.sourceInventory.filter(g=>g.resource===spell && g.families?.includes(route))){
    const req={actorId:m.id,claim:{spell,route,rank,grantId:g.grantId}};
    const [q]=m.io.enumerate(req,snap);
    assert.deepEqual(m.io.snapshot(),snap,'enumeration does not spend or add an effect');
    if(q)return [req,{...q,expectedVersion:snap.version}];
  }
  return null;
}
function debit(m,q){assert.ok(q,'expected a legal actor-owned transaction');assert.equal(m.io.commit(...q),true);}
function checkpoints({session:s,party:p,day},refs){
  assert.ok(day instanceof Day && day.r instanceof Dice && p.rests instanceof RestAuthority);
  assert.equal(day.party.length,refs.length);assert.equal(p.rests.now(),s.now);
  assert.ok(Math.abs(day.hours*3600-s.now)<1e-7);
  for(const [i,m] of p.actors.entries()){
    const a=refs[i],state=s.view(m.id).observation.own.state;
    assert.ok(a instanceof Actor);assert.equal(day.party[i],a);assert.equal(m.actor,a);assert.equal(a.sccDay,day);
    assert.deepEqual(state.slots,a.slots);assert.equal(state.hp,a.hp);assert.equal(state.resources.channel,a.channel);
    assert.deepEqual(state.prepared,[...m.access().prepared].sort());assert.deepEqual(state.arcanum,[...a.arcanum].sort());
    assert.deepEqual(state.used,[...a.used].sort());assert.equal(state.di,a.di);
  }
}
const nativeAudit=s=>s.audit().filter(e=>e.type==='native-step');
function battle(h,names,operationId){
  const {session:s,day,party}=h,start=s.now,from=nativeAudit(s).length,at=day.at;
  const before=party.actors.map(m=>m.io.snapshot()),seed=[day.r.x,...day.rd.map(d=>d.x)];
  assert.equal(s.startNative({zone:'hall',names,options:{reach:15,rounds:2},arena,operationId}),true);
  assert.deepEqual([day.r.x,...day.rd.map(d=>d.x)],seed,'opening does not pre-roll');
  assert.throws(()=>party.rests.begin(party.actors[0].id,'short'),/occupied/);
  s.advanceTo(start);
  const steps=()=>nativeAudit(s).slice(from);
  for(const [i,m] of party.actors.entries())assert.deepEqual(steps()[0].before[m.id],before[i]);
  assert.notDeepEqual([day.r.x,...day.rd.map(d=>d.x)],seed,'initiative used the shared native RNGs');
  s.advanceTo(start+12);
  assert.deepEqual(s.assessment().executionFaults,[]);
  assert.equal(s.nativeActive,false);
  const events=steps();assert.ok(events.some(x=>x.boundary.kind==='turn'));
  assert.equal(day.at-at,events.at(-1).result.turns);
  return events;
}
function rest(h,ms,kind){
  const {session:s,party:{rests:r}}=h,start=s.now;
  const balances=ms.map(m=>m.io.snapshot());
  for(const m of ms)r.begin(m.id,kind);
  const time=kind==='short'?3600:28800;
  s.advanceTo(start+time-1);
  for(const [i,m] of ms.entries()){
    assert.equal(r.finish(m.id).status,'unfinished');
    const current=m.io.snapshot().state,previous=balances[i].state;
    // Actual rest changes the feature's context, not its pool/use history.
    // Preserve the full state comparison except these two documented view
    // fields, and explicitly require the resting context to be unavailable.
    if(current.magicalCunning){
      assert.equal(current.magicalCunning.available,false);
      assert(current.magicalCunning.contextGaps.some(reason=>reason.startsWith('Rite/rest activity compatibility')));
      const observed=structuredClone(current),initial=structuredClone(previous);
      for(const state of [observed,initial]){
        delete state.magicalCunning.available;delete state.magicalCunning.contextGaps;
      }
      assert.deepEqual(observed,initial,'all resources, use history and other state remain unchanged before rest completion');
    }else assert.deepEqual(current,previous);
  }
  s.advanceTo(start+time);
  for(const m of ms){const {event,status}=r.apply(r.finish(m.id).recovery);assert.equal(status,'applied');
    assert.equal(event.actorId,m.id);assert.equal(event.at,s.now);assert.equal(event.recoveryEvidence.method,'Actor.rest');}
}
let pactDebits=0;
for(const level of Array.from({length:20},(_,i)=>i+1)){
  const h=open(members(level)),{party,day,session:s,coverage,enrollment}=h;
  const [w,c,k,r]=party.actors,refs=day.party.slice();
  const full=party.actors.map(slots),prep=party.actors.map(m=>m.io.snapshot().state.prepared);
  assert.equal(day.lv,level);assert.equal(enrollment.level,level);assert.equal(coverage.rankEligible,false);assert.equal(coverage.complete,false);
  assert.equal(s.manifest().sourceSnapshot,party.sourceSnapshot);
  assert.deepEqual(party.actors.map(m=>m.io.snapshot().version),enrollment.versions);
  assert.ok(refs.every(a=>!a.con && !a.spent && !a.bodies.length && a.hp===a.p.hp));
  assert.equal(w.actor.p.ac,10+w.actor.p.stat[1]);assert.equal(w.io.snapshot().state.defense.rule,baseACRule.sourceId);
  assert.equal(w.io.snapshot().state.defense.effect,'not-cast');
  const has=(actorId,resource,atLevel)=>coverage.featureGaps.some(g=>g.actorId===actorId && g.resource===resource &&
    g.atLevel===atLevel && g.sourceRef.path.startsWith('5etools-src/data/class/') && g.sourceRef.sha256.length===64);
  assert.equal(has(r.id,'Cunning Action',2),level>=2);assert.equal(has(r.id,'Steady Aim',3),level>=3);
  assert.equal(has(r.id,'Improved Cunning Strike',11),level>=11);assert.equal(has(r.id,'Elusive',18),level>=18);
  assert.equal(has(c.id,'Divine Intervention',10),level>=10);assert.equal(has(c.id,'Greater Divine Intervention',20),level===20);
  assert.equal(has(k.id,'Magical Cunning',2),level>=2);assert.equal(has(k.id,'Mystic Arcanum',17),level>=17);
  assert.equal(has(w.id,'Spell Mastery',18),level>=18);assert.equal(has(w.id,'Signature Spells',20),level===20);
  assert.equal(has(k.id,'Eldritch Master',20),false,'the same source rite now binds this capacity upgrade');
  if(level===20){
    assert.equal(k.magicalCunning.view().masterRef.name,'Eldritch Master');
    assert.equal(k.magicalCunning.view().recoveryMaximum,4);
  }
  checkpoints(h,refs);
  assert.equal(c.actor.di,level>=10 && level<20);assert.equal(c.actor.greater,level===20);
  if(level===20){
    assert.equal(c.io.snapshot().state.diLongRests,1);assert.equal(quote(c,'Fireball','grand',3),null);
    const before=w.io.snapshot();
    assert.deepEqual(w.actor.can('Fireball'),['free',3]);
    assert.deepEqual(observeDuring([w],[],()=>w.actor.can('Fireball')),['slot',3]);
    assert.deepEqual(w.io.snapshot(),before,'fall back to a lawful candidate, not a debit');
  }
  const events=battle(h,level<=4?['Goblin','Goblin','Goblin']:['Orog','Orog']);
  const payments=events.flatMap(e=>e.payments).filter(p=>p.kind==='Actor.pay');
  assert.ok(payments.length,`native payment L${level}`);
  assert.ok(payments.every(p=>p.actorSource===party.actors.find(m=>m.id===p.actorId)?.selection));
  const hurt=party.actors.find(m=>m.actor.hp>0 && m.actor.hp<m.actor.p.hp);
  assert.ok(hurt,`real enemy damage L${level}`);
  const hp=hurt.actor.hp;s.advanceTo(s.now+9);assert.equal(hurt.actor.hp,hp,'scene waiting must not repair battle damage');
  checkpoints(h,refs);
  assert.deepEqual(party.actors.map(m=>m.io.snapshot().state.prepared),prep);

  // Shared IO exercises payment only. It must not conjure temp HP, truesight,
  // a summoned companion or a free use of an unselected/foreign spell.
  const warlock=slots(k),pactRank=full[2].findIndex(x=>x>0)+1;
  const pact=quote(k,'Armor of Agathys','slot',pactRank);
  if(pact){debit(k,pact);pactDebits++;}
  else assert.ok(!k.actor.bonus || k.actor.slotTurn || !warlock[pactRank-1], 'unexplained veto of Warlock own spell');
  assert.equal(slots(k)[pactRank-1],warlock[pactRank-1]-Number(!!pact));
  assert.equal(k.actor.temp,0);
  const arcanum=level>=11?quote(k,'True Seeing','arcanum',6):null;
  if(arcanum){const p=slots(k);debit(k,arcanum);assert.deepEqual(slots(k),p);assert.ok(k.actor.used.has('True Seeing'));}
  assert.equal(k.actor.arcanum.size,[11,13,15,17].filter(unlock=>level>=unlock).length);
  if(level>=11)assert.ok(arcanum);
  assert.equal(quote(k,'True Seeing','slot',6),null);
  const cSlots=slots(c);
  rest(h,level<5?[k,w]:[k],'short');assert.deepEqual(slots(k),full[2]);assert.deepEqual(slots(c),cSlots);
  assert.equal(k.actor.used.has('True Seeing'),level>=11,'short rest does not reset Mystic Arcanum');
  if(level<5){
    const [q]=s.quotes(w.id,{adapterId:'self-mage-armor'}),before=slots(w);
    s.start(q);s.advanceTo(s.now+6);before[q.cost.slotRank-1]--;
    assert.deepEqual(slots(w),before);assert.equal(w.actor.p.ac,13+w.actor.p.stat[1]);
  }
  if(level>=10 && level<20){
    assert.equal(observeDuring([c],[],()=>c.actor.can('Hallow')),null,'native dispatch cannot improvise DI effect');
    const di=quote(c,'Hallow','intervention',5);assert.ok(di);assert.equal(di[1].cost.duration,6);
    debit(c,di);assert.equal(c.actor.di,false);assert.deepEqual(slots(c),cSlots);
  }
  rest(h,[c,k],'long');assert.deepEqual(slots(c),full[1]);assert.deepEqual(slots(k),full[2]);
  assert.equal(c.actor.hp,c.actor.p.hp);assert.equal(k.actor.hp,k.actor.p.hp);
  assert.equal(k.actor.used.has('True Seeing'),false);
  assert.equal(c.actor.di,level>=10);
  if(level>=11){const high=level>=17?9:6,before=slots(c);
    debit(c,quote(c,level>=17?'Mass Heal':'Heal','slot',high));before[high-1]--;assert.deepEqual(slots(c),before);}
  if(level===20){assert.equal(c.io.snapshot().state.diLongRests,0);assert.ok(quote(c,'Fireball','grand',3));}
  assert.deepEqual(party.actors.map(m=>m.io.snapshot().state.prepared),prep);checkpoints(h,refs);
  if(level===4){battle(h,['Goblin','Goblin']);checkpoints(h,refs);}
  console.log(`L${level}: native turns, continued HP and source payments/rests; rankEligible=false`);
}
assert.ok(pactDebits>0,'at least one real Pact Magic payment must be observed');

// Scenes can enroll independent actors of the same pick (including the 1D
// four-Rogue shape). Own-turn work spends the main action, not a rogue bonus.
for(const level of [1,20]){
  const group=members(level).map(m=>({...m,pick:pick('Rogue',level),interventionHistory:undefined}));
  const operator=group[3].id;
  // At L20 use the highest attainable Investigation DC. The actual dice
  // will fail before the native one-use Stroke of Luck fallback, no stat mocks.
  const sample=open(group),m=sample.party.actors[3],dc=level===20?20+m.actor.p.mod.Investigation:13;
  const bindings=[{kind:'study-ciphers',id:'cipher',actorId:operator,zone:'hall',arena,
    sourceRef:'test:visible-cipher',testRefs:['tests/adventure_party_battle_levels.mjs'],certify:()=>true,ciphers:[{id:'plate',dc}]}];
  const h=open(group,{operations:bindings}),refs=h.day.party.slice();
  const events=battle(h,['Orog'],'cipher');const worked=events.find(e=>e.operation?.targetId==='plate');
  assert.equal(worked?.operation.actorId,operator);assert.equal(worked.operation.channel,'main');
  assert.ok(worked.after[operator].state.bonus,'Study must not spend the bonus action');
  const a=refs[3];
  if(level===20){
    assert.equal(worked.operation.status,'deciphered');assert.ok(a.used.has('luck'));
    rest(h,[h.party.actors[3]],'short');assert.equal(a.used.has('luck'),false);
  }
  checkpoints(h,refs);
}
