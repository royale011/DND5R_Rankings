// Addressed authority entry. A controller sees view(), not this module's
// ledgers, hidden conditions, native Actor, or future turn plans.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {AdventureSession} from './session.mjs';
import {laneMap,stage,laneRound,zone,assumptions,fileTurns,roundSeconds} from './gate_geometry.mjs';

const check=(ok,msg)=>{if(!ok)throw new Error(msg);};
const here=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,here));
const sha=b=>createHash('sha256').update(b).digest('hex');
const address=basename(fileURLToPath(here)),manifest=read('manifest.json');
check(sha(manifest)===address,'wrong Gate edition address');
for(const [n,h] of Object.entries(JSON.parse(manifest)))check(sha(read(n))===h,'changed task member: '+n);
const card=JSON.parse(read('gate.json')),rules=card.rules;
check(card.card==='4C'&&card.rankEligible===false&&/^[0-9a-f]{64}$/.test(card.native),'wrong task/dependency');
const lib=n=>import(new URL(`../${card.native}/adventure/${n}.mjs`,here));
const {loadEdition}=await lib('native_source'),{openParty}=await lib('party_source');
const {Actor,Dice}=await lib('native'),{createInformationState,createInformationResolver}=await lib('information');
const E=loadEdition(),print=E.index.print('Gate'),gate=rules.Gate.row;
check(E.address===card.native&&['path','pointer','sha256'].every(k=>print[k]===rules.Gate.ref[k]),'wrong native Gate print');
const descriptor=E.index.describe(print,'slot'),[diamond]=descriptor.components.materials;
check(descriptor.rules.level===9&&diamond.minCp===500000&&!diamond.focusOrPouchAllowed&&!diamond.consumed,'unreviewed material');
const [{duration,concentration}]=gate.duration;
check(concentration&&duration.type==='minute','unreviewed Gate duration');
const lifetime=duration.amount*60,walk=rules.Commoner.row.speed.walk;
const authored=address+'#level-platforms',testRefs=['tests/adventure_gate_transport.mjs','tests/adventure-gate-geometry.test.mjs'];
const tags=(id,sourceRef=authored)=>({id,sourceRef,testRefs,edition:address,propose:()=>[]});
const target=Object.freeze({mode:'place',origin:'Material/west-platform/lip',destination:'Haven/east-platform/lip',front:'toward-each-platform'});
const gaps=Object.freeze(['Named-creature alternative not implemented: specific name (not a pseudonym, title or nickname), on another plane, portal next to creature, transport to nearest unoccupied space on caster side, no control.',
  'Only these precise cross-plane endpoints, front faces, safe matched landings and upright aperture reviewed; other geometry is not a failed route.',
  'No head/rear combat, hostiles, alternative spells, acquisition census or complete scene.']);
const inert=(a,s)=>!!(a?.dead||a?.hp<=0||a?.incapacitated||a?.special?.incapacitated||s?.incapacitated);

function effects(transitions){
  // Session owns actual zones; fine positions witness the attended sub-path
  // in each zone. Everyone goes in the same direction this round, so edges
  // occur in topological order (arrival before intake; exit before return).
  const batches=new Map();
  for(const {from,to,id,crossing} of transitions){
    const key=from+'>'+to;
    if(!batches.has(key))batches.set(key,{kind:'transfer',mode:crossing?'teleport':'movement',from,to,
      ...(crossing?{}:{edgeId:key}),ids:[],loads:[],capacity:0});
    const b=batches.get(key);b.ids.push(id);b.loads.push({id,units:1});b.capacity++;
  }
  const order={'approach>landing':0,'landing>received':1,'received>landing':0,'landing>approach':1};
  return [...batches.entries()].sort(([a],[b])=>order[a]-order[b]).map(([,b])=>b);
}

/** Binding for the marked platforms. Call startFiles ONCE at deployment (no
 * cast required). Drive Session through the returned advanceTo function. The
 * clocks for expiry and NPC turns do not reset one another. Call casterChanged
 * inside the actual mutation applying damage/conditions/concentration loss.
 */
