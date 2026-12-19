import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const load=name=>import(pathToFileURL(`${process.argv[2]}/adventure/${name}.mjs`));
const {openMaverickPreparation:open,proposePreparation}=await load('maverick_rest');
const {AdventureSession}=await load('session');
const {createInformationResolver}=await load('information');
const {Actor}=await load('native');
const {createCastingInventory,bindCastingIO}=await load('casting_inventory');
const HOUR=3600, sourceRef='fixture:preparation-bulletin';
const testRefs=['tests/adventure_maverick_rest.mjs'];

// Made-up bulletin and room, not an adventure from the book or a personal sample.
// What is visible, intelligible, and held is mediated by the real services.
function exercise({pick='10:0:0',value='Bless',privateId='sealed-a',held=true}={}) {
  const id='preparer', scout='reader', members=new Map();
  let session, sight=true, speech=true, result;
  const clock=()=>session?.now??0;
  const inventory=createCastingInventory({actors:[id,scout].map(id=>({id,hands:2,canSpeak:true,sourceRef})),
    items:[{id:'tool-kit',kind:'plain',uid:"Tinker's Tools|XPHB",holder:id,held,sourceRef}],
    clock,locate:()=> 'room',withinReach:()=>true,accepts:()=>true});
  for (const actorId of [id,scout]) {
    const x=open({pick,actorId,clock,seed:579,lastLongRestFinished:null,inventory:inventory.forActor(actorId)});
    assert(x.actor instanceof Actor);
    bindCastingIO(inventory.forActor(actorId),x.actor,x.io);
    members.set(actorId,x);
  }
  const a=members.get(id), b=members.get(scout);
  const info=createInformationResolver({opportunities:[{id:'look',label:'Read the bulletin',method:'observe'},
    {id:'say',label:'Relay it',method:'report',targets:[id]}],adapters:{now:clock,
    quote:({actor})=>({ok:!members.get(actor).io.snapshot().state.incapacitated,token:members.get(actor).io.snapshot().version}),
    pay:({request,token,reservation})=>({ok:request.actor===reservation.actorId && token===members.get(request.actor).io.snapshot().version,costs:[]}),
    geometry:({op,actor,recipient})=>op==='speech'?
      {ok:session.position(actor).at===session.position(recipient).at,scope:'room'}:
      {ok:sight && actor===scout && session.position(actor).at==='room',scope:privateId,senses:['sight']},
    perceive:({scope})=>({observations:scope!==privateId?[]:[
      {sense:'sight',subject:id,predicate:'identity',value:true},
      {sense:'sight',subject:'bulletin',predicate:'requestedPreparation',value}]}),
    communication:({actor})=>({ok:speech && inventory.forActor(actor).read().canSpeak}),
  }});
  const pending=new Map();
  const adapter={id:'information',edition:a.edition,sourceRef,testRefs,propose:()=>[],
    precheck(o){
      assert(!members.get(o.actorId).rest.state().active);
      return {channel:'main',duration:6,payment:null,onInterrupt:true};
    },begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){
      if (ctx.phase==='begin') {
        const {opportunity,args}=ctx.attempt;
        const p=info.prepare({actor:ctx.actorId,opportunity,args}); assert.equal(p.status,'pending',JSON.stringify(p));
        assert(info.charge(p.handle,{actorId:ctx.actorId,actionId:ctx.actionId}));
        pending.set(ctx.actionId,p.handle);
      } else {
        const handle=pending.get(ctx.actionId);
        result=info.finish(handle,{status:ctx.phase==='interrupt'?'interrupted':'completed'});
        pending.delete(ctx.actionId);
      }
    }};
  session=new AdventureSession({sourceSnapshot:a.edition,zones:[{id:'room',sourceRef}],geometry:{sense:()=>[]},
    knowledgeView:actor=>info.projectDecision(actor).facts,
    actors:[...members].map(([id,m])=>({id,identity:m.identity,zone:'room',io:m.io})),
    adapters:[adapter,...inventory.adapters({edition:a.edition,sourceRef,testRefs,timing:()=>({channel:'main',duration:6})})]});
  inventory.bindSession(session);
  function perform(d,{actor=scout,interrupt=false}={}) {
    const [q]=session.quotes(actor,d); assert(q,JSON.stringify(d));
    const due=clock()+q.duration;
    session.start(q);
    if (interrupt) {
      session.advanceTo(clock()+1);
      assert(session.interrupt(actor,'fixture stops the report',sourceRef));
    }
    session.advanceTo(due);
    assert.deepEqual(session.assessment().executionFaults,[]);
    return result;
  }
  function rest(m,kind){
    m.rest.begin(kind); session.advanceTo(clock()+(kind==='short'?1:8)*HOUR);
    const applied=m.rest.finish(); assert.equal(applied.status,'applied');
    assert.equal(applied.event.recoveryEvidence.method,'Actor.rest');
    return applied.event;
  }
  const state=()=>a.io.snapshot().state;
  const plan=event=>proposePreparation({facts:info.projectDecision(id).facts,base:state().base,bonus:state().bonus,options:a.options(event)});
  const look=()=>perform({adapterId:'information',opportunity:'look',args:{}});
  const say=(interrupt=false)=>perform({adapterId:'information',opportunity:'say',args:{to:id,
    factIds:info.projectDecision(scout).facts.filter(f=>f.predicate==='requestedPreparation').map(f=>f.id)}},{interrupt});
  return {a,b,state,info,clock,session,rest,plan,look,say,perform,id,scout,hide:()=>{sight=false;},mute:()=>{speech=false;},
    unmute:()=>{speech=true;}};
}

