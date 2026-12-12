// Referee side. Load only the addressed party edition; never pass the packet,
// true itinerary, other actors' journals or future rolls to the loadout policy.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const need = (ok, reason) => { if (!ok) throw Error(reason); };
const HOUR = 3600, SOURCE = 'fixture:preparation-study-v1', C = 'caster', R = 'reader';
const resources = {
  seal:['Knock','Dispel Magic'], conceal:['Invisibility','Greater Invisibility'],
  sun:['Daylight'], night:['Darkvision'], wound:['Cure Wounds','Healing Word','Mass Healing Word'],
  barrier:['Wall of Force'], recovery:['Prayer of Healing']
};
const missingEffects = new Set(['Prayer of Healing','Greater Invisibility']);
const orders = {relay:['seal','conceal','night'], clinic:['sun','night','wound'], containment:['barrier'], respite:['recovery']};
const variants = {
  targeted:{}, baseline:{adapt:false}, vague:{lore:'general'}, missed:{meet:false}, blind:{study:false},
  short:{window:'short'}, interrupted:{window:'interrupted'}, 'failed-check':{checkSeed:1}
};
export const cases = Object.entries(orders).flatMap(([order, tasks]) =>
  Object.entries(variants).filter(([v]) => ['relay','clinic'].includes(order) || v==='targeted').map(([v, changes]) =>
    ({id:`${order}-${v}`, tasks, adapt:true, lore:'local', meet:true, study:true, window:'long', checkSeed:2, ...changes})));

// Prefer existing coverage. Otherwise add a supported response to the first
// outstanding request, replacing the last ordinary position not needed by the
// report. This is one explicit policy, not exhaustive search or a utility fit.
export function decide({facts, ordinary, prepared, pool, budget}) {
  const next = [...ordinary], fixed = prepared.filter(n => !ordinary.includes(n));
  const requests = facts.filter(f => f.predicate==='serviceClaim').map(f => resources[f.value]);
  const protect = new Set(requests.flat().filter(n => !missingEffects.has(n)));
  for (const options of requests) {
    if (options.some(n => !missingEffects.has(n) && (next.includes(n) || fixed.includes(n)))) continue;
    const add = options.find(n => pool.includes(n) && !missingEffects.has(n));
    const i = next.findLastIndex(n => !protect.has(n));
    if (budget && add && i>=0) { next[i]=add; budget--; }
  }
  return next;
}