export function bindGatePassage({member,map,initial,turnPlan,capacity,destination}){
  map=laneMap(map);
  const {actor,io}=member;
  check(actor instanceof Actor&&typeof turnPlan==='function'&&Number.isSafeInteger(capacity)&&capacity>=0&&
    ['clear','ruler-refuses','unmapped-exit'].includes(destination),'unreviewed Gate binding');
  const binding=member.sourceInventory.find(b=>b.resource==='Gate'&&b.basis==='class-list'&&b.families.includes('slot'));
  check(binding&&member.access().grants.some(g=>g.id===binding.grantId&&g.acquisition==='class-list'),'no qualified Cleric list grant');
  const declaration={grantId:binding.grantId,spell:'Gate',route:'slot',rank:gate.level,target:{...target,diameter:map.diameter}};
  let positions=structuredClone(initial),window=null,status='not cast',scheduled=null;
  let firstAt=null,lastRound=-1,waiting=null,unmapped=false;
  const timeline=[],windows=[];
  function close(reason,now,{release=true}={}){
    if(release&&actor.con==='Gate')actor.con='';
    if(window)windows.push({...window,closedAt:now,reason});
    window=null;status=reason;
  }
  const able=()=>!inert(actor,io.snapshot().state);
  const maintains=()=>!!window&&actor.con==='Gate'&&able();
  function casterChanged(now){
    if((window||actor.con==='Gate')&&!able())close(actor.dead?'dead':'incapacitated',now);
    else if(window&&actor.con!=='Gate')close('concentration lost',now);
  }
  const atOrigin=o=>o.actorId===member.id&&o.visible.at==='overlook'&&o.briefing.origin.visible&&o.briefing.origin.unoccupied&&
    o.briefing.origin.distanceFeet<=gate.range.distance.amount&&o.briefing.origin.plane!==o.briefing.exit.plane;
  const cast={...tags('spell:Gate',print.sourceId),
    propose:o=>atOrigin(o)&&o.own.state.canCast?[declaration]:[],
    precheck(o,d){
      check(d.target?.mode!=='named','coverage gap: named-creature summoning');
      check(equal(d,{...declaration,adapterId:cast.id}),'unknown grant, destination or unreviewed Gate geometry');
      check(atOrigin(o)&&able(),'invalid origin, incapacitated or same-plane endpoint');
      return {...io.plan(o,d),onInterrupt:true};
    },begin:ctx=>{check(ctx.paid&&actor.con==='Gate','native payment did not start Gate concentration');return {ok:true,apply:true};},
    interrupt:()=>({ok:true,apply:true}),
    resolve(ctx){check(ctx.paid,'no native casting payment');
      const outcome=actor.con!=='Gate'||!able()?'concentration lost':destination==='ruler-refuses'?'prevented by ruler':destination==='unmapped-exit'?'unresolved exit geometry':'open';
      return {ok:true,apply:true,information:[{sourceRef:print.sourceId,outcome}]};
    },apply(ctx,d){
      // Native pay started concentration on this cast. A previous portal must
      // not remain usable during the six seconds before this one opens.
      if(ctx.phase==='begin'){close('casting',ctx.now,{release:false});return;}
      if(ctx.phase==='interrupt'){close('cast interrupted',ctx.now);return;}
      const outcome=d.information[0].outcome;
      status=outcome;
      if(outcome==='open'||outcome==='unresolved exit geometry'){
        window={castId:ctx.actionId,openedAt:ctx.now,expiresAt:ctx.now+lifetime,resolved:outcome==='open'};
        if(!window.resolved)unmapped=true;
      }else close(outcome,ctx.now);
    }};
  const end={...tags('release-Gate',rules.Concentration.ref.sourceId),propose:o=>o.actorId===member.id&&o.visible.maintaining?[{}]:[],
    precheck(o){check(o.actorId===member.id&&o.visible.maintaining,'no maintained Gate');return {duration:0,channel:'free',payment:null};},
    begin:()=>({ok:true}),resolve:()=>({ok:true,apply:true}),apply:ctx=>close('voluntary end',ctx.now)};
  const expiry={...tags('Gate-expiry',print.sourceId),world(ctx){return {ok:true,apply:window?.castId===ctx.attempt.castId&&window.expiresAt===ctx.now};},apply:ctx=>close('duration ended',ctx.now)};
  function plan(round,now){
    const {direction,dash}=turnPlan(round);
    const castId=window?.resolved&&now<window.expiresAt&&maintains()?window.castId:null;
    return {direction,dash,castId};
  }
  const turn={...tags('Gate-file-turns',rules['Movement and Position'].ref.sourceId),world(ctx){
    const {round}=ctx.attempt;
    check(firstAt!==null&&Number.isSafeInteger(round)&&round>lastRound&&ctx.now===firstAt+round*roundSeconds,'duplicate/off-grid passenger turns');
    const order=plan(round,ctx.now),zones=new Map(ctx.positions.map(p=>[p.id,p.at]));
    check(!unmapped&&positions.every(p=>zone(p.x)===zones.get(p.id)),'unresolved or inconsistent passenger positions');
    const batch=laneRound({map,positions,speed:walk,dash:order.dash,direction:order.direction,capacity,portalOpen:order.castId!==null});
    return {ok:true,apply:true,batch,order,effects:effects(batch.transitions)};
  },apply(ctx,d){
    positions=d.batch.positions;lastRound=ctx.attempt.round;
    const {entries,intakes,turns}=d.batch;
    // A fixed point, NOT a throughput cap. With static capacity, board and
    // identical orders, nobody can take a step on a retry. They wait instead
    // of making 14,400 copies of identical blocked turns in a 24h run.
    waiting=turns.every(t=>t.moved===0)?d.order:null;
    timeline.push({round:lastRound,at:ctx.now,castId:d.order.castId,entries,intakes,turns});
  }};
  function startFiles(session,deadlineAt){
    check(firstAt===null,'files already deployed');firstAt=session.now+roundSeconds+1;
    const ticks=fileTurns(firstAt,deadlineAt);
    return to=>{
      check(Number.isSafeInteger(to)&&to>=session.now&&to<=deadlineAt,'outside task clock');
      for(const {at,round} of ticks(to)){
        // Due condition changes, expiry and guide completion at the same
        // instant resolve BEFORE NPCs. No extra turn if advanceTo is repeated.
        session.advanceTo(at);
        if(unmapped||waiting&&equal(waiting,plan(round,at)))continue;
        session.schedule({at,round,adapterId:turn.id,sourceRef:turn.sourceRef});session.advanceTo(at);
      }
      session.advanceTo(to);
    };
  }
  return {cast,end,turn,expiry,binding,startFiles,casterChanged,claim:{grantId:binding.grantId,spell:'Gate',route:'slot',rank:gate.level},
    scheduleExpiry(session,deadlineAt){
      if(!window)return;
      const {castId,openedAt,expiresAt}=window;
      check(session.now===openedAt&&scheduled!==castId,'missed/repeated expiry scheduling');scheduled=castId;
      if(expiresAt<deadlineAt)session.schedule({at:expiresAt,castId,adapterId:expiry.id,sourceRef:expiry.sourceRef});
    },sense:({actorId,positions:ledger})=>({at:ledger.find(p=>p.id===actorId).at,status,maintaining:maintains(),
      ...(maintains()&&window.resolved?{visibleExit:target.destination}:{})}),
    evidence:()=>structuredClone({positions,status,window,windows,timeline,unmapped})};
}