// No branch consumes an unseen ID, and unread or undelivered facts change nothing.
for (const [privateId,value] of [['sealed-a','Bless'],['sealed-b','Magic Missile']]) {
  const x=exercise({privateId,value}), {a,b,info,state}=x, initial=state();
  assert.equal(initial.base.length,9); assert.equal(initial.bonus.length,4);
  assert(initial.bonus.includes('Revivify') && !initial.base.includes('Revivify'));
  assert(!initial.prepared.includes('Fireball'));
  assert.deepEqual(a.limits.extraCantrip,{count:1,selected:null});
  assert.deepEqual(initial.cantrips,['Fire Bolt','Ray of Frost','True Strike']);
  assert(a.actor.p.known.has('True Strike') && !a.actor.prepared.has('True Strike'));
  const blind=x.rest(a,'short'); assert.deepEqual(x.plan(blind),[]);
  assert.equal(x.look().status,'resolved'); assert.deepEqual(info.projectDecision(x.id).facts,[]);
  const report=x.say(); assert.equal(report.status,'resolved');
  assert.equal(info.receive({...report}).status,'rejected');
  assert.equal(info.receive(report).status,'received');
  assert.equal(info.receive(report).status,'rejected');
  const facts=info.projectDecision(x.id).facts;
  assert.equal(facts[0].value,value);
  assert.equal(facts[0].provenance.from,x.scout);
  assert(!JSON.stringify(facts).includes(privateId));
  assert.throws(()=>x.plan(blind),/current completed rest/);
  a.rest.begin('short'); b.rest.begin('short'); x.session.advanceTo(x.clock()+HOUR-1);
  assert.equal(a.rest.finish().status,'unfinished'); assert.deepEqual(state().prepared,initial.prepared);
  x.session.advanceTo(x.clock()+1);
  const event=a.rest.finish().event, foreign=b.rest.finish().event, plan=x.plan(event);
  assert.equal(plan[0].to,value); assert.equal(plan.length,1);
  const before=state();
  for (const invalid of [{...event},{completed:true,actorId:x.id,kind:'short-rest'},foreign])
    assert.throws(()=>a.prepare(invalid,plan),/current completed rest/);
  assert.deepEqual(state(),before);
  const from=initial.base[0];
  for (const to of ['Pass without Trace','Heal','Guidance','Revivify','__proto__'])
    assert.throws(()=>a.prepare(event,[{from,to}]),/legal replacement/);
  assert.throws(()=>a.prepare(event,[...plan,{from,to:'Alarm'}]),/number/);
  assert.deepEqual(state().prepared,initial.prepared);
  const change=a.prepare(event,plan);
  assert.equal(change.ruleRef.pointer,'/subclassFeature/14'); assert.equal(change.changes[0].lane,'bonus');
  assert(a.actor.prepared.has(value) && a.actor.p.releasable.has(value) && !a.actor.p.known.has(plan[0].from));
  assert.deepEqual(state().base,initial.base); assert.equal(state().bonus.length,4);
  assert.deepEqual(state().cantrips,initial.cantrips); assert.deepEqual(state().slots,initial.slots);
  assert.throws(()=>a.prepare(event,[{from:value,to:plan[0].from}]),/current completed rest/);
  assert.deepEqual(a.io.enumerate({claim:{spell:value}},a.io.snapshot()),[]);
  assert.equal(a.io.commit({claim:{spell:value}},{}),false);
}