function episode(api, config, spec) {
  const {openParty,Dice,createCastingInventory,createInformationState,createInformationResolver,AdventureSession,healAmount,endTurn} = api;
  let session, pending, offer;
  const clock = () => session?.now ?? 0, zone = id => session?.position(id).at ?? 'camp';
  // Separate dice streams keep an earlier healing roll from changing the
  // counterfactual Study roll. Neither is a prescribed natural die result.
  const dice = new Dice(101), studyDice = new Dice(spec.checkSeed);
  const cls = config.pick.split(':')[0];
  const items = [{id:'pouch',kind:'component-pouch',holder:C,sourceRef:SOURCE}];
  if (cls==='Wizard') items.push({id:'book',kind:'spellbook',owner:C,holder:C,sourceRef:SOURCE});
  if (cls==='Artificer') items.push({id:'tools',kind:'plain',uid:"Tinker's Tools|XPHB",held:true,holder:C,sourceRef:SOURCE});
  const inventory = createCastingInventory({actors:[C,R].map(id => ({id,hands:2,canSpeak:true,sourceRef:SOURCE})),
    items,clock,locate:zone,withinReach:({actorId,at})=>zone(actorId)===at,accepts:()=>true});
  const member = (id,pick) => ({id,pick,inventory:inventory.forActor(id),lastLongRestFinished:-16*HOUR});
  const caster = member(C,config.pick);
  if (cls==='Wizard') caster.scribing={bookId:'book',workZone:'camp',sourceRef:SOURCE};
  const checks=[], information=[], services=[];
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
          inventory.forActor(actor).read().canSpeak && subject.actor.hp>0 && !subject.actor.dead})
      }})});
  const [subject,reader] = party.actors, info=party.information, a=subject.actor, patient=reader.actor;
  const facts = id => info.projectDecision(id).facts;
  const meta = {edition:party.edition,sourceRef:SOURCE,testRefs:['tests/test_adventure_preparation_study.py'],propose:()=>[]};
  const ok = () => ({ok:true});
  const plain = channel => ({channel,duration:6,payment:null});
  const edges = [['camp','archive'],['archive','camp']].map(([from,to])=>({id:`${from}-${to}`,from,to,sourceRef:SOURCE}));
  const walk = {...meta,id:'walk',precheck:()=>plain('movement'),begin:ok,resolve:ctx=>{
    const from=zone(ctx.actorId),to=ctx.attempt.to,edge=edges.find(e=>e.from===from && e.to===to);
    need(edge,'no such edge');return {ok:true,effects:[{kind:'transfer',mode:'movement',from,to,edgeId:edge.id,
      ids:[ctx.actorId],capacity:1,loads:[{id:ctx.actorId,units:1}]}]};
  }};
  const research = {...meta,id:'research',precheck:()=>plain('main'),begin:()=>({ok:true,apply:true}),resolve:ok,
    apply:ctx=>need(info.charge(pending,{actorId:ctx.actorId,method:ctx.attempt.method,startedAt:ctx.startedAt,
      seconds:ctx.plan.duration,actionId:ctx.actionId}),'unpaid information reservation')};

  // All casting points/creatures below are visible and within touch at the
  // bench. The sunlight meter is 50 ft away in unobstructed space. The runner
  // is passive. No alternative senses, dispelling, overlapping wards or combat.
  let chest, light=null, vision=null, concentration=null, lastResult=null;
  const active = kind => concentration?.kind===kind && concentration.until>clock() && a.con===kind;
  const read = goal => {
    switch(goal) {
      case 'seal': return chest.enchanted && clock()>=chest.suppressedUntil;
      case 'conceal': return !(active('Invisibility') && concentration.target===R); // seen, not heard
      case 'sun': return !!light && clock()<light.until && Math.abs(50-light.center)<=light.radius;
      case 'night': return vision?.target===R && clock()<vision.until ? vision.feet : 0;
      case 'wound': return patient.hp;
      // Straight unobstructed 20-ft probe from outside the dome to its center.
      // Return actual traversable distance, not the number of spells paid.
      case 'barrier': return active('Wall of Force') ? 20-concentration.radius : 20;
      case 'recovery': return null; // no target short-rest-benefits adapter
      default: throw Error(`unknown service ${goal}`);
    }
  };
  const cast = {...meta,id:'cast',precheck:(o,d)=>{
    const q=subject.io.enumerate({claim:d.claim},subject.io.snapshot())[0];
    need(q && q.cost.duration===6 && zone(C)==='camp' && zone(C)===zone(R),'invalid short service cast');
    return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim:d.claim}};
  },begin:ok,resolve:()=>({ok:true,apply:true}),apply:ctx=>{
    need(ctx.paid && ctx.actorId===C && zone(C)===zone(R) && patient.hp>0,'no matching payment/live target');
    const {spell,rank}=ctx.plan.payment.claim;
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
      case 'Wall of Force': case 'Invisibility':
        a.con=spell;concentration={kind:spell,target:R,radius:10,until:ctx.now+(spell==='Invisibility'?HOUR:600)};
        result.until=concentration.until;break;
      default: throw Error(`no effect handler: ${spell}`);
    }
    lastResult={action:ctx.actionId,...result};
  }};
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,io:m.io,identity:m.identity,zone:'camp'})),
    zones:['camp','archive'].map(id=>({id,sourceRef:SOURCE})),edges,adapters:[walk,research,cast],
    knowledgeView:facts,geometry:{sense:({actorId})=>({at:zone(actorId)})},sourceSnapshot:party.sourceSnapshot});
  inventory.bindSession(session);
  function advance(to) {
    if (concentration && concentration.until<=to) {
      session.advanceTo(concentration.until); if (a.con===concentration.kind) a.con=''; concentration=null;
    }
    session.advanceTo(to);
  }
  function perform(q) {
    const id=session.start(q);advance(clock()+q.duration);
    const event=session.audit().find(e=>e.actionId===id && ['completion','failure'].includes(e.type));
    need(event?.type==='completion',event?.reason??'no completed action');return id;
  }
  const move = to => perform(session.quotes(R,{adapterId:'walk',to})[0]);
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
  function options(goal) {
    const result=[];
    for(const spell of resources[goal]) for(const g of stock.filter(g=>g.resource===spell && a.prepared.has(spell))) {
      const claim={grantId:g.grantId,spell,route:'slot'};
      for(const q of subject.io.enumerate({claim},subject.io.snapshot())) result.push({g,q,claim:{...claim,rank:q.cost.rank}});
    }
    return result.sort((x,y)=>x.q.cost.rank-y.q.cost.rank);
  }
  // One actual six-second opportunity per request. Open a native turn once,
  // never refresh action resources inside quotes. Missing target mechanics
  // are not paid as if implemented. A live prior effect needs no second slot.
  function service(goal,station) {
    if (goal==='seal') chest={enchanted:true,suppressedUntil:0}; // distinct chest each shift
    if (goal==='wound') patient.hit(Math.min(16,patient.hp-1),dice);
    const before=read(goal), at=clock(), balance=slots();
    a.round();
    const paths=options(goal), chosen=paths.find(p=>!missingEffects.has(p.claim.spell));
    const prepared=resources[goal].filter(n=>a.prepared.has(n));
    const gaps=paths.filter(p=>missingEffects.has(p.claim.spell)).map(p=>p.claim.spell);
    let status, payment=null;
    try {
      if(goal==='night' && before===150) { advance(at+6);status='still-active'; }
      else if (chosen) {
        const {claim,q,g}=chosen;
        const quote=session.quotes(C,{adapterId:'cast',claim}).find(t=>t.path===q.path);
        const action=perform(quote);need(lastResult?.action===action,'missing same-action effect');
        payment={spell:claim.spell,rank:q.cost.slotRank,channel:q.cost.channel,basis:g.basis,rule:g.ruleRef.name,
          printing:g.printRef.pointer,...lastResult};
        status='executed';
      } else {
        advance(at+6);
        status=gaps.length?'missing-effect':!prepared.length?'not-prepared':
          prepared.every(n=>!balance.slice(a.w.spells[n].level-1).some(v=>v>0))?'out-of-slots':'unbound-payment';
      }
    } finally { endTurn(a); }
    const after=read(goal);
    const measured=goal==='wound'?after>before:goal==='sun'?after:goal==='night'?after===150:
      goal==='barrier'?after<20:goal==='recovery'?false:!after;
    services.push({station,goal,at,status,met:['missing-effect','unbound-payment'].includes(status)?null:measured,
      before,after,prepared,missing:[...new Set(gaps)],payment,slotsBefore:balance,slotsAfter:slots()});
  }
  // The identical opening work is before archive access. Earlier spending is
  // retained even if the subsequent investigation, report or rest fails.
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
    e=party.rests.apply(party.rests.finish(C).recovery).event;need(e,'unapplied physical rest');
  }
  const seen=facts(C), s=subject.access();
  const budget=!e?0:e.kind==='short-rest'?(cls==='Wizard' && s.level>=5?1:0):
    ['Ranger','Paladin'].includes(cls)?1:cls==='Wizard'||s.fullLongPreparation?s.ordinaryPrepared.length:0;
  const next=decide({facts:spec.adapt?seen:[],ordinary:s.ordinaryPrepared,prepared:s.prepared,pool,budget});
  if(budget) subject.prepare(e,next);
  const final=subject.access().ordinaryPrepared;
  const window={kind:spec.window,started:restStart,at:clock(),completed:e?.kind??null,receipt:e?.id??null,
    recovery:e?.recoveryEvidence.method??null,hp:[restHP,a.hp],slotsBefore:restSlots,slotsAfter:slots(),budget,
    known:seen.map(f=>[f.predicate,f.value]),added:final.filter(n=>!s.ordinaryPrepared.includes(n)),
    dropped:s.ordinaryPrepared.filter(n=>!final.includes(n))};
  if(zone(R)!=='camp') move('camp'); // too late for a report at the window
  for(const station of (spec.tasks.includes('barrier')?['first','repeat','third']:['first','repeat'])) {
    if(station!=='first') advance(clock()+HOUR+1); // quiet elapsed time, not a declared rest
    for(const goal of spec.tasks) service(goal,station);
  }
  return {initial,result:{id:spec.id,checkSeed:spec.checkSeed,checks,information,window,services,elapsed:clock()}};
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
