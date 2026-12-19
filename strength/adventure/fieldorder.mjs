// Limited referee runner. Only view() is a player input; don't expose the
// Session, native Actors, encounter seed or future DC to decision code.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {openParty} from './party_source.mjs';
import {fieldDesk} from './field_bridge.mjs';
import {result} from '../runtime/standard/tier-adventure-days/field-trial/jobs.mjs';
import {Dice} from './native.mjs';
import {AdventureSession} from './session_core.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {check,digest} from './live_actor.mjs';
import {chooseSupport} from './fieldorder_policy.mjs';

const packet=JSON.parse(readFileSync(new URL('./fieldorder.json',import.meta.url)));
const {rules,saves,bless:spell}=packet.evidence;
const levels=[3,7,11,17], crew=['runner','reader','watch'], caster='keeper', enemy='rival';
const ids=[caster,...crew,enemy];
const adapterId='fieldorder-local', fixture='fixture:fieldorder-v1';
const ref=key=>`${rules[key].source}:${rules[key].path}#${rules[key].pointer}`;
const matches=(a,b)=>a?.path===b.path && a.pointer===b.pointer && a.sha256===b.documentSha256;
const hasFeature=(m,key)=>m.sourceInventory.some(x=>matches(x.sourceRef,rules[key]));
const dex=1; // The four pinned project rows use Dexterity.

function condition(m){
  const a=m.actor;
  const automatic=['unconscious','paralyzed','petrified','stunned'].find(k=>a.special?.[k]) ??
    (!a.dead && a.hp===0?'unconscious':null);
  return {dead:a.dead, incapacitated:!!(automatic || m.io.snapshot().state.incapacitated),
    automatic, restrained:!!a.special?.restrained, exhaustion:a.exhaust};
}
function d20(dice,adv,dis){
  const first=dice.die(20);
  if(Boolean(adv)===Boolean(dis))return {faces:[first],face:first,edge:'normal'};
  const second=dice.die(20);
  return {faces:[first,second],face:adv?Math.max(first,second):Math.min(first,second),edge:adv?'advantage':'disadvantage'};
}
function stationDistances(tier,branch){
  return branch?[5,[20,30,40,55][tier-1],[30,50,70,90][tier-1]]:[5,8,10];
}
function rollStreams(seed){
  const root=new Dice(seed);
  // Fixed streams by person and check. Losing a d4 or using Advantage does
  // not change the first d20 of someone else in a paired run.
  const keys=new Map(ids.map(id=>[id,[root.die(0x100000000)-1,root.die(0x100000000)-1]]));
  return (id,phase)=>new Dice(keys.get(id)[phase]);
}

