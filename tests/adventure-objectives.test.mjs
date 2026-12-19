import test from 'node:test';
import assert from 'node:assert/strict';
import {AdventureSession} from '../strength/adventure/session.mjs';
import {evaluateObjectives} from '../strength/adventure/objectives.mjs';
import {cardContracts, cardContract, seagrowContract} from '../strength/adventure/current_contracts.mjs';

import {cardContract as archived} from '../strength/adventure/card_contracts.mjs';

test('the new gift condition preserves all other cards and every original weight',()=>{
  for (const id of Object.keys(cardContracts)) {
    for (const l of id==='4E'?[17,18,19,20]:[0]) {
      const current=cardContract(id,l), previous=archived(id,l);
      if (id!=='1B') {
        assert.deepEqual(current,previous);
        continue;
      }
      assert.deepEqual(current.parts.slice(0,2),previous.parts.slice(0,2));
      assert.equal(current.parts[2].id,previous.parts[2].id);
      assert.deepEqual(current.parts[2].weight,previous.parts[2].weight);
      assert.notDeepEqual(current.parts[2].test,previous.parts[2].test);
      assert.deepEqual(seagrowContract({midnight:true}),previous);
    }
  }
});

// Synthetic authority fixtures: the declaration can select a reviewed adapter,
// never its effects, clock, actor, result, or payment. Each actor has one IO.
const src='fixture:reviewed-mechanism', read=(subject,field,value)=>({kind:'observed',subject,field,value});
const move=(from,to,...ids)=>({kind:'transfer',mode:'teleport',from,to,ids,loads:ids.map(id=>({id,units:1})),capacity:ids.length});
const give=(entityId,at,fromHolder,toHolder)=>({kind:'custody',entityId,at,fromHolder,toHolder});
const person=id=>({id,kind:'passenger',zone:'start'}), item=id=>({id,kind:'item',zone:'start'});
const world=(at,...effects)=>({at,effects});
const act=(at,actor,...effects)=>({at,actor,effects});
function scene({actors=['hero'],npcs=[],states={},entities=[],zones=[],groups={},times={},steps=[],end=90,finish=true}={}) {
  let s; const commits=[];
  const rows=[...actors,...npcs].map(id=>{
    let rev=0; const spent=new Set();
    return {id,role:npcs.includes(id)?'npc':'party',zone:'start',identity:id,io:{
      snapshot:()=>({version:rev,state:states[id]??{hp:8,dead:false}}),
      enumerate:({claim})=>[{path:claim,cost:1}],
      commit({claim},{path,actionId,expectedVersion}){
        const turn=Math.floor(s.now/6);
        if(expectedVersion!==rev || path!==claim || (claim==='ritual-own-turn' && spent.has(turn))) return false;
        spent.add(turn); rev++; commits.push({id,actionId,claim,turn});return true;
      }
    }};
  });
  const adapters=steps.map((step,i)=>{
    const effects=step.effects??[], reply=()=>({ok:true,effects,information:step.information??[]});
    return {id:'step'+i,sourceRef:src,testRefs:['tests/adventure-objectives.test.mjs'],edition:'synthetic',
      observes:step.observes??effects.filter(o=>o.kind==='observed').map(o=>o.field),world:reply,propose:()=>[],
      precheck:o=>{assert.equal(o.actorId,step.actor);return {channel:step.channel??'main',duration:step.duration??0,
        payment:step.claim?{timing:'completion',claim:step.claim}:null};},begin:()=>({ok:true}),resolve:reply};
  });
  s=new AdventureSession({actors:rows,adapters,entities,zones:['start',...zones].map(id=>({id,sourceRef:src})),
    verification:{sourceRef:src,times,groups},sourceSnapshot:'fixture',deadline:{at:end,sourceRef:src},knowledgeView:()=>[],geometry:{sense:()=>[]}});
  for(const [i,step] of steps.entries()){
    s.advanceTo(step.at);
    if(step.actor){const [ticket]=s.quotes(step.actor,{adapterId:'step'+i,...step.declaration});s.start(ticket);}
    else s.schedule({at:step.at,adapterId:'step'+i,sourceRef:src});
    s.advanceTo(step.at);
  }
  if(finish)s.advanceTo(end);
  return {s,commits};
}
const run=(id,opts,level)=>evaluateObjectives(scene(opts).s,cardContract(id,level));
const row=(r,id)=>{const p=r.parts.find(p=>p.id===id);assert.ok(p,id);return p;};
function check(r,id,want){const p=row(r,id);assert.deepEqual(p.reasons,[],id+': '+p.reasons.join('; '));assert.equal(p.value,want,id);}

