// Local fixtures on actual Cold actors. The build is already fixed when this
// entry point receives a scene. Nothing here can change a source selection.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const dir = process.argv[2], config = JSON.parse(readFileSync(0, 'utf8'));
const load = p => import(pathToFileURL(resolve(dir, p)));
const [{openParty}, {Actor, Dice}, {createCastingInventory}, {createInformationState, createInformationResolver},
  {AdventureSession}, {healAmount, endTurn}] = await Promise.all([
  ...['party_source', 'native', 'casting_inventory', 'information', 'session_core'].map(n => load(`adventure/${n}.mjs`)),
  load(config.healing),
]);
const SOURCE = 'fixture:bard-trajectory-study-v1';
const C = 'bard', P = 'patient', CAMP = 'camp', LEDGE = 'ledge';
const TURN = 6, HOUR = 3600;
const WORD = 'Healing Word', HEAL = 'Heal', STEP = 'Misty Step', DOOR = 'Dimension Door';
const need = (ok, why) => { if (!ok) throw Error(why); };

function episode(spec) {
  const dice = new Dice(413);
  let session, pending, lastEffect;
  const clock = () => session?.now ?? 0;
  const at = id => session?.position(id).at ?? CAMP;
  const inventory = createCastingInventory({actors: [C, P].map(id => ({id, hands:2, canSpeak:true, sourceRef:SOURCE})),
    items:[], clock, locate:at, withinReach:({actorId,at:zone}) => at(actorId) === zone, accepts:() => true});
  const member = (id, pick) => ({id, pick, inventory:inventory.forActor(id), lastLongRestFinished:-16*HOUR});
  const party = openParty({members:[member(C,config.pick), member(P,config.reader)], clock, dice, createInformationState,
    bindInformation: state => createInformationResolver({state, opportunities:[{id:'survey',label:'Visible local cue',method:'observe'}],
      adapters:{now:clock,
        quote:({actor,at:offeredAt}) => ({ok:actor===C, token:{actor,offeredAt}}),
        pay:({token,reservation:r}) => ({ok:token.actor===r.actorId && token.offeredAt===r.startedAt,
          costs:[{payer:r.actorId,channel:'main',seconds:r.seconds,action:r.actionId}]}),
        geometry:({actor}) => ({ok:at(actor)===CAMP, scope:spec.distance===undefined?'triage':'gap',senses:['sight']}),
        perceive:({scope}) => ({observations:[scope==='gap' ?
          {sense:'sight', subject:LEDGE, predicate:'distanceFeet', value:spec.distance} :
          {sense:'sight', subject:P, predicate:'visibleInjury', value:'severe'}]}),
      }})});
  const [bard, patient] = party.actors;
  const a = bard.actor, target = patient.actor, info = party.information;
  need(a instanceof Actor && target instanceof Actor && a.p.cls==='Bard', 'missing native bodies');
  const facts = (id=C) => info.projectDecision(id).facts;
  const balance = () => a.slots.slice();
  const wound = amount => target.hit(Math.min(amount,target.hp-1),dice);
  const visibleTarget = () => at(C)===at(P) && !target.dead && target.hp>0; // same lit zone, 5 feet apart
  const quoteSlot = claim => bard.io.enumerate({claim},bard.io.snapshot())[0];
  const ok = () => ({ok:true});
  const meta = {edition:party.edition, sourceRef:SOURCE, testRefs:['tests/test_adventure_bard_study.py'], propose:()=>[]};
  const survey = {...meta, id:'survey', precheck:() => ({channel:'main',duration:TURN,payment:null}),
    begin:() => ({ok:true,apply:true}), resolve:ok, apply:ctx => {
      need(info.charge(pending,{actorId:ctx.actorId,method:'observe',startedAt:ctx.startedAt,
        seconds:ctx.plan.duration,actionId:ctx.actionId}),'no survey payment');
    }};
  const cast = {...meta, id:'cast', precheck:(_,attempt) => {
    const q = quoteSlot(attempt.claim);
    need(q?.cost.duration===TURN && at(C)===CAMP, 'no payable local spell');
    const {spell} = attempt.claim;
    if (spell===STEP || spell===DOOR) {
      const distance = facts().find(f=>f.subject===LEDGE && f.predicate==='distanceFeet')?.value;
      need(at(P)!==LEDGE && typeof distance==='number' && distance==spec.distance &&
        distance<=(spell===STEP?30:500), 'not an observed empty destination in range');
    } else need([HEAL,WORD].includes(spell) && visibleTarget(), 'not a visible wounded target in range');
    return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim:attempt.claim}};
  }, begin:ok, resolve:ctx => {
    const {spell} = ctx.plan.payment.claim;
    if (spell===STEP || spell===DOOR) {
      need(ctx.paid && at(C)===CAMP && at(P)!==LEDGE,'invalid teleport landing');
      return {ok:true, effects:[{kind:'transfer',mode:'teleport',from:CAMP,to:LEDGE,ids:[C],capacity:1,loads:[{id:C,units:1}]}]};
    }
    return {ok:true,apply:true};
  }, apply:ctx => {
    need(ctx.paid && visibleTarget(),'healing without a matching payment/live target');
    const {spell,rank,route} = ctx.plan.payment.claim;
    const rolls = spell===WORD ? Array.from({length:2*rank},()=>dice.die(4)) : [];
    const healing = spell===WORD ? rolls.reduce((sum,n)=>sum+n,a.p.prime) : 70+10*((route==='wish'?6:rank)-6);
    const hpRegained = healAmount(target,healing);
    lastEffect = {action:ctx.actionId,rolls,healing,hpRegained};
  }};
  session = new AdventureSession({actors:party.actors.map(m=>({id:m.id,io:m.io,identity:m.identity,zone:CAMP})),
    zones:[CAMP,LEDGE].map(id=>({id,sourceRef:SOURCE})), edges:[], adapters:[survey,cast], knowledgeView:facts,
    geometry:{sense:({actorId})=>({at:at(actorId)})}, sourceSnapshot:party.sourceSnapshot});
  inventory.bindSession(session);
  const perform = q => {
    const id = session.start(q);
    session.advanceTo(clock()+q.duration);
    need(session.audit().some(e=>e.actionId===id && e.type==='completion'),'action did not complete');
    return id;
  };
  const prepared = () => bard.access().prepared.slice().sort();
  const initial = {selection:bard.selection, reader:patient.selection, level:a.p.level, prepared:prepared(), slots:balance()};
  const state = () => ({position:at(C), patientAt:at(P), patientHP:target.hp, slots:balance()});
  function options(spell,route,rank) {
    return bard.sourceInventory.filter(g=>g.resource===spell && g.families?.includes(route)).flatMap(g=>{
      const claim = {spell,route,rank,grantId:g.grantId};
      return bard.io.enumerate({claim},bard.io.snapshot()).map(q=>({claim,q,basis:g.basis}));
    });
  }
  function service(requests) {
    a.round();
    const before = state();
    try {
      const eligible = requests.flatMap(args=>options(...args));
      const choice = eligible[0];
      if (!choice) return {status:'no-offered-route-in-policy',before,after:state(),payment:null};
      const {claim,q,basis} = choice;
      const id = perform(session.quotes(C,{adapterId:'cast',claim}).find(t=>t.path===q.path));
      const event = session.audit().find(e=>e.type==='payment' && e.actionId===id && e.accepted);
      need(event,'missing native payment');
      const after = state();
      need(after.slots.every((n,i)=>n===before.slots[i]-Number(i===q.cost.slotRank-1)), 'wrong slot charge');
      const effect = [STEP,DOOR].includes(claim.spell) ? {from:before.position,to:after.position} : lastEffect;
      if (![STEP,DOOR].includes(claim.spell)) need(effect?.action===id,'missing healing');
      return {status:'executed',before,after,effect,payment:{action:id,at:event.at,spell:claim.spell,route:claim.route,
        rank:q.cost.slotRank,channel:q.cost.channel,basis,ruleRef:q.cost.ruleRef,printRef:q.cost.printRef},
        otherOffered:eligible.slice(1).map(({claim,q})=>({spell:claim.spell,route:claim.route,rank:q.cost.slotRank}))};
    } finally { endTurn(a); }
  }

  // Pre-information, both sides spend exactly the same first-rank attempt.
  wound(16);
  const opening = service([[WORD,'slot',1]]);
  need(opening.payment,'unbound opening healing');
  if (spec.distance===undefined) wound(80);
  const beforeKnowledge = facts();
  const reservation = info.prepare({actor:C,opportunity:'survey'});
  need(reservation.status==='pending','no observation window');
  pending = reservation.handle;
  perform(session.quotes(C,{adapterId:'survey'})[0]);
  const observation = info.finish(pending,{status:'completed'});
  need(observation.status==='resolved','observation failed');
  const started = clock(), beforeRest = balance();
  party.rests.begin(C,spec.rest);
  session.advanceTo(clock()+(spec.rest==='long'?8*HOUR:HOUR));
  const rest = party.rests.apply(party.rests.finish(C).recovery);
  need(rest.status==='applied','physical rest failed');
  const swap = spec.distance===undefined?'Aura of Vitality':'Greater Invisibility';
  let rejectedSwap;
  try { bard.prepare(rest.event,[swap]); } catch (e) { rejectedSwap = e.message; }
  need(rejectedSwap?.includes('no reviewed preparation window'), 'live rest permitted an illegal Bard swap');
  need(bard.actor===a && JSON.stringify(initial.prepared)===JSON.stringify(prepared()),'changed native body or preparation');
  const window = {started,at:clock(),id:rest.event.id,kind:rest.event.kind,recovery:rest.event.recoveryEvidence.method,
    slotsBefore:beforeRest,slotsAfter:balance(),swap,rejectedSwap,preparedAfter:prepared()};

  // The policy reads only the completed observation. Native IO decides which
  // requested payment paths exist. 'direct-only' deliberately saves Wish.
  const known = facts(), distance = known.find(f=>f.predicate==='distanceFeet')?.value;
  let requests = [];
  if (distance!==undefined) requests = distance<=30 ? [[STEP,'slot',2],[DOOR,'slot',4]] : [[DOOR,'slot',4]];
  if (known.some(f=>f.predicate==='visibleInjury' && f.value==='severe')) {
    requests = [[HEAL,'slot',6]];
    if (spec.policy==='allow-wish') requests.push([HEAL,'wish',6]);
  }
  const response = service(requests);
  return {initial,result:{id:spec.id,beforeKnowledge,observation,known,opening,window,response}};
}

const level = Number(config.pick.split(':')[1]);
const cases = level===14 ? [
  {id:'visible-near',distance:25,rest:'short'}, {id:'visible-far',distance:80,rest:'long'},
] : level===17 ? [
  {id:'save-ninth',policy:'direct-only',rest:'short'}, {id:'allow-duplication',policy:'allow-wish',rest:'short'},
  {id:'allow-duplication-long',policy:'allow-wish',rest:'long'},
] : [];
need(cases.length,'not a reviewed trajectory level');
const runs = cases.map(episode);
need(runs.every(r=>JSON.stringify(r.initial)===JSON.stringify(runs[0].initial)),'scenario changed the initial build');
console.log(JSON.stringify({initial:runs[0].initial,cases:runs.map(r=>r.result)}));
