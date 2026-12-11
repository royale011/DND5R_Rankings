import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const [dir,traceFile]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{Actor,Dice},{createCastingInventory},{AdventureSession},info,{bindAutomaticDrops}]=await Promise.all(
  ['party_source','native','casting_inventory','session_core','information','custody_events'].map(load));
const ref='fixture:source-custody-boundary',choices={cantrips:['Guidance|XPHB','Light|XPHB','Mending|XPHB'],rituals:['Find Familiar|XPHB','Detect Magic|XPHB']},traces=[];
function setup({shield=false,unknownShield=false,heldLetter=true}={}){
  let session,party;const clock=()=>session?.now??0,dice=new Dice(99),locate=id=>session?.position(id).at??'camp';
  const inventory=createCastingInventory({clock,locate,withinReach:({actorId,at})=>locate(actorId)===at,
    accepts:id=>{const m=party?.actors.find(m=>m.id===id);return !!m&&m.actor.hp>0&&!m.actor.dead&&!m.actor.special?.incapacitated;},
    actors:['t','w'].map(id=>({id,hands:2,canSpeak:true,wearingArmor:false,sourceRef:ref+'#declared-standard-body'})),
    items:[{id:'letter',kind:'plain',holder:'t',held:heldLetter&&!shield,sourceRef:ref+'#owned-letter'},
      ...(shield?[{id:'shield',kind:'plain',uid:'Shield|XPHB',shield:true,holder:'t',held:true,sourceRef:ref+'#declared-shield'}]:[])]});
  party=openParty({clock,dice,members:[{id:'t',pick:'Warlock:1:0:0:0:0',inventory:inventory.forActor('t'),lastLongRestFinished:null},
    {id:'w',pick:'Wizard:1:0:0:0:0',inventory:inventory.forActor('w'),lastLongRestFinished:null}],
    createInformationState:info.createInformationState,bindInformation:state=>info.createInformationResolver({state,adapters:{now:clock}})});
  const t=party.actors[0],w=party.actors[1],meta={edition:party.edition,sourceRef:ref,testRefs:['tests/adventure_custody_events.mjs']};
  const move={...meta,id:'move',propose:()=>[],precheck:()=>({channel:'movement',duration:6,payment:null}),begin:()=>({ok:true}),
    resolve:ctx=>({ok:true,effects:[{kind:'transfer',mode:'teleport',from:locate(ctx.actorId),to:ctx.attempt.to,ids:[ctx.actorId],capacity:1,loads:[{id:ctx.actorId,units:1}]}]})};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'camp'})),
    zones:['camp','hall'].map(id=>({id,sourceRef:ref+'#explicit-test-zones'})),adapters:[move,...inventory.adapters({...meta,timing:()=>({channel:'main',duration:6})})],
    knowledgeView:()=>[],geometry:{sense:()=>[]}});inventory.bindSession(session);
  const cfg={condition:'inactive',size:'M',exceptions:'none',zeroHp:'unconscious',unknownShield,looseShield:false,unknownRetention:false,omit:false,foreignActor:false,foreignSession:false,stale:false};
  const unconsciousState=c=>({actor:cfg.foreignActor?w.actor:c.actor,session:cfg.foreignSession?{}:c.session,
    at:c.at-(cfg.stale?1:0),status:cfg.condition,sourceRef:ref+'#trusted-current-condition-state'});
  const physicalState=c=>({actor:c.actor,session:c.session,at:c.at,sourceRef:ref+'#current-body-and-equipment',size:cfg.size,hands:c.hands,
    holdingModel:'separate-items',dropExceptions:cfg.exceptions,zeroHpResponse:cfg.zeroHp,zeroHpSourceRef:ref+'#reviewed-standard-zero-hp',
    deathGrip:'releases-loose-items',held:(cfg.omit?c.held.slice(1):c.held).map(x=>({id:x.id,
      mode:x.shield?(cfg.unknownShield?'unknown':cfg.looseShield?'loose':'equipped-shield'):'loose',
      ...(x.shield?{shieldEquipped:!cfg.looseShield,retention:cfg.unknownRetention?'unknown':'secured-without-grip'}:{}),sourceRef:ref+'#actual-held-classification:'+x.id}))});
  const drop=bindAutomaticDrops({inventory:inventory.forActor('t'),actor:t.actor,session,catalog:party.catalog,physicalState,unconsciousState});
  const act=(id,adapterId,fields={})=>{const q=session.quotes(id,{adapterId,...fields})[0];assert(q);session.start(q);session.advanceTo(clock()+q.duration);};
  const book=()=>{party.rests.begin('t','short');session.advanceTo(clock()+3600);const e=party.rests.apply(party.rests.finish('t').recovery).event;return t.tome.conjure(e,choices).bookId;};
  const query=()=>{const g=t.sourceInventory.find(g=>g.resource==='Light'&&g.basis==='pact-tome');assert(g);return t.io.enumerate({claim:{spell:'Light',grantId:g.grantId,route:'cantrip'}},t.io.snapshot());};
  const snapshot=()=>JSON.stringify({actor:t.io.snapshot(),history:inventory.history(),items:['letter','shield',t.tome.view().book?.id].filter(Boolean).map(id=>inventory.inspect(id)),now:clock()});
  const capture=(label,result)=>traces.push({label,result,at:clock(),actor:t.io.snapshot(),book:t.tome.view(),inventory:inventory.history(),assessment:session.assessment()});
  return {party,t,w,inventory,session,dice,cfg,physicalState,unconsciousState,drop,act,book,query,snapshot,capture};
}