test('twenty actual cards, level-specific 4E only; weighted parts are inspectable immutable data',()=>{
  assert.deepEqual(Object.keys(cardContracts),[1,2,3,4].flatMap(i=>Array.from('ABCDE',s=>i+s)));
  for(const id of Object.keys(cardContracts)) for(const level of id==='4E'?[17,18,19,20]:[0]){
    const c=cardContract(id,level); assert.match(c.sourceRef,/cards\.md:L\d+/);assert.ok(c.reviewRef.includes('task-review.md'));assert.ok(c.counterconditions);
    assert.deepEqual(c,JSON.parse(JSON.stringify(c)));assert.ok(Object.isFrozen(c.parts));
    assert.ok(Math.abs(c.parts.reduce((n,p)=>n+p.weight[0]/p.weight[1],0)-100)<1e-8);
  }
  assert.throws(()=>cardContract('4E'),/level/);
});
test('1A: first cart cannot stand for second; guide must arrive alive (not necessarily conscious)',()=>{
  const opts={npcs:['guide'],entities:['cart1','cart2'].map(item),zones:['past-junction','village'],steps:[world(1,read('cart1','cargo','intact'),read('cart2','cargo','intact'),move('start','past-junction','cart1'))]};
  const r=run('1A',opts);check(r,'cargo',.5);check(r,'guide',false);
  opts.steps.push(act(2,'hero',move('start','village','hero','guide')));
  for(const [dead,expected] of [[false,true],[true,false]])check(run('1A',{...opts,states:{guide:{hp:0,incapacitated:true,dead}}}),'guide',expected);
  const unknown=run('1A',{...opts,states:{guide:{hp:8}}});assert.equal(unknown.value,null);assert.match(row(unknown,'guide').reasons.join(),/unknown dead state/);
});
test('1B: actual clearance, not a prescribed action count; separate access and actual gift, with midnight pressure only',()=>{
  const opts={actors:['worker','guard'],entities:[person('myconid'),{id:'supplies',kind:'item',holder:'myconid'}],zones:['vent'],times:{'supply-window':10},
    steps:[world(0,read('vent','obstruction','blocked'),read('cave','air','foul')),
      world(1,move('start','vent','worker'),read('vent','approach','safe')),act(2,'worker',read('vent','obstruction','debris-removed')),
      act(3,'guard',read('vent','obstruction','debris-removed'),read('cave','air','clear'))]};
  const r=run('1B',opts);check(r,'vent-access',true);check(r,'smoke',false);check(r,'supplies',false);
  opts.steps.push(act(4,'worker',read('vent','obstruction','cleared'),read('cave','air','clear')),
    world(5,give('supplies','start','myconid','guard')));assert.equal(run('1B',opts).value,1);
  // Authority fixtures represent already executed, source-qualified mechanisms.
  // A one-action remote solution earns clearance, not unperformed vent arrival.
  const remote={...opts,steps:[act(1,'guard',read('vent','approach','unsafe'),read('vent','obstruction','cleared'),read('cave','air','clear'))]};
  check(run('1B',remote),'smoke',true);check(run('1B',remote),'vent-access',false);check(run('1B',remote),'supplies',false);
  remote.steps.push(world(2,read('vent','obstruction','blocked'),read('cave','air','foul')));
  check(run('1B',remote),'smoke',false);
  const pressure=seagrowContract({midnight:true});
  assert.deepEqual(pressure.parts.map(p=>p.weight),cardContract('1B').parts.map(p=>p.weight));
  assert.throws(()=>seagrowContract({midnight:1}),/invalid/);
  for(const when of [9,10,11]){
    const award=world(when,give('supplies','start','myconid','guard'));
    const s=scene({...opts,steps:opts.steps.slice(0,-1).concat(award)}).s;
    const main=evaluateObjectives(s,cardContract('1B'));
    const stress=evaluateObjectives(s,pressure);
    check(main,'supplies',true);check(stress,'supplies',when<10);
    assert.equal(main.value,1);assert.equal(stress.value,when<10?1:.675);
  }
  // Neither waking, party possession via a third party, nor a promise is a gift.
  const noGift={...opts,entities:opts.entities.concat(person('visitor')),
    steps:[...opts.steps.slice(0,-1),world(11,read('myconid','consciousness','awake')),
      world(12,give('supplies','start','myconid','visitor')),world(13,give('supplies','start','visitor','guard'))]};
  check(run('1B',noGift),'supplies',false);
  const native={...opts,entities:[person('Sinensa'),person('Tarak'),{id:'supplies',kind:'item',holder:'Sinensa'}],
    times:{},steps:[...opts.steps.slice(0,-1),world(11,give('supplies','start','Sinensa','guard'))]};
  const atGift=evaluateObjectives(scene(native).s,seagrowContract({native:true}));
  check(atGift,'supplies',true);assert.equal(atGift.value,1);
  native.steps.push(world(15,give('supplies','start','guard','Tarak')));
  const after=evaluateObjectives(scene(native).s,seagrowContract({native:true}));
  assert.equal(after.value,1);assert.equal(row(after,'supplies').witness,row(atGift,'supplies').witness);
});
test('1C: recipient custody before midnight, detention independent of being inside or outside',()=>{
  const opts={actors:['carrier','slow'],entities:[item('egg'),person('receiver')],zones:['outside'],times:{midnight:6},steps:[world(0,
    give('egg','start',null,'carrier'),read('egg','shell','unhatched-intact'),read('carrier','detention','free'),read('slow','detention','free')),
    world(2,{...move('start','outside','carrier','receiver'),capacity:3,loads:['egg','carrier','receiver'].map(id=>({id,units:1}))}),world(6,give('egg','outside','carrier','receiver'))]};
  const r=run('1C',opts);check(r,'handoff',false);check(r,'escape',true); // slow is still inside, and free
  opts.steps[2].at=5;opts.steps.push(world(6,move('start','outside','slow'),read('slow','detention','detained')));
  const outside=run('1C',opts);check(outside,'handoff',true);check(outside,'escape',false);
});
test('1D: untransported second batch gets no credit; lawful rear-route rescue after front breach does count',()=>{
  const opts={entities:['batch1','batch2'].map(person),zones:['rear','shelter'],steps:[world(0,read('temple-door','breach','intact')),world(2,move('start','shelter','batch1')),
    world(3,read('temple-door','breach','broken')),world(4,read('garrison','deployment','departed'),read('garrison','received','appeal'))]};
  const r=run('1D',opts);check(r,'villagers',.5);check(r,'appeal',false);
  opts.steps.push(world(5,move('start','rear','batch2')),world(6,move('rear','shelter','batch2')));check(run('1D',opts),'villagers',1);
});
test('1E: all entered but the rearguard is still inside when retreat closes',()=>{
  const r=run('1E',{actors:['a','b','c'],zones:['fort','outside'],steps:[world(0,read('entrance','access','party-width'),move('start','fort','a','b','c')),
    world(2,read('retreat','passage','protected'),move('fort','outside','a','b')),world(3,read('retreat','passage','blocked'))]});
  check(r,'entrance',true);check(r,'retreat',false);
});
test('2A: retained is not a sticky receipt; recovery before horizon counts; independent evacuees and recipient',()=>{
  const opts={entities:[item('relic'),person('evac1'),person('evac2')],zones:['dig','recovered','shelter'],steps:[world(0,read('relic','control','town'),move('start','dig','relic')),
    world(5,move('dig','start','relic'),read('relic','control','raider'),move('start','shelter','evac1'),read('city-defense','received','unrelated'))]};
  const r=run('2A',opts);check(r,'relic',false);check(r,'evacuations',.5);check(r,'approach',false);
  opts.steps.push(world(7,read('relic','control','town'),move('start','recovered','relic')));check(run('2A',opts),'relic',true);
});
test('2B: permanent shutdown cannot repair a missed lane window',()=>{
  const ids=[1,2,3];const r=run('2B',{entities:ids.map(i=>person('residents'+i)),zones:ids.map(i=>'past-lane'+i),times:Object.fromEntries(ids.map(i=>['lane'+i+'-window',i*3])),
    steps:[world(4,read('town-controller','mode','permanent-control'),...ids.flatMap(i=>[read('lane'+i,'hazard','safe'),move('start','past-lane'+i,'residents'+i)]))]});
  check(r,'lanes',2/3);check(r,'control',true);
});
test('2C: two receipts need qualified evidence; the source fog does not erase a written record',()=>{
  const opts={entities:[person('hearing'),item('record1'),item('record2')],zones:['hearing'],steps:[
    world(0,read('hearing','testimony','none'),...[1,2].flatMap(i=>[read('record'+i,'provenance','verifiable-history'+i),read('record'+i,'medium','durable-record')])),
    world(6,give('record1','start',null,'hearing'),give('record2','start',null,'hearing'),read('public-record','history','corrected'),read('spirit','response','refused'))]};
  check(run('2C',opts),'witnesses',1);check(run('2C',opts),'correction',false);
  opts.steps.splice(1,0,world(5,read('record2','medium','unverified-recollection')));
  check(run('2C',opts),'witnesses',.5);
});
test('2C: qualified retained/restored testimony counts only after the mechanism certifies an accepted receipt',()=>{
  const opts={npcs:['witness1','witness2'],entities:[person('hearing'),item('record1'),item('record2')],zones:['hearing'],steps:[
    world(0,read('hearing','testimony','none'),read('public-record','history','uncorrected'),read('spirit','response','waiting'),
      ...[1,2].flatMap(i=>[read('record'+i,'provenance','verifiable-history'+i),read('record'+i,'medium',i===1?'verified-testimony':'forgotten')])),
    world(1,move('start','hearing','witness1','hearing')),
    act(2,'witness1',read('hearing','testimony','verifiable-history1')),
    act(3,'witness2',read('witness2','speech','forgotten-no-report'))]};
  check(run('2C',opts),'witnesses',.5);
  opts.steps.push(world(4,read('record2','medium','verified-testimony')),
    act(5,'witness2',read('witness2','speech','out-of-range-no-receipt')));
  check(run('2C',opts),'witnesses',.5);
  opts.steps.push(world(6,move('start','hearing','witness2')),act(7,'witness2',read('hearing','testimony','verifiable-history2')));
  check(run('2C',opts),'witnesses',1);
  // These are objective semantics only. Real source-effect/knowledge handlers
  // must prove which testimony is retained/restored and verify its provenance.
});
function testimonyCase(channel='exclusive'){
  return {npcs:['witness1','witness2'],entities:[person('hearing'),item('record1'),item('record2')],zones:['hearing','annex'],steps:[
    world(0,read('hearing','testimony','none'),read('public-record','history','uncorrected'),read('spirit','response','waiting'),
      ...[1,2].flatMap(i=>[read('record'+i,'provenance','verifiable-history'+i),read('record'+i,'medium','verified-testimony')])),
    world(1,move('start','hearing','witness1','witness2','hearing')),
    {...act(2,'witness1',read('hearing','testimony','verifiable-history1')),channel,duration:6},
    {...act(9,'witness2',read('hearing','testimony','verifiable-history2')),channel,duration:6}]};
}
test('2C: identical accepted testimony may use a main or an exclusive occupied interval',()=>{
  for(const channel of ['main','exclusive'])check(run('2C',testimonyCase(channel)),'witnesses',1);
});
test('2C: qualified remote receipt and a moved authorized recipient are not fixed to the hearing zone',()=>{
  // This fixture certifies a bounded legal remote receipt; it does not implement
  // Sending or waive any real mechanism's time, range, language or word limits.
  const opts=testimonyCase();
  opts.steps[1]=world(1,move('start','hearing','hearing'));
  opts.steps.splice(3,0,world(4,move('hearing','annex','hearing')),
    world(8,move('start','annex','witness2')));
  const {s}=scene(opts);
  assert.equal(s.position('witness1').at,'start');assert.equal(s.position('hearing').at,'annex');
  check(evaluateObjectives(s,cardContract('2C')),'witnesses',1);
  // A genuine receipt by someone else is not a receipt by the authorized target.
  const wrong=structuredClone(opts);wrong.entities.push(person('other-recipient'));
  wrong.steps[2].effects=[read('other-recipient','testimony','verifiable-history1')];
  check(run('2C',wrong),'witnesses',.5);
});
test('2C: utterances, declarations, interrupted work and invalid provenance cannot manufacture receipts',()=>{
  const opts=testimonyCase(),forged=read('hearing','testimony','verifiable-history1');
  opts.steps=opts.steps.slice(0,3);opts.steps[2]={...opts.steps[2],effects:[read('witness1','speech','spoken')],
    declaration:{effects:[forged],received:true},information:[{...forged,sourceRef:src}]};
  check(run('2C',opts),'witnesses',0);
  const interrupted=testimonyCase();interrupted.steps=interrupted.steps.slice(0,3);interrupted.end=7;
  const {s}=scene(interrupted);assert.ok(s.audit().some(e=>e.type==='interruption'&&e.adapterId==='step2'));
  check(evaluateObjectives(s,cardContract('2C')),'witnesses',0); // the six-second report has not finished
  for(const change of [read('record1','medium','forgotten'),read('record1','provenance','unverified-history')]){
    const unqualified=testimonyCase();unqualified.steps.splice(2,0,world(2,change));
    check(run('2C',unqualified),'witnesses',.5);
  }
});
test('2D: three different rescues under one collapse; carrying both gems to town is not joint installation',()=>{
  const victims=['pinned','unconscious','kitchen'],gems=['B6-gem','B13-gem'];const opts={entities:[...victims.map(person),...gems.map(item)],zones:['fire-safe','vane'],times:{collapse:3,nightfall:20},
    steps:[world(1,...victims.map(id=>read(id,'vitality','alive')),move('start','fire-safe',...victims.slice(0,2))),world(3,move('start','fire-safe','kitchen')),
      world(5,move('start','vane',...gems),read(gems[0],'mount','installed'),read(gems[1],'mount','loose'))]};
  const r=run('2D',opts);check(r,'rescues',2/3);check(r,'vane',false);
  opts.steps.push(world(6,read(gems[0],'mount','removed')),world(7,read(gems[1],'mount','installed')));check(run('2D',opts),'vane',false);
});
test('2E: lost access at end despite two disabled nodes and earlier route handover',()=>{
  const r=run('2E',{steps:[world(1,read('node1','power','disabled'),read('node2','power','disabled'),read('follow-up','received','usable-route'),read('passage','access','reusable')),
    world(5,read('passage','access','sealed'))]});check(r,'nodes',1);check(r,'follow-up',false);
});
// Locator fixtures certify already executed mechanisms, not source acquisition
// or a newly implemented Sending/guide/transport effect. One evidence ID keeps
// the reliable content and the actual recipient's accepted receipt together.
const locatorIds=['opening-map','raid-map','floor-map','orders','rift-map','copied-route','guide'];
const locatorReading=(id,target,evidence)=>[read(id,'locator-target',target),read(id,'locator-evidence',evidence)];
const locatorReceipt=(id,recipient='locator-recipient',status='accepted-usable-location')=>[
  read(recipient,'accepted-locator-source',id),read(recipient,'locator-receipt',status)];
