// One conditional cut in a single source Party's life. Only player is a controller API;
// the other handles (history, tickets, conditions, scheduling) belong to the GM.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {AdventureSession} from './session.mjs';
import {registerOwnTurns} from './own-turn-binding.mjs';
import {createWorkshopActors} from './workshop_actors.mjs';
import {localLanes,daggerAdapter} from './workshop_geometry.mjs';
const base=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,base));
const need=(x,m)=>{if(!x)throw Error(m);return x;};
const sha=x=>createHash('sha256').update(x).digest('hex');
const manifest=read('manifest.json'),edition=sha(manifest);
need(edition===basename(fileURLToPath(base)),'workshop address mismatch');
for(const [n,h] of Object.entries(JSON.parse(manifest)))need(sha(read(n))===h,'changed '+n);
const binding=JSON.parse(read('workshop.json')),{rules}=binding;
const lib=n=>import(new URL(`../${binding.native}/adventure/${n}.mjs`,base));
const [{openParty},{Dice},{createCastingInventory},{createInformationResolver,createInformationState}]=await Promise.all(['party_source','native','casting_inventory','information'].map(lib));
const REF='project:4D-conditional-local-positions',tests=['tests/adventure_workshop.mjs','tests/test_adventure_workshop.py'];
const copy=structuredClone,ok=()=>({ok:true});
export const roster=Object.freeze(['wizard','cleric','warlock','rogue']);