test('real 0HP drop uses the same Actor/Session zone, not an unavailable self-drop action',()=>{
  const h=setup(),book=h.book();h.act('t','move',{to:'hall'});assert(h.t.actor instanceof Actor);
  h.t.actor.hit(h.t.actor.hp,h.dice,true);assert.equal(h.t.actor.hp,0);assert.equal(h.t.actor.dead,false);
  assert.throws(()=>h.session.quotes('t',{adapterId:'inventory:drop',itemId:book}),/incapacitated/);
  const beforeSlots=h.t.actor.slots.slice(),result=h.drop.apply();assert.equal(result.status,'dropped');
  assert.deepEqual(new Set(result.ids),new Set(['letter',book]));assert.equal(result.zone,'hall');
  for(const id of result.ids){assert.equal(h.inventory.inspect(id).holder,null);assert.equal(h.inventory.inspect(id).zone,'hall');assert.equal(h.inventory.inspect(id).held,false);}
  assert.equal(h.inventory.inspect(book).alive,true);assert.equal(h.t.tome.view().book.onPerson,false);
  assert.deepEqual(h.t.actor.slots,beforeSlots);const history=h.inventory.history();assert.deepEqual(h.drop.apply().ids,[]);assert.deepEqual(h.inventory.history(),history);
  h.capture('real-zero-hp-current-zone',result);
});

test('positive-HP ordinary Incapacitated does not drop; current sourced Unconscious does, and the lost Tome grant stays withdrawn after waking',()=>{
  const h=setup({heldLetter:false}),book=h.book(),hp=h.t.actor.hp;
  h.t.actor.special.incapacitated=true;let before=h.snapshot();assert.equal(h.drop.apply().status,'unchanged');assert.equal(h.snapshot(),before);
  h.cfg.condition='active';const result=h.drop.apply();assert.deepEqual(result.ids,[book]);assert.equal(h.t.actor.hp,hp);
  // Explicit source-condition boundary, not a completed Sleep spell: the
  // inventory never creates/clears Unconscious, Prone or native incapacity.
  h.cfg.condition='inactive';h.t.actor.special.incapacitated=false;assert.deepEqual(h.query(),[]);
  h.act('t','inventory:take',{itemId:book});assert(h.query().length);assert.equal(h.t.tome.view().book.id,book);
  h.capture('source-unconscious-and-real-retake',result);
});

test('actual death ends the creator Tome first; no vanished book is dropped or recreated',()=>{
  const h=setup(),book=h.book();h.t.actor.hit(h.t.actor.hp+h.t.actor.p.hp+1,h.dice,true);
  assert.equal(h.t.actor.dead,true);assert.equal(h.inventory.inspect(book).alive,false);assert.equal(h.t.tome.view().book,null);
  const result=h.drop.apply();assert.deepEqual(result.ids,['letter']);assert.equal(h.inventory.inspect(book).zone,null);
  assert(!h.inventory.history().some(e=>e.kind==='drop'&&e.itemId===book));h.capture('real-death-before-custody-loss',result);
});

