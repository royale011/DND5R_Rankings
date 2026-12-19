// Public-source composition witness, not a card. This file is the referee;
// combined_policy.mjs is intentionally independent of it and the source packet.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {loadObstacleBinding, obstacleEquipment, exampleScene} from './obstacles.mjs';
import {bindRelocation, relocationEdition} from './relocation.mjs';
import {chooseCombined, MAX_DECISIONS, scope} from './combined_policy.mjs';
export {AdventureSession} from './session.mjs';

const check=(ok,msg)=>{if(!ok)throw Error(msg);};
const root=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,root));
const sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=read('manifest.json'),edition=sha(manifest);
check(edition===basename(fileURLToPath(root)),'wrong combined edition address');
for(const [n,h] of Object.entries(JSON.parse(manifest)))check(sha(read(n))===h,'changed combined member: '+n);
const packet=JSON.parse(read('combined.json'));
check(packet.edition==='source-combined-route-v1' && packet.rankEligible===false &&
  /^[a-f0-9]{64}$/.test(packet.native) && packet.native===relocationEdition.native &&
  packet.native===JSON.parse(read('obstacle.json')).native,'wrong combined dependency');
const {openPartyBattle}=await import(new URL(`../${packet.native}/adventure/party_battle.mjs`,root));
const {ordinaryArenaSight}=await import(new URL(`../${packet.native}/adventure/visible_arena.mjs`,root));
const obstacles=await loadObstacleBinding();
const sourceRef='authored:sealed-dispatch#integration-v1',testRefs=['tests/adventure_combined.mjs'];
const hall='gallery',court='court',circle='relay-circle',office='dispatch-office',off='off-duty',
  item='sealed-dispatch',receiver='receiving-clerk',courier='Wizard',cipher='cage-dial';
const collectAt=3702, deadline=3720, roadFeet=150, rounds=3, inquiry='posted-sigil-sheet';
const source=suffix=>sourceRef+'/'+suffix;
const goal=Object.freeze({courier,item,receiver,court,receiptSite:circle,collectAt,deadline,
  briefing:'Recover the dispatch from the court cage and get it into the clerk’s hands. The painted wall is believed thicker than five feet. The gallery has a safe study bench and a posted relay reference. A clerk is expected at the relay circle for the scheduled collection.'});
const stamp=(id,methods)=>({id,edition,sourceRef:source(id),testRefs,begin:()=>({ok:true}),propose:()=>[],...methods});
const plan=(channel='main',duration=6)=>({channel,duration,payment:null});
const refusal=reason=>({ok:false,reason});
const nativeResult=s=>s.audit().findLast(e=>e.type==='native-step' && e.done)?.result;
const timedMain=new Set(['relocation:learn','obstacle:Passwall','lift-dispatch','relocation:Teleport','give-dispatch']);

/** The successful route uses one real short rest (Memorize Spell), two six-
 * second passage legs per actor, an initiative arena with six-second rounds,
 * and a later object-only Teleport. The courier's authored exploration action
 * windows run on the same clock, outside the whole-party initiative lease.
 */
