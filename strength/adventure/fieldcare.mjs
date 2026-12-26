// Opt-in referee for four Field cells. Care itself always uses the original
// jobs.result -> fieldDesk -> Session path. This file owns only the scene.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {result} from '../runtime/standard/tier-adventure-days/field-trial/jobs.mjs';
import {endTurn} from '../runtime/standard/tier-adventure-days/trial/healing.mjs';
import {openParty} from './party_source.mjs';
import {fieldDesk} from './field_bridge.mjs';
import {AdventureSession} from './session_core.mjs';
import {Dice} from './native.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {check} from './live_actor.mjs';
import {approach,chooseCare,choosePatientMove,feet} from './fieldcare_policy.mjs';

const edition=JSON.parse(readFileSync(new URL('./fieldcare.json',import.meta.url)));
const fixture='project:fieldcare-v1';
const adapterId='fieldcare-scene', medic='medic', patients=['patient-a','patient-b','patient-c'];
const ids=[medic,...patients], cells=['1.0','1.1','11.0','11.1'];
const environments=['standard','obscured','bound','bound-medic','late','relapse','dispersing'];
const six=6;
const point=(x,y=0)=>({x,y}), zone=({x,y})=>`${x}:${y}`;
const edge=(from,to)=>`${from}>${to}`;
const same=(a,b)=>a.x===b.x && a.y===b.y;

function sceneFor(tier,job,branch,environment){
  const rescue=job===1, [a,,c]=patients;
  const distance=(branch?[25,45,65,90]:[10,15,25,40])[tier-1];
  const start=rescue?[point(distance),point(-100,-5),point(-100,5)]:branch?
    [point(-45,-5),point(0,5),point(45)]:[point(10,-5),point(10,5),point(10)];
  const exits=new Map();
  if(rescue)exits.set(a,point(distance+(branch?60:30)));
  if(!rescue && environment==='dispersing'){
    // A local alarm gives two patients their own outward routes. The medic
    // does not get those orders; new positions are visible after movement.
    exits.set(a,point(start[0].x-90,start[0].y));
    exits.set(c,point(start[2].x+90,start[2].y));
  }
  return {rescue,start:new Map(ids.map((id,i)=>[id,i?start[i-1]:point(0)])),exits,
    wounded:rescue?[a]:patients,rounds:rescue?2:3,missing:[6,15,27,45][tier-1],
    hidden:environment==='obscured'?new Set([a]):new Set(),
    restrained:environment==='bound'?a:environment==='bound-medic'?medic:null,
    late:environment==='late',relapse:rescue && environment==='relapse',
    dispersing:!rescue && environment==='dispersing'};
}

function mapForScene(){
  // The optional 5-ft grid: straight and diagonal steps cost one square.
  // Patient lanes are distinct squares, not three bodies in one square.
  const places=new Map();
  for(let x=-180;x<=180;x+=5)for(const y of [-5,0,5])places.set(zone(point(x,y)),point(x,y));
  const edges=[];
  for(const [from,p] of places)for(const dx of [-5,0,5])for(const dy of [-5,0,5]){
    const to=zone(point(p.x+dx,p.y+dy));
    if(to!==from && places.has(to))edges.push({id:edge(from,to),from,to,sourceRef:fixture});
  }
  return {places,edges,zones:[...places.keys()].map(id=>({id,sourceRef:fixture}))};
}
const map=mapForScene();
const potion=edition.evidence.rules.potion;
const potionRef=`${potion.source}:${potion.path}#${potion.pointer}`;