/** Each call creates one parent party and one Session, not an actor per roll. */
export function openFieldOrder({tier,branch,seed=2024,visibility='clear',delay=7,rivalFirst=true,
    amulet=true,warned=false}={}){
  check(levels[tier-1] && Number.isInteger(tier) && [0,1].includes(branch) &&
    Number.isSafeInteger(seed) && seed>=0 && seed<=0xffffffff &&
    ['clear','concealed','screened'].includes(visibility) && Number.isSafeInteger(delay) && delay>=0 && delay<=90 &&
    [rivalFirst,amulet,warned].every(v=>typeof v==='boolean'),'invalid field order fixture');
  const level=levels[tier-1], picks=packet.picks[level], hazard=saves[tier-1];
  const feet=stationDistances(tier,branch);
  const stations=new Map([[caster,0],...crew.map((id,i)=>[id,feet[i]]),[enemy,-15]]);
  const diceFor=rollStreams(seed), required=branch===0?2:3, assignAt=6, saveAt=assignAt+delay;
  let session, active=null, phase='start', blessing=null, submitted=null;
  const clock=()=>session?.now??0;
  const inventory=createCastingInventory({clock,locate:id=>id,withinReach:()=>false,accepts:()=>false,
    actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:fixture})),items:amulet?[{
      id:'keeper-amulet',kind:'material',uid:'Amulet|XPHB',componentText:spell.materialText,
      valueCp:spell.valueCp,holder:caster,held:true,sourceRef:ref('amulet'),
    }]:[]});
  const party=openParty({clock,dice:new Dice(seed),createInformationState,
    bindInformation:state=>createInformationResolver({state,adapters:{now:clock}}),
    members:ids.map(id=>({id,pick:picks[id],inventory:inventory.forActor(id),lastLongRestFinished:null}))});
  const people=new Map(party.actors.map(m=>[m.id,m]));
  check(people.size===ids.length && new Set(party.actors.map(m=>m.actor)).size===ids.length,'physical members must be distinct');
  const keeper=people.get(caster), blessGrant=keeper.sourceInventory.find(g=>g.resource==='Bless' &&
    g.families.includes('slot') && matches(g.printRef,rules.bless));
  check(blessGrant && keeper.actor.prepared.has('Bless'),'ordinary Bless not in the parent selection');
  const claim=Object.freeze({spell:'Bless',grantId:blessGrant.grantId,route:'slot',rank:spell.rank});
  const distance=(a,b)=>Math.abs(stations.get(session.position(a).at)-stations.get(session.position(b).at));
  const canSee=(observer,id)=>observer===id || !(
    visibility==='concealed' && (id===enemy && observer!==enemy || id==='reader' && observer===caster) ||
    visibility==='screened' && id==='reader' && observer===caster);
  // The screen is total cover from the keeper, not from the separate check's
  // source. Mere obscurity in the other fixture is not total cover.
  const clearPath=(observer,id)=>!(visibility==='screened' && observer===caster && id==='reader');
  const sense=id=>({people:ids.filter(other=>other!==id && canSee(id,other)).map(other=>({id:other,
    visible:true,clear:clearPath(id,other),feet:distance(id,other)})),work:[]});
  const desk=fieldDesk({party,dice:new Dice(seed),sense});
  function clearBless(){
    if(keeper.actor.con==='Bless')keeper.actor.con='';
    blessing=null;
  }
  const currentBless=()=>blessing && keeper.actor.con==='Bless' && !condition(keeper).incapacitated &&
    !keeper.actor.dead && clock()<blessing.until?blessing:null;
  function reports(){
    // Authored public station report before the announced save; there is no
    // such report when the check arrives immediately. No rival/DC data here.
    return delay===0?[]:crew.map(id=>({id,feet:distance(caster,id),visible:canSee(caster,id),clear:clearPath(caster,id)}));
  }
  function legalTargets(){
    return reports().filter(r=>r.feet<=spell.range && r.clear && !people.get(r.id).actor.dead).map(r=>r.id);
  }
  function offers(id){
    if(active?.job!==4 || active.cast || id!==caster || clock()+spell.duration>=saveAt ||
      condition(keeper).incapacitated || keeper.actor.dead || keeper.actor.con || party.rests.state(caster).active)return [];
    const targets=legalTargets();
    if(!targets.length || targets.length>spell.targets)return [];
    const snap=keeper.io.snapshot();
    const available=keeper.io.enumerate({actorId:caster,claim},snap).some(q=>q.cost.slotRank===spell.rank &&
      q.cost.channel===spell.channel && q.cost.duration===spell.duration);
    return available?[{kind:'bless',targets}]:[];
  }
  function initiativeRolls(){
    return ids.map(id=>{
      const m=people.get(id), s=condition(m);
      if(s.dead)return {id,notRolled:'dead',canAct:false};
      const aware=id===enemy || warned || canSee(id,enemy), surprised=!aware;
      const adv=hasFeature(m,'feral')?[ref('feral')]:[];
      const dis=[...(surprised?[ref('initiative')+'/entries/1']:[]),...(s.incapacitated?[ref('incapacitated')]:[])];
      const mod=m.actor.p.stat[dex], penalty=2*s.exhaustion,roll=d20(diceFor(id,0),adv.length,dis.length);
      return {id,...roll,mod,penalty,total:roll.face+mod-penalty,adv,dis,surprised,canAct:!s.incapacitated};
    });
  }
  function orderResult(){
    const rolls=initiativeRolls();
    check(rolls.find(r=>r.id===enemy).total!=null,'rival must be present for the initiative comparison');
    // Referee sets the rival's place in a tie; allied players use declared
    // seat order for their own ties. No extra tie-breaking roll.
    const ties=rivalFirst?[enemy,...ids.filter(id=>id!==enemy)]:ids;
    const order=rolls.filter(r=>r.total!=null).sort((a,b)=>b.total-a.total || ties.indexOf(a.id)-ties.indexOf(b.id));
    const before=order.slice(0,order.findIndex(r=>r.id===enemy)).filter(r=>crew.includes(r.id));
    return {kind:'initiative',rule:ref('initiative'),rolls,order:order.map(r=>r.id),tieOrder:ties,
      required,ahead:before.map(r=>r.id),ableAhead:before.filter(r=>r.canAct).map(r=>r.id)};
  }
  function saveResult(){
    const effect=currentBless();
    if(!effect && blessing)clearBless();
    const rolls=crew.map(id=>{
      const m=people.get(id),s=condition(m);
      const eligibility={id,distanceFromKeeper:distance(caster,id),visibleToKeeper:canSee(caster,id)};
      if(s.dead)return {...eligibility,notRolled:'dead',passed:null};
      if(s.automatic)return {...eligibility,notRolled:ref(s.automatic),passed:false};
      const adv=hasFeature(m,'danger')&&!s.incapacitated?[ref('danger')]:[];
      const dis=s.restrained?[ref('restrained')]:[];
      const dice=diceFor(id,1),roll=d20(dice,adv.length,dis.length);
      const mod=m.actor.p.save[dex],penalty=2*s.exhaustion;
      const benefit=effect?.targets.includes(id)?{actionId:effect.actionId,sourceRef:ref('bless'),d4:dice.die(4)}:null;
      const total=roll.face+mod-penalty+(benefit?.d4??0);
      return {...eligibility,...roll,mod,penalty,adv,dis,benefit,total,passed:total>=hazard.dc};
    });
    return {kind:'save',rule:ref('save'),hazard,rolls,required,passed:rolls.filter(r=>r.passed).map(r=>r.id)};
  }
  const adapter={id:adapterId,edition:party.edition,sourceRef:fixture,
    testRefs:['tests/test_adventure_fieldorder.py'],propose:obs=>offers(obs.actorId),
    precheck(obs,{adapterId:_,...d}){
      check(submitted===digest(d) && offers(obs.actorId).some(x=>digest(x)===submitted),'not an attached Bless declaration');
      return {channel:spell.channel,duration:spell.duration,payment:{timing:'start',claim},onInterrupt:true};
    },
    begin(e){check(e.paid && keeper.actor.con==='Bless','missing native Bless payment/concentration');return {ok:true};},
    resolve(e){
      const targets=e.attempt.targets.filter(id=>legalTargets().includes(id));
      if(!targets.length || keeper.actor.con!=='Bless' || condition(keeper).incapacitated)
        return {ok:true,apply:true,kind:'bless-not-applied',reason:'lost concentration or no legal target'};
      return {ok:true,apply:true,kind:'blessed',targets};
    },
    interrupt(){return {ok:true,apply:true,kind:'interrupted'};},
    world(e){
      const {kind,cast}=e.attempt;
      if(kind==='expiry')return {ok:true,apply:true,kind,cast};
      check(active?.trigger===e.actionId && kind===(active.job===3?'initiative':'save'),'no matching attached field trigger');
      return {ok:true,apply:true,kind};
    },
    apply(e,d){
      if(d.kind==='blessed'){
        blessing={actionId:e.actionId,targets:d.targets,at:e.now,until:e.now+spell.seconds};
        active.records.push({kind:d.kind,...blessing,sourceRef:ref('bless')});
      }else if(d.kind==='interrupted' || d.kind==='bless-not-applied'){
        if(e.paid)clearBless();
        if(d.reason)active.records.push({kind:d.kind,reason:d.reason,at:e.now,actionId:e.actionId,sourceRef:ref('bless')});
      }else if(d.kind==='expiry'){
        if(blessing?.actionId===d.cast && e.now>=blessing.until)clearBless();
      }else{
        const record=d.kind==='initiative'?orderResult():saveResult();
        active.records.push({...record,at:e.now,actionId:e.actionId});
      }
    }};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,
    actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:m.id})),
    zones:ids.map(id=>({id,sourceRef:fixture})),geometry:{sense:({actorId})=>sense(actorId)},
    knowledgeView:()=>[],adapters:[desk.adapter,adapter]});
  inventory.bindSession(session);
  desk.attach(session);

  function attach(job,kind,at,sourceRef){
    check(!active,'another duty is still attached');
    const preparation=desk.preparation(caster);
    check(preparation.changes===0,'only ordinary preparation can be frozen');
    // Inherited materialized jobs.mjs, opaque fieldDesk token. No coordinates
    // or rest event enter the preparation call.
    const freezeAt=clock(), duty=result(desk.freeze(caster),{job,branch});
    const trigger=session.schedule({adapterId,kind,at,sourceRef});
    active={job,duty,preparation,freezeAt,trigger,records:[],cast:null,expiry:null};
  }
  function finish(){
    const a=active,report=a.duty.finish();
    const events=session.audit().filter(e=>[a.trigger,a.cast,a.expiry].includes(e.actionId));
    check(events.some(e=>e.type==='world' && e.actionId===a.trigger),'field trigger did not resolve');
    check(session.assessment().executionFaults.length===0,'field execution fault');
    active=null;
    return {...report,attachment:{sourceRef:fixture,sourceSnapshot:party.sourceSnapshot,freezeAt:a.freezeAt,operator:caster,
      crew:[...crew],members:party.actors.map(m=>({id:m.id,selection:m.selection})),preparation:a.preparation,
      records:structuredClone(a.records),events,fullCard:false,combatTurnsExecuted:false}};
  }
  function initiative(){
    check(phase==='start' && clock()===0,'initiative already started');
    attach(3,'initiative',clock(),ref('initiative'));
    session.advanceTo(clock());
    phase='initiative-finished';
    return finish();
  }
  function assignSaves(){
    check(phase==='initiative-finished' && clock()<=assignAt,'need the same completed initiative and current clock');
    session.advanceTo(assignAt);
    attach(4,'save',saveAt,hazard.projectRef);
    phase='saving';
    return view();
  }
  function view(){
    check(phase==='saving','no current save duty');
    const {goal,own,observed}=active.duty.control.view();
    return {goal,own,observed,stationReports:reports(),attempts:offers(caster)};
  }
  function cast(d){
    const signature=digest(d);
    check(view().attempts.some(x=>digest(x)===signature),'not a visible Bless declaration');
    submitted=signature;
    try{
      const [q]=session.quotes(caster,{adapterId,...d});
      check(q,'no actual spell payment');
      active.cast=session.start(q);
    }finally{submitted=null;}
    active.expiry=session.schedule({adapterId,kind:'expiry',cast:active.cast,
      at:clock()+spell.duration+spell.seconds,sourceRef:ref('concentration')});
    return active.cast;
  }
  function resolveSaves(){
    check(phase==='saving' && clock()<=saveAt,'no current save duty');
    session.advanceTo(saveAt);
    phase='finished';
    return finish();
  }
  return Object.freeze({party,session,inventory,initiative,assignSaves,view,cast,resolveSaves});
}