/** Regression fixture (private variants are not preparation hints). No profile,
 * inventory service, balance or grant is accepted from the caller. Prelude only:
 * no rest or automatic slot recovery while transporting the queue.
 */
export function openGate(options={}){
  const {demand=1000,geometry={},component='held',prepare=true,destination='clear',capacity=demand,dash=true,reverseRounds=[],damageSeed=924}=options;
  check(Object.keys(options).every(k=>['demand','geometry','component','prepare','destination','capacity','dash','reverseRounds','damageSeed'].includes(k)),'foreign fixture option');
  check(['held','missing','cheap','on-ground'].includes(component)&&typeof dash==='boolean'&&typeof prepare==='boolean'&&Array.isArray(reverseRounds)&&
    reverseRounds.every(n=>Number.isSafeInteger(n)&&n>=0)&&Number.isSafeInteger(damageSeed),'invalid Gate fixture');
  const reverse=new Set(reverseRounds),map=laneMap(geometry),initial=stage(map,demand);
  // Only hand-held and ground lots exist in this fixture. No packed items or
  // allied possession treated as held. The guide has a free hand and can speak
  // unless incapacitated. Speech/condition changes also revise the native IO.
  const id='guide',lot={id:'mission-diamond',kind:'item',form:'diamond',valueCp:component==='cheap'?diamond.minCp-1:diamond.minCp,
    ...(component==='on-ground'?{zone:'overlook'}:{holder:id})};
  let session,receipt,actor;
  const clock=()=>session?.now??0;
  const inventory={read(){const held=component!=='missing'&&(session?session.position(lot.id).holder:lot.holder)===id;
    const items=held?[{id:lot.id,form:lot.form,valueCp:lot.valueCp}]:[],canSpeak=!inert(actor);
    return {items,canSpeak,freeHand:true,revision:JSON.stringify([items,canSpeak])};},
    allows(n,c){const v=this.read();return n==='Gate'&&equal(c,descriptor.components)&&v.canSpeak&&v.freeHand&&
      v.items.some(l=>l.form==='diamond'&&l.valueCp>=c.materials[0].minCp);}};
  const party=openParty({clock,dice:new Dice(924),createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}}),
    members:[{id,pick:card.pick,inventory,lastLongRestFinished:null}]});
  const [member]=party.actors,{io}=member;actor=member.actor;
  const passage=bindGatePassage({member,map,initial,capacity,destination,turnPlan:r=>({dash,direction:reverse.has(r)?-1:1})});
  const bridge={snapshot(){const snap=io.snapshot(),s=snap.state,incapacitated=inert(actor,s);
    return {version:snap.version,state:{hp:s.hp,dead:s.dead,incapacitated,prepared:s.prepared,con:s.con,slots:s.slots,inventory:s.inventory,
      canCast:!incapacitated&&io.enumerate({actorId:id,claim:passage.claim},snap).length>0}};},
    enumerate(req,snap){return io.enumerate(req,snap);},
    commit(req,t){const snap=io.snapshot();if(t.expectedVersion!==snap.version)return false;
      const q=io.enumerate(req,snap).find(q=>q.path===t.path&&equal(q.cost,t.cost));
      return !!q&&io.commit(req,{...t,cost:q.cost});},
    finishRest(req){check(req.kind==='long'&&req.expectedVersion===io.snapshot().version,'stale long rest');
      const {recovery}=party.rests.finish(id);check(recovery,'no completed rest');
      const applied=party.rests.apply(recovery);check(applied.status==='applied','no native recovery');receipt=applied.event;
      return {ok:true,recovery:receipt.recoveryEvidence,completionEvent:receipt};}};
  const prelude={...tags('preparation-rest'),precheck(o){check(o.now===0&&!receipt,'not the pre-mission rest');return {channel:'exclusive',duration:28800,rest:'long',payment:null};},
    begin:()=>({ok:true,apply:true}),apply:()=>party.rests.begin(id,'long'),resolve:()=>({ok:true})};
  const nextTurn={...tags('guide-turn'),world:()=>({ok:true,apply:true}),apply:()=>{actor.slotTurn=false;}};
  // Authored already-adjudicated damage/condition countercases, not attacks
  // or condition probabilities. One private native Dice stream per trial;
  // no roll in quotes, no seed in the source snapshot or policy observation.
  const damageDice=new Dice(damageSeed);
  const hit={...tags('guide-damage',rules.Concentration.ref.sourceId),world:()=>({ok:true,apply:true}),apply(ctx){
    actor.hit(ctx.attempt.amount,damageDice);passage.casterChanged(ctx.now);
  }};
  const condition={...tags('guide-incapacitated',rules.Incapacitated.ref.sourceId),world:()=>({ok:true,apply:true,interruptActors:[id]}),apply(ctx){
    actor.incapacitated=true;passage.casterChanged(ctx.now);
  }};
  const zones=['approach','landing','received','overlook'].map(id=>({id,sourceRef:authored}));
  const edges=[['landing','received'],['received','landing']].map(([from,to])=>({id:from+'>'+to,from,to,sourceRef:authored}));
  const briefing={target,map,demand,assumptions,origin:{plane:'Material',visible:true,unoccupied:true,distanceFeet:30},exit:{plane:'Haven',point:target.destination}};
  const preRest=prepare&&!actor.prepared.has('Gate'),deadlineAt=86400+(preRest?28800:0);
  session=new AdventureSession({actors:[{id,identity:member.identity,io:bridge,zone:'overlook'}],zones,edges,
    entities:[...initial.map(({id,x})=>({id,kind:'passenger',zone:zone(x)})),...(component==='missing'?[]:[lot])],briefing,
    deadline:{at:deadlineAt,sourceRef:authored},sourceSnapshot:party.sourceSnapshot,knowledgeView:()=>({}),geometry:{sense:passage.sense},
    adapters:[prelude,nextTurn,hit,condition,passage.cast,passage.end,passage.turn,passage.expiry]});
  const checked=()=>check(session.assessment().scorable,'Session execution fault: '+JSON.stringify(session.assessment()));
  let drive=to=>session.advanceTo(to); // no files deployed during preparation
  function advanceTo(to){drive(to);checked();}
  function execute(d){const [ticket]=session.quotes(id,d);check(ticket,'no current payment');
    const action=session.start(ticket),due=session.now+ticket.duration;
    if(d.adapterId===passage.cast.id&&due<deadlineAt)session.schedule({at:due,adapterId:nextTurn.id,sourceRef:authored});
    advanceTo(Math.min(due,deadlineAt));
    const events=session.audit().filter(e=>e.actionId===action);
    if(events.some(e=>e.type==='interruption'))return;
    check(events.some(e=>e.type==='completion'),'action did not complete');
    if(d.adapterId===passage.cast.id)passage.scheduleExpiry(session,deadlineAt);
  }
  if(preRest){
    const a=member.access();check(a.fullLongPreparation&&a.ordinaryPrepared.length,'no replaceable ordinary preparation');
    execute({adapterId:prelude.id});member.prepare(receipt,[...a.ordinaryPrepared.slice(1),'Gate']);
  }
  const missionStart=session.now;
  drive=passage.startFiles(session,deadlineAt);
  function result(){const e=passage.evidence(),delivered=[];
    for(const p of e.positions){const at=session.position(p.id).at;check(at===zone(p.x),'invalid final location');if(at==='received')delivered.push(p.id);}
    return {...e,actual:e.unmapped?null:{delivered,total:demand,value:delivered.length/demand},missionStart,deadlineAt,now:clock(),rankEligible:false,gaps,
      sourceSnapshot:party.sourceSnapshot,edition:address,native:party.edition,selection:member.selection,binding:passage.binding,receipt:receipt??null};
  }
  const view=()=>{const v=session.view(id);return session.now>=deadlineAt?{...v,attempts:[]}:v;};
  const schedule=(a,at,extra={})=>session.schedule({at,adapterId:a.id,sourceRef:a.sourceRef,...extra});
  return {member,clock,audit:()=>session.audit(),view,quotes:d=>{check(session.now<deadlineAt,'deadline reached');return session.quotes(id,d);},execute(d){
    check(view().attempts.some(a=>equal(a,d)),'not a public Gate declaration');execute(d);},advanceTo,result,
    scheduleIncapacitation:at=>schedule(condition,at),scheduleDamage(at,amount){
      check(Number.isSafeInteger(amount)&&amount>0,'need declared positive damage');return schedule(hit,at,{amount});}};
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const h=openGate();h.execute(h.view().attempts[0]);h.advanceTo(h.clock()+lifetime);
  const expiry=h.result();h.advanceTo(expiry.deadlineAt);const final=h.result();
  console.log(JSON.stringify({task:address,demand:final.actual.total,entries:final.timeline.flatMap(t=>t.entries).length,
    receivedAtExpiry:expiry.actual.delivered.length,receivedAtDeadline:final.actual.delivered.length,rankEligible:final.rankEligible}));
}