export function runFieldCare({tier=1,cell='1.0',environment='standard',stock='none',priority='potion',prior=false,lockMain=false,seed=41}={}){
  const picks=edition.rosters[tier];
  check(Number.isInteger(tier) && Array.isArray(picks) && cells.includes(cell) && environments.includes(environment) &&
    ['none','held','packed'].includes(stock) && Number.isSafeInteger(seed) && typeof prior==='boolean' &&
    typeof lockMain==='boolean' && ['potion','spell'].includes(priority),'unsupported fieldcare options');
  const [job,branch]=cell.split('.').map(Number), scene=sceneFor(tier,job,branch,environment);
  const {rescue,wounded,restrained,exits}=scene, locked=rescue && lockMain;
  let session;
  const clock=()=>session?.now??0, dice=new Dice(seed), active=new Map(), prone=new Set();
  const turnLog=[], injuries=[];
  const inv=createCastingInventory({clock,actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:fixture})),
    items:stock==='none'?[]:[{id:'red-vial',kind:'plain',holder:medic,uid:'Potion of Healing|XDMG',
      quantity:1,quantityUnit:'vial',held:stock==='held',sourceRef:potionRef}],
    locate:id=>zone(scene.start.get(id)),withinReach:()=>false,accepts:()=>false});
  const party=openParty({clock,dice,createInformationState,
    bindInformation:state=>createInformationResolver({state,adapters:{now:clock}}),
    members:ids.map((id,i)=>({id,pick:picks[i],inventory:inv.forActor(id),lastLongRestFinished:null}))});
  const members=new Map(party.actors.map(m=>[m.id,m])), body=id=>members.get(id).actor;
  const at=id=>map.places.get(session.position(id).at);
  const able=id=>{const s=members.get(id).io.snapshot().state;return s.hp>0 && !s.dead && !s.incapacitated;};
  const speed=id=>!able(id) || restrained===id?0:Math.max(0,body(id).p.speed-5*body(id).exhaust);
  const status=id=>{const a=body(id);return {id,place:at(id),hp:a.hp,maxHp:a.p.hp,dead:a.dead,
    stable:a.stable,failures:a.failures,successes:a.successes,prone:prone.has(id),restrained:restrained===id};};
  function cues(observer){
    if(!able(observer))return [];
    // The fixture allows exact HP deficits of visible allies to be shared.
    return ids.filter(id=>!body(id).dead && (id===observer || observer!==medic || !scene.hidden.has(id)))
      .map(id=>{const p=status(id);return {id,place:p.place,feet:feet(at(observer),p.place),missing:p.maxHp-p.hp,
        down:p.hp===0,visible:true,clear:true,willing:true,wounded:p.hp<p.maxHp};});
  }
  const desk=fieldDesk({party,dice,sense:id=>({people:cues(id),work:[]})});

  function movePlan(id,d){
    const t=active.get(id), s=speed(id), stand=prone.has(id);
    check(d.kind==='move' && t && !t.moved && s>0 && stand===d.stand && typeof d.dash==='boolean' &&
      (!d.dash || id!==medic) && Array.isArray(d.path) && (d.path.length || stand),'movement needs an able own turn');
    const budget=s*(d.dash?2:1)-(stand?Math.floor(s/2):0);
    let from=at(id);
    check(d.path.length*5<=budget,'move exceeds remaining speed');
    for(const to of d.path){
      check(map.places.has(zone(to)) && feet(from,to)===5,'unbound movement path');
      from=to;
    }
    check(!d.path.length || ids.every(other=>id===other || !same(from,at(other))),'end square occupied');
    return {channel:d.dash?'main':'movement',duration:0,payment:null};
  }
  const sceneAdapter={id:adapterId,edition:party.edition,sourceRef:fixture,testRefs:['tests/test_adventure_fieldcare.py'],
    propose:()=>[],
    precheck(o,d){
      if(d.kind==='hold-post'){
        check(locked && o.actorId===medic && active.has(medic),'no occupied-main duty here');
        return {channel:'main',duration:six,payment:null};
      }
      return movePlan(o.actorId,d);
    },
    begin:()=>({ok:true}),
    resolve({actorId,attempt}){
      if(attempt.kind==='hold-post')return {ok:active.has(medic)};
      movePlan(actorId,attempt);
      let from=zone(at(actorId));
      const effects=attempt.path.map(p=>{
        const to=zone(p),e={kind:'transfer',mode:'movement',ids:[actorId],from,to,
          edgeId:edge(from,to),capacity:1,loads:[{id:actorId,units:1}]};
        from=to;return e;
      });
      return {ok:true,apply:true,effects};
    },
    world:({attempt})=>({ok:true,apply:true,payload:attempt}),
    apply(ctx,d){
      if(ctx.phase==='resolve'){
        active.get(ctx.actorId).moved=true;
        if(ctx.attempt.stand)prone.delete(ctx.actorId);
        return;
      }
      const {target:id,kind,round,phase,amount}=d.payload, actor=body(id);
      if(kind==='injury'){
        check(actor.hp>0,'this fixture binds injury only to a conscious body');
        const before=actor.hp;
        actor.hit(amount,dice);
        if(actor.hp===0 && !actor.dead)prone.add(id);
        injuries.push({id,at:clock(),phase,amount,before,after:actor.hp,dead:actor.dead,place:at(id)});
      }else if(kind==='turn-start'){
        check(!active.has(id) && !actor.special.onTurn,'duplicate own turn');
        const before=status(id), deathSave=!actor.hp && !actor.dead && !actor.stable;
        if(!before.dead){
          actor.round();
          if(deathSave)actor.deathSave(dice);
          active.set(id,{moved:false});
        }
        turnLog.push({id,at:clock(),phase,round,kind:before.dead?'turn-skipped':kind,deathSave,before,after:status(id),able:able(id)});
      }else if(kind==='turn-end'){
        check(active.delete(id),'turn not open');
        endTurn(actor);
        turnLog.push({id,at:clock(),phase,round,kind});
      }else throw Error('unknown medical scene event');
    },
  };
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:zone(scene.start.get(m.id))})),
    sourceSnapshot:party.sourceSnapshot,zones:map.zones,edges:map.edges,adapters:[sceneAdapter,desk.adapter],
    geometry:{sense:({actorId})=>({people:cues(actorId)})},knowledgeView:()=>[],verification:{sourceRef:fixture}});
  inv.bindSession(session);desk.attach(session);

  function world(event){
    session.schedule({adapterId,sourceRef:fixture,at:clock(),...event});
    session.advanceTo(clock());
    check(session.assessment().executionFaults.length===0,'medical scene world event did not execute');
  }
  function declare(id,attempt){
    const [ticket]=session.quotes(id,{adapterId,...attempt});
    return session.start(ticket);
  }
  function move(id,plan){
    if(!plan || (!plan.path.length && !plan.stand))return;
    const actionId=declare(id,{kind:'move',...plan});
    session.advanceTo(clock());
    check(session.audit().some(e=>e.actionId===actionId && e.type==='completion'),'field movement did not execute');
  }
  function startCare(phase,coordinate,policy){
    const f=result(desk.freeze(medic),coordinate);
    const {attempts}=f.control.view(), people=cues(medic);
    const declaration=chooseCare({people,attempts,ability:body(medic).p.prime??0},policy);
    if(declaration)f.control.act(declaration);
    const startedAt=clock();
    return ()=>{
      const r=f.finish();
      return {phase,startedAt,finishedAt:clock(),declaration,people:people.map(({id,feet,missing,down})=>({id,feet,missing,down})),
        cell:r.cell,prompt:r.prompt,projectRef:r.projectRef,
        beforeSlots:r.before.slots,afterSlots:r.after.slots,effects:r.effects,payments:r.payments,
        events:r.events.filter(e=>['payment','completion','failure','interruption'].includes(e.type)).map(e=>({
          type:e.type,at:e.at,channel:e.channel,actionId:e.actionId,reason:e.reason??null,
          ...(e.type==='payment'?{accepted:e.accepted}:{})}))};
    };
  }
  const snapshot=()=>({medicSlots:members.get(medic).io.snapshot().state.slots,
    potion:stock==='none'?null:inv.inspect('red-vial'),prepared:desk.preparation(medic).ordinary,patients:wounded.map(status)});
  const arrival=snapshot();
  let priorCare=null;
  if(prior){
    world({kind:'injury',target:medic,phase:'prior',amount:Math.min(5,body(medic).hp-1)});
    world({kind:'turn-start',target:medic,phase:'prior',round:0});
    const finish=startCare('prior',{job,branch,locked:false},{spellOnly:true});
    session.advanceTo(clock()+six);
    priorCare=finish();
    world({kind:'turn-end',target:medic,phase:'prior',round:0});
  }
  for(const id of wounded)world({kind:'injury',target:id,phase:'opening',
    amount:rescue?body(id).hp:Math.min(scene.missing,body(id).hp-1)});
  const startedAt=clock(), opening=snapshot(), turns=[];

  function patientTurns(round){
    for(const id of wounded){
      world({kind:'turn-start',target:id,phase:'duty',round});
      const s=speed(id), standing=prone.has(id), standCost=standing?Math.floor(s/2):0;
      if(s>0)move(id,choosePatientMove({origin:at(id),destination:exits.get(id),
        prone:standing,walk:s-standCost,dash:2*s-standCost}));
      if(active.has(id))world({kind:'turn-end',target:id,phase:'duty',round});
    }
  }
  // The fixture supplies relative turn order; only the original Field action
  // takes the six-second window. Grid moves of the participants advance the
  // same Session at the boundary (or at the authored mid-window alarm).
  for(let round=1;round<=scene.rounds;round++){
    const start=clock();
    if(scene.late)patientTurns(round);
    world({kind:'turn-start',target:medic,phase:'duty',round});
    move(medic,{path:approach({people:cues(medic),origin:at(medic),movement:speed(medic),wakeOnly:rescue}),dash:false,stand:false});
    if(locked)declare(medic,{kind:'hold-post'});
    const finish=startCare('duty',{job,branch,locked},{wakeOnly:rescue,priority});
    if(scene.dispersing){session.advanceTo(start+3);patientTurns(round);}
    session.advanceTo(start+six);
    turns.push({...finish(),round});
    world({kind:'turn-end',target:medic,phase:'duty',round});
    if(scene.relapse && round===1 && able(wounded[0]))world({kind:'injury',target:wounded[0],phase:'relapse',amount:body(wounded[0]).hp});
    if(!scene.late && !scene.dispersing)patientTurns(round);
  }

  check(session.assessment().executionFaults.length===0,'fieldcare execution faults');
  const final=snapshot();
  const completed=session.audit().filter(e=>e.type==='completion' && e.adapterId===adapterId);
  const mainReservations=completed.filter(e=>e.declaration.kind==='hold-post').map(e=>({from:e.startedAt,until:e.at,actionId:e.actionId}));
  const movements=completed.filter(e=>e.declaration.kind==='move').map(e=>({
    id:e.actorId,at:e.at,feet:e.effects.length*5,dash:e.declaration.dash,stood:e.declaration.stand,
    from:e.changes.length?map.places.get(e.changes[0].from):at(e.actorId),
    to:e.changes.length?map.places.get(e.changes[0].at):at(e.actorId),actionId:e.actionId}));
  const outcomes=wounded.map((id,i)=>{
    const p=final.patients[i], dest=exits.get(id);
    const restored=turns.flatMap(t=>t.effects.filter(e=>e.target===id).map(e=>({...e,at:t.finishedAt,round:t.round})));
    const fromZero=restored.filter(e=>e.before===0 && e.after>0).map(e=>e.at);
    const personalTurns=turnLog.filter(t=>t.id===id && t.kind==='turn-start');
    return {id,restored,fromZero,netHp:p.hp-opening.patients[i].hp,missingAtClose:p.maxHp-p.hp,
      ...(rescue?{awakeOnOwnTurns:personalTurns.filter(t=>t.able).map(t=>t.round),
        recoveredOnOwnSave:personalTurns.filter(t=>t.deathSave && t.after.hp>0).map(t=>t.at),
        safety:dest,arrivedAt:movements.find(m=>m.id===id && same(m.to,dest))?.at??null,
        aliveAtSafety:!p.dead && same(p.place,dest)}:{})};
  });
  const gaps=['只接原岗位已有的普通法术位单体治疗与手持药水；未接群疗、职业特性或其他取药办法。',
    '原岗位一次派工仅能完成一项照护；未穷举同回合动作组合、其他机动和策略。',
    '伤害时点、可见伤势和行动顺序是项目条件；未执行原设置中的怪物、地图和完整战斗。'];
  if(rescue)gaps.push('撤离仅接本人步行及疾走；搬运、其他接应、解除束缚和长期照护未接。');
  if(prior && !priorCare.payments.length)gaps.push('所选人物没有完成有法术位付款的前段照护。');
  return {edition:edition.edition,fieldParent:edition.parent,sourceSnapshot:party.sourceSnapshot,
    mode:'continuous-within-fragment',rankEligible:false,tier,cell,environment,stock,priority,seed,picks,
    startedAt,closedAt:clock(),rounds:scene.rounds,mainLocked:locked,arrival,priorCare,opening,final,
    outcomes,turns,turnLog,movements,mainReservations,injuries,gaps};
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const {tiers=[1],cells:requested=cells,...options}=JSON.parse(process.argv[2]??'{}');
  console.log(JSON.stringify({edition:edition.edition,fieldParent:edition.parent,
    evidence:edition.evidence,runs:tiers.flatMap(tier=>requested.map(cell=>runFieldCare({tier,cell,...options})))}));
}