// Failed sight/speech, interrupted delivery, and an interrupted actual rest.
{
  const x=exercise(), {state,info}=x, initial=state();
  x.hide(); assert.equal(x.look().status,'failed');
  assert.deepEqual(info.projectDecision(x.scout).facts,[]);
  assert.deepEqual(state().prepared,initial.prepared);
}
{
  const x=exercise(), {a,info,state}=x, initial=state();
  x.look(); x.mute(); let report=x.say();
  assert.equal(report.status,'failed'); assert.equal(info.receive(report).status,'rejected');
  x.unmute(); report=x.say(true);
  assert.equal(report.status,'interrupted'); assert.equal(info.receive(report).status,'rejected');
  assert.deepEqual(x.plan(x.rest(a,'short')),[]);
  assert.equal(info.receive(x.say()).status,'received');
  a.rest.begin('short'); x.session.advanceTo(x.clock()+HOUR/2);
  assert.equal(a.rest.interrupt({kind:'initiative',sourceRef}),null);
  assert.throws(()=>a.rest.finish(),/not resting/);
  assert.deepEqual(state().prepared,initial.prepared);
  assert.equal(state().shortCount,initial.shortCount+1);
  a.rest.begin('long'); x.session.advanceTo(x.clock()+HOUR);
  const benefit=a.rest.interrupt({kind:'initiative',sourceRef}).event;
  assert.equal(benefit.origin,'interrupted-long-rest');
  assert.throws(()=>a.options(benefit),/current completed rest/);
  assert.deepEqual(state().prepared,initial.prepared);
  a.rest.resume(); x.session.advanceTo(x.clock()+8*HOUR);
  assert.equal(a.rest.finish().event.kind,'long-rest');
}

// The inherited window can replace more than one entry; it does not make the
// EFA lane a three-list menu. Work in Progress can specifically replace a base
// entry with a cross-list spell without adding a position or any general grant.
{
  const x=exercise({held:false}), {a,state}=x, initial=state();
  const from=initial.base[0], second=initial.base[1];
  const short=x.rest(a,'short'); a.prepare(short,[{from,to:'Bless'}]);
  assert(state().base.includes('Bless')); assert.equal(state().base.length,9);
  assert.deepEqual(state().bonus,initial.bonus);
  assert.equal(state().focus.usable,false);
  a.actor.hp-=7; // Explicit fixture state; not a spell or attack outcome.
  const long=x.rest(a,'long');
  assert.equal(state().hp,initial.hp);
  assert.equal(a.options(long).max,13);
  assert.throws(()=>a.prepare(long,[{from:second,to:'Magic Missile'}]),/legal replacement/);
  assert.throws(()=>a.prepare(long,[{from:second,to:'Revivify'}]),/legal replacement/);
  const changes=a.prepare(long,[{from:'Bless',to:'Alarm'},{from:second,to:'Grease'},
    {from:initial.bonus[0],to:'Magic Missile'}]);
  assert.deepEqual(changes.changes.map(c=>c.lane),['base','base','bonus']);
  assert.deepEqual(state().prepared,[...a.actor.prepared]);
  assert(state().bonus.includes('Revivify')); assert(!state().base.includes('Revivify'));
  assert(state().prepared.includes('Grease') && !state().prepared.includes('Bless'));
  assert.equal(state().prepared.length,13);
  assert.throws(()=>a.prepare(long,[{from:'Grease',to:second}]),/current completed rest/);
  assert.throws(()=>a.rest.begin('long'),/16 hours/);
}

// Real custody is not readiness to cast. Incapacitated while the tool is
// physically held is distinct from stowing the tool or lacking the feature.
{
  const x=exercise(), {a,state}=x;
  assert.equal(state().focus.held,true); assert.equal(state().focus.usable,true);
  a.actor.incapacitated=true;
  assert.equal(state().focus.held,true); assert.equal(state().focus.usable,false);
  assert.deepEqual(a.io.enumerate({claim:{spell:'Cure Wounds'}}),[]);
  a.actor.incapacitated=false;
  x.perform({adapterId:'inventory:stow',itemId:'tool-kit'},{actor:x.id});
  assert.equal(state().focus.held,false);
  const e=x.rest(a,'short'); a.prepare(e,[{from:state().bonus[0],to:'Bless'}]);
}

for (const level of [2,3,8,9,15]) {
  const x=exercise({pick:`${level}:0:0`}), {a,state}=x, before=state();
  assert.equal(a.actor.p.level,level);
  assert.equal(a.limits.extraCantrip?.count??0,level>=3?1:0);
  assert.equal(before.bonus.length,a.limits.bonus);
  const event=x.rest(a,'short');
  if (level<9) assert.throws(()=>a.prepare(event,[{from:before.base[0],to:'Bless'}]),/not unlocked/);
  else a.prepare(event,[{from:before.bonus[0],to:'Bless'}]);
  assert.equal(a.limits.prototypeSwap?.scope??null,level===15?'prototype-only':null);
  assert(!state().prepared.includes('Fireball'));
  assert.equal(state().prepared.length,before.prepared.length);
  assert.deepEqual(state().cantrips,before.cantrips);
  assert.equal(a.limits.rankingEligible,false);
}
