// Vault-table receiving station. All balances and custody belong to openParty's
// original Actors/IO and inventory; only the referee gets the hidden cargo.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {chooseTreatment, handleLoad, planRelay} from './spell_day_policy.mjs';
import {bookRitual, SCHEDULE} from './spell_day_ritual.mjs';

const C='operator', R='witness', TURN=6, HOUR=3600, sourceRef='project:spell-day-v1';
const tests=['tests/test_adventure_spell_day.py'];
const need=(v,msg)=>{if(!v) throw Error(msg);};
const methods=['observe','investigate','report'];
const plain=(channel,duration=TURN)=>({channel,duration,payment:null});
const ok=()=>({ok:true});
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const terminal=['completion','failure','interruption'];
const loads=[ // Pennants are folded under the rim. Not policy inputs.
  {marked:true, rough:true, pennant:'red'},
  {marked:false,rough:false,pennant:'white'},
  {marked:true, rough:true, pennant:'red'},
];
const groups={Wizard:'represented-book',Cleric:'daily-list',Druid:'daily-list',Artificer:'daily-list',
  Ranger:'one-replacement',Paladin:'one-replacement',Warlock:'fixed-pact'};

export function episode(api,{pick,reader,condition,evidence,ritual=null,arm=null}) {
  const {Actor,Dice,AdventureSession,openParty,createCastingInventory,createInformationState,
         createInformationResolver,fieldDesk,result,endTurn}=api;
  const [subject,lv]=pick.split(':'), cls=subject.split('/')[0], level=Number(lv);
  need(!arm||subject==='Wizard'&&ritual,'book arm requires the reviewed Wizard');
  const rule=k=>evidence.rules[k], ref=k=>`${rule(k).source}:${rule(k).path}#${rule(k).pointer}`;
  const dice=new Dice(41), studyDie=new Dice(condition==='failed-study'?1:2), workDie=new Dice(17);
  let session, pending, offer, load=null, until=null;
  const clock=()=>session?.now??0, zone=id=>session?.position(id).at??'vault';
  const distance=()=>zone(C)===zone(R)?5:Infinity;
  const roster={[C]:pick,[R]:reader}, ids=Object.keys(roster), events=[];
  const log=(kind,details={})=>events.push({kind,at:clock(),...details});
  const stock=Array.from({length:evidence.stock.count},(_,i)=>({id:`vial-${i+1}`,kind:'plain',zone:'vault',
    uid:evidence.stock.uid,quantityUnit:'vial',sourceRef:ref('table')}));
  if(cls==='Artificer') stock.push({id:'tools',kind:'plain',uid:"Tinker's Tools|XPHB",holder:C,held:true,sourceRef:ref('toolKitA')});
  if(cls==='Wizard') stock.push({id:'own-book',kind:'spellbook',holder:C,owner:C,sourceRef:ref('personalBookA')});
  const inv=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef})),items:stock,clock,locate:zone,
    withinReach:({actorId,at})=>zone(actorId)===at, accepts:()=>true});
  const members=ids.map(id=>({pick:roster[id],id,inventory:inv.forActor(id),lastLongRestFinished:-16*HOUR}));
  if(cls==='Wizard') members[0].scribing={bookId:'own-book',workZone:'camp',sourceRef:ref('personalBookA')};
  const evidenceFacts=[{subject:'waybill',predicate:'arcaneSurveyRequested',value:true},
    {subject:'waybill',predicate:'medicalSuppliesRequested',value:true}];
  // The optional signed appointment is learned and conveyed through the same
  // paid investigation and speech, never inferred from later load timing.
  if(arm)evidenceFacts.push({subject:'waybill',predicate:SCHEDULE,value:ritual.lead});
  const infoAdapters={now:clock,
    quote:({actor,method})=>({ok:actor===R&&!pending,token:offer={actor,method,at:clock()}}),
    pay:({request,token,reservation:r})=>({ok:!!offer && token.at===offer.at && request.actor===r.actorId &&
      token.method===r.method && r.startedAt===token.at,costs:[{actor:r.actorId,method:r.method,seconds:r.seconds,action:r.actionId}]}),
    geometry:({actor,op,recipient})=>({ok:actor===R && (op==='speech'?zone(actor)===zone(recipient):
      op==='observe'?distance()===5:op==='investigate'&&zone(actor)==='booth'),scope:op,senses:['sight']}),
    perceive:({scope})=>({observations:(scope==='observe'?[{subject:C,predicate:'identity',value:true}]:evidenceFacts)
      .map(f=>({...f,sense:'sight'}))}),
    skill:({actor,op})=>{
      need(actor===R&&op==='investigate'&&zone(R)==='booth','not the reader at the manifest');
      const {mod,checkFloor,advantage}=witness.io.snapshot().state, skill='Investigation';
      const rolls=[studyDie.die(20)]; if(advantage[skill]) rolls.push(studyDie.die(20));
      const floor=checkFloor[skill]??1, modifier=mod[skill]-2*witness.actor.exhaust;
      const total=Math.max(floor,...rolls)+modifier, dc=condition==='failed-study'?30:10;
      need(Number.isFinite(total),'unbound witness check');log('check',{actor,skill,rolls,floor,modifier,total,dc});
      return {ok:total>=dc,source:ref('Study')};
    },
    communication:({actor,recipient,op})=>({ok:op==='executeSpeech'&&actor===R&&recipient===C&&
      zone(R)===zone(C)&&inv.forActor(R).read().canSpeak&&operator.actor.hp>0&&!operator.actor.incapacitated})};
  const party=openParty({members,clock,dice,createInformationState,bindInformation:state=>createInformationResolver({state,
    opportunities:methods.map(method=>({id:method,method,label:method,...(method==='report'?{targets:[C]}:{})})),adapters:infoAdapters})});
  const [operator,witness]=party.actors, a=operator.actor, w=witness.actor;
  const actual=Object.fromEntries(party.actors.map(m=>[m.id,m]));
  const continuity=()=>ids.every((id,i)=>party.actors[i]===actual[id] && actual[id].actor===(id===C?a:w) &&
    actual[id].actor instanceof Actor && session.ownsActorIO(id,actual[id].io));
  const info=party.information, facts=id=>info.projectDecision(id).facts;
  const states=()=>Object.fromEntries(ids.map(id=>{const m=actual[id],s=m.io.snapshot().state;
    return [id,{at:zone(id),hp:s.hp,maxHp:s.maxHp,slots:s.slots,hitDice:m.actor.hd,con:m.actor.con,
      held:inv.forActor(id).read().held.map(x=>x.id)}];}));
  const access=()=>{const s=operator.access();return {ordinary:s.ordinaryPrepared,fixed:s.fixedPrepared,always:s.alwaysPrepared,
    wizardBook:cls==='Wizard'?s.longBook:null,arcanum:s.arcanum,representedCapacity:s.prepCapacity,prepared:s.prepared};};
  const desk=fieldDesk({party,dice:workDie,sense:id=>({people:id===C&&distance()===5?[{id:R,feet:5,visible:true,clear:true,
    wounded:w.hp<w.p.hp,willing:true}]:[],work:load&&zone(id)==='camp'?[{ref:'folded-pennant',skill:'Perception',visible:true}]:[]}),
    difficulty:(_id,site)=>site==='folded-pennant'?17:null});
  const meta={edition:party.edition,sourceRef,testRefs:tests,propose:()=>[]};
  const book=arm?bookRitual({arm,operator,reader:R,inventory:inv,clock,session:()=>session,zone,facts,act,advance,
    meta:{...meta,testRefs:['tests/test_adventure_spell_day_ritual.py']},ref,rules:evidence.rules,timing:evidence.ritualTiming,
    endTurn,onComplete:t=>{until=t;},log}):null;
  const edges=[['vault','camp',125],['camp','booth',20],['booth','camp',20]]
    .map(([from,to,feet])=>({id:from+'>'+to,from,to,feet,sourceRef}));
  const transfer=(id,to,mode)=>({kind:'transfer',mode,from:zone(id),to,edgeId:zone(id)+'>'+to,ids:[id],loads:[{id,units:1}],capacity:1});
  const walk={...meta,id:'walk',precheck:({actorId:id},d)=>{
    const edge=edges.find(e=>e.from===zone(id)&&e.to===d.to);need(edge,'unknown walk');
    return plain('movement',TURN*Math.ceil(edge.feet/actual[id].actor.p.speed));},begin:ok,
    resolve:e=>({ok:true,effects:[transfer(e.actorId,e.attempt.to,'movement')]})};
  const message={...meta,id:'message',precheck:({actorId},d)=>{need(actorId===R&&pending&&methods.includes(d.method),'no witness reservation');return plain('main');},
    begin:()=>({ok:true,apply:true}),resolve:ok,apply:e=>need(info.charge(pending,{actorId:R,method:e.attempt.method,
      seconds:e.plan.duration,startedAt:e.startedAt,actionId:e.actionId}),'message not charged')};
  const active=()=>until!==null&&clock()<until&&a.con==='Detect Magic'&&a.hp>0&&!a.incapacitated;
  function prices(spell) {
    const s=operator.io.snapshot(), pin=rule(spell);
    if(!a.prepared.has(spell)) return [];
    return operator.sourceInventory.filter(g=>g.resource===spell&&g.families?.includes('slot')&&
      g.printRef.path===pin.path&&g.printRef.pointer===pin.pointer&&g.printRef.sha256===pin.documentSha256).flatMap(g=>{
      const claim={spell,route:'slot',grantId:g.grantId};return operator.io.enumerate({actorId:C,claim},s)
        .filter(q=>q.cost.duration===TURN).map(q=>({claim:{...claim,rank:q.cost.rank},q}));}).sort((x,y)=>x.q.cost.rank-y.q.cost.rank);
  }
  const jumpAllowed=()=>zone(C)==='vault'&&zone(R)!=='camp'; // visible empty landing, 25 ft across; walking uses the ramp
  const spells={...meta,id:'relay-spell',precheck:({actorId},d)=>{
    need(actorId===C&&((d.claim.spell==='Misty Step'&&jumpAllowed())||(d.claim.spell==='Detect Magic'&&zone(C)==='camp'&&load)), 'wrong station');
    const p=prices(d.claim.spell).find(x=>x.claim.grantId===d.claim.grantId&&x.claim.rank===d.claim.rank);
    need(p,'no live matching grant');return {channel:p.q.cost.channel,duration:TURN,payment:{timing:'start',claim:d.claim}};
  },begin:e=>({ok:true,apply:e.attempt.claim.spell==='Detect Magic'}),resolve:e=>{need(e.paid,'unpaid relay spell');return e.attempt.claim.spell==='Misty Step'?
    {ok:jumpAllowed(),effects:[transfer(C,'camp','teleport')]}:{ok:a.con==='Detect Magic',apply:true};},
    apply:e=>{need(e.paid&&e.attempt.claim.spell==='Detect Magic','wrong aura receipt');
      if(e.phase==='begin') a.con='Detect Magic';else until=clock()+600;}};
  let school=null, receivedOrder=null;
  const examine={...meta,id:'read-aura',precheck:({actorId})=>{need(actorId===C&&zone(C)==='camp'&&load&&active(),'no live detection');return plain('main');},
    begin:ok,resolve:()=>({ok:active(),apply:true}),apply:()=>{
      // Presence alone cannot identify a marked load. The fixed reference hatch
      // always bears an active Arcane Lock. Both hatches visible, clear, 10 ft.
      school=load.marked?'abjuration':null;
    }};
  const nearCrew=()=>zone(C)==='camp'&&distance()===5&&a.hp>0&&w.hp>0&&!w.incapacitated;
  const order={...meta,id:'call-instruction',precheck:({actorId},d)=>{need(actorId===C&&load&&['sling','hand'].includes(d.method),'no such order');return plain('main');},
    begin:ok,resolve:()=>({ok:nearCrew()&&inv.forActor(C).read().canSpeak,apply:true}),apply:e=>{receivedOrder=e.attempt.method;}};
  const handle={...meta,id:'handle-load',precheck:({actorId},d)=>{need(actorId===R&&nearCrew()&&load&&receivedOrder&&
    receivedOrder===d.method,'handler did not receive that instruction');return plain('main',d.method==='sling'?18:6);},
    begin:ok,resolve:()=>({ok:true,apply:true}),apply:e=>{if(load.rough&&e.attempt.method==='hand') w.hit(3,dice);}};
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,io:m.io,identity:m.identity,zone:'vault'})),
    sourceSnapshot:party.sourceSnapshot,zones:['vault','booth','camp'].map(id=>({id,sourceRef})),edges,
    knowledgeView:facts,geometry:{sense:({actorId})=>({at:zone(actorId)})},adapters:[desk.adapter,walk,message,spells,examine,order,handle,
    ...(book?.adapters??[]),...inv.adapters({...meta,timing:()=>plain('main')})]});
  inv.bindSession(session);desk.attach(session);
  function advance(seconds){
    const to=clock()+seconds;
    if(book&&until!==null&&to>=until){
      session.advanceTo(until);if(a.con==='Detect Magic')a.con='';until=null;
      log('detect-magic-expiry',{spell:'Detect Magic'});
    }
    session.advanceTo(to);if(until!==null&&clock()>=until){if(a.con==='Detect Magic') a.con='';until=null;}
  }
  function act(id,d){const [q]=session.quotes(id,d);need(q,`unavailable ${d.adapterId}`);const action=session.start(q);advance(q.duration);
    const e=session.audit().findLast(e=>e.actionId===action&&terminal.includes(e.type));need(e?.type==='completion',e?.reason??'action not completed');return action;}
  function walkTo(id,to){const from=zone(id),start=clock(),action=act(id,{adapterId:'walk',to});log('walk',{id,action,from,to,start});}
  function inform(method,args={}){const start=clock(),before=new Set(facts(R).map(f=>f.id));
    const b=info.prepare({actor:R,opportunity:method,args});need(b.status==='pending','unavailable information action: '+method);
    pending=b.handle;act(R,{adapterId:'message',method});pending=null;
    const e=info.finish(b.handle,{status:'completed'}), receipt=method==='report'?info.receive(e):null;
    need(['resolved','failed'].includes(e.status),'unbound information: '+JSON.stringify(e));
    log(method,{actor:R,to:method==='report'?C:null,start,status:e.status,received:receipt?.status??null,cost:e.trace.costs,
      learned:receipt?.facts??facts(R).filter(f=>!before.has(f.id))});}
  function attemptSpell(spell){a.round();try{const p=prices(spell)[0];if(!p){
    log('no-slot-declaration',{spell,prepared:a.prepared.has(spell),slots:a.slots.slice()});return false;}
    const before=a.slots.slice(),start=clock(),action=act(C,{adapterId:'relay-spell',claim:p.claim});
    const payment=session.audit().find(e=>e.type==='payment'&&e.accepted&&e.actionId===action);
    need(payment,'no same-action debit');log('cast',{actor:C,action,start,spell,rank:p.q.cost.rank,route:p.q.cost.route,grant:p.claim.grantId,
      channel:p.q.cost.channel,paidAt:payment.at,rule:p.q.cost.ruleRef,printing:p.q.cost.printRef,
      slotsBefore:before,slotsAfter:a.slots.slice(),destination:zone(C),until});return true;
  }finally{endTurn(a);}}
  function field(kind,phase){a.round();try{
    const f=result(desk.freeze(C),{job:kind==='check'?12:11,branch:0}), start=clock(),view=f.control.view();
    const choice=kind==='check'?view.attempts.find(d=>d.kind==='check'):chooseTreatment(view);
    if(choice)f.control.act(choice);advance(TURN);const r=f.finish();
    need(!r.events.some(e=>e.type==='failure'||e.type==='interruption'),'field declaration failed');
    log('field',{phase,start,actor:C,cell:r.cell,projectRef:r.projectRef,choice:choice??null,payments:r.payments,effects:r.effects,
      slotsBefore:r.before.slots,slotsAfter:r.after.slots,patientHP:w.hp,scope:r.gap});return r.effects;
  }finally{endTurn(a);}}
  const initial={states:states(),access:access(),vials:stock.filter(i=>i.zone==='vault').map(i=>inv.inspect(i.id)),
    tools:inv.inspect('tools'),personalBook:inv.inspect('own-book')};
  // Already at the illuminated table; no award for finding the key or opening the vault.
  act(C,{adapterId:'inventory:take',itemId:'vial-1'});act(R,{adapterId:'inventory:take',itemId:'vial-2'});
  if(!attemptSpell('Misty Step'))walkTo(C,'camp');walkTo(R,'camp');
  const hurt=(phase,n)=>{const before=w.hp;need(before>n,'injury outside conscious fixture');w.hit(n,dice);log('injury',{phase,target:R,before,after:w.hp});};
  hurt('arrival',5);field('care','arrival');act(R,{adapterId:'inventory:give',to:C,itemId:'vial-2'});
  inform('observe');walkTo(R,'booth');
  if(condition!=='blind-long')inform('investigate');else advance(TURN);
  const claims=facts(R).filter(f=>f.subject==='waybill');
  if(condition!=='missed-long')walkTo(R,'camp');
  if(claims.length)inform('report',{to:C,factIds:claims.map(f=>f.id)});else advance(TURN);
  const restStart=clock(), kind=condition==='early-short'?'short':'long', before=states(), prior=access();
  party.rests.begin(C,kind);let event=null;
  if(condition==='interrupted'){
    advance(1800);const hp=a.hp;a.hit(1,dice);need(hp-a.hp===1,'interruption requires actual damage');
    need(!party.rests.interrupt(C,{kind:'damage',damage:1,sourceRef}),'premature short rest');party.rests.abandon(C);
  }else{advance(kind==='short'?HOUR:8*HOUR);event=party.rests.apply(party.rests.finish(C).recovery).event;need(event,'no recovery');}
  const known=desk.preparation(C).facts;let budget=0,eligible=[];
  const timelyRitual=book?.plansRitual()??false;
  const protectedSpells=book?ritual.protect.filter(n=>prior.ordinary.includes(n)):[];
  desk.freeze(C,{event,choose:v=>{budget=v.changes;const pool=cls==='Wizard'?v.pool.filter(n=>inv.forActor(C).readableBook(C,{resource:n})):v.pool;
    eligible=pool.filter(n=>['Detect Magic','Healing Word','Cure Wounds'].includes(n));return planRelay({...v,pool,protectedSpells,timelyRitual});}});
  const next=access(),window={start:restStart,end:clock(),kind,event,history:party.rests.history(),known,budget,eligibleForPolicy:eligible,before,after:states(),
    added:next.ordinary.filter(n=>!prior.ordinary.includes(n)),dropped:prior.ordinary.filter(n=>!next.ordinary.includes(n)),prepared:next.prepared,
    ...(book&&{ritualPlan:timelyRitual,protectedSpells})};
  if(zone(R)!=='camp')walkTo(R,'camp');
  const appointment=book?.beforeFirstCargo();
  const stations=[];
  for(const [i,cargo] of loads.entries()){
    if(i)advance(i===1?60:610); // waiting on later carts is neither recovery nor a refill
    load=cargo;school=null;receivedOrder=null;const start=clock(),from=states();
    const reused=active();if(!reused)attemptSpell('Detect Magic');
    let auraAction=null;
    if(active()){
      if(book)a.round();
      try{auraAction=act(C,{adapterId:'read-aura'});}finally{if(book)endTurn(a);}
      if(book)log('read-aura',{actor:C,action:auraAction,actionType:'Magic',start:clock()-TURN,referenceSchool:'abjuration',signalSchool:school,expires:until});
    }
    const aura=auraAction?{action:auraAction,referenceSchool:'abjuration',signalSchool:school,expires:until}:null;
    const inspected=school===null?field('check','inspect-'+i)[0]:null;
    const pennant=inspected?.passed?cargo.pennant:null,choice=handleLoad({school,pennant});
    const orderAction=act(C,{adapterId:'call-instruction',method:choice});
    const hp=w.hp,action=act(R,{adapterId:'handle-load',method:receivedOrder});
    const afterHandling=w.hp;
    if(i>0)hurt(i===1?'relief-shift':'follow-up',4); // medical needs after even correct handling
    field('care','after-load-'+i);
    stations.push({start,end:clock(),from,aura,reused,pennant,choice,orderAction,receivedOrder,action,hpBeforeHandling:hp,hpAfterHandling:afterHandling,to:states()});load=null;
  }
  need(continuity()&&!session.assessment().executionFaults.length,'lost actor binding or unresolved execution fault');
  return {subject,cls,level,pick,group:groups[cls]??'fixed-at-rest',condition,comparison:'early-long vs blind-long; early-short vs early-long; failed delivery, failed acquisition or interrupted rest vs early-long',
    roster,continuity:{sameActorAndIO:continuity(),snapshot:party.sourceSnapshot,selection:operator.selection,witnessSelection:witness.selection},
    initial,window,events,stations,final:states(),inventoryHistory:inv.history(),elapsed:clock(),
    ...(book&&{arm,appointment}),
    unknowns:['Other strategies, sources of supply, and the entire module/field duty are not assessed.',
      book?'Only the first appointment has announced lead. Later carts use the original on-arrival slot/fallback policy.':'Slot casts only. No inference of unchosen spells or preparation vacancies.',
      ...(!book&&cls==='Wizard'?['Ritual Adept/book ritual and pre-casting while waiting are alternatives, not bound by this on-arrival policy.']:[]),
      ...(cls==='Warlock'?['No invocation history chosen, Tome conjuration, Magical Cunning or Arcanum activation; none are ordinary rest swaps.']:[]),
      ...(cls==='Artificer'?['No additional plan history, created items or Spell-Storing Item activations established here.']:[]),
      ...(subject.includes('/')?['Field desk only offers base-class spell healing. Subclass prepared grants, extra uses and other effects are not exhausted.']:[])]};
}

async function main(){const dir=resolve(process.argv[2]), conf=JSON.parse(readFileSync(0,'utf8'));
  const load=f=>import(pathToFileURL(resolve(dir,f)));
  const api=Object.assign({},...await Promise.all([...['party_source','native','field_bridge','session_core','information','casting_inventory'].map(n=>`adventure/${n}.mjs`),
    'runtime/standard/tier-adventure-days/trial/healing.mjs','runtime/standard/tier-adventure-days/field-trial/jobs.mjs'].map(load)));
  const rows=[];
  for(const pick of conf.picks){let initial;
    const run=(condition,arm=null)=>{const row=episode(api,{...conf,pick,condition,arm});
      initial??=row.initial;need(same(row.initial,initial),'conditions changed the starting selection or stock');rows.push(row);};
    for(const condition of conf.conditions)run(condition);
    if(conf.ritual&&pick.startsWith('Wizard:'))for(const [condition,arm] of conf.ritual.trials)run(condition,arm);
  }
  console.log(JSON.stringify(rows));}
if(import.meta.url===pathToFileURL(resolve(process.argv[1])).href) await main();