export function openCombinedRoute({variant='ordinary',seed=821}={}){
  check(['ordinary','iron','absent','early-deadline'].includes(variant),'unknown authority variant');
  // An unannounced emergency cutoff can end the appointment during rest.
  const closeAt=variant==='early-deadline'?3000:deadline;
  const scene=exampleScene(),wall=scene.barriers[1];
  scene.sourceRef=sourceRef;scene.barriers=[wall];scene.zones=scene.zones.filter(id=>id!=='leaf-inside');
  Object.assign(wall,{sourceRef:source('painted-panel'),depth:8,material:variant==='iron'?'iron':'stone'});
  scene.zones.push(circle,office,off);
  const members=packet.picks.map(pick=>{
    const id=pick.split(':')[0];
    return {pick,id,zone:hall,book:id===courier,wearingArmor:id!==courier,
      materials:id===courier?['a pinch of sesame seeds']:id==='Cleric'?['soft clay']:[],lastLongRestFinished:null};
  });
  let session,obstacle,relocation;
  const {equipment,inventories}=obstacleEquipment(members,()=>session);
  const point=(positions,id)=>positions.find(p=>p.id===id);
  const heldBy=(positions,id,holder)=>{
    for(let p=point(positions,id);p?.holder!=null;p=point(positions,p.holder))if(p.holder===holder)return true;
    return false;
  };
  const transfer=(positions,id,edge)=>{
    const loads=positions.filter(p=>p.id===id||heldBy(positions,p.id,id)).map(p=>({id:p.id,units:1}));
    return {kind:'transfer',mode:'movement',edgeId:edge.id,from:edge.from,to:edge.to,ids:[id],loads,capacity:loads.length};
  };
  const edge=(id,from,to)=>({id,from,to,sourceRef:source(id)});
  const road=edge('outer-road',court,circle),on=edge('start-shift',office,circle),away=edge('absent-from-shift',office,off);
  const take=(fromHolder,toHolder,at)=>({kind:'custody',entityId:item,fromHolder,toHolder,at});
  const cageOpen=s=>nativeResult(s)?.won===true && s.audit().some(e=>e.operation?.targetId===cipher && e.operation.status==='deciphered');
  // Authored brightly lit, level, unobstructed native arena (15 ft reach); no extra bodies
  // or off-lane actions. Six initiative entries, ordered at +0…+5 s each
  // round. Cage dial is within reach of the operator at entry.
  const sight=ordinaryArenaSight(source('open-court-initiative'),({day,zone,attacker,defenderId,positions,boundary})=>
    zone===court && day.combatReach===15 && [16,17].includes(boundary.index) &&
    attacker.m===day.w.monsters.Orog && point(positions,defenderId)?.at===court);
  const arena={sourceRef:source('open-court-initiative'),testRefs,...sight,
    certify:({zone,positions,options})=>zone===court && options.reach===15 &&
      members.every(m=>point(positions,m.id)?.at===court) && point(positions,item)?.at===court,
    turnOffset:e=>e.ordinal};
  const operations=[{id:'read-cage-dial',kind:'study-ciphers',actorId:courier,zone:court,arena,sourceRef:source('cage-dial'),testRefs,
    certify:({actorId,zone,targetId})=>actorId===courier && zone===court && targetId===cipher,
    ciphers:[{id:cipher,dc:10}]}];
  const bundle=openPartyBattle({members:members.map(m=>({...m,inventory:inventories.get(m.id)})),seed,operations,
    bindScene({party,day,session:current}){
      obstacle=obstacles({party,scene,members,inventories});
      relocation=bindRelocation({party,dice:day.r});
      const geometry={sense(ctx){
        const base=obstacle.sense(ctx),at=base.at,parcel=point(ctx.positions,item),clerk=point(ctx.positions,receiver);
        const available=at===court && cageOpen(current()) && parcel.at===at;
        return {...base,guards:at===court && !nativeResult(current()),teamInCourt:at===court && members.every(m=>point(ctx.positions,m.id).at===court),
          looseDispatch:available && parcel.holder===null, carrying:parcel.holder===ctx.actorId,
          receiverHere:at===circle && clerk.at===at,
          relocation:{targets:available?[{id:item,kind:'item'}]:[],inquiries:at===hall?[{id:inquiry,duration:6}]:[]}};
      },
      learnRelocation(ctx){
        if(ctx.attempt.target!==inquiry || point(ctx.positions,ctx.actorId).at!==hall)return null;
        return {destination:circle,kind:'sigil',sigil:'relay-sequence',witness:inquiry,sourceRef:source('posted-sigils')};
      },
      relocationTarget(ctx,id){
        if(id!==item)return;
        const actor=point(ctx.positions,ctx.actorId),parcel=point(ctx.positions,item);
        // Visible Tiny dispatch case in hand or within 5 feet on the released shelf.
        const visible=actor.at===court && parcel.at===actor.at && cageOpen(current());
        return {feet:parcel.holder===ctx.actorId?0:5,visible,clearPath:visible,size:'Tiny'};
      },
      relocationDestination(_ctx,target){return target.id===circle?
        {status:'place',anchor:circle,samePlane:true,visible:false,sigil:'relay-sequence'}:{status:'invalid'};},
      relocationLanding(_ctx,req){
        // Only the known on-target circle and a single case are bound. The
        // circle contains an open receiving mat, not a creature holder.
        if(req.spell==='Teleport' && req.anchor===circle && req.outcome==='On Target' && equal(req.ids,[item]))
          return {status:'arrival',places:[{id:item,at:circle}]};
      }};
      const lift=stamp('lift-dispatch',{
        propose:o=>o.visible.looseDispatch?[{target:item}]:[],
        precheck(o,d){check(d.target===item && o.visible.looseDispatch,'no reachable dispatch');return plan();},
        resolve(ctx){const p=point(ctx.positions,item);
          return cageOpen(current()) && p.at===court && p.holder===null && point(ctx.positions,ctx.actorId).at===court?
            {ok:true,effects:[take(null,ctx.actorId,court)]}:refusal('dispatch unavailable');}});
      const roadTime=speed=>6*Math.ceil(roadFeet/speed);
      const walk=stamp('walk-road',{
        propose:o=>o.visible.at===court && o.visible.carrying && o.own.state.speed>0?
          [{duration:roadTime(o.own.state.speed)}]:[],
        precheck(o,d){check(equal(this.propose(o),[{duration:d.duration}]),'no observed road with dispatch');return plan('movement',d.duration);},
        resolve(ctx){return point(ctx.positions,ctx.actorId).at===court && point(ctx.positions,item).holder===ctx.actorId &&
          ctx.attempt.duration===roadTime(ctx.own.state.speed)?{ok:true,effects:[transfer(ctx.positions,ctx.actorId,road)]}:refusal('road leg not completed');}});
      const give=stamp('give-dispatch',{
        propose:o=>o.visible.receiverHere && o.visible.carrying?[{target:receiver}]:[],
        precheck(o,d){check(d.target===receiver && this.propose(o).length,'no observed receiver and custody');return plan();},
        resolve(ctx){return point(ctx.positions,item).holder===ctx.actorId && [ctx.actorId,receiver].every(id=>point(ctx.positions,id).at===circle)?
          {ok:true,effects:[take(ctx.actorId,receiver,circle)]}:refusal('no co-located handoff');}});
      const shift=stamp('clerk-walk',{
        world(ctx){const path=ctx.attempt.to===circle?on:away;
          return point(ctx.positions,receiver).at===path.from?{ok:true,effects:[transfer(ctx.positions,receiver,path)]}:refusal('clerk did not leave office');}});
      const receive=stamp('receive-dispatch',{
        world(ctx){const p=point(ctx.positions,item),clerk=point(ctx.positions,receiver);
          // A separate actual receipt, never remote. Held objects require the
          // courier’s explicit handoff; arriving in the circle isn't enough.
          return p.at===circle && p.holder===null && clerk.at===circle?{ok:true,effects:[take(null,receiver,circle)]}:
            refusal('no clerk and loose dispatch together at collection');}});
      const events=[{at:variant==='absent'?1806:collectAt-6,adapterId:shift.id,to:variant==='absent'?off:circle,sourceRef:shift.sourceRef},
        {at:collectAt,adapterId:receive.id,sourceRef:receive.sourceRef}].filter(e=>e.at<closeAt);
      return {scene:{briefing:goal,zones:scene.zones.map(id=>({id,sourceRef})),edges:[...obstacle.edges,road,on,away],
        entities:[...equipment,{id:item,kind:'item',zone:court},{id:receiver,kind:'passenger',zone:office}],
        deadline:{at:closeAt,sourceRef:source(closeAt===deadline?'end-of-window':'emergency-closure')},
        worldEvents:[...obstacle.worldEvents,...events],geometry,
        adapters:[...obstacle.adapters,...relocation.adapters.filter(a=>['relocation:learn','relocation:Teleport'].includes(a.id)),lift,walk,give,shift,receive],
        predicates:[{id:'clerk-has-case',kind:'delivery',entityId:item,recipient:receiver,zone:circle,sourceRef:receive.sourceRef}],
        objectives:[{id:'received',kind:'all',predicates:['clerk-has-case'],sourceRef:receive.sourceRef}]},
        facts:id=>[...obstacle.facts(current(),id),...relocation.knowledgeView(id)]};
    }});
  session=bundle.session;
  const {party}=bundle;
  function view(id){
    const v=session.view(id),o=v.observation,m=party.actors.find(m=>m.id===id),extra=[];
    if(session.now>=closeAt || session.nativeActive)return {observation:o,attempts:[]};
    if(!o.own.state.incapacitated){
      if(o.visible.teamInCourt && o.visible.guards && id===courier && !session.audit().some(e=>e.type==='native-reservation'))extra.push({adapterId:'engage'});
      if(o.visible.at===hall && id===courier && !m.actor.shortCount && session.permitsRest(id)){
        // Actual one-spell short-rest replacement, not a class-list grant.
        const a=m.access(),drop=a.ordinaryPrepared.find(n=>n==='Alarm');
        if(drop)for(const s of obstacle.study(o))if(a.shortBook.includes(s.spell))extra.push({adapterId:'rest-prepare',spell:s.spell,drop,duration:3600});
      }
      if(id===courier)extra.push({adapterId:'wait-for-appointment'});
    }
    // This scene has no reviewed creature-mode or alternate-object placement.
    return {observation:o,attempts:v.attempts.filter(d=>d.adapterId!=='relocation:Teleport'||d.objectId===item).concat(extra)};
  }
  function courierWindow(stage){
    if(session.currentTurn(courier))return;
    const at=session.nextOwnTurnAt(courier);
    if(at>=closeAt)return;
    session.scheduleOwnTurn({at,actorId:courier,sourceRef:source('exploration-window/'+stage)});
    session.advanceTo(at);
  }
  function act(id,d){
    check(session.now<closeAt,'deadline reached');
    check(view(id).attempts.some(p=>equal(p,d)),'not a discovered declaration');
    if(d.adapterId==='wait-for-appointment'){
      session.advanceTo(session.now<collectAt?collectAt:closeAt);return;
    }
    if(d.adapterId==='rest-prepare'){
      const m=party.actors.find(m=>m.id===id);
      party.rests.begin(id,'short');session.advanceTo(party.rests.nextBoundary(id));
      if(session.now>=closeAt){party.rests.abandon(id);return;}
      const r=party.rests.apply(party.rests.finish(id).recovery);
      check(r.status==='applied','did not finish native recovery');
      m.prepare(r.event,m.access().ordinaryPrepared.map(n=>n===d.drop?d.spell:n));
      courierWindow('panel');return;
    }
    if(d.adapterId==='engage'){
      check(session.startNative({zone:court,names:['Orog','Orog'],operationId:operations[0].id,arena,options:{rounds,reach:15,needKill:true}}),
        'native encounter refused');
      // Advance to real queued steps, not a fabricated duration or outcome.
      while(session.nativeActive)session.nextEvent();
      if(session.lastOwnTurn(courier)?.kind==='native' && cageOpen(session))courierWindow('released-cage');
      return;
    }
    if(id===courier && timedMain.has(d.adapterId))courierWindow(d.adapterId);
    const [q]=session.quotes(id,d);check(q,'no current payment');
    const action=session.start(q),end=q.at+q.duration;
    obstacle.scheduleExpiry(session,d,action,end,closeAt);
    session.advanceTo(end);
    if(id===courier && d.adapterId==='lift-dispatch' && session.position(item).holder===id)courierWindow('held-dispatch');
    return action;
  }
  return Object.freeze({...bundle,goal,view,act,rankEligible:false,scope,
    assessment:()=>relocation.assessment(session),barrier:obstacle.barrier});
}

export function runCombinedRoute(options){
  const route=openCombinedRoute(options),tried=[],decisions=[];
  for(let i=0;i<MAX_DECISIONS && !route.session.outcome()[0].value;i++){
    const step=chooseCombined({goal:route.goal,views:route.party.actors.map(m=>route.view(m.id)),tried:[...tried]});
    if(!step)break;
    decisions.push({at:route.session.now,...step});tried.push(step.key);route.act(step.id,step.d);
  }
  return {route,decisions,received:route.session.outcome()[0].value===true};
}