export function runFieldOrder(options){
  const f=openFieldOrder(options), initiative=f.initiative();
  const support=chooseSupport(f.assignSaves());
  if(support)f.cast(support);
  const saves=f.resolveSaves();
  return {initiative,saves};
}

if(process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url){
  const seed=Number(process.argv[2]??2024), rows=[];
  for(const tier of [1,2,3,4])for(const branch of [0,1]){
    const variants=[['预警',{}],['来不及',{delay:0}],['遮蔽',{visibility:'concealed'}]].map(([label,options])=>
      ({label,...runFieldOrder({tier,branch,seed,...options})}));
    rows.push({tier,branch,variants});
  }
  if(process.argv.includes('--json'))console.log(JSON.stringify({seed,parent:packet.parent,rankEligible:false,rows}));
  else{
    console.log(`局部读数（不计分）｜种子 ${seed}｜各列：先攻在前人数／通过豁免人数［加祝福术骰人数］`);
    for(const {tier,branch,variants} of rows){
      const label=variants.map(({label,initiative,saves})=>{
        const {ahead}=initiative.attachment.records.at(-1),{passed,rolls}=saves.attachment.records.at(-1);
        return `${label} ${ahead.length}/${passed.length}［${rolls.filter(r=>r.benefit).length}］`;
      });
      console.log(`T${tier}  3.${branch}→4.${branch}  ${label.join('  ')}`);
    }
  }
}
