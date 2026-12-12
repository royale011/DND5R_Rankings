// Referee side. Never give the policy the itinerary, other journals or future dice.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {TURN, PRAYER, PRAYER_SECONDS, PRAYER_RANGE, INVISIBILITY, GREATER,
  concentrationOf, incapacitated, prayerHistory, prayerBenefit} from './preparation_services.mjs';

const need = (ok, reason) => { if (!ok) throw Error(reason); };
const HOUR = 3600, SOURCE = 'fixture:preparation-study-v2', C = 'caster', R = 'reader';
export const resources = {
  seal:['Knock','Dispel Magic'], conceal:[INVISIBILITY,GREATER], activeConceal:[GREATER],
  sun:['Daylight'], night:['Darkvision'], wound:['Cure Wounds','Healing Word','Mass Healing Word'],
  barrier:['Wall of Force'], recovery:[PRAYER], spot:['See Invisibility'],
};
export const unboundEffects = ['See Invisibility'];
const supported = n => !unboundEffects.includes(n);
const orders = {relay:['seal','conceal','night'], clinic:['sun','night','wound'], containment:['barrier'], respite:['recovery']};
const variants = {
  targeted:{}, baseline:{adapt:false}, vague:{lore:'general'}, missed:{meet:false}, blind:{study:false},
  short:{window:'short'}, interrupted:{window:'interrupted'}, 'failed-check':{checkSeed:1},
};
const scenario = (id,tasks,changes={}) =>
  ({id,tasks,adapt:true,lore:'local',meet:true,study:true,window:'long',checkSeed:2,...changes});
export const cases = [
  ...Object.entries(orders).flatMap(([order,tasks]) => Object.entries(variants)
    .filter(([v]) => ['relay','clinic'].includes(order) || v==='targeted')
    .map(([v,changes]) => scenario(`${order}-${v}`,tasks,changes))),
  scenario('active-conceal-baseline',['activeConceal'],{adapt:false}),
  scenario('active-conceal-targeted',['activeConceal']),
  scenario('active-conceal-short',['activeConceal'],{window:'short'}),
  scenario('active-conceal-no-book',['activeConceal'],{window:'short',bookAway:true}),
  scenario('active-conceal-disrupted',['activeConceal'],{castingEvent:'damage'}),
  scenario('respite-baseline',['recovery'],{adapt:false}),
  scenario('respite-group',['recovery'],{targets:[C,R]}),
  scenario('respite-mixed',['recovery'],{targets:[C,R],previousUse:[R]}),
  scenario('respite-reset',['recovery'],{recipientRest:'long'}),
  scenario('respite-short',['recovery'],{recipientRest:'short'}),
  scenario('respite-disrupted',['conceal','recovery'],{castingEvent:'damage'}),
  scenario('respite-missed-action',['recovery'],{castingEvent:'other-action'}),
  scenario('respite-out-of-range',['recovery'],{castingEvent:'range'}),
  scenario('respite-upcast',['recovery'],{minPrayerRank:3}),
  scenario('respite-late',['recovery'],{prayerWindow:PRAYER_SECONDS-TURN}),
  scenario('spot-targeted',['spot']),
];

// Prefer existing coverage. Replace the last ordinary position not needed by
// the report. This is one policy, not exhaustive search or a utility fit.
export function decide({facts, ordinary, prepared, pool, budget}) {
  const next = [...ordinary], fixed = prepared.filter(n => !ordinary.includes(n));
  const requests = facts.filter(f => f.predicate==='serviceClaim' && Object.hasOwn(resources,f.value))
    .map(f => resources[f.value].filter(supported));
  const protect = new Set(requests.flat());
  for (const options of requests) {
    if (options.some(n => next.includes(n) || fixed.includes(n))) continue;
    const add = options.find(n => pool.includes(n));
    const i = next.findLastIndex(n => !protect.has(n));
    if (budget && add && i>=0) { next[i]=add; budget--; }
  }
  return next;
}