function locatorCase(){
  return {entities:[...locatorIds.filter(id=>id!=='guide').map(item),person('guide'),person('locator-recipient')],
    zones:['base','annex'],groups:{'locator-evidence':locatorIds},
    times:{'force1-last-intercept':6,'force2-last-intercept':9},steps:[
      world(0,read('force1','march','departed'),read('force2','march','departed'),
        ...locatorReceipt('none','locator-recipient','none'),
        ...locatorIds.flatMap(id=>locatorReading(id,'unknown','unverified'))),
      world(2,read('force1','march','halted')),world(8,read('force2','march','halted'))]};
}
test('3A: unchanged departure deadlines and 90/10; acquisition or arrival is not accepted delivery',()=>{
  const contract=cardContract('3A');assert.deepEqual(contract.parts.map(p=>p.weight),[[90,1],[10,1]]);
  assert.equal(contract.criteriaRevision.nextStronghold,'frost-rift');assert.equal(contract.criteriaRevision.executionBound,false);
  const opts=locatorCase();opts.steps[2].at=10;
  opts.steps.push(world(11,...locatorReading('rift-map','frost-rift','reliable-location'),give('rift-map','start',null,'hero')));
  let r=run('3A',opts);check(r,'stopped',.5);check(r,'locator',false);
  opts.steps.push(world(12,{...move('start','base','hero'),capacity:2,loads:['hero','rift-map'].map(id=>({id,units:1}))}));
  check(run('3A',opts),'locator',false);
  // Exact deadline is still too late, as it was before the locator amendment.
  const late=locatorCase();late.steps[2].at=9;check(run('3A',late),'stopped',.5);
});
test('3A: a reliable map alone or another reliable locating record actually received is sufficient',()=>{
  for(const id of ['rift-map','copied-route']){
    const opts=locatorCase();opts.steps.push(world(10,...locatorReading(id,'frost-rift','reliable-location'),give(id,'start',null,'hero')),
      world(11,{...move('start','base','hero','locator-recipient'),capacity:3,loads:['hero','locator-recipient',id].map(x=>({id:x,units:1}))}),
      act(12,'hero',give(id,'base','hero','locator-recipient'),...locatorReceipt(id)));
    const {s}=scene(opts);assert.equal(s.position(id).holder,'locator-recipient');
    check(evaluateObjectives(s,cardContract('3A')),'locator',true);
    // Merely handing it over unreadable or without accepting usable location
    // does not meet this goal; no arbitrary extra action count is imposed.
    const unusable=structuredClone(opts);unusable.steps.at(-1).effects.at(-1).value='unreadable';
    check(run('3A',unusable),'locator',false);
  }
});
test('3A: the other three printed maps and ordinary raid orders do not locate the next stronghold',()=>{
  for(const [id,target] of [['opening-map','steading'],['raid-map','regional-raids'],['floor-map','steading-floor'],['orders','next-raid']]){
    const opts=locatorCase();opts.steps.push(world(10,...locatorReading(id,target,'reliable-location'),...locatorReceipt(id)));
    check(run('3A',opts),'locator',false);
  }
  const nameOnly=locatorCase();nameOnly.steps.push(world(10,...locatorReading('orders','frost-rift','name-only'),...locatorReceipt('orders')));
  check(run('3A',nameOnly),'locator',false);
});
test('3A: a guide must really know and actually convey usable location; arrival or self-report is insufficient',()=>{
  const opts=locatorCase();opts.steps.push(world(10,move('start','base','guide','locator-recipient'),
    ...locatorReading('guide','frost-rift','self-report')));
  check(run('3A',opts),'locator',false);
  opts.steps.push(world(11,...locatorReceipt('guide')));check(run('3A',opts),'locator',false);
  opts.steps.push(world(12,...locatorReading('guide','frost-rift','reliable-location')));
  check(run('3A',opts),'locator',false); // later knowledge cannot repair the earlier receipt
  opts.steps.push(act(13,'hero',...locatorReceipt('guide')));check(run('3A',opts),'locator',true);
  // A reviewed interview adapter may have the party ask and certify the
  // knowledgeable guide's reply. This is not free speech for an unable guide.
});
test('3A: accepted remote delivery and a moved recipient need no sender arrival or fixed action channel',()=>{
  for(const channel of ['main','exclusive']){
    const opts=locatorCase();opts.steps.push(world(10,...locatorReading('copied-route','frost-rift','reliable-location'),
      move('start','annex','locator-recipient')),
      {...act(11,'hero',...locatorReceipt('copied-route')),channel,duration:6});
    const {s}=scene(opts);assert.equal(s.position('hero').at,'start');assert.equal(s.position('locator-recipient').at,'annex');
    check(evaluateObjectives(s,cardContract('3A')),'locator',true);
    const wrong=structuredClone(opts);wrong.entities.push(person('other-recipient'));
    wrong.steps.at(-1).effects=locatorReceipt('copied-route','other-recipient');
    check(run('3A',wrong),'locator',false);
  }
});
test('3A: reliable evidence elsewhere cannot qualify another instance or an earlier/later partial receipt',()=>{
  const opts=locatorCase();opts.steps.push(world(10,...locatorReading('rift-map','frost-rift','reliable-location'),...locatorReceipt('orders')));
  check(run('3A',opts),'locator',false);
  opts.steps.push(world(11,read('locator-recipient','accepted-locator-source','rift-map')));
  check(run('3A',opts),'locator',false);
  opts.steps.push(world(12,read('locator-recipient','locator-receipt','accepted-usable-location')));
  check(run('3A',opts),'locator',false);
  opts.steps.push(world(13,...locatorReceipt('rift-map')));check(run('3A',opts),'locator',true);
});
test('3A: blocked, rejected, absent, interrupted or declared-only delivery gives no receipt',()=>{
  for(const status of ['blocked','rejected','recipient-absent']){
    const opts=locatorCase();opts.steps.push(world(10,...locatorReading('rift-map','frost-rift','reliable-location')),
      act(11,'hero',...locatorReceipt('rift-map','locator-recipient',status)));
    check(run('3A',opts),'locator',false);
  }
  const opts=locatorCase();opts.steps.push(world(10,...locatorReading('rift-map','frost-rift','reliable-location')),
    {...act(11,'hero',read('hero','speech','spoken')),declaration:{received:true,effects:locatorReceipt('rift-map')},
      information:locatorReceipt('rift-map').map(r=>({...r,sourceRef:src}))});
  check(run('3A',opts),'locator',false);
  const interrupted=locatorCase();interrupted.end=16;
  interrupted.steps.push(world(10,...locatorReading('rift-map','frost-rift','reliable-location')),
    {...act(11,'hero',...locatorReceipt('rift-map')),duration:6,channel:'exclusive'});
  const {s}=scene(interrupted);assert.ok(s.audit().some(e=>e.type==='interruption'));
  check(evaluateObjectives(s,cardContract('3A')),'locator',false);
});
test('3A: changed evidence before delivery is rechecked; missing mechanism evidence is a gap',()=>{
  const opts=locatorCase();opts.steps.push(world(10,...locatorReading('rift-map','frost-rift','reliable-location')),
    world(11,read('rift-map','locator-evidence','unusable')),act(12,'hero',...locatorReceipt('rift-map')));
  check(run('3A',opts),'locator',false);
  opts.steps[0].effects=opts.steps[0].effects.filter(r=>r.subject!=='guide');
  const gap=row(run('3A',opts),'locator');assert.equal(gap.value,null);assert.match(gap.reasons.join(),/no reading: guide/);
});
test('3B: stock without shipment, suppression without extraction, renewed spread despite a promise',()=>{
  const r=run('3B',{entities:[...['medicine','provisions'].map(item),person('investigators')],zones:['front','out-of-contact'],times:{'medicine-window':10,'provisions-window':12,'next-day':20,'recurrence-check':40},
    steps:[world(2,read('source-guard','threat','safely-suppressed'),read('source','reservoir','severed')),world(20,read('region','spread','ceased')),world(40,read('source','recurrence','returned'))]});
  check(r,'guardian',true);check(r,'extraction',false);check(r,'supply',false);check(r,'regional-source',false);
});
test('3C: claims in information and declaration do not operate the fleet; separate ship windows',()=>{
  const r=run('3C',{times:{'ship1-window':5,'ship2-window':10},steps:[world(0,read('allied-transit','passage','closed'),read('transport1','voyage','departed')),
    {...act(5,'hero'),declaration:{success:true,effects:[read('allied-transit','passage','opened-for-party')]},information:[{...read('allied-transit','passage','opened-for-party'),sourceRef:src}]},world(6,read('transport2','voyage','intercepted'))]});
  check(r,'route',false);check(r,'ships',.5);
});
// Fixed actual identities. Initial entry readings certify these entities'
// declared danger-side snapshot; they are not player actions or extra checks.
const breachRoster=Object.freeze(['first','middle1','middle2','last']);
const dangerEntry=id=>read(id,'evacuation','entered-danger');
function breachFixture({steps=[],initialZone='danger-side',extra=[]}={}){
  const entities=[...breachRoster,...extra].map(id=>({id,kind:'passenger',zone:initialZone}));
  return {entities,zones:['danger-side','home-side','other-safe'],groups:{'danger-team':[...breachRoster]},times:{'ritual-origin':0},end:4000,
    steps:[world(0,read('rift','passage','opened'),read('opener','ritual','completed-under-protection'),read('investigation','identified','erosion-source'),
      ...breachRoster.map(id=>read(id,'evacuation',entities.find(x=>x.id===id).zone==='danger-side'?'entered-danger':'not-entered'))),...steps]};
}
const breachHome=()=>breachRoster.map((id,i)=>world([7,9,11,17][i],move('danger-side','home-side',id)));
const breachEarly=()=>[world(6,read('rift','passage','sealed')),...breachHome()];
// A genuine source-qualified reopening after an assumed elapsed 1h cooldown
// and before this fixture's deadline. This does not grant such a real window,
// reset resources, or execute a Hammock/alternate-return mechanism.
const breachReopen=()=>world(3600,read('rift','passage','opened'));
const breachReenter=()=>world(3601,move('home-side','danger-side','last'),dangerEntry('last'));
const breachBack=()=>world(3607,move('danger-side','home-side','last'));
const breachClose=at=>world(at,read('rift','passage','sealed'));
test('3D: criteria revision keeps the original weights and declares the source boundary',()=>{
  const c=cardContract('3D');assert.equal(c.criteriaRevision.id,'3D-member-danger-entry-v1');assert.equal(c.criteriaRevision.executionBound,false);
  assert.deepEqual(c.parts.map(p=>p.weight),[[55,2],[55,2],[45,2],[45,2]]);
  assert.match(c.criteriaRevision.preservedTiming,/Three-round/);assert.match(c.criteriaRevision.preservedTiming,/later real round/);
  assert.equal(c.criteriaRevision.goalMapping.main,'travel-passage-closure-after-safe-extraction');
  assert.equal(c.criteriaRevision.goalMapping.regionalCure,'P2-variant-only');
  assert.match(c.criteriaRevision.goalMapping.sourceDistinction,/does not restore the Sleeping Stone/);
});
test('3D: require actual opening, every initial dangerous-side member and later-round closure',()=>{
  const opts=breachFixture({steps:[world(6,read('rift','passage','opened'),read('opener','ritual','completed-under-protection')),
    ...breachHome(),breachClose(18)]});
  opts.steps[0].effects=opts.steps[0].effects.map(x=>x.subject==='rift'?read('rift','passage','interrupted'):
    x.subject==='opener'?read('opener','ritual','incomplete'):x);
  check(run('3D',{...opts,steps:opts.steps.slice(0,1)}),'opener',false);
  check(run('3D',{...opts,steps:opts.steps.filter(x=>x.at!==17)}),'extraction',false);
  const r=run('3D',opts);check(r,'opener',true);check(r,'extraction',true);check(r,'seal',true);
});
test('3D: lawful alternate return after an early closure gives extraction, not a retroactive safe closure',()=>{
  const r=run('3D',breachFixture({steps:breachEarly()}));check(r,'extraction',true);check(r,'seal',false);
});
test('3D: early closure can be repaired by actual lawful return, reopening and a later real closure',()=>{
  const r=run('3D',breachFixture({steps:[...breachEarly(),breachReopen(),breachClose(3606)]}));
  check(r,'extraction',true);check(r,'seal',true);
});
test('3D: a fixed member actually re-entering and not returning still blocks extraction and safe closure',()=>{
  const r=run('3D',breachFixture({steps:[...breachEarly(),breachReopen(),breachReenter(),breachClose(3606)]}));
  check(r,'extraction',false);check(r,'seal',false);
});
test('3D: a re-entrant returned in the closing round has not satisfied the next-round condition',()=>{
  const r=run('3D',breachFixture({steps:[...breachEarly(),breachReopen(),breachReenter(),breachBack(),breachClose(3608)]}));
  check(r,'extraction',true);check(r,'seal',false);
});
test('3D: only the real re-entrant must return again; safe companions need no repeated dangerous trip',()=>{
  const r=run('3D',breachFixture({steps:[...breachEarly(),breachReopen(),breachReenter(),breachBack(),breachClose(3612)]}));
  check(r,'extraction',true);check(r,'seal',true);
});
test('3D: reopening without any new entrant preserves the completed evacuation',()=>{
  const r=run('3D',breachFixture({steps:[...breachHome(),breachClose(18),breachReopen(),breachClose(3606)]}));
  check(r,'extraction',true);check(r,'seal',true);
});
test('3D: current extraction becomes false on later independent re-entry; an already valid closure stays closed',()=>{
  const r=run('3D',breachFixture({steps:[...breachHome(),breachClose(18),world(20,move('home-side','danger-side','last'),dangerEntry('last'))]}));
  check(r,'extraction',false);check(r,'seal',true);
});
test('3D: a returned alias cannot replace the original missing member in the fixed roster',()=>{
  const r=run('3D',breachFixture({extra:['last-alias'],steps:[world(7,move('danger-side','home-side','first','middle1','middle2','last-alias')),breachClose(18)]}));
  check(r,'extraction',false);check(r,'seal',false);
});
test('3D: visiting home before ever entering danger is not an evacuation',()=>{
  const r=run('3D',breachFixture({initialZone:'other-safe',steps:[world(7,move('other-safe','home-side',...breachRoster)),breachClose(18)]}));
  check(r,'extraction',false);check(r,'seal',false);
});
test('3D: declarations and messages cannot forge entry or a real closed-portal receipt',()=>{
  const claimedEntries=breachRoster.map(dangerEntry);
  const entry=breachFixture({initialZone:'other-safe',steps:[{...act(1,'hero'),declaration:{success:true,effects:claimedEntries},
    information:claimedEntries.map(x=>({...x,sourceRef:src}))},world(7,move('other-safe','home-side',...breachRoster)),breachClose(18)]});
  check(run('3D',entry),'extraction',false);
  const closed=read('rift','passage','sealed'),closure=breachFixture({steps:[...breachHome(),{...act(18,'hero'),
    declaration:{success:true,effects:[closed]},information:[{...closed,sourceRef:src}]}]});
  const r=run('3D',closure);check(r,'extraction',true);check(r,'seal',false);
});
function ritual(rounds,{omitOther=false,worldChant=false}={}){
  const npcs=Array.from({length:5},(_,i)=>'npc'+i),steps=[world(0,read('summoning','site','intact'))];
  for(const [r,count] of rounds.entries()){
    for(const id of npcs.slice(0,count))steps.push(worldChant?world(r*6,read(id,'ritual-action','chant')):
      {...act(r*6,id,read(id,'ritual-action','chant')),claim:'ritual-own-turn'});
    if(!omitOther)for(const id of npcs.slice(count))steps.push({...act(r*6,id,read(id,'ritual-action','other-action')),claim:'own-turn-elsewhere'});
    steps.push(world(r*6+5,read('summoning','initiative','round-ended')));
  }
  return scene({npcs,steps,groups:{officiants:npcs,prisoners:['prisoner']},times:{'temple-entry':0,assault:0},entities:[person('prisoner')],zones:['safe'],end:rounds.length*6});
}
test('3E: own-turn payments by five distinct NPCs per effective round, two interruptions reset, restart can still finish',()=>{
  const ten=Array(10).fill(5),value=s=>row(evaluateObjectives(s,cardContract('3E')),'stop').value;
  const {s,commits}=ritual(ten);assert.equal(commits.length,50);assert.equal(new Set(commits.map(c=>c.id)).size,5);assert.equal(value(s),false);
  assert.equal(value(ritual([5,5,4,4,...ten.slice(1)]).s),true);assert.equal(value(ritual([5,5,4,4,...ten]).s),false);
  assert.equal(value(ritual(Array(10).fill(4)).s),true);assert.equal(value(ritual([4],{omitOther:true}).s),null);
  assert.equal(value(ritual([5],{worldChant:true}).s),null);
});
test('4A: dead dragon despite freed bonds/dead guards; ally item obtained without onward handoff',()=>{
  const opts={npcs:['dragon','next-executor'],states:{dragon:{hp:0,dead:true}},entities:[{id:'quest-item',kind:'item',holder:'dragon'}],
    steps:[world(1,read('dragon','bonds','unbound'),read('chamber','hostile-threat','removed'),give('quest-item','start','dragon','hero'))]};
  const r=run('4A',opts);check(r,'dragon',false);check(r,'threat',true);check(r,'quest-item',false);
  opts.states={};opts.steps.push(act(2,'hero',give('quest-item','start','hero','next-executor')));check(run('4A',opts),'quest-item',true);
});
test('4B: impersonating issuer, promises and expired ceasefire do not prove next-day performance',()=>{
  const ids=['trade-authority','hostage-authority'];const opts={npcs:ids,times:{'trade-window':5,'hostage-window':9,'next-day':50},steps:[act(1,'hero',read('hero','trade-authorization','not-authorized'),read('trade-road','access','agreed-scope')),
    act(2,ids[1],read('hostage','custody','released'),read(ids[1],'orders','ceasefire-in-force')),act(3,ids[0],read(ids[0],'orders','ceasefire-in-force')),
    world(45,read(ids[1],'orders','expired')),world(50,read('protected-area','inspection','safe-agreed-scope'))]};
  const r=run('4B',opts);check(r,'trade',false);check(r,'hostage',true);check(r,'truce',false);
  opts.steps.splice(4,0,act(49,'hero',read(ids[1],'orders','ceasefire-in-force')));check(run('4B',opts),'truce',false);
  opts.steps[4].actor=ids[1];check(run('4B',opts),'truce',true);
});
function delegatedCase({tradeIssuer='trade-authority',hostageIssuer='hostage-authority',
  tradeGrantee='trade-deputy',hostageGrantee='hostage-guard',tradePerformer='trade-deputy',hostagePerformer='hostage-guard',
  tradePermission='trade-authorization',hostagePermission='hostage-authorization',scope='agreed-scope-in-force',
  tradeResult='agreed-scope',hostageResult='released',updates=[],times={}}={}){
  const npcs=['trade-authority','hostage-authority','trade-deputy','hostage-guard','other-helper'];
  return {npcs,times:{'trade-window':30,'hostage-window':40,'next-day':50,...times},end:60,steps:[
    world(0,...['hero',...npcs].flatMap(id=>['trade-authorization','hostage-authorization'].map(field=>read(id,field,'not-authorized')))),
    act(1,'trade-authority',read('trade-authority','orders','ceasefire-in-force')),
    act(2,'hostage-authority',read('hostage-authority','orders','ceasefire-in-force')),
    act(3,tradeIssuer,read(tradeGrantee,tradePermission,scope)),act(4,hostageIssuer,read(hostageGrantee,hostagePermission,scope)),
    {...act(6,tradePerformer,read('trade-road','access',tradeResult)),duration:6,channel:'exclusive'},
    {...act(13,hostagePerformer,read('hostage','custody',hostageResult)),duration:6,channel:'exclusive'},
    world(50,read('protected-area','inspection','safe-agreed-scope')),...updates].sort((a,b)=>a.at-b.at)};
}
test('4B: direct rescue, faction release and authorized delegate release earn the same 25%',()=>{
  const c=cardContract('4B');assert.deepEqual(c.parts.map(p=>[p.id,p.weight]),[['trade',[25,1]],['hostage',[25,1]],['truce',[50,1]]]);
  assert.equal(c.criteriaRevision.confirmedOn,'2026-12-11');assert.equal(c.criteriaRevision.executionBound,false);
  for(const hostagePerformer of ['hero','hostage-authority','hostage-guard']){
    const opts=delegatedCase({hostagePerformer,tradeResult:'closed'});
    // The fixture certifies actual release, not how a PC infiltrates or extracts.
    // Even a safe next-day inspection does not prove either faction kept a truce.
    for(const step of opts.steps.filter(s=>[1,2].includes(s.at)))step.effects[0].value='promised';
    if(hostagePerformer==='hero')opts.steps=opts.steps.filter(s=>s.at!==4);
    const r=run('4B',opts);check(r,'trade',false);check(r,'hostage',true);check(r,'truce',false);
    assert.equal(r.value,.25);
  }
});
test('4B: actual trade authority and currently authorized trade delegate receive equal credit',()=>{
  for(const opts of [delegatedCase(),delegatedCase({tradePerformer:'trade-authority',hostagePerformer:'hostage-authority'})]){
    const r=run('4B',opts);check(r,'trade',true);check(r,'hostage',true);check(r,'truce',true);
  }
});
test('4B: trade grants bind issuer, performer, task, scope and validity; hostage release is independent',()=>{
  const invalid=[
    {tradeIssuer:'hero',hostageIssuer:'hero'},
    {tradeGrantee:'other-helper',hostageGrantee:'other-helper'},
    {tradePermission:'hostage-authorization',hostagePermission:'trade-authorization'},
    {scope:'partial-scope-in-force'},
    ...['expired','revoked'].map(value=>({updates:[world(10,read('trade-deputy','trade-authorization',value)),
      world(17,read('hostage-guard','hostage-authorization',value))]})),
    {updates:[world(9,read('trade-deputy','trade-authorization','expired')),
      act(10,'hero',read('trade-deputy','trade-authorization','agreed-scope-in-force')),
      world(16,read('hostage-guard','hostage-authorization','expired')),
      act(17,'hero',read('hostage-guard','hostage-authorization','agreed-scope-in-force'))]}
  ];
  for(const opts of invalid){const r=run('4B',delegatedCase(opts));check(r,'trade',false);check(r,'hostage',true);check(r,'truce',true);}
});
test('4B: permission alone, partial fulfillment and missed windows are not actual agreed results',()=>{
  for(const opts of [
    {tradeResult:'promised',hostageResult:'promised'},
    {tradeResult:'partial-scope',hostageResult:'partly-released'},
    {times:{'trade-window':12,'hostage-window':19}}
  ]){const r=run('4B',delegatedCase(opts));check(r,'trade',false);check(r,'hostage',false);check(r,'truce',true);}
});
test('4B: declarations, ordinary information and undelivered messages cannot certify release',()=>{
  const claimed=read('hostage','custody','released');
  for(const claim of [
    {declaration:{success:true,effects:[claimed]}},
    {information:[{...claimed,sourceRef:src}]},
    {effects:[read('messenger','delivery','not-received')]},
    {effects:[read('illusion','custody','released')]}
  ]){
    const opts=delegatedCase({hostagePerformer:'hero',hostageResult:'detained'});
    opts.steps[0].effects.push(read('hostage','custody','detained'));
    const step=opts.steps.find(s=>s.at===13);step.effects=[];Object.assign(step,claim);
    const r=run('4B',opts);check(r,'hostage',false);assert.equal(r.value,.75);
  }
});
test('4B: arriving and unlocking the cell without ending custody do not earn release credit',()=>{
  const opts=delegatedCase({hostagePerformer:'hero',hostageResult:'detained'});
  opts.zones=['cell'];opts.steps[0].effects.push(read('hostage','custody','detained'));
  opts.steps.splice(5,0,act(5,'hero',move('start','cell','hero')));
  check(run('4B',opts),'hostage',false);
  opts.steps.find(s=>s.at===13).effects.push(read('cell-lock','mechanism','unlocked'));
  check(run('4B',opts),'hostage',false);
});
test('4B: direct rescue must finish strictly before the same hostage window',()=>{
  for(const [cutoff,expected] of [[20,true],[19,false],[18,false]]){
    const opts=delegatedCase({hostagePerformer:'hero',times:{'hostage-window':cutoff}});
    const {s}=scene(opts);
    assert.ok(s.audit().some(e=>e.type==='completion' && e.actorId==='hero' && e.at===19 &&
      e.effects.some(o=>o.subject==='hostage' && o.field==='custody' && o.value==='released')));
    check(evaluateObjectives(s,cardContract('4B')),'hostage',expected);
  }
});
test('4B: declaration or information cannot forge trade authorization; missing trade authority remains unproven',()=>{
  const opts=delegatedCase();
  for(const step of opts.steps.filter(s=>[3,4].includes(s.at))){
    step.declaration={effects:step.effects,authorized:true};step.information=step.effects.map(e=>({...e,sourceRef:src}));step.effects=[];
  }
  const denied=run('4B',opts);check(denied,'trade',false);check(denied,'hostage',true);
  // No read proving trade permission or its absence is an implementation gap,
  // not a fabricated denial or an awarded delegation.
  opts.steps[0].effects=[];const unknown=run('4B',opts);
  assert.equal(row(unknown,'trade').value,null);check(unknown,'hostage',true);
  assert.equal(unknown.scorable,false);assert.equal(unknown.value,null);
});
test('4C: 1,000 separate main-column identities: no credit for nominal capacity, waiting at intake, or repeat arrival',()=>{
  const ids=Array.from({length:1000},(_,i)=>'p'+i);
  const opts={entities:[...ids,'vanguard','rearguard'].map(person),groups:{'main-column':ids},zones:['reception','safe-destination','intake'],times:{'evacuation-start':0},end:86401,
    steps:[world(1,move('start','intake',ids[0],ids[1]),move('start','safe-destination','vanguard'),read('vanguard','transit','safe'),read('rearguard','transit','waiting')),
      world(2,move('intake','reception',ids[0])),world(3,move('reception','intake',ids[0])),world(4,move('intake','reception',ids[0])),world(86400,move('intake','reception',ids[1]))]};
  const r=run('4C',opts);check(r,'guards',.5);check(r,'main',.001);
  // A later return out of the receiving area does not remain an evacuation.
  check(run('4C',{...opts,steps:[...opts.steps,world(86400,move('reception','intake',ids[0]))]}),'main',0);
  opts.groups={'main-column':['vanguard',...ids.slice(1)]};assert.equal(row(run('4C',opts),'main').value,null);
});
test('4D: ordinary golem still blocks last actor, mage woke in 11c even though workshop lost its caster',()=>{
  const r=run('4D',{actors:['scout','rear'],zones:['retreat-safe'],times:{'withdrawal-end':30},steps:[world(2,read('room13','golem','no-spellcasting-golem'),move('start','retreat-safe','scout'),read('mage-11c','freedom','prevented')),
    world(28,read('mage-11c','freedom','awake-free')),world(30,move('start','retreat-safe','rear'))]});
  check(r,'workshop',true);check(r,'retreat',false);check(r,'mage',false);
});
test('4E levels 17–19: agreement is not acquisition; skip overlook; finding Kas alone does not supply location or reseal Miska',()=>{
  check(run('4E',{entities:[item('fragment7')],zones:['Avernus'],steps:[world(1,move('start','Avernus','hero'),read('unicorn','transport-custody','bound'))]},17),'fragment',false);
  check(run('4E',{zones:['Outlook','Carapace-Ridge'],steps:[world(1,read('artifact','custody','stolen-by-Kas')),world(2,move('start','Carapace-Ridge','hero'))]},18),'pursuit',false);
  const r=run('4E',{steps:[world(1,read('Kas','contact','located'),read('Kas','condition','banishable'),read('party','knowledge','unknown-location'),read('Miska','binding','loose'))]},19);
  check(r,'location',false);check(r,'Miska',false);
});
test('4E20: three distinct paid dismantlings are progress only; different toucher and payer allowed, HP and item checked before use',()=>{
  const cave='Cave-of-Shattered-Reflection',planes=[1,2,3].map(i=>'demiplane'+i), opts={actors:['payer','toucher'],npcs:['Vecna'],states:{Vecna:{hp:50,dead:false}},zones:[...planes,cave],entities:[{kind:'item',id:'chime',holder:'payer'},item('rod')],steps:[]};
  for(const [i,z] of planes.entries())opts.steps.push(world(i*2,{...move(planes[i-1]??'start',z,'payer','toucher'),capacity:3,loads:['payer','toucher','chime'].map(id=>({id,units:1}))}),
    {...act(i*2+1,'payer',read('secret'+(i+1),'contact','toucher'),read(z,'structure','dismantled')),claim:'eligible-slot'});
  opts.steps.push(world(7,{...move(planes[2],cave,'payer'),capacity:2,loads:['payer','chime'].map(id=>({id,units:1}))},move('start',cave,'Vecna'),read('cave-expedition','dawn','no-dawn-since-entry'),read('Vecna','visibility','obscured'),read('Vecna','plane','present')));
  let r=run('4E',opts,20);check(r,'banishment',false);assert.deepEqual(r.progress.map(p=>p.value),[true,true,true]);assert.equal(r.value,0);
  opts.steps.push({...act(9,'payer',read('Vecna','visibility','clearly-seen-by-acting-holder'),read('Vecna','plane','banished')),claim:'chime-use'});
  check(run('4E',opts,20),'banishment',true);check(run('4E',{...opts,states:{Vecna:{hp:51,dead:false}}},20),'banishment',false);
  delete opts.steps[3].claim;check(run('4E',opts,20),'banishment',false);
});
test('same-time exclusive deadline wins, execution defects invalidate even already witnessed results',()=>{
  const opts={entities:[item('egg'),person('receiver')],zones:['outside'],times:{midnight:10},end:10,steps:[world(0,read('egg','shell','unhatched-intact'),read('hero','detention','free')),
    {...act(9,'hero',give('egg','start',null,'receiver')),duration:1}]};
  check(run('1C',opts),'handoff',false);
  opts.steps[1].duration=0;opts.steps.push({...world(9,read('hero','detention','free')),observes:[]});const r=run('1C',opts);
  assert.equal(r.value,null);assert.equal(r.status,'fault');assert.ok(r.parts.every(p=>p.value===null));assert.equal(r.executionFaults.length,1);
});
test('unknown binding, empty run, incomplete horizon, forbidden opcode: never silently score as failure',()=>{
  const c=cardContract('1C');for(const opts of [{},{steps:[world(1)],finish:false},{steps:[world(1)]}]){
    const r=evaluateObjectives(scene(opts).s,c);assert.equal(r.value,null);assert.equal(r.status,'incomplete');assert.ok(r.parts.every(p=>p.reasons.length));
  }
  const s=scene({steps:[world(1,read('hero','detention','free'))]}).s;
  const r=evaluateObjectives(s,c,{missing:[{part:'escape',sourceRef:src,reason:'capture transition not implemented'}]});
  assert.equal(row(r,'escape').value,null);assert.match(row(r,'escape').reasons.join(),/capture transition/);
  assert.throws(()=>evaluateObjectives(s,{...c,parts:[{id:'x',weight:[100,1],test:['javascript','return true']}] }),/unsupported objective operator/);
  assert.throws(()=>scene({groups:{fake:['hero','hero']}}),/roster/);
});

test('active 3D requires the real opening inside the window, irrespective of three screens', async()=>{
  const active=(await import('../strength/adventure/breach_contract.mjs')).cardContract('3D');
  const old=cardContract('3D');
  assert.equal(active.criteriaRevision.supersedes,old.criteriaRevision.id);
  assert.deepEqual(active.parts.slice(1),old.parts.slice(1));
  assert.deepEqual(active.parts.map(p=>p.weight),old.parts.map(p=>p.weight));
  for(const [at,opened,protectedRite,credit] of [
    [6,true,true,false],[30,true,false,true],[48,true,false,true],[49,true,true,false],
    [30,false,true,false],[30,false,false,false]
  ]){
    const steps=[world(0,read('rift','passage','folded-unused'),read('opener','ritual','not-started')),
      world(at,read('rift','passage',opened?'opened':'closed'),
        read('opener','ritual',protectedRite?'completed-under-protection':'not-started'))];
    const opts={...breachFixture({steps:[]}),times:{'ritual-origin':12,'opening-cutoff':49},steps};
    check(evaluateObjectives(scene(opts).s,active),'opener',credit);
  }
});
