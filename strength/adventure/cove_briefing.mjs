// Two real ordinary locks and a separate, controlled travel/communication
// fixture. This probe stops at B6. It never issues a gem, rescue or day score.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const root=pathToFileURL(process.argv[2]+'/');
const {native,picks,prints}=JSON.parse(readFileSync(new URL('obstacle.json',root)));
const {exampleScene,loadObstacleBinding}=await import(new URL('obstacles.mjs',root));
const bind=await loadObstacleBinding();
const {AdventureSession}=await import(new URL('session.mjs',root));
const {registerOwnTurns}=await import(new URL('own-turn-binding.mjs',root));
const load=n=>import(new URL('../'+native+'/adventure/'+n+'.mjs',root));
const [{openParty},{Dice},{createCastingInventory},{createInformationState,createInformationResolver}]=await Promise.all(['party_source','native','casting_inventory','information'].map(load));

const skills=JSON.parse(readFileSync(new URL('skills.json',root)));
const plans=['toolsKnown','toolsLate','toolsPrepared','late','early','silent','noBook','cutShort','precaution','holdSlot','otherDrop'];
const capture=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const sceneRef='DrDe-BtS:conditional-cleared-approach';
function scene() {
  const door=exampleScene().barriers[0];
  const make=(id,front,back)=>({...door,id,front,back,sourceRef:'DrDe-BtS:'+id,interior:id+'-gap',
    locks:[{id:id+'-lock',kind:'mundane',engaged:true}],
    sites:{[front]:{feet:1,seen:true,touch:true,known:['restraints']}},
    hearing:{camp:80,approach:35,inner:35},landings:[{zone:back,feet:1}]});
  return {sourceRef:sceneRef,zones:['camp','approach','inner','room','B5-gap','B6-gap'],
    barriers:[make('B5','approach','inner'),make('B6','inner','room')],events:[],entities:[]};
}
function run(pick,plan) {
  const level=Number(pick.split(':')[1]);
  const site=scene();
  const useTools=plan.startsWith('tools');
  const rolls=[];
  const dice=new Dice(5519);
  let s;
  const clock=()=>s?.now??0,zone=id=>s?.position(id).at??'camp';
  const ids=['wizard','scout'];
  const inv=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:sceneRef})),
    clock,locate:zone,withinReach:({actorId,at})=>zone(actorId)===at,accepts:()=>true,
    items:[{id:'book',kind:'spellbook',owner:'wizard',holder:plan==='noBook'?'scout':'wizard',
            sourceRef:'personal-book:initial'},...(useTools?[{id:'tools',kind:'plain',uid:"Thieves' Tools|XPHB",
            holder:'scout',held:true,sourceRef:skills[level].tools}]:[])]});
  const members=ids.map((id,i)=>({id,pick:i?'Rogue:'+level+':0:0:0:0':pick,zone:'camp',
     inventory:inv.forActor(id),lastLongRestFinished:null,
     ...(!i&&{scribing:{bookId:'book',workZone:'camp',sourceRef:sceneRef}})}));
  const party=openParty({members,clock,dice,createInformationState,
    bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const [w,scout]=party.actors;
  const physical=()=>inv.forActor('wizard').readableBook('wizard',{resource:'Knock'});
  const ready=()=>useTools && inv.forActor('scout').read().onPerson.some(it=>it.id==='tools'&&it.held);
  const train=skills[level];
  assert.equal(train.profile,scout.selection);
  assert.equal(train.mod,scout.actor.p.stat[1]+2*scout.actor.p.pb);
  const binding=bind({party,scene:site,members,
    toolTrial:{ready,dice,rolls,train},inventories:new Map([
    ['wizard',{readableBook:physical}],['scout',{readableBook:()=>false}]])});
  const edges=[['camp','approach',35],['approach','camp',35],['approach','inner',30,'B5'],['inner','room',5,'B6']]
    .map(([from,to,feet,door])=>({id:from+'>'+to,from,to,feet,door:door??null,sourceRef:sceneRef}));
  const seen=[],reports=[];
  const meta={propose:()=>[],edition:'cove-briefing-v1',sourceRef:sceneRef,testRefs:['tests/test_adventure_cove_briefing.py']};
  const walk={...meta,id:'walk',begin:()=>({ok:true}),
    precheck:({actorId,own},d)=>{
      const edge=edges.find(e=>e.from===zone(actorId)&&e.to===d.to);
      assert(edge&&(!edge.door||binding.barrier(edge.door).open));
      return {channel:'movement',duration:6*Math.ceil(edge.feet/own.state.speed),payment:null};
    },resolve:({actorId,attempt})=>{
      const from=zone(actorId),to=attempt.to;
      return {ok:true,effects:[{kind:'transfer',mode:'movement',from,to,edgeId:from+'>'+to,
        ids:[actorId],loads:[{id:actorId,units:1}],capacity:1}]};
    }};
  const report={...meta,id:'report',begin:()=>({ok:true}),
    precheck:o=>{
      assert(o.actorId==='scout' && seen.length && zone('scout')===zone('wizard'));
      return {channel:'main',duration:6,payment:null};
    },resolve:()=>({ok:true,apply:true}),
    apply:e=>{if(plan!=='silent')reports.push({...seen[0],received:e.now});}};
  s=new AdventureSession({turnAuthority:registerOwnTurns(party),sourceSnapshot:party.sourceSnapshot,
    actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'camp'})),
    zones:site.zones.map(id=>({id,sourceRef:sceneRef})),edges:[...edges,...binding.edges],
    geometry:{sense:binding.sense},knowledgeView:id=>id==='wizard'?reports:seen,
    adapters:[walk,report,...binding.adapters,...w.scribing.adapters(),...inv.adapters({...meta,
      timing:()=>({channel:'main',duration:6})})]});
  inv.bindSession(s);
  const perform=(id,d)=>{
    const [q]=s.quotes(id,d); assert(q);
    const op=s.start(q);
    binding.scheduleExpiry(s,d,op,s.now+q.duration);
    s.advanceTo(s.now+q.duration);
    const receipt=s.audit().find(x=>x.actionId===op && x.type==='completion');
    assert(receipt,'missing completion of '+d.adapterId);
    return receipt;
  };
  const travel=(id,to)=>perform(id,{adapterId:'walk',to});
  const scoutFirst=()=>{
    travel('scout','approach');
    const door=s.view('scout').observation.visible.barriers.find(x=>x.seen && x.restraints?.some(l=>l.active));
    assert(door);
    seen.push({observed:clock(),kind:'visible-lock',target:door.id});
    travel('scout','camp');perform('scout',{adapterId:'report'});
  };
  // Same time and confirmed starting resources in the paired variants.
  const original=[...w.access().ordinaryPrepared];
  const initial=[...w.actor.slots];
  assert(w.access().longBook.includes('Knock') && !w.actor.prepared.has('Knock'));
  assert(!s.view('wizard').observation.visible.barriers.length);
  if(!['late','toolsLate','precaution'].includes(plan))scoutFirst();
  if(clock()<30)s.advanceTo(30);
  assert.equal(clock(),30);
  party.rests.begin('wizard','short');
  let event=null;
  if(plan==='cutShort'){
    s.advanceTo(1830);
    party.rests.abandon('wizard');
    s.advanceTo(3630);
  }else{
    s.advanceTo(3630);
    event=party.rests.apply(party.rests.finish('wizard').recovery).event;
    assert(event.completed && event.kind==='short-rest' && event.at===3630);
  }
  const informed=reports.some(x=>x.kind==='visible-lock' && x.received<=clock());
  const want=(informed && (!ready()||plan==='toolsPrepared')) || plan==='precaution';
  const canRead=physical();
  let dropped=null;
  const reserve=plan==='otherDrop'?'Dimension Door':'Invisibility';
  if(want && event && canRead){
    assert(original.includes(reserve));
    w.prepare(event,original.map(n=>n===reserve?'Knock':n));
    assert(w.actor.prepared.has('Knock')&&!w.actor.prepared.has(reserve));
    assert.throws(()=>w.prepare(event,original));
    dropped=reserve;
  }
  const frozen=capture(w.access().ordinaryPrepared);
  if(plan==='late'||plan==='toolsLate')scoutFirst();
  if(clock()<3660)s.advanceTo(3660);
  assert.equal(frozen,capture(w.access().ordinaryPrepared));
  assert.deepEqual(w.actor.slots,initial);
  const opened=[],casts=[];
  const lead=useTools?'scout':'wizard';
  travel(lead,'approach');
  const turn=()=>{
    const at=s.nextOwnTurnAt(lead);
    assert.equal(at,s.now);
    s.scheduleOwnTurn({actorId:lead,at,sourceRef:s.ownTurnEvidence().rules.yourTurn.sourceId});
    s.advanceTo(at);
  };
  for(const to of ['inner','room']){
    turn();
    const obs=s.view(lead);
    if(useTools){
      const action=obs.attempts.find(d=>d.adapterId==='pick-ordinary');
      assert(action);
      perform(lead,action);
      if(binding.barrier(action.target).locks.some(l=>l.engaged))break;
      assert(!binding.barrier(action.target).open);
      turn();perform(lead,{adapterId:'open-object',target:action.target});
      assert(binding.barrier(action.target).open);
      opened.push(action.target);
      turn();travel(lead,to);
      continue;
    }
    const possible=obs.attempts.filter(x=>x.spell==='Knock' && x.route==='slot').sort((a,b)=>a.rank-b.rank);
    if(!possible.length||plan==='holdSlot'&&casts.length===1)break;
    const chosen=possible[0];
    const receipt=perform('wizard',chosen);
    const id=chosen.target;
    assert(receipt.sourceRef===prints.Knock.ref.sourceId && receipt.payment.cost.slotRank===chosen.rank);
    assert(!binding.barrier(id).open && binding.barrier(id).locks.every(q=>!q.engaged));
    casts.push({target:id,rank:chosen.rank,at:clock()});
    turn();perform('wizard',{adapterId:'open-object',target:id});
    assert(binding.barrier(id).open);
    opened.push(id);turn();travel('wizard',to);
  }
  const heard=binding.facts(s,'scout').filter(x=>x.kind==='knock');
  assert.equal(heard.length,casts.length);
  assert(heard.every(v=>v.feet===300));
  const final=initial.slice();
  for(const c of casts)final[c.rank-1]--;
  assert.deepEqual(w.actor.slots,final);
  assert(!s.assessment().executionFaults.length);
  return {pick,plan,informed,readable:canRead,rest:event?.id??null,
    source:w.selection,seen,reports,frozen,dropped,casts,opened,initial,final,heard,
    lead,rolls,place:zone(lead),finish:clock(),entry:zone(lead)==='room',audit:capture(s.audit())};
}
const results=[];
for(const pick of picks.filter(p=>p.startsWith('Wizard:'))){
  for(const arm of plans)results.push(run(pick,arm));
}
console.log(JSON.stringify(results));