export function openWorkshop({seed=1,positions,windows,items=[],adjacent={},entry,enemy={},interrupts,timerFixture=null,courierLane=false,blockedSight={}}={}){
  need(entry==='outer-and-secret-door-reached'&&positions&&roster.every(id=>['13','11c'].includes(positions[id]))&&Object.keys(positions).length===4,'explicit conditional arrival and four room assignments required');
  need(interrupts==='no-pending-hostile-reaction','material gap: enemy reaction/Counterspell decision not bound');
  need(Array.isArray(windows)&&windows.length&&new Set(windows).size===windows.length&&windows.every(id=>roster.includes(id)),'conditioned remaining own windows required');
  need(Number.isSafeInteger(seed)&&seed>=0&&seed<=0xffffffff&&[null,'no-hostile-schedule'].includes(timerFixture)&&typeof courierLane==='boolean','unbound fixture');
  need(Object.entries(blockedSight).every(([room,ids])=>['13','11c'].includes(room)&&Array.isArray(ids)&&ids.every(id=>roster.includes(id))),'invalid observer-to-caster sight lane');
  blockedSight=copy(blockedSight);positions=copy(positions);windows=windows.slice();const lanes=localLanes(roster,adjacent);
  const dice=new Dice(seed),checks=[],messages=[],steps=[],reactions=[];
  let session,info,permit=null,phase='prior',cursor=0,active=null,entryAt=null,landingOpen=courierLane,pending=null;
  const clock=()=>session?.now??0,at=id=>session?.position(id).at??'prior';
  const inventory=createCastingInventory({actors:roster.map(id=>({id,hands:2,canSpeak:true,sourceRef:REF})),items,clock,
    locate:at,withinReach:()=>false,accepts:()=>false});
  const members=roster.map((id,i)=>({id,pick:binding.picks[i],zone:'prior',lastLongRestFinished:null,inventory:inventory.forActor(id)}));
  const party=openParty({members,clock,dice,createInformationState,bindInformation:state=>info=createInformationResolver({state,
    opportunities:[{id:'see',method:'observe',label:'Local sight'},{id:'tell',method:'report',label:'Speak to local ally',targets:roster}],
    adapters:{now:clock,quote:r=>({ok:r.actor===permit?.actor,token:{key:permit?.key??null}}),
      pay:({request,token,reservation})=>({ok:request.actor===permit?.actor&&token.key===permit.key&&reservation.key===permit.key,costs:[]}),
      time:(_r,charge)=>permit&&charge({key:permit.key})?{status:'completed'}:{status:'denied'},
      geometry:({op,actor,recipient})=>({ok:actor===permit?.actor&&(op==='observe'||op==='speech'&&hears(actor,recipient)),scope:at(actor),senses:['sight','hearing']}),
      perceive:({observer})=>({observations:observer===permit?.actor?permit.observations:[]}),
      communication:({op,actor,recipient})=>({ok:actor===permit?.actor&&op==='executeSpeech'&&hears(actor,recipient)})}})});
  const member=id=>need(party.actors.find(m=>m.id===id),'not a party member'),able=id=>{const a=member(id).actor;return a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated;};
  const hears=(a,b)=>a!==b&&able(a)&&able(b)&&at(a)===at(b)&&inventory.forActor(a).read().canSpeak;
  const turns=registerOwnTurns(party),npc=createWorkshopActors(rules,clock,enemy,windows);
  const facts=id=>info.projectDecision(id).facts;
  function sense(id){const room=at(id);
    if(room==='prior')return {room};
    const w=npc.state();return room==='13'?{room,pillars:lanes(id,room,w.pillars),shell:w.shell.zone==='13'?(w.shell.hp?'standing':'ruined'):'absent'}:
      {room,body:npc.bodyAppearance()};}
  const seen=new Map();let serial=0;
  function observe(){for(const id of roster){if(!able(id)||at(id)==='prior')continue;
    const v=sense(id),peers=roster.filter(other=>other!==id&&at(other)===at(id)),stamp=JSON.stringify([v,peers]);if(seen.get(id)===stamp)continue;
    const observations=v.room==='11c'?[{sense:'sight',subject:'slab-body',predicate:'appearance',value:v.body}]:v.pillars.map(p=>({sense:'hearing',subject:p.id,predicate:'humming',value:p.humming}));
    observations.push(...peers.map(subject=>({sense:'sight',subject,predicate:'identity',value:true})));
    permit={key:++serial,actor:id,observations};try{const e=info.resolve({actor:id,opportunity:'see',args:{}});need(e.status==='resolved','local observation: '+JSON.stringify(e));seen.set(id,stamp);}finally{permit=null;}
  }}
  const baseAdapter=(id,key)=>({id,edition,sourceRef:rules[key]?.ref??REF,testRefs:tests,begin:ok});
  const openMain=id=>active===id&&!!session.currentTurn(id)&&turns.actionAllowed(id,{channel:'main',occupancy:0});
  function declarations(o,spell,targets){
    if(!openMain(o.actorId)||!targets.length)return [];
    const m=member(o.actorId),s=m.io.snapshot();
    return m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(g=>{
      const claim={spell,route:'slot',grantId:g.grantId};
      return m.io.enumerate({actorId:m.id,claim},s).filter(q=>q.cost.duration===6&&q.cost.channel==='main').flatMap(q=>targets.map(target=>({...claim,rank:q.cost.rank,target})));});
  }
  const clean=({adapterId,...rest})=>rest;
  function cast(id,spell,targets,resolve,apply){return {...baseAdapter(id,spell),propose:o=>declarations(o,spell,targets(o)),
    precheck(o,d){need(this.propose(o).some(x=>equal(x,clean(d))),'no legal targeted payment');
      return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId:d.grantId,route:'slot',rank:d.rank}}};},
    resolve(ctx){need(ctx.paid&&targets({actorId:ctx.actorId,visible:sense(ctx.actorId)}).includes(ctx.attempt.target),'unpaid or lost target');return resolve(ctx);},apply};}
  const dispel=cast('dispel-pillar','Dispel Magic',o=>phase==='segment'&&o.visible.room==='13'?o.visible.pillars.filter(p=>!p.ruined&&p.clear&&p.feet<=rules['Dispel Magic'].row.range.distance.amount).map(p=>p.id):[],ctx=>{
    const face=dice.die(20),modifier=member(ctx.actorId).actor.p.prime,total=face+modifier;
    return {ok:true,apply:true,payload:{face,modifier,total,dc:19,success:total>=19},information:[{sourceRef:rules.pillar.ref,face,modifier,total,dc:19}]};},(ctx,d)=>{
      const {rank,target}=ctx.attempt;checks.push({actionId:ctx.actionId,at:clock(),actor:ctx.actorId,rank,target,...d.payload});
      if(d.payload.success)npc.suppress([target],ctx.actionId);
    });
  const prior=cast('prior-dispel-self','Dispel Magic',o=>phase==='prior'?[o.actorId]:[],()=>({ok:true}),()=>{});
  const door=cast('courier-door','Dimension Door',o=>phase==='segment'&&landingOpen&&o.visible.room==='11c'?['13']:[],()=>({ok:true,apply:true,effects:[{kind:'transfer',mode:'teleport',ids:[active],from:'11c',to:'13',capacity:1,loads:[{id:active,units:1}]}]}),()=>{landingOpen=false;});
  const dagger=daggerAdapter({base:baseAdapter('dagger-pillar','Attack'),openMain,member,inventory,dice,rules,npc,need,equal});
  const interacted=new WeakSet();
  function physicalActions(doff){
    const channel=doff?'main':'free',sourceRef=doff?rules['shield-utilize'].ref:turns.evidence.rules.yourTurn.sourceId;
    const available=id=>doff?openMain(id):active===id&&session.currentTurn(id)&&!interacted.has(session.currentTurn(id));
    return inventory.adapters({edition,sourceRef,testRefs:tests,timing:()=>({duration:0,channel})})
      .filter(a=>doff?a.id==='inventory:doff-shield':['inventory:hold','inventory:stow'].includes(a.id)).map(a=>({...a,
        propose:o=>available(o.actorId)?a.propose(o):[],
        precheck(o,d){need(available(o.actorId),'not this physical interaction window');return a.precheck(o,d);},
        apply(ctx,d){a.apply(ctx,d);if(!doff)interacted.add(session.currentTurn(ctx.actorId));}}));
  }
  const spoken=new Set();
  const report={...baseAdapter('report',null),propose(o){if(active!==o.actorId||phase!=='segment'||spoken.has(o.actorId))return [];
    return facts(o.actorId).filter(f=>f.subject==='slab-body').flatMap(f=>roster.filter(id=>hears(o.actorId,id)).map(to=>({to,factId:f.id})));},
    precheck(o,d){need(this.propose(o).some(x=>equal(x,clean(d))),'no current local report');return {channel:'free',duration:0,payment:null};},
    resolve:()=>({ok:true,apply:true}),apply(ctx){const {to,factId}=ctx.attempt;permit={actor:ctx.actorId,key:ctx.actionId};
      try{const e=info.resolve({actor:ctx.actorId,opportunity:'tell',args:{to,factIds:[factId]}});need(e.status==='resolved','speech was not executed');
        const received=info.receive(e);need(received.status==='received','report not received');spoken.add(ctx.actorId);messages.push({actor:ctx.actorId,to,at:clock(),actionId:ctx.actionId,received});}finally{permit=null;}}};
  const arrival={...baseAdapter('conditional-entry',null),propose:()=>[],world(){need(phase==='admitting','no new conditional arrival');return {ok:true,effects:roster.map(id=>({kind:'conditional-entry',id,to:positions[id]}))};}};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,turnAuthority:turns,actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'prior'})),zones:['prior','13','11c'].map(id=>({id,sourceRef:REF})),
    adapters:[dispel,prior,door,report,dagger,...physicalActions(false),...physicalActions(true),arrival],geometry:{sense:({actorId})=>sense(actorId)},knowledgeView:facts});
  inventory.bindSession(session);
  function enter(){need(phase==='prior'&&!active,'already entered');session.advanceTo(Math.max(clock(),...roster.map(id=>turns.nextOwnTurnAt(id))));
    phase='admitting';session.schedule({at:clock(),adapterId:arrival.id,sourceRef:REF});session.advanceTo(clock());need(roster.every(id=>at(id)===positions[id]),'conditional entry not installed');phase='segment';entryAt=clock();observe();}
  function begin(id){need(!active&&(phase==='prior'||phase==='segment'&&windows[cursor]===id),'not the next PC window');
    const t=session.nextOwnTurnAt(id);need(phase==='prior'||t===clock(),'unexpected elapsed segment turn');session.advanceTo(t);session.scheduleOwnTurn({actorId:id,at:t,sourceRef:turns.evidence.rules.yourTurn.sourceId});session.advanceTo(t);
    need(session.currentTurn(id),'missing native own turn');active=id;}
  function end(){need(!pending,'material gap: pending Counterspell');need(active,'no open window');turns.close(active);active=null;if(phase==='segment'&&++cursor===windows.length)phase='stopped';}
  function view(id){const v=session.view(id);return pending?{...v,attempts:[]}:v;}
  function quotes(id,d){need(active===id&&view(id).attempts.some(x=>equal(x,d)),'not offered in this window');return session.quotes(id,d).filter(q=>q.cost===null||q.cost.rank===d.rank);}
  function finish(id,q){session.advanceTo(clock());const r=session.audit().find(e=>e.actionId===id&&e.type==='completion');need(r,'workshop action did not complete: '+JSON.stringify(session.assessment()));
    steps.push({at:clock(),actor:active,actionId:id,attempt:q.attempt,channel:q.channel,information:r.information});observe();}
  function commit(q){need(!pending&&active&&q.actorId===active&&(phase==='prior'||phase==='segment'),'closed window');need(q.cost===null||q.cost.rank===q.attempt.rank,'wrong selected rank');
    const id=session.start(q);
    // start has consumed the actual action and (PHB hostile Counterspell) the
    // PC's slot. The same Session action is still queued, not yet resolved.
    if(q.attempt.spell){
      need(session.audit().some(e=>e.actionId===id&&e.type==='begin'),'spell declaration did not start');
      const room=at(active),spell=q.attempt.spell,op=npc.counterspell(room,!blockedSight[room]?.includes(active),rules[spell].row.components);
      if(op){const decision={...op,actionId:id,caster:active,spell,at:clock(),status:'pending'};
        pending={id,q,decision};reactions.push(decision);return id;}
    }
    finish(id,q);return id;}
  function declineCounterspell(id){need(pending&&id===pending.id,'no matching live Counterspell opportunity');
    const {q,decision}=pending;decision.status='declined';pending=null;finish(id,q);}
  function result(){const world=npc.state(),due=timerFixture?[]:world.enemies.filter(e=>!e.turnCompleted);
    const stop=timerFixture?{kind:'mechanism-only',decision:null,remaining:[],reason:'No hostile windows scheduled in this isolated timer fixture'}:
      {kind:'material-gap',decision:due[0]??null,remaining:due,reason:due.length?'Unbound hostile turn: no enemy choice executed':'Remaining initiative / following round not bound'};
    return {at:clock(),entryAt,phase:pending?'reaction':phase,world,checks:copy(checks),messages:copy(messages),steps:copy(steps),reactions:copy(reactions),positions:Object.fromEntries(roster.map(id=>[id,at(id)])),
      next:pending?{kind:'material-gap',decision:copy(pending.decision),reason:'Unresolved hostile Counterspell before spell effect'}:phase==='stopped'?stop:{kind:'pc-window',id:active??windows[cursor]},
      payments:session.audit().filter(e=>e.type==='payment').map(e=>({id:e.actionId,at:e.at,actor:e.actorId,cost:e.payment.cost,accepted:e.accepted})),faults:session.assessment().executionFaults,
      gaps:['Object/spell interaction beyond WDMM b43 and Abjurer Spell Breaker/refund are unbound','No perimeter, general retreat, Counterspell resolution, enemy combat or complete cross-room initiative execution'],complete:false,rankEligible:false,formalScore:null};}
  const gmOnly=fn=>(...args)=>{need(!active&&phase!=='stopped','condition after material stop or during PC transaction');fn(...args);observe();};
  return {party,inventory,player:Object.freeze({view}),begin,end,enter,quotes,commit,result,
    gm:{declineCounterspell,harmBody:gmOnly(npc.gmHarmBody),destroyShell:gmOnly(npc.gmDestroyShell),force:gmOnly(npc.gmForce),simultaneous:gmOnly(ids=>npc.suppress(ids,'GM-simultaneous')),strike:gmOnly((id,packet)=>npc.strike(id,packet,'GM-resolved-hit'))},
    advanceTimer(seconds){need(timerFixture==='no-hostile-schedule'&&phase==='stopped'&&Number.isSafeInteger(seconds)&&seconds>=0&&clock()+seconds<=entryAt+60,'no uncontested timer fixture');session.advanceTo(clock()+seconds);observe();}};
}