function episode(api, config, spec) {
  const {openParty,Dice,createCastingInventory,createInformationState,createInformationResolver,AdventureSession,healAmount,endTurn} = api;
  let session, pending, offer;
  const clock = () => session?.now ?? 0, zone = id => session?.position(id).at ?? 'camp';
  const dice = new Dice(101), studyDice = new Dice(spec.checkSeed), hazardDice = new Dice(1);
  const cls = config.pick.split(':')[0];
  const items = [{id:'pouch',kind:'component-pouch',holder:C,sourceRef:SOURCE}];
  if (cls==='Wizard') items.push({id:'book',kind:'spellbook',owner:C,
    ...(spec.bookAway ? {zone:'archive'} : {holder:C}),sourceRef:SOURCE});
  if (cls==='Artificer') items.push({id:'tools',kind:'plain',uid:"Tinker's Tools|XPHB",held:true,holder:C,sourceRef:SOURCE});
  const inventory = createCastingInventory({actors:[C,R].map(id => ({id,hands:2,canSpeak:true,sourceRef:SOURCE})),
    items,clock,locate:zone,withinReach:({actorId,at})=>zone(actorId)===at,accepts:()=>true});
  const lastLongRestFinished = -16*HOUR;
  const member = (id,pick) => ({id,pick,inventory:inventory.forActor(id),lastLongRestFinished});
  const caster = member(C,config.pick);
  if (cls==='Wizard') caster.scribing={bookId:'book',workZone:'camp',sourceRef:SOURCE};
  const history = prayerHistory(Object.fromEntries([C,R].map(id=>[id,{lastLongRestFinished,
    lastAffectedAt:spec.previousUse?.includes(id)?-HOUR:null}])),clock);
  const prayerInitial = Object.fromEntries([C,R].map(id=>[id,history.read(id)]));
  const checks=[], information=[], services=[], recipientRests=[];
  const written = spec.lore==='local' ? spec.tasks.map(value=>({subject:'duty-note',predicate:'serviceClaim',value})) :
    [{subject:'duty-note',predicate:'generalClaim',value:'a shift at the field station'}];
  const party = openParty({members:[caster,member(R,config.reader)],clock,dice,createInformationState,
    bindInformation:state=>createInformationResolver({state,opportunities:['observe','investigate','report'].map(method=>
      ({id:method,label:method,method,...(method==='report'?{targets:[C]}:{})})),adapters:{
        now:clock,
        quote:({actor,method})=>({ok:actor===R && !pending,token:offer={actor,method,at:clock()}}),
        pay:({token,request,reservation:r})=>({ok:token.at===offer.at && token.method===offer.method &&
          request.actor===r.actorId && request.method===r.method && r.startedAt===token.at,
          costs:[{payer:request.actor,channel:'main',seconds:r.seconds,action:r.actionId}]}),
        geometry:({actor,op,recipient})=>({ok:op==='speech'?zone(actor)===zone(recipient):zone(actor)===(op==='observe'?'camp':'archive'),
          scope:op,senses:['sight']}),
        perceive:({scope})=>({observations:(scope==='observe'?[{subject:C,predicate:'identity',value:true}]:written).map(f=>({sense:'sight',...f}))}),
        skill:({actor,op})=>{
          need(actor===R && op==='investigate' && zone(R)==='archive','wrong Study payer');
          const {mod,checkFloor,advantage} = reader.io.snapshot().state;
          const rolls=[studyDice.die(20)]; if (advantage.Investigation) rolls.push(studyDice.die(20));
          const floor=checkFloor.Investigation, modifier=mod.Investigation, dc=15;
          const total=Math.max(floor,...rolls)+modifier;
          need(Number.isFinite(total) && reader.actor.exhaust===0,'unbound Study check');
          checks.push({payer:actor,pick:config.reader,rolls,modifier,floor,dc,total,at:clock()});
          return {ok:total>=dc,source:'XPHB Study /action/41; fixture cipher DC15'};
        },
        communication:({actor,recipient,op})=>({ok:op==='executeSpeech' && zone(actor)===zone(recipient) &&
          inventory.forActor(actor).read().canSpeak && !incapacitated(subject.actor)})
      }})});
  const [subject,reader] = party.actors, info=party.information, a=subject.actor, patient=reader.actor;
  const actors = {[C]:a,[R]:patient}, con = concentrationOf(a);
  // Alternate reader's explicit pre-episode use, independent of earlier Prayer.
  if (patient.p.cls==='Cleric' && spec.tasks.includes('recovery')) {
    Object.assign(prayerInitial[R],{channelSpent:patient.channel,channelSpentAt:-HOUR});
    patient.channel=0;
  }
  const facts = id => info.projectDecision(id).facts;
  const meta = {edition:party.edition,sourceRef:SOURCE,testRefs:['tests/test_adventure_preparation_study.py'],propose:()=>[]};
  const ok = () => ({ok:true});
  const plain = channel => ({channel,duration:TURN,payment:null});
  const edges = [['camp','archive'],['archive','camp']].map(([from,to])=>({id:`${from}-${to}`,from,to,sourceRef:SOURCE}));
  const walk = {...meta,id:'walk',precheck:()=>plain('movement'),begin:ok,resolve:ctx=>{
    const from=zone(ctx.actorId),to=ctx.attempt.to,edge=edges.find(e=>e.from===from && e.to===to);
    need(edge,'no such edge');return {ok:true,effects:[{kind:'transfer',mode:'movement',from,to,edgeId:edge.id,
      ids:[ctx.actorId],capacity:1,loads:[{id:ctx.actorId,units:1}]}]};
  }};
  const research = {...meta,id:'research',precheck:()=>plain('main'),begin:()=>({ok:true,apply:true}),resolve:ok,
    apply:ctx=>need(info.charge(pending,{actorId:ctx.actorId,method:ctx.attempt.method,startedAt:ctx.startedAt,
      seconds:ctx.plan.duration,actionId:ctx.actionId}),'unpaid information reservation')};

  let chest, light=null, vision=null, lastResult=null, attackResult=null, prayer=null;
  const distance = id => id===C ? 0 : zone(C)===zone(id) ? 5 : 35;
  const concentrationSpells = [INVISIBILITY,GREATER,'Wall of Force'];
  const read = goal => {
    switch(goal) {
      case 'seal': return chest.enchanted && clock()>=chest.suppressedUntil;
      case 'conceal': case 'activeConceal': return !con.invisible(R,clock()); // seen, not heard
      case 'sun': return !!light && clock()<light.until && Math.abs(50-light.center)<=light.radius;
      case 'night': return vision?.target===R && clock()<vision.until ? vision.feet : 0;
      case 'wound': return patient.hp;
      case 'barrier': return con.barrier(clock()) ? 10 : 20;
      case 'spot': return null; // the observation of an invisible witness is not bound
      default: throw Error(`unknown service ${goal}`);
    }
  };
  const quoteSlot = claim => subject.io.enumerate({claim},subject.io.snapshot())[0];
  const cast = {...meta,id:'cast',precheck:(o,d)=>{
    const q=quoteSlot(d.claim);
    need(q && q.cost.duration===TURN && zone(C)==='camp' && distance(R)<=5 && patient.hp>0,'invalid short service cast');
    return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim:d.claim}};
  },begin:ctx=>({ok:true,apply:concentrationSpells.includes(ctx.plan.payment.claim.spell)}),
  resolve:()=>({ok:true,apply:true}),apply:ctx=>{
    need(ctx.paid && ctx.actorId===C && distance(R)<=5 && patient.hp>0,'no matching payment/live target');
    const {spell,rank}=ctx.plan.payment.claim;
    if(ctx.phase==='begin') { con.start(spell);return; }
    const result={};
    switch(spell) {
      case 'Healing Word': case 'Cure Wounds': case 'Mass Healing Word': {
        const count=spell==='Mass Healing Word'?2+rank-3:2*rank;
        result.rolls=Array.from({length:count},()=>dice.die(spell==='Cure Wounds'?8:4));
        result.hpRegained=healAmount(patient,result.rolls.reduce((s,n)=>s+n,a.p.prime));break;
      }
      case 'Daylight': light={center:0,radius:60,until:ctx.now+HOUR};result.until=light.until;break;
      case 'Darkvision': vision={target:R,feet:150,until:ctx.now+8*HOUR};result.until=vision.until;break;
      case 'Knock': chest.suppressedUntil=ctx.now+600;result.suppressedUntil=chest.suppressedUntil;break;
      case 'Dispel Magic': chest.enchanted=false;result.ended='Arcane Lock';break;
      case 'Wall of Force': case INVISIBILITY: case GREATER:
        result.until=con.finish(spell,R,ctx.now);break;
      default: throw Error(`no effect handler: ${spell}`);
    }
    lastResult={action:ctx.actionId,...result};
  }};
  const drill = {...meta,id:'drill',precheck:o=>{need(o.actorId===R,'drill belongs to the reader');return plain('main');},begin:ok,
    resolve:()=>({ok:true,apply:true}),apply:ctx=>{
      // Unarmed Attack against an inert practice prop. Observe the attack roll,
      // not damage or adjudication of a full fight. The prop cannot see.
      const wasInvisible=con.invisible(R,ctx.now), rolls=[dice.die(20)];
      if(wasInvisible) rolls.push(dice.die(20));
      con.targetActed(R,ctx.now,'attack-roll');
      attackResult={action:ctx.actionId,at:ctx.now,payer:R,rolls,natural:Math.max(...rolls),wasInvisible};
    }};
  // The native quote is for the whole spell. Occupy each actual Magic action;
  // pay only when the last action resolves with concentration intact.
  const prayerTurn = {...meta,id:'prayer-turn',precheck:(o,d)=>{
    need(o.actorId===C && prayer && d.index===prayer.turns.length && clock()===prayer.start+d.index*TURN,
      'not the next Magic action');
    return {...plain('main'),onInterrupt:true,
      payment:d.index===prayer.required-1 ? {timing:'success',claim:prayer.claim} : null};
  },begin:ctx=>({ok:true,apply:ctx.attempt.index===0}),interrupt:ok,
  resolve:()=>({ok:con.maintains(PRAYER),reason:'casting concentration lost',apply:true}),apply:ctx=>{
    if(ctx.phase==='begin') {
      con.start(PRAYER);prayer.readerVisibleAtStart=!con.invisible(R,ctx.now);return;
    }
    prayer.turns.push({action:ctx.actionId,at:ctx.startedAt});
    for(const id of prayer.targets) if(distance(id)>PRAYER_RANGE || actors[id].dead) prayer.excluded.add(id);
    if(prayer.turns.length!==prayer.required) return;
    need(ctx.paid,'last Magic action did not pay');
    const recipients=[];
    for(const id of prayer.targets) {
      if(prayer.excluded.has(id) || !history.read(id).eligible) continue;
      recipients.push({id,...prayerBenefit(actors[id],prayer.claim.rank,dice,healAmount)});
      history.affected(id);
    }
    con.end();
    lastResult={action:ctx.actionId,recipients};
  }};
  const sortSupplies = {...meta,id:'sort-supplies',precheck:()=>plain('main'),begin:ok,resolve:ok};
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,io:m.io,identity:m.identity,zone:'camp'})),
    zones:['camp','archive'].map(id=>({id,sourceRef:SOURCE})),edges,adapters:[walk,research,cast,drill,prayerTurn,sortSupplies],
    knowledgeView:facts,geometry:{sense:({actorId})=>({at:zone(actorId)})},sourceSnapshot:party.sourceSnapshot});
  inventory.bindSession(session);
  function advance(to) { session.advanceTo(to); con.expire(to); }
  function perform(q) {
    const id=session.start(q);advance(clock()+q.duration);
    const event=session.audit().findLast(e=>e.actionId===id && ['completion','failure','interruption'].includes(e.type));
    need(event?.type==='completion',event?.reason??'no completed action');return id;
  }
  const moveQuote = to => session.quotes(R,{adapterId:'walk',to})[0];
  const move = to => perform(moveQuote(to));
  function inform(method,args={}) {
    const before=new Set(facts(R).map(f=>f.id));
    const b=info.prepare({actor:R,opportunity:method,args});need(b.status==='pending',`no ${method} reservation: ${b.event?.status}`);
    pending=b.handle;perform(session.quotes(R,{adapterId:'research',method})[0]);pending=null;
    const e=info.finish(b.handle,{status:'completed'});
    need(['resolved','failed'].includes(e.status),`${method}: ${e.gap??e.reason??e.status}`);
    const receipt=method==='report'?info.receive(e):null;
    information.push({method,status:e.status,at:e.at,cost:e.trace.costs[0],receive:receipt?.status??null,
      learned:(receipt?.facts??facts(R).filter(f=>!before.has(f.id))).map(f=>[f.predicate,f.value])});
  }
  const slots = () => a.slots.slice();
  const initialState = subject.access();
  const initial = {ordinary:initialState.ordinaryPrepared,fixed:initialState.fixedPrepared,always:initialState.alwaysPrepared,
    slots:slots(),ability:a.p.prime,book:initialState.longBook};
  const stock=subject.sourceInventory.filter(g=>g.families?.includes('slot'));
  const pool=cls==='Wizard'?initialState.longBook:stock.filter(g=>g.basis==='class-list').map(g=>g.resource);
  initial.servicePool=Object.fromEntries(Object.entries(resources).map(([goal,names])=>[goal,names.filter(n=>pool.includes(n))]));
  function options(names) {
    const result=[];
    for(const spell of names) for(const g of stock.filter(g=>g.resource===spell && a.prepared.has(spell))) {
      const claim={grantId:g.grantId,spell,route:'slot'};
      for(const q of subject.io.enumerate({claim},subject.io.snapshot())) result.push({g,q,claim:{...claim,rank:q.cost.rank}});
    }
    return result.sort((x,y)=>x.q.cost.rank-y.q.cost.rank);
  }
  const paymentFor = ({claim,q,g},result) => ({spell:claim.spell,rank:q.cost.slotRank,channel:q.cost.channel,basis:g.basis,
    rule:g.ruleRef.name,printing:g.printRef.pointer,...result});
  function damageCaster() {
    const hp=a.hp, before=a.con;
    a.hit(Math.min(hp-1,50),hazardDice);
    return {at:clock(),amount:hp-a.hp,dc:Math.min(30,Math.max(10,Math.floor((hp-a.hp)/2))),before,after:a.con};
  }
  function executePrayer(chosen, ids) {
    need(new Set(ids).size===ids.length && ids.length<=5,'invalid Prayer recipient list');
    const targets=ids.filter(id=>history.read(id).eligible && distance(id)<=PRAYER_RANGE && !actors[id].dead);
    const casting={started:null,finished:null,turns:[],requiredSeconds:chosen.q.cost.duration,targets,
      previousConcentration:a.con,excluded:[],interruption:null,rangeEvents:[]};
    if(!targets.length || chosen.q.cost.duration>(spec.prayerWindow??Infinity)) {
      advance(clock()+TURN);
      return {status:targets.length?'too-late':'no-eligible-target',casting,payment:null};
    }
    casting.started=clock();
    prayer={claim:chosen.claim,start:clock(),required:chosen.q.cost.duration/TURN,turns:casting.turns,targets,excluded:new Set()};
    const halfway=prayer.required/2;
    for(let index=0;index<prayer.required;index++) {
      if(index>0) a.round(); // the first turn is already open for service quotes
      try {
        if(!quoteSlot(prayer.claim) || (index>0 && !con.maintains(PRAYER))) {
          casting.interruption={reason:'cannot-continue',at:clock()};break;
        }
        if(index===halfway && spec.castingEvent==='other-action') {
          con.end();
          const action=perform(session.quotes(C,{adapterId:'sort-supplies'})[0]);
          casting.interruption={reason:'missed-magic-action',action,at:clock()};break;
        }
        const destination=spec.castingEvent==='range'?(index===halfway?'archive':index===halfway+1?'camp':null):null;
        const movement=destination?session.start(moveQuote(destination)):null;
        const q=session.quotes(C,{adapterId:'prayer-turn',index})[0];
        if(index===halfway && spec.castingEvent==='damage') {
          const action=session.start(q);advance(clock()+TURN/2);
          casting.damage=damageCaster();
          if(!con.maintains(PRAYER)) {
            need(session.interrupt(C,'casting concentration lost',SOURCE),'missing interrupted Magic action');
            casting.interruption={reason:'lost-concentration',action,at:clock()};break;
          }
          advance(clock()+TURN/2);
          need(prayer.turns.length===index+1,'uncompleted Magic action after damage');
        } else perform(q);
        if(movement) casting.rangeEvents.push({action:movement,at:clock(),id:R,distance:distance(R)});
      } finally { endTurn(a); }
    }
    casting.finished=clock();casting.excluded=[...prayer.excluded];casting.readerVisibleAtStart=prayer.readerVisibleAtStart;
    const completed=casting.turns.length===prayer.required;
    prayer=null;
    if(!completed) { con.end();return {status:'casting-interrupted',casting,payment:null}; }
    const action=casting.turns.at(-1).action;
    const paid=session.audit().findLast(e=>e.type==='payment' && e.actionId===action);
    need(lastResult?.action===action && paid?.accepted && paid.phase==='success','missing same-action Prayer benefit/payment');
    return {status:'executed',casting,payment:paymentFor(chosen,{...lastResult,channel:'main',paidAt:paid.at})};
  }
  function service(goal,station) {
    if (goal==='seal') chest={enchanted:true,suppressedUntil:0}; // distinct chest each shift
    if (goal==='wound') patient.hit(Math.min(16,patient.hp-1),dice);
    const isPrayer=goal==='recovery', ids=spec.targets??[R];
    if(isPrayer) for(const id of ids) { const t=actors[id]; t.hit(Math.min(25,t.hp-1),dice); }
    const state = () => isPrayer ? Object.fromEntries(ids.map(id=>[id,{hp:actors[id].hp,hitDice:actors[id].hd,
      channel:actors[id].channel,inspiration:actors[id].inspire,slots:actors[id].slots.slice(),...history.read(id)}])) : read(goal);
    const before=state(), at=clock(), balance=slots();
    a.round();
    const names=goal==='activeConceal'?[GREATER,INVISIBILITY]:resources[goal];
    const paths=options(names), prepared=names.filter(n=>a.prepared.has(n));
    const unbound=paths.filter(p=>!supported(p.claim.spell));
    const gaps=[...new Set(unbound.map(p=>p.claim.spell))];
    const usable=paths.filter(p=>supported(p.claim.spell) && (!isPrayer || p.claim.rank>=(spec.minPrayerRank??2)));
    const chosen=(goal==='activeConceal'&&usable.find(p=>p.claim.spell===GREATER))||usable[0];
    let status, payment=null, casting=null, observation=null;
    try {
      if(goal==='night' && before===150) { advance(at+TURN);status='still-active'; }
      else if(chosen && isPrayer) {
        need(chosen.q.cost.duration===PRAYER_SECONDS && chosen.q.cost.cast.timing.requiresCastingConcentration,'unexpected Prayer timing');
        ({status,casting,payment}=executePrayer(chosen,ids));
      } else if(chosen) {
        const quote=session.quotes(C,{adapterId:'cast',claim:chosen.claim}).find(t=>t.path===chosen.q.path);
        const action=perform(quote);need(lastResult?.action===action,'missing same-action effect');
        payment=paymentFor(chosen,lastResult);
        status='executed';
      } else {
        advance(at+TURN);
        status=gaps.length?'missing-effect':!prepared.length?'not-prepared':
          prepared.every(n=>!balance.slice(Math.max(a.w.spells[n].level,spec.minPrayerRank??0)-1).some(v=>v>0))?'out-of-slots':'unbound-payment';
      }
    } finally { if(!casting?.turns.length) endTurn(a); }
    if(goal==='activeConceal') {
      const afterCast=read(goal);
      const damage=payment && spec.castingEvent==='damage'?damageCaster():null;
      patient.round();
      try { perform(session.quotes(R,{adapterId:'drill'})[0]); } finally { endTurn(patient); }
      observation={afterCast,damage,attack:attackResult};
    }
    const after=state(), end=clock();
    if(observation && payment?.spell===GREATER && con.invisible(R,clock())) {
      advance(payment.until-1);observation.beforeExpiry=read(goal);
      advance(payment.until);observation.atExpiry=read(goal);
    }
    const measured=isPrayer?(payment?.recipients.length??0)>0:goal==='wound'?after>before:goal==='sun'?after:
      goal==='night'?after===150:goal==='barrier'?after<20:after===false;
    services.push({station,goal,at,end,status,met:['missing-effect','unbound-payment'].includes(status)?null:measured,
      before,after,prepared,missing:gaps,payment,slotsBefore:balance,slotsAfter:slots(),
      ...(casting && {casting}),...(observation && {observation}),
      ...(unbound.length && {unboundQuotes:unbound.map(p=>({...paymentFor(p),seconds:p.q.cost.duration}))})});
  }
  function finishRest(id) {
    const e=party.rests.apply(party.rests.finish(id).recovery).event;need(e,'unapplied physical rest');
    history.observeRest(e);return e;
  }
  const bookReadable = n => inventory.forActor(C).readableBook(C,{resource:n,route:'preparation'});
  // Identical opening work; earlier spending survives failures of study, report or rest.
  service('seal','opening');service('wound','opening');
  inform('observe');
  if(spec.study) {
    move('archive');inform('investigate');
    const clues=facts(R).filter(f=>f.subject==='duty-note');
    if(spec.meet) move('camp');
    if(clues.length) inform('report',{to:C,factIds:clues.map(f=>f.id)});
  }
  const restStart=clock(), restSlots=slots(), restHP=a.hp;
  const kind=spec.window==='short'?'short':'long';
  party.rests.begin(C,kind);
  let e=null;
  if(spec.window==='interrupted') {
    advance(clock()+1800);a.hit(1,dice);need(a.hp<restHP,'fixture interruption did no damage');
    const handle=party.rests.interrupt(C,{kind:'damage',damage:restHP-a.hp,sourceRef:SOURCE});
    need(!handle,'unexpected short-rest benefit');party.rests.abandon(C);
  } else {
    advance(clock()+(kind==='short'?HOUR:8*HOUR));
    // Native physical short rest auto-selects the optional Arcane Recovery.
    // In this local case the Wizard cannot study the missing book: suppress
    // that choice, without marking the feature as really spent.
    const skipRecovery=kind==='short' && cls==='Wizard' && !pool.some(bookReadable) && !a.used.has('recovery');
    if(skipRecovery) a.used.add('recovery');
    try { e=finishRest(C); } finally { if(skipRecovery) a.used.delete('recovery'); }
  }
  const seen=facts(C), s=subject.access();
  const available=cls==='Wizard'?pool.filter(bookReadable):pool;
  const bookAvailable=cls==='Wizard'?available.length>0:null;
  const budget=!e?0:e.kind==='short-rest'?(cls==='Wizard' && s.level>=5?1:0):
    ['Ranger','Paladin'].includes(cls)?1:cls==='Wizard'||s.fullLongPreparation?s.ordinaryPrepared.length:0;
  const next=decide({facts:spec.adapt?seen:[],ordinary:s.ordinaryPrepared,prepared:s.prepared,pool:available,budget});
  if(budget) subject.prepare(e,next);
  const final=subject.access().ordinaryPrepared;
  const window={kind:spec.window,started:restStart,at:clock(),completed:e?.kind??null,receipt:e?.id??null,
    recovery:e?.recoveryEvidence.method??null,hp:[restHP,a.hp],slotsBefore:restSlots,slotsAfter:slots(),budget,bookAvailable,
    known:seen.map(f=>[f.predicate,f.value]),added:final.filter(n=>!s.ordinaryPrepared.includes(n)),
    dropped:s.ordinaryPrepared.filter(n=>!final.includes(n))};
  if(zone(R)!=='camp') move('camp'); // too late for the report
  const stations=['first','repeat'];
  if(spec.tasks.includes('barrier') || spec.recipientRest) stations.push('third');
  for(const station of stations) {
    if(station==='third' && spec.recipientRest) {
      const started=clock(), before=history.read(R), hp=patient.hp;
      party.rests.begin(R,spec.recipientRest);advance(clock()+(spec.recipientRest==='long'?8*HOUR:HOUR));
      const event=finishRest(R);
      recipientRests.push({started,at:event.at,id:event.actorId,kind:event.kind,receipt:event.id,
        recovery:event.recoveryEvidence.method,hp:[hp,patient.hp],before,after:history.read(R)});
    } else if(station!=='first') advance(clock()+HOUR+1); // elapsed time is not a rest
    for(const goal of spec.tasks) service(goal,station);
  }
  return {initial,result:{id:spec.id,checkSeed:spec.checkSeed,checks,information,window,services,prayerInitial,recipientRests,elapsed:clock()}};
}

async function main() {
  const dir=process.argv[2],config=JSON.parse(readFileSync(0,'utf8'));
  const load=p=>import(pathToFileURL(resolve(dir,p)));
  const modules=await Promise.all(['party_source','native','casting_inventory','information','session_core'].map(n=>load(`adventure/${n}.mjs`)));
  const api=Object.assign({},...modules,await load(config.healing));
  const selected=config.cases?config.cases.map(id=>{const row=cases.find(c=>c.id===id);need(row,`unknown case: ${id}`);return row;}):cases;
  const runs=selected.map(s=>episode(api,config,s));
  need(runs.every(r=>JSON.stringify(r.initial)===JSON.stringify(runs[0].initial)),'case changed initial build');
  console.log(JSON.stringify({initial:runs[0].initial,cases:runs.map(r=>r.result)}));
}
if(import.meta.url===pathToFileURL(resolve(process.argv[1])).href) await main();