test('an unknown shield or incomplete held collection makes the entire drop atomic; equipped shield is not freely doffed',()=>{
  const h=setup({shield:true,unknownShield:true}),book=h.book(),ac=h.t.actor.p.ac;
  h.t.actor.hit(h.t.actor.hp,h.dice,true);let before=h.snapshot();assert.equal(h.drop.apply().status,'gap');assert.equal(h.snapshot(),before);
  assert.equal(h.inventory.inspect(book).holder,'t');assert.equal(h.inventory.inspect('shield').holder,'t');
  h.cfg.unknownShield=false;h.cfg.omit=true;before=h.snapshot();assert.equal(h.drop.apply().status,'gap');assert.equal(h.snapshot(),before);
  h.cfg.omit=false;h.cfg.unknownRetention=true;before=h.snapshot();assert.equal(h.drop.apply().status,'gap');assert.equal(h.snapshot(),before);
  h.cfg.unknownRetention=false;const result=h.drop.apply();assert.deepEqual(result.ids,[book]);assert.deepEqual(result.retainedIds,['shield']);
  assert.equal(h.inventory.inspect('shield').held,true);assert.equal(h.inventory.inspect('shield').holder,'t');assert.equal(h.t.actor.p.ac,ac);
  h.capture('equipped-shield-retained-atomically',result);
});

test('a separately certified loose, unequipped shield may drop without pretending a don/doff or AC operation',()=>{
  const h=setup({shield:true}),ac=h.t.actor.p.ac;h.cfg.looseShield=true;h.cfg.condition='active';h.t.actor.special.incapacitated=true;
  const result=h.drop.apply();assert.deepEqual(result.ids,['shield']);assert.equal(h.inventory.inspect('shield').holder,null);
  assert.equal(h.t.actor.p.ac,ac);assert.equal(h.inventory.forActor('t').armorHistory().donCount,0);h.capture('declared-loose-shield-only',result);
});

test('unknown form, exception or unsynchronized life refuses before any object change',()=>{
  for(const change of [h=>h.cfg.size='unknown',h=>h.cfg.exceptions='unknown',h=>h.cfg.zeroHp='unknown',h=>h.t.actor.exhaust=6,h=>h.t.actor.p.hp=0]){
    const h=setup();h.t.actor.hit(h.t.actor.hp,h.dice,true);change(h);const before=h.snapshot();
    assert.equal(h.drop.apply().status,'gap');assert.equal(h.snapshot(),before);
  }
});

test('independently sourced Unconscious needs no redundant inference from the zero-HP response',()=>{
  const h=setup();h.t.actor.hit(h.t.actor.hp,h.dice,true);h.cfg.zeroHp='unknown';h.cfg.condition='active';
  const result=h.drop.apply();assert.equal(result.status,'dropped');assert.equal(result.cause,'source-unconscious');assert.deepEqual(result.ids,['letter']);
});

test('copied/foreign/stale condition evidence and player certification flags do not authorize drops',()=>{
  for(const key of ['foreignActor','foreignSession','stale']){
    const h=setup();h.cfg.condition='active';h.cfg[key]=true;const before=h.snapshot();assert.equal(h.drop.apply().status,'gap');assert.equal(h.snapshot(),before);
  }
  const h=setup();const before=h.snapshot();assert.throws(()=>h.drop.apply({unconscious:true,certified:true}),/no player declaration/);assert.equal(h.snapshot(),before);
  assert.throws(()=>bindAutomaticDrops({inventory:{...h.inventory.forActor('t')},actor:h.t.actor,session:h.session,catalog:h.party.catalog,
    physicalState:h.physicalState,unconsciousState:h.unconsciousState}),/actual inventory/);
  assert.throws(()=>bindAutomaticDrops({inventory:h.inventory.forActor('t'),actor:h.w.actor,session:h.session,catalog:h.party.catalog,
    physicalState:h.physicalState,unconsciousState:h.unconsciousState}),/actual inventory/);
  assert.throws(()=>bindAutomaticDrops({inventory:h.inventory.forActor('t'),actor:h.t.actor,session:{},catalog:h.party.catalog,
    physicalState:h.physicalState,unconsciousState:h.unconsciousState}),/same bound Session/);
});
process.on('exit',()=>{if(traceFile)writeFileSync(traceFile,JSON.stringify(traces,null,2)+'\n');});
