// Persistent SKT bodies and the source-party initiative. Controller projections
// contain actual observations and own resources, never private HP/work forecasts.
import {readFileSync} from 'node:fs';
import {healAmount} from './native-battle.mjs';
import {bindCommands} from './command_effects.mjs';
import {chooseGiantsAction} from './giants_policy.mjs';
import {sizeFeet,overlap,range,routeDistance,stepToward,sight,rayThroughBox} from './giants_geometry.mjs';
export const data=JSON.parse(readFileSync(new URL('./giants-binding.json',import.meta.url)));
export const REF='project:2A-triboar-book-clock-v1',TEST=['tests/adventure_giants.mjs'];
export const need=(x,m)=>{if(!x)throw Error(m);return x;};
export const ref=k=>data.refs[k].ref;
export const able=a=>a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated;
const life=a=>({hp:a.hp,dead:!!a.dead,stable:!!a.stable,successes:a.successes??0,failures:a.failures??0,prone:!!a.prone,temp:a.temp??0});
const freeze=o=>{if(o&&typeof o==='object'){Object.values(o).forEach(freeze);Object.freeze(o);}return o;};
const near=(a,b,n=5)=>range(a,b)<=n+1e-8;
const pit={id:'excavation-work-area',xy:[0,0],width:15}; // Declared work footprint; ordinary five-foot interaction.
const exit=[200,260];
const initialPC=[[-10,-120],[-5,-120],[5,-120],[10,-120]];
const zone=b=>b.xy[1]+b.width/2<=-240?'south-safe':b.xy[0]-b.width/2>=180&&b.xy[1]-b.width/2>=240?'north-exit':'town';
const isEnemy=r=>r.team==='raiders';
const isGiant=r=>r.kind==='Fire Giant';
const part=(type,rolled,magical=false)=>({type,rolled,magical});
function dieAttack(d,mod,ac,edge=0){const faces=[d.die(20)];if(edge)faces.push(d.die(20));const face=edge>0?Math.max(...faces):Math.min(...faces);
 return {faces,face,edge,modifier:mod,ac,hit:face===20||face!==1&&face+mod>=ac,critical:face===20};}

export function giantsRegistry(day,roster,{edition,gear,sourceStatus,orders,clock}){
 const ids=roster.map(m=>m.id),pcs=roster.map((m,i)=>({id:m.id,actor:m.actor,xy:[...initialPC[i]],width:5,height:6,z:0,team:'town',pc:i}));
 const rows=[],knowledge=new Map(ids.map(id=>[id,{origin:null,excavation:null,seen:new Set(),actions:new Map(),motion:new Map()}])),history=[],gaps=new Map(),recovery=new Map(),looseItems=new Map();
 const scopes=[{material:true,reason:'Full printed town map, T11/T7 approach destruction and collateral fire propagation are not yet bound; this is local geometry evidence, not whole-card certification',sourceRef:ref('attack')}];
 let frame=null,projected=null,started=false,done=false,stopReason=null,round=0,retreat=null,fragment={phase:'buried',work:0,holder:null,xy:[0,0],extractedAt:null,escapedAt:null},evidence=null;
 const buildings=[{id:'western-tent',xy:[-62.5,2.5],width:10,height:8,z:0,hp:27,burning:false},{id:'eastern-tent',xy:[62.5,2.5],width:10,height:8,z:0,hp:27,burning:false}];
 function add(id,kind,team,xy,extra={}){
  const m=structuredClone(data.models[kind]),a={hp:m.hp,temp:0,dead:false,stable:false,successes:0,failures:0,prone:false,p:{hp:m.hp},incapacitated:false,special:{}};
  const r={id,kind,team,xy:[...xy],width:sizeFeet(m.size),height:m.size==='H'?18:m.size==='L'?7:m.size==='S'?3:6,z:0,m,actor:a,e:{m,hp:m.hp,lr:0,stopped:0,sealed:false,sight:true,sceneFriendly:team!=='raiders'},react:true,bonus:true,burning:false,
    held:[],stock:{arrows:kind==='Urgala Meltimer'?20:0,javelins:['Orc','Orog'].includes(kind)?4:0,bolts:kind==='Darathra Shendrel'?20:0,stones:kind==='Darz Helgar'?20:0},slowUntil:null,departed:false,publicAction:null,...extra};
  // The plain NPC life and foe HP are one property, not two drifting copies.
  Object.defineProperty(a,'hp',{enumerable:true,get:()=>r.e.hp,set:n=>{r.e.hp=n;}});
  const io={enumerate:()=>[],commit:()=>false,snapshot(){const state={id,kind,sourceRef:m.sourceRef,...life(a),point:r.departed?null:[...r.xy],lastLocalPoint:r.departed?[...r.xy]:null,width:r.width,initiative:r.e.order??null,
    held:[...r.held],heldItems:Object.fromEntries(r.heldItems??[]),stock:{...r.stock},controlledBy:r.controlledBy??null,rider:r.rider??null,burning:r.burning,departed:r.departed};return {version:JSON.stringify(state),state};}};
  r.registration={id,role:'npc',identity:kind,zone:zone(r),io};rows.push(r);return r;
 }
 // Four printed, preselected special NPCs; the two unselected names do not join.
 add('darathra','Darathra Shendrel','town',[-15,-120],{ownerPC:0,job:'defend',held:['Greatsword']});
 add('darz','Darz Helgar','town',[60,0],{ownerPC:1,job:'defend',held:['Shortsword']});
 add('urgala','Urgala Meltimer','town',[240,-80],{ownerPC:2,job:'defend',held:['Shortbow']});
 add('ghelryn','Ghelryn Foehammer','town',[130,420],{ownerPC:3,job:'defend',held:['Battleaxe'],shield:true});
 const ild=add('ildmane','Fire Giant','raiders',[60,60],{job:'giant',held:['Greatsword','Rod'],rodCharges:10,located:false});
 const oks=add('okssort','Fire Giant','raiders',[80,60],{job:'giant',held:['Greatsword'],located:false});
 for(const [i,xy] of [[-35,-10],[35,-10],[0,-60],[-60,50],[60,50]].entries())add('orog-'+(i+1),'Orog','raiders',xy,{job:'raider',held:['Greataxe']});
 for(let i=0;i<6;i++)add('orc-'+(i+1),'Orc','raiders',[120+i*15,95],{job:'rider',held:['Greataxe'],mount:'axe-'+(i+1)});
 for(let i=0;i<6;i++){
  const rider=rows.find(r=>r.id==='orc-'+(i+1));const mount=add('axe-'+(i+1),'Axe Beak','raiders',[rider.xy[0]+2.5,rider.xy[1]+2.5],{job:'controlled-mount',rider:rider.id,riderOffset:[-2.5,-2.5],controlledBy:rows.indexOf(rider)});rider.width=5;rider.z=5;
  mount.e.controlledBy=rows.indexOf(rider);
 }
 for(let i=0;i<12;i++)add('magmin-'+(i+1),'Magmin','raiders',[i<6?-45:45,35+(i%6)*5],{job:'magmin',building:i<6?'western-tent':'eastern-tent'});
 for(let i=0;i<8;i++)add('civil-'+(i+1),'Commoner','town',[i<4?-10+i*5:15+(i-4)*5,i<4?-20:-140],
  {job:'civilian',group:i<4?'north':'south',destination:[i<4?-35+i*5:20+(i-4)*5,-250]});
 add('buster','Warhorse','town',[-32.5,-122.5],{job:'uncommitted-mount'});
 for(const r of rows)if(r.ownerPC!==undefined)r.e.ownerPC=r.ownerPC;
 const byId=new Map([...pcs,...rows].map(r=>[r.id,r])),byEnemy=new Map(rows.map(r=>[r.e,r]));
 const bodies=()=>[...pcs,...rows];
 const missing=reason=>gaps.set(reason,{reason,sourceRef:REF});
 const note=(detail,effects=[])=>{need(frame,'Triboar event outside turn');stage(effects);frame.events.push({adapterId:'giants-source',effects,detail});history.push({at:frame.now,...structuredClone(detail)});};
 function stage(effects){
  for(const e of effects){
   if(e.kind==='custody'){const p=projected.find(p=>p.id===e.entityId);need(p&&p.holder===e.fromHolder&&p.at===e.at,'bad Triboar custody '+JSON.stringify({effect:e,position:p}));p.holder=e.toHolder;p.zone=e.toHolder===null?e.at:null;}
   else if(e.kind==='transfer')for(const id of e.ids){const p=projected.find(p=>p.id===id);need(p&&p.holder===null&&p.at===e.from,'bad Triboar mover');p.zone=e.to;}
   for(const p of projected){let root=p;while(root.holder!==null)root=projected.find(q=>q.id===root.holder);p.at=root.zone;}
  }
 }
 function transfer(ids_,from,to){const roots=new Set(ids_),loads=projected.filter(p=>{let root=p;while(root.holder!==null)root=projected.find(q=>q.id===root.holder);return roots.has(root.id);}).map(p=>({id:p.id,units:p.kind==='item'?0:1}));
  return {kind:'transfer',mode:'movement',edgeId:from+'>'+to,from,to,ids:ids_,capacity:ids_.length,loads};}
 function own(index,id,name,source,fn){if(frame.movementUnresolved)return false;need(frame.boundary.index===index&&!frame.paid,'duplicate/foreign Triboar main');frame.paid=true;
  const detail=fn()??{};frame.events.push({adapterId:'giants-source',actorId:id,payment:{paid:true,claim:name,path:source,timing:'native-own-turn',cost:{main:1}},effects:[],detail:{action:name,...detail}});
  history.push({at:frame.now,action:name,actorId:id,...structuredClone(detail)});}
 const npcMain=(r,name,key,fn)=>own(16+rows.indexOf(r),r.id,name,ref(key),fn);
 const position=id=>projected?.find(p=>p.id===id);
 function relocate(r,to,reason='movement'){
  const linked=[r,...(r.rider?[byId.get(r.rider)]:[])],before=new Map(linked.map(x=>[x.id,zone(x)]));
  r.xy=[...to];if(fragment.holder===r.id)fragment.xy=[...to];
  if(r.rider)byId.get(r.rider).xy=to.map((n,i)=>n+r.riderOffset[i]);
  // Different body extents can cross a region boundary on different steps.
  // Each actual actor and its held cargo transfers from its own prior region.
  for(const body of linked){const from=before.get(body.id),next=zone(body);if(from!==next)note({action:'move-zone',ids:[body.id],from,to:next},[transfer([body.id],from,next)]);}
 }
 const shape=r=>({...r,height:r.actor?.prone?1:r.height});
 const structureSight=(a,b)=>sight(shape(a),shape(b),buildings.filter(b=>b.hp>0));
 function visible(from,target){
  if(!able(from.actor)||target.departed)return false;
  // The current local lane has daylight and no hidden creature grants. Full
  // source building interiors and propagation across them remain scope gaps.
  return structureSight(from,target)!=='none';
 }
 function publicObserve(){
  for(const pc of pcs)if(able(pc.actor)){
   const k=knowledge.get(pc.id);
   for(const r of rows)if(visible(pc,r))k.seen.add(r.id);
  }
 }
 function markOrigin(r,from,to){
  if(!isGiant(r)||retreat||fragment.extractedAt!==null||from[0]<=0||from[1]<=0||!((from[0]>=to[0]&&from[1]>to[1])||(from[0]>to[0]&&from[1]>=to[1])))return;
  for(const pc of pcs)if(visible(pc,{...r,xy:from})&&visible(pc,r)&&!knowledge.get(pc.id).origin){const proof={at:frame.now,source:r.id,from,to,direction:'northeast',sourceRef:ref('attack')};knowledge.get(pc.id).origin=proof;note({action:'origin-observed',observer:pc.id,...proof});}
 }
 function actorDeathSave(r){
  const a=r.actor;if(a.hp>0||a.dead||a.stable)return;
  const before=life(a),face=day.r.die(20);if(face===20)healAmount(a,1);else if(face>=10)a.successes++;else a.failures+=face===1?2:1;
  if(a.failures>=3)a.dead=true;
  if(a.successes>=3){a.stable=true;a.failures=0;a.successes=0;}
  note({action:'npc-death-save',id:r.id,face,before,after:life(a),sourceRef:ref('life')});
 }
 function trackLife(){for(const r of [...pcs,...rows.filter(r=>r.team==='town'&&r.job!=='uncommitted-mount')]){
  const a=r.actor;if(a.hp>0||a.dead){recovery.delete(r.id);continue;}if(a.stable&&!recovery.has(r.id)){a.failures=0;a.successes=0;const hours=day.r.die(4);recovery.set(r.id,frame.now+hours*3600);note({action:'stable-recovery-scheduled',id:r.id,hours,due:frame.now+hours*3600,sourceRef:ref('life')});}
 }}
 function dropHeld(r){
  if(r.pc!==undefined){const q=gear.drop(r.id,r.xy,zone(r));q.apply();if(q.effects.length)note(q.detail,q.effects);return;}
  if(r.held.includes('Fragment')){const at=zone(r);fragment.holder=null;fragment.phase='loose';fragment.xy=[...r.xy];note({action:'fragment-dropped',id:r.id,point:[...r.xy],weightLb:1000},[{kind:'custody',entityId:'fragment',fromHolder:r.id,toHolder:null,at}]);}
  for(const name of r.held){const itemId=itemFor(r,name);if(itemId){looseItems.set(itemId,[...r.xy]);note({action:'npc-weapon-dropped',id:r.id,weapon:name,point:[...r.xy]},[{kind:'custody',entityId:itemId,fromHolder:r.id,toHolder:null,at:zone(r)}]);}}
  if(r.held.includes('Rod')){looseItems.set('rod',[...r.xy]);note({action:'rod-dropped',id:r.id,point:[...r.xy]},[{kind:'custody',entityId:'rod',fromHolder:r.id,toHolder:null,at:zone(r)}]);}
  r.held=[];r.heldItems?.clear();
 }
 function damage(target,parts,{critical=false,cause=null}={}){
  const a=target.actor,before=life(a),m=target.m;
  const applied=parts.map(p=>{const modifier=m?.immune.includes(p.type)?'immune':m?.resist.includes(p.type)||m?.resist.includes('mundane')&&!p.magical&&['bludgeoning','piercing','slashing'].includes(p.type)?'resistant':null;
   return {...p,modifier,applied:modifier==='immune'?0:modifier==='resistant'?Math.floor(p.rolled/2):p.rolled};});
  const n=applied.reduce((s,p)=>s+p.applied,0);
  if(n>0&&!a.dead){
   if(target.pc!==undefined)need(!a.con&&!a.rageOn&&!a.prayer&&!a.barrierPool,'unbound PC mitigation/concentration effect');
   if(a.hp===0){
    // Accepted XPHB life binding: THP absorbs HP loss, not the damage event
    // at zero HP. Use the applied amount before THP for this death threshold.
    a.temp-=Math.min(a.temp,n);
    if(a.stable){a.stable=false;a.successes=0;a.failures=0;}
    a.failures+=critical?2:1;a.dead=n>=(target.pc!==undefined?a.p.hp:m.hp)||a.failures>=3;
   }else if(target.pc!==undefined)a.hit(n,day.rd[target.pc]);
   else{const absorbed=Math.min(a.temp,n);a.temp-=absorbed;const actual=n-absorbed,overflow=actual-a.hp;a.hp=Math.max(0,a.hp-actual);if(a.hp===0)a.dead=target.team==='raiders'||target.job==='uncommitted-mount'||overflow>=m.hp;}
   if(a.hp===0){a.prone=true;target.dodging=false;dropHeld(target);recovery.delete(target.id);}if(target.locateUntil&&n>0){const q=able(a)?save(target,2,Math.min(30,Math.max(10,Math.floor(n/2)))):null;if(!q?.passed)target.locateUntil=null;note({action:'item-concentration',id:target.id,save:q,active:!!target.locateUntil,sourceRef:ref('Concentration')});}
  }
  note({action:'damage',id:target.id,cause,parts:applied,amount:n,critical,before,after:life(a)});
  if(isGiant(target)&&a.hp<=81&&!retreat){retreat={at:frame.now,trigger:target.id};note({action:'giant-retreat-intent',trigger:target.id,sourceRef:ref('attack')});}
  if(target.kind==='Magmin'&&before.hp>0&&a.hp===0&&!target.burst){target.burst=true;const raw=day.r.sum(2,6);
   note({action:'Death Burst',id:target.id,raw,sourceRef:ref('Magmin')});
   for(const other of bodies().filter(r=>r!==target&&!r.actor.dead&&near(target,r,10))){if(structureSight(target,other)!=='clear'){missing('Magmin Death Burst propagation through partial/total structure cover is unbound');continue;}const cover=bodyCover(target,other),q=save(other,1,11,cover.bonus);note({action:'Death Burst save',id:other.id,origin:target.id,...q,cover});damage(other,[part('fire',q.passed?Math.floor(raw/2):raw)],{cause:target.id});}
   for(const b of buildings)if(near(target,b,10))igniteBuilding(b,target.id);
  }
  if((target.mount||target.rider)&&a.hp===0)missing('Mounted rider/mount loss needs the reviewed fall, dismount and independent-lifetime continuation');
  return n;
 }
 function save(r,index,dc,coverBonus=0){const modifier=(r.pc!==undefined?r.actor.p.save[index]:r.m.save[index])+coverBonus;const automatic=r.actor.hp===0&&(index===0||index===1);const faces=automatic?[]:[day.r.die(20)];if(!automatic&&index===1&&r.dodging&&able(r.actor)&&currentSpeed(r)>0)faces.push(day.r.die(20));const face=faces.length?Math.max(...faces):null;
  return {face,faces,modifier,dc,passed:face!==null&&face+modifier>=dc,automaticFailure:automatic};}
 function igniteBuilding(b,by){if(!b.burning){b.burning=true;note({action:'building-ignited',id:b.id,by,sourceRef:ref('Magmin')});scopes.push({material:true,reason:'Fire spread/structural consequences at '+b.id+' remain unbound beyond the printed ignition',sourceRef:ref('Magmin')});}}
 // More turn/effect handlers are installed below; keep all bodies live while
 // these independent mechanics are developed, never replace them with counters.
 function hostileReach(r){return isGiant(r)&&r.held?.includes('Greatsword')&&r.held.length===1?10:5;}
 function hostile(a,b){return (a.team==='raiders')!==(b.team==='raiders');}
 function blockAt(r,xy,known=null){
  const moving={...r,xy};const linked=new Set([r.id,r.rider,r.mount].filter(Boolean));
  if(buildings.some(b=>b.hp>0&&overlap(moving,b)))return {hard:['building'],contacts:[]};
  const contacts=bodies().filter(b=>!linked.has(b.id)&&(!known||known.has(b.id))&&!b.actor.dead&&!b.departed&&overlap(moving,b));
  const hard=contacts.filter(b=>hostile(r,b)&&able(b.actor)&&!(r.width>=b.width+10||b.width>=r.width+10));
  return {hard,contacts};
 }
 function move(r,to,budget,{desired=0,disengage=false,riderReach=false}={}){
  if(!able(r.actor)||r.departed||frame?.movementUnresolved)return 0;
  const old=[...r.xy],known=new Set(bodies().filter(b=>visible(r,b)).map(b=>b.id)),way=[];let used=0,at=[...r.xy];
  const goal=Array.isArray(to)?{xy:to,width:5}:to;
  const distanceAt=xy=>range(riderReach?{...byId.get(r.rider),xy:xy.map((n,i)=>n+r.riderOffset[i])}:{...r,xy},goal);
  if(distanceAt(r.xy)<=desired&&!blockAt(r,r.xy).contacts.length){note({action:'movement-budget',id:r.id,from:old,to:[...r.xy],feet:0,cost:0,budget,disengage,path:[],stepCosts:[]});return 0;}
  // Bounded Dijkstra: passing an ally is free under XPHB, but the final
  // space must be empty. Pick an actual reachable endpoint rather than trim
  // an entire greedy route back to zero merely because its last cell is held.
  const first={p:at,cost:0,parent:null},queue=[first],visited=new Map([[at.join(','),first]]),endpoints=[];
  while(queue.length){
   queue.sort((a,b)=>a.cost-b.cost||a.p[0]-b.p[0]||a.p[1]-b.p[1]);const node=queue.shift();
   if(visited.get(node.p.join(','))!==node)continue;
   const here=blockAt(r,node.p,known),distance=distanceAt(node.p);
   if(!here.contacts.length)endpoints.push({...node,score:distance<=desired?0:distance-desired});
   if(node.cost>=budget)continue;
   for(const dx of [-5,0,5])for(const dy of [-5,0,5])if(dx||dy){
    const p=[node.p[0]+dx,node.p[1]+dy],q=blockAt(r,p,known);if(q.hard.length)continue;
    const stepCost=5+(q.contacts.some(b=>hostile(r,b))?5:0),cost=node.cost+stepCost;if(cost>budget)continue;
    const key=p.join(','),old=visited.get(key);if(old&&old.cost<=cost)continue;
    const next={p,cost,stepCost,parent:node};visited.set(key,next);queue.push(next);
   }
  }
  endpoints.sort((a,b)=>a.score-b.score||a.cost-b.cost||(Math.abs(a.p[0]-goal.xy[0])+Math.abs(a.p[1]-goal.xy[1]))-(Math.abs(b.p[0]-goal.xy[0])+Math.abs(b.p[1]-goal.xy[1]))||a.p[0]-b.p[0]||a.p[1]-b.p[1]);
  let selected=endpoints[0];while(selected?.parent){way.unshift({p:selected.p,cost:selected.stepCost});selected=selected.parent;}
  let walked=0,spent=0;const actualPath=[],stepCosts=[];
  const terrainCost=contacts=>5+(contacts.some(b=>hostile(r,b))?5:0);
  function stop(reason){
   const inside=blockAt(r,r.xy).contacts.length>0;
   note({action:'movement-budget-stop',id:r.id,point:[...r.xy],spent,budget,reason,insideOccupiedSpace:inside});
   if(inside){frame.movementUnresolved=true;missing('Movement continuation inside occupied space needs a legal reroute; this turn is unresolved, not a voluntary endpoint');}
  }
  for(let index=0;index<way.length;index++){
   const q=way[index],previous=[...r.xy],future={...r,xy:q.p};let actual=blockAt(r,q.p);
   if(actual.hard.length||index===way.length-1&&actual.contacts.length){note({action:'movement-obstruction-observed',id:r.id,atPoint:[...r.xy],next:q.p});stop('destination cannot be entered or used as an endpoint');break;}
   let cost=terrainCost(actual.contacts);
   if(cost!==q.cost){
    const observed=actual.contacts.filter(b=>visible(r,b));for(const body of observed)known.add(body.id);
    note({action:'movement-terrain-observed',id:r.id,point:[...r.xy],next:q.p,observed:observed.map(b=>b.id),plannedCost:q.cost,actualCost:cost});
    if(actual.contacts.some(b=>!known.has(b.id))){frame.movementUnresolved=true;missing('The still-unseen traversed creature needs a bound contact/route observation; no free hidden-path planning');break;}
    // Reserve the cost of leaving this now-observed occupied stretch. This
    // lookahead uses only currently known bodies, never hidden future actors.
    if(actual.contacts.length&&!blockAt(r,r.xy).contacts.length){
     let exitCost=0,exitFound=false;
     for(let j=index;j<way.length;j++){
      const visibleStep=blockAt(r,way[j].p,known);if(visibleStep.hard.length)break;
      exitCost+=terrainCost(visibleStep.contacts);
      if(!visibleStep.contacts.length){exitFound=true;break;}
     }
     if(!exitFound||spent+exitCost>budget){stop('remaining movement cannot leave the observed occupied stretch');break;}
    }
   }
   if(spent+cost>budget){stop('actual next-step cost exceeds remaining movement');break;}
   if(!disengage)for(const enemy of bodies().filter(b=>hostile(r,b)&&able(b.actor)&&!b.departed&&b.react!==false)){
    if(near(r,enemy,hostileReach(enemy))&&!near(future,enemy,hostileReach(enemy))&&visible(enemy,r)){
     if(enemy.pc!==undefined||['civilian','uncommitted-mount'].includes(enemy.job))continue; // Declared evacuation reaction policy; Uncanny Dodge is separate.
     enemy.react=false;strike(enemy,r,{opportunity:true});if(!able(r.actor)||gaps.size)break;
    }
   }
   if(!able(r.actor)||gaps.size)break;
   // Reactions can change the world. Recheck the actual footprint and price
   // before committing this step; all earlier movement/damage stays committed.
   actual=blockAt(r,q.p);cost=terrainCost(actual.contacts);
   if(actual.hard.length||index===way.length-1&&actual.contacts.length||spent+cost>budget){stop('reaction changed destination or movement price');break;}
   relocate(r,q.p);for(const pc of pcs)if(isEnemy(r)&&visible(pc,{...r,xy:previous})&&visible(pc,r))knowledge.get(pc.id).motion.set(r.id,{at:frame.now,from:previous,to:[...r.xy]});actualPath.push([...q.p]);stepCosts.push(cost);walked+=5;spent+=cost;
   if(isGiant(r))markOrigin(r,previous,q.p);
  }
  note({action:'movement-budget',id:r.id,from:old,to:[...r.xy],feet:walked,cost:spent,budget,disengage,path:actualPath,stepCosts,unresolved:!!frame.movementUnresolved});
  if(isEnemy(r)&&zone(r)==='north-exit'){r.departed=true;r.e.sceneDeparted=true;note({action:'raider-left',id:r.id,hp:r.actor.hp});
   if(r.rider){const rider=byId.get(r.rider);rider.departed=true;rider.e.sceneDeparted=true;}
   if(fragment.holder===r.id){fragment.escapedAt=frame.now;note({action:'fragment-carried-away',id:r.id,weightLb:1000,point:[...r.xy]});}
  }
  return walked;
 }
 const attacks={
  'Fire Giant':{melee:{name:'Greatsword',hit:11,faces:6,die:6,add:7,type:'slashing',reach:10},ranged:{name:'Rock',hit:11,faces:4,die:10,add:7,type:'bludgeoning',normal:60,long:240}},
  'Orog':{melee:{name:'Greataxe',hit:6,faces:1,die:12,add:4,type:'slashing',reach:5},ranged:{name:'Javelin',hit:6,faces:1,die:6,add:4,type:'piercing',normal:30,long:120}},
  'Orc':{melee:{name:'Greataxe',hit:5,faces:1,die:12,add:3,type:'slashing',reach:5},ranged:{name:'Javelin',hit:5,faces:1,die:6,add:3,type:'piercing',normal:30,long:120}},
  'Axe Beak':{melee:{name:'Beak',hit:4,faces:1,die:8,add:2,type:'slashing',reach:5}},
  'Magmin':{melee:{name:'Touch',hit:4,faces:2,die:6,add:0,type:'fire',reach:5}},
  'Darathra Shendrel':{melee:{name:'Greatsword',hit:5,faces:2,die:6,add:3,type:'slashing',reach:5},ranged:{name:'Heavy Crossbow',hit:2,faces:1,die:10,add:0,type:'piercing',normal:100,long:400}},
  'Darz Helgar':{melee:{name:'Shortsword',hit:4,faces:1,die:6,add:2,type:'piercing',reach:5},ranged:{name:'Sling',hit:4,faces:1,die:4,add:2,type:'bludgeoning',normal:30,long:120}},
  'Urgala Meltimer':{melee:{name:'Morningstar',hit:5,faces:1,die:8,add:3,type:'piercing',reach:5},ranged:{name:'Shortbow',hit:3,faces:1,die:6,add:1,type:'piercing',normal:80,long:320}},
  'Ghelryn Foehammer':{melee:{name:'Battleaxe',hit:6,faces:1,die:8,add:4,type:'slashing',reach:5}},
  'Commoner':{melee:{name:'Club',hit:2,faces:1,die:4,add:0,type:'bludgeoning',reach:5}},
  'Warhorse':{melee:{name:'Hooves',hit:6,faces:2,die:6,add:4,type:'bludgeoning',reach:5}},
 };
 const natural=new Set(['Beak','Touch','Hooves','Rock']);
 const npcItems=new Map(rows.map(r=>[r.id,new Map(Object.values(attacks[r.kind]).filter(w=>!natural.has(w.name)).map(w=>[w.name,isGiant(r)?r.id+'-sword':r.id+'-'+w.name.toLowerCase().replaceAll(' ','-')]))]));
 const itemEntities=[];
 for(const r of rows){r.heldItems=new Map();for(const [name,id] of npcItems.get(r.id)){
  if(name==='Javelin'){r.javelins=Array.from({length:4},(_,i)=>id+'-'+(i+1));for(const item of r.javelins)itemEntities.push({id:item,kind:'item',holder:r.id,name});}
  else {itemEntities.push({id,kind:'item',holder:r.id,name});if(r.held.includes(name))r.heldItems.set(name,id);}
 }}
 const itemFor=(r,name)=>r.heldItems.get(name)??(name==='Javelin'?r.javelins?.find(id=>position(id)?.holder===r.id):npcItems.get(r.id)?.get(name));
 function equipForAttack(r,name){
  if(r.held.includes(name))return true;
  const itemId=itemFor(r,name);if(!itemId){if(natural.has(name)){r.held=[name];return true;}return false;}
  const p=position(itemId);if(!p)return false;
  if(p.holder!==r.id){
   const at=zone(r),xy=looseItems.get(itemId);
   if(p.holder!==null||p.at!==at||!xy||range(r,{xy,width:5})>5)return false;
   note({action:'npc-retrieve-weapon',id:r.id,itemId,attackEquip:1},[{kind:'custody',entityId:itemId,fromHolder:null,toHolder:r.id,at}]);looseItems.delete(itemId);
  }
  const stowed=r.held.filter(x=>x!==name);r.held=[name];r.heldItems.clear();r.heldItems.set(name,itemId);
  note({action:'npc-equip',id:r.id,weapon:name,stowed,ordinaryInteraction:stowed.length?1:0,attackEquip:1,sourceRef:ref('Attack')});
  return stowed.length===0; // Switching two objects uses a single generic Attack, not Multiattack.
 }
 function bodyCover(from,to){
  const a=[...from.xy,(from.z??0)+(from.actor.prone?1:from.height)/2],b=[...to.xy,(to.z??0)+(to.actor.prone?1:to.height)/2];
  const blockers=bodies().filter(r=>r!==from&&r!==to&&!r.actor.dead&&!r.departed&&r.id!==from.mount&&r.id!==to.mount&&r.id!==from.rider&&r.id!==to.rider&&rayThroughBox(a,b,{...r,height:r.actor.prone?1:r.height})).map(r=>r.id);
  return {bonus:blockers.length?2:0,blockers,sourceRef:ref('cover detail')};
 }
 function strike(r,target,{opportunity=false,weapon=null}={}){
  const distance=range(r,target),options=attacks[r.kind];if(!options)return;
  let w=weapon??(opportunity?options.melee:distance<=options.melee.reach?options.melee:options.ranged);if(!w||distance>(w.long??w.reach)||!visible(r,target))return;
  if(opportunity&&(!r.held.includes(w.name)||w.name==='Greatsword'&&r.held.length>1)&&!natural.has(w.name))w={name:'Unarmed Strike',hit:options.melee.hit,faces:0,die:1,add:Math.max(0,1+Math.floor((r.m.strength-10)/2)),type:'bludgeoning',reach:5};
  if(distance>(w.long??w.reach))return;
  if(!natural.has(w.name)&&w.name!=='Unarmed Strike'&&!r.held.includes(w.name))return;
  if(structureSight(r,target)==='partial'){missing('Partial structure cover degree for this attack is unbound');return;}
  const ammunition={'Shortbow':'arrows','Heavy Crossbow':'bolts','Sling':'stones','Javelin':'javelins'}[w.name];
  if(ammunition){if(r.stock[ammunition]<=0)return;r.stock[ammunition]--;note({action:'npc-ammunition',id:r.id,weapon:w.name,remaining:r.stock[ammunition]});if(w.name==='Javelin'){const itemId=itemFor(r,'Javelin');need(position(itemId)?.holder===r.id,'foreign javelin');looseItems.set(itemId,[...target.xy]);note({action:'javelin-thrown',id:r.id,itemId,target:target.id,landing:[...target.xy]},[{kind:'custody',entityId:itemId,fromHolder:r.id,toHolder:null,at:zone(r)}]);if(zone(target)!==zone(r))note({action:'javelin-flight',id:itemId,from:zone(r),to:zone(target)},[transfer([itemId],zone(r),zone(target))]);r.heldItems.delete('Javelin');}}
  if(r.controlledBy!==undefined&&!opportunity){missing('Controlled mount cannot acquire a Beak main attack');return;}
  if(isGiant(r)&&r.held.includes('Fragment')){if(!opportunity||distance>5)return;w={name:'Unarmed Strike',hit:11,faces:0,die:1,add:8,type:'bludgeoning',reach:5};}
  const t=target.actor,d=day.r,adv=t.hp===0||t.prone&&distance<=5;
  const dis=t.prone&&distance>5||w.long&&distance>w.normal||target.dodging&&able(t)&&visible(target,r)||r.actor.prone||w.long&&bodies().some(b=>hostile(r,b)&&able(b.actor)&&near(r,b));
  const cover=bodyCover(r,target),q=dieAttack(d,w.hit,(target.pc!==undefined?target.actor.p.ac:target.m.ac)+cover.bonus,Number(!!adv)-Number(!!dis));
  const critical=q.critical||q.hit&&t.hp===0&&distance<=5;
  let bonusDice=r.m.giantSlayer&&isGiant(target)?2:0;
  if(r.kind==='Darz Helgar'&&!frame.sneak&&q.hit&&q.edge>=0&&(q.edge>0||bodies().some(b=>b!==r&&b.team===r.team&&able(b.actor)&&near(b,target)))){bonusDice+=2;frame.sneak=true;}
  const weaponDice=q.hit?Array.from({length:(critical?2:1)*w.faces},()=>d.die(w.die)):[],extraDice=q.hit?Array.from({length:(critical?2:1)*bonusDice},()=>d.die(6)):[];
  const raw=q.hit?weaponDice.reduce((a,b)=>a+b,0)+w.add+extraDice.reduce((a,b)=>a+b,0):0;
  let reduced=raw;
  if(q.hit&&target.pc!==undefined&&target.actor.p.cls==='Rogue'&&target.actor.p.level>=5&&target.actor.react&&visible(target,r)){
   target.actor.react=false;reduced=Math.floor(raw/2);note({action:'Uncanny Dodge',id:target.id,attacker:r.id,before:raw,after:reduced,sourceRef:ref('Uncanny Dodge')});
  }
  note({action:opportunity?'Opportunity Attack':w.name,id:r.id,target:target.id,range:distance,...q,cover,critical,weaponDice,extraDice,flat:w.add,raw,reduced,giantSlayer:r.m.giantSlayer&&isGiant(target),sourceRef:r.m.sourceRef});
  if(q.hit){damage(target,[part(w.type,reduced)],{critical,cause:r.id});if(r.kind==='Magmin'&&!target.actor.dead){target.burning=true;note({action:'creature-ignited',id:target.id,by:r.id,sourceRef:ref('Magmin')});}}
 }
 function npcAttack(r,target){
  if(frame.movementUnresolved)return false;
  const w=attacks[r.kind],distance=range(r,target),melee=distance<=w.melee.reach;
  let count=(['Orog','Fire Giant','Ghelryn Foehammer'].includes(r.kind)&&melee||r.kind==='Darathra Shendrel'&&melee||r.kind==='Urgala Meltimer')?2:1;
  const selected=melee?w.melee:w.ranged;if(!selected)return false;
  const ammunition={'Shortbow':'arrows','Heavy Crossbow':'bolts','Sling':'stones','Javelin':'javelins'}[selected.name];
  if(ammunition&&r.stock[ammunition]<=0)return false;
  const multiReady=equipForAttack(r,selected.name);if(!r.held.includes(selected.name))return;if(!multiReady)count=1;
  npcMain(r,'printed-attack',r.kind,()=>{for(let n=0;n<count&&able(r.actor)&&!target.actor.dead;n++){strike(r,target);if(selected.name==='Javelin')r.held=r.held.filter(x=>x!=='Javelin');}return {target:target.id,attacks:count};});return true;
 }
 function commandVisibility(index,t){const from=pcs[index];return visible(from,t)&&range(from,t)<=60&&t.controlledBy===undefined&&!t.mount&&isGiant(t);}
 const command=bindCommands({source:data.command,roster,targets:rows,frame:()=>frame,visible:commandVisibility,save,ownMain:own});
 function burnEnd(r){if(!r.burning||r.actor.dead)return;const raw=day.r.die(6);note({action:'ignition-end-turn',id:r.id,raw,sourceRef:ref('Magmin')});damage(r,[part('fire',raw)],{cause:'Magmin Touch ignition'});}
 function clearFire(r){r.burning=false;note({action:'douse',id:r.id,sourceRef:ref('Magmin')});}
 function giantTurn(r){
  if(retreat){
   r.publicAction='withdrawing';note({action:'giant-withdrawal-order',id:r.id,sourceRef:ref('attack')});
   withdrawOrder(r);
   npcMain(r,'Dash', 'Dash',()=>({extraMovement:r.m.speed}));move(r,exit,r.moveBudget+currentSpeed(r));return;
  }
  if(fragment.holder){npcMain(r,'Dash','Dash',()=>({extraMovement:r.m.speed}));r.publicAction=fragment.holder===r.id?'carrying-away':'withdrawing';move(r,exit,r.moveBudget+currentSpeed(r));return;}
  for(const m of rows.filter(x=>x.job==='magmin'&&!x.fireOrder&&able(x.actor)&&range(r,x)<=240&&visible(x,r))){m.fireOrder={from:r.id,at:frame.now,target:m.building};note({action:'fire-target-received',...m.fireOrder,to:m.id,range:range(r,m),sourceRef:ref('attack')});}
  if(r.id==='ildmane'&&!r.located){
   npcMain(r,'Rod of the Vonindod','Rod of the Vonindod',()=>{need(r.rodCharges>0&&r.held.includes('Rod'),'no held charged rod');r.rodCharges--;r.locateUntil=frame.now+600;r.located=true;if(able(oks.actor)&&range(r,oks)<=60&&visible(r,oks)){oks.located=true;note({action:'fragment-location-received',from:r.id,to:oks.id,range:range(r,oks),sourceRef:REF});}
    // SKT supplies the location result; the item still pays its action/charge
    // and maintains PHB Locate Object concentration. Prior attunement and no
    // lead obstruction are explicit local initial conditions.
    r.held=r.held.filter(x=>x!=='Rod');return {charges:r.rodCharges,located:'T2',knowledge:'source-scripted fragment location',concentrationUntil:r.locateUntil,spellRef:ref('Locate Object'),itemCastingRef:ref('item casting'),stowedRod:true,ordinaryInteraction:1};});
   move(r,{xy:r.id==='ildmane'?[-10,15]:[10,15],width:15},r.moveBudget);return;
  }
  if(!r.located)return;
  if(!near(r,pit,5)){npcMain(r,'Dash','Dash',()=>({extraMovement:r.m.speed}));move(r,r.id==='ildmane'?[-10,15]:[10,15],r.moveBudget+currentSpeed(r));return;}
  if(fragment.phase==='loose'){
   const target={xy:fragment.xy,width:5};move(r,target,r.moveBudget,{desired:5});
   if(near(r,target,5)&&r.held.length<=1)npcMain(r,'recover-fragment','fragment',()=>{if(r.held.length){r.held=[];note({action:'stow-giant-tool',id:r.id,ordinaryInteraction:1,sourceRef:ref('turn')});}return takeFragment(r);});return;
  }
  const sword=position(r.id+'-sword');
  if(fragment.work<10&&!r.held.includes('Greatsword')){
   if(sword?.holder===null&&sword.at===zone(r)){const xy=looseItems.get(r.id+'-sword');if(!xy||range(r,{xy,width:5})>5){missing('Dropped giant tool is not reachable; alternate excavation route is unbound');return;}note({action:'retrieve-giant-tool',id:r.id,interaction:1},[{kind:'custody',entityId:r.id+'-sword',fromHolder:null,toHolder:r.id,at:zone(r)}]);looseItems.delete(r.id+'-sword');r.held.push('Greatsword');}
   else if(sword?.holder===r.id){r.held.push('Greatsword');note({action:'draw-giant-tool',id:r.id,interaction:1,sourceRef:ref('turn')});}
  }
  if(fragment.work<10){
   if(!r.held.includes('Greatsword')){missing('Alternate giant excavation tools/hands need a source work binding');return;}
   npcMain(r,'dig','fragment',()=>{const before=fragment.work;fragment.work++;r.publicAction='dig';if(fragment.work===10)fragment.phase='exposed';
    for(const pc of pcs)if(visible(pc,r)){knowledge.get(pc.id).excavation={at:frame.now,source:r.id,place:'T2'};knowledge.get(pc.id).actions.set(r.id,{at:frame.now,action:'dig'});}
    return {before,after:fragment.work,totalRequired:10,tool:'Greatsword as a tool; no invented Two-Handed attack requirement'};});return;
  }
  npcMain(r,'pull-free','fragment',()=>{need(fragment.phase==='exposed','not exposed');r.held=r.held.filter(x=>x!=='Greatsword');note({action:'stow-giant-tool',id:r.id,ordinaryInteraction:1,sourceRef:ref('turn')});return takeFragment(r,true);});
  move(r,exit,r.moveBudget);
 }
 function takeFragment(r,pull=false){
  need(!fragment.holder&&r.held.length===0,'no two free hands for source carry');
  const at=zone(r);need(position('fragment')?.at===at,'fragment not present');
  fragment.phase='carried';fragment.holder=r.id;fragment.extractedAt??=frame.now;r.held.push('Fragment');r.publicAction='carrying-away';
  note({action:'fragment-custody',id:r.id,weightLb:1000,hands:2,pull,point:[...r.xy]},[{kind:'custody',entityId:'fragment',fromHolder:null,toHolder:r.id,at}]);
  return {fragment:'fragment',holder:r.id,weightLb:1000,hands:2,pull};
 }
 function currentSpeed(r){return Math.max(0,(r.pc!==undefined?r.actor.p.speed:r.m.speed)-(Number.isInteger(r.slowUntil)?10:0));}
 function npcTarget(r){
  let candidates=bodies().filter(t=>hostile(r,t)&&!t.actor.dead&&t.actor.hp>0&&!t.departed&&visible(r,t));
  if(r.kind==='Orc'){
   const archers=candidates.filter(t=>(t.pc!==undefined?gear.held(t.id):t.held).some(n=>['Shortbow','Heavy Crossbow','Sling'].includes(n)));
   if(archers.length)candidates=archers;
  }
  if(isEnemy(r)){
   const inReach=candidates.filter(t=>near(r,t,hostileReach(r)));
   const nearbyNPC=inReach.filter(t=>t.pc===undefined);
   if(nearbyNPC.length)candidates=nearbyNPC;
   else if(!inReach.length){const accessibleNPC=candidates.filter(t=>t.pc===undefined&&range(r,t)<=currentSpeed(r)+hostileReach(r));if(accessibleNPC.length)candidates=accessibleNPC;}
  }
  // Actual visible held bows motivate the rider's printed melee-distraction
  // role. At comparable immediate opportunities, printed NPC preference wins.
  return candidates.sort((a,b)=>range(r,a)-range(r,b)||Number(a.pc!==undefined)-Number(b.pc!==undefined)||a.id.localeCompare(b.id))[0];
 }
 function withdrawOrder(r){
  for(const f of rows.filter(x=>isEnemy(x)&&!isGiant(x)&&!x.departed&&able(x.actor)&&range(r,x)<=240&&visible(x,r))){
   f.retreatReceived=true;note({action:'retreat-order-received',from:r.id,to:f.id,range:range(r,f),channel:'declared prearranged visual withdrawal signal',sourceRef:REF});
  }
 }
 function npcTurn(_,e){
  const r=byEnemy.get(e);need(r,'foreign Triboar entity');
  const effect=command.nextTurn(r.id);
  if(r.departed||r.actor.dead){if(effect)note({action:'command-expired-on-inactive-turn',...effect});return true;}
  r.react=true;r.bonus=true;r.publicAction=null;
  if(r.locateUntil&&r.locateUntil<=frame.now){r.locateUntil=null;note({action:'item-concentration-expired',id:r.id});}
  actorDeathSave(r);if(!able(r.actor)){if(effect)note({action:'command-expired-on-inactive-turn',...effect});return true;}
  if(effect){if(effect.dropHeld)dropHeld(r);note({action:'command-next-turn',...effect});return true;}
  let speed=currentSpeed(r);r.moveBudget=speed;
  if(r.actor.prone&&speed>0){r.actor.prone=false;r.moveBudget-=Math.floor(speed/2);note({action:'npc-stand',id:r.id,cost:Math.floor(speed/2),sourceRef:ref('Prone')});}
  if(r.burning){npcMain(r,'douse','Magmin',()=>{clearFire(r);});return true;}
  if(isGiant(r)){if(fragment.holder)withdrawOrder(r);giantTurn(r);return true;}
  if(r.job==='civilian'||r.job==='uncommitted-mount'){
   const goal=r.destination??[-50,-250];
   if(zone(r)!=='south-safe'){
    npcMain(r,'Dash','Dash',()=>({extraMovement:speed}));move(r,goal,r.moveBudget+speed);
    if(zone(r)==='south-safe'&&r.arrived===undefined){r.arrived=frame.now;note({action:'civilian-arrived',id:r.id,group:r.group??'owned-horse',point:[...r.xy],alive:!r.actor.dead});}
   }else npcMain(r,'Dodge','Dodge',()=>{r.dodging=true;return {until:'next actual owner turn'};});
   return true;
  }
  if(r.job==='controlled-mount')return true;
  if(r.retreatReceived){
   const pursuer=npcTarget(r),nearbyGiant=rows.some(g=>isGiant(g)&&!g.departed&&!g.actor.dead&&visible(r,g)&&range(r,g)<=60),w=attacks[r.kind];
   if(pursuer&&nearbyGiant&&(near(r,pursuer,w.melee.reach)||w.ranged&&range(r,pursuer)<=w.ranged.normal)){
    r.publicAction='covering-retreat';note({action:'rear-guard-opportunity',id:r.id,target:pursuer.id,nearbyVisibleGiant:true,sourceRef:ref('attack')});
    if(npcAttack(r,pursuer))return true;
   }
   if(r.mount){mountedMove(r,exit,true);return true;}
   npcMain(r,'Dash','Dash',()=>({extraMovement:speed}));move(r,exit,r.moveBudget+speed);return true;
  }
  if(r.job==='magmin'){
   const b=buildings.find(b=>b.id===r.building),target=npcTarget(r);
   if(target&&near(r,target,5)){npcAttack(r,target);return true;}
   if(!r.fireOrder){npcMain(r,'Dodge','Dodge',()=>{r.dodging=true;return {awaitingVisibleGiantDirective:true};});return true;}
   if(!b.burning){
    move(r,b,r.moveBudget,{desired:5});
    if(near(r,b,5))npcMain(r,'Touch object','Magmin',()=>{const q=dieAttack(day.r,4,11),before=b.hp,raw=q.hit?day.r.sum(q.critical?4:2,6):0;if(q.hit){b.hp=Math.max(0,b.hp-raw);igniteBuilding(b,r.id);if(!b.hp)note({action:'cloth-structure-destroyed',id:b.id,sourceRef:ref('Breaking Objects')});}
      return {target:b.id,...q,raw,before,after:b.hp,objectCondition:'authored Large resilient cloth tent, AC 11 / HP 27; later fire spread unresolved',sourceRef:ref('Breaking Objects')};});
    else npcMain(r,'Dash','Dash',()=>{move(r,b,speed,{desired:5});});
   }else if(target){move(r,target,r.moveBudget,{desired:5});if(near(r,target,5))npcAttack(r,target);else npcMain(r,'Dash','Dash',()=>{move(r,target,speed,{desired:5});});}
   return true;
  }
  const target=npcTarget(r);if(!target)return true;
  if(r.mount){mountedMove(r,target,false);if(!frame.paid&&able(r.actor)&&!npcAttack(r,target))npcMain(r,'Dodge','Dodge',()=>{r.dodging=true;return {tactic:'mounted rider holds position when its declared ranged ammunition is unavailable; alternate dismount remains a candidate'};});return true;}
  const w=attacks[r.kind],preferRange=r.kind==='Urgala Meltimer'&&r.held.includes('Shortbow')?80:w.melee.reach;
  move(r,target,r.moveBudget,{desired:preferRange});
  if(!frame.movementUnresolved&&range(r,target)>w.melee.reach&&['Orc','Orog'].includes(r.kind)&&r.bonus&&visible(r,target)){
   r.bonus=false;note({action:'Aggressive',id:r.id,bonus:1,toward:target.id,sourceRef:r.m.sourceRef});move(r,target,speed,{desired:w.melee.reach});
  }
  if((range(r,target)<=w.melee.reach||w.ranged&&range(r,target)<=w.ranged.long)&&npcAttack(r,target))return true;
  npcMain(r,'Dash','Dash',()=>{move(r,target,speed,{desired:preferRange});});
  return true;
 }
 function mountedMove(r,to,leaving){
  const mount=byId.get(r.mount);if(!mount||!able(mount.actor)||!able(r.actor)){missing('Mounted rider/mount control continuation is unbound');return;}
  // One controlled-mount action in its rider's actual turn, never a second
  // Beak turn. Rider action remains independent; no fictitious PC payment.
  need(frame.boundary.index===16+rows.indexOf(r)&&!frame.mountPaid,'duplicate or foreign mount turn');frame.mountPaid=true;
  const action=leaving?'Dash':'Disengage';mount.react=true;
  frame.events.push({adapterId:'giants-source',actorId:mount.id,payment:{paid:true,claim:action,path:ref('mounted combat'),timing:'native-controlled-mount',cost:{main:1}},effects:[],
   detail:{action:'controlled-mount',id:mount.id,rider:r.id,mountAction:action,sourceRef:ref('mounted combat')}});
  history.push({at:frame.now,action:'controlled-mount',id:mount.id,rider:r.id,mountAction:action});
  move(mount,to,currentSpeed(mount)*(leaving?2:1),{desired:leaving?0:5,disengage:!leaving,riderReach:!leaving});
 }
 function spellReady(i,name){
  const m=roster[i];if(!able(m.actor))return false;
  if(name==='Command')return !!command.price(i,1);
  const rule=data.spells[name],route=rule.level?'slot':'cantrip';
  return m.sourceInventory.some(g=>g.resource===name&&g.families?.includes(route)&&m.io.enumerate({actorId:m.id,claim:{spell:name,route,grantId:g.grantId}},m.io.snapshot()).length);
 }
 function cast(i,name){const family=data.spells[name].level?'slot':'cantrip',a=pcs[i].actor,q=a.can(name,0,{adventureFamily:family});
  if(!q)return null;need(q[0]===family&&a.pay(name,q),'unpaid Triboar effect');return q[1];}
 function view(i){
  const pc=pcs[i],a=pc.actor,k=knowledge.get(pc.id);
  const foes=rows.filter(r=>isEnemy(r)&&visible(pc,r)&&!r.actor.dead&&r.actor.hp>0).map(r=>({id:r.id,kind:r.kind,visible:true,creature:true,point:[...r.xy],distance:range(pc,r),
   holdingFragment:r.held.includes('Fragment'),observedAction:k.actions.get(r.id)?.action??null,observedActionAt:k.actions.get(r.id)?.at??null,visiblyLeaving:(()=>{const m=k.motion.get(r.id);return !!m&&m.to[0]>=m.from[0]&&m.to[1]>m.from[1]&&m.at>=clock()-6;})(),
   threatensCivilian:rows.some(t=>t.job==='civilian'&&visible(pc,t)&&near(r,t,10)),structureSight:structureSight(pc,r)}));
  const allies=bodies().filter(r=>r.team==='town').map(r=>{const seen=r===pc||visible(pc,r),base={id:r.id,visible:seen};
   return seen?{...base,point:[...r.xy],distance:range(pc,r),down:r.actor.hp===0&&!r.actor.dead,dead:!!r.actor.dead,
     // Stability is not observable without examination; don't expose the
     // referee's death-save successes or scheduled recovery roll.
     burning:!!r.burning}:base;});
  return freeze({at:clock(),id:pc.id,order:{...orders[pc.id]},own:{able:able(a),hp:a.hp,prone:!!a.prone,point:[...pc.xy],speed:a.p.speed,bonus:a.bonus,cunning:a.p.cls==='Rogue',burning:!!pc.burning},
   foes,allies,spells:[...Object.keys(data.spells),'Command'].filter(n=>n!=='Light'&&spellReady(i,n)),weapons:gear.weapons(pc.id,pc.xy,zone(pc)),
   knowledge:{origin:k.origin?structuredClone(k.origin):null,excavation:k.excavation?structuredClone(k.excavation):null},
   geometry:'Authored daytime open streets; opaque cloth tents. Unknown partial structure cover is a gap.',
   candidateGaps:roster[i].sourceInventory.filter(g=>g.resource&&!Object.hasOwn(data.spells,g.resource)&&g.resource!=='Command').map(g=>g.resource)});
 }
 function pcAttack(i,name,id){
  const r=byId.get(id),pc=pcs[i],a=pc.actor,d=day.rd[i],w=['Rapier','Shortbow'].includes(name);
  if(!r||r.actor.dead||!visible(pc,r))return false;const distance=range(pc,r),max=w?(name==='Rapier'?5:320):data.spells[name].range;
  if(distance>max)return false;
  if(structureSight(pc,r)==='partial'&&!['Magic Missile','Sacred Flame'].includes(name)){missing('Partial structure cover degree for PC attack is unbound');return false;}
  if(w){const q=gear.equip(pc.id,name,pc.xy,zone(pc),!frame.interaction);if(!q)return false;q.apply();if(q.interaction)frame.interaction=true;note(q.detail,q.effects);if(name==='Shortbow'&&!gear.arrow(pc.id))return false;}
  const rank=w?0:cast(i,name);if(rank===null){note({action:'payment-refused',id:pc.id,name});return false;}
  own(i,pc.id,name,w?ref(name):data.spells[name].sourceRef,()=>{
   if(name==='Magic Missile'){const darts=Array.from({length:rank+2},()=>d.die(4)+1);damage(r,[part('force',darts.reduce((x,y)=>x+y,0),true)],{cause:pc.id});return {target:id,rank,darts};}
   const close=bodies().some(t=>hostile(pc,t)&&able(t.actor)&&near(pc,t)&&visible(t,pc));
   const beams=name==='Eldritch Blast'?2:1,hits=[];
   for(let n=0;n<beams;n++){
    // Beams were assigned to the observed target before the first hit; no
    // retargeting on private remaining HP. A corpse ends remaining targeting.
    if(r.actor.dead)break;
    const adv=r.actor.hp===0||r.actor.prone&&distance<=5,dis=a.prone||r.actor.prone&&distance>5||name!=='Rapier'&&close||name==='Shortbow'&&distance>80;
    const edge=Number(adv)-Number(!!dis),cover=bodyCover(pc,r),q=name==='Sacred Flame'?save(r,1,a.p.dc):dieAttack(d,(w?a.p.stat[1]:a.p.prime)+a.p.pb,r.m.ac+cover.bonus,edge);
    if(name==='Sacred Flame')q.hit=!q.passed;
    const crit=!!q.critical||q.hit&&r.actor.hp===0&&distance<=5;
    const sneak=w&&a.p.cls==='Rogue'&&q.hit&&!frame.sneak&&edge>=0&&(edge>0||bodies().some(t=>t!==pc&&t.team===pc.team&&able(t.actor)&&near(t,r)));
    const nd=name==='Eldritch Blast'||w?1:2,sides=name==='Eldritch Blast'?10:name==='Shortbow'?6:8;
    const raw=q.hit?d.sum(nd*(crit?2:1),sides)+(w?a.p.stat[1]:0)+(sneak?d.sum(crit?6:3,6):0):0;
    if(sneak)frame.sneak=true;
    if(q.hit){damage(r,[part(name==='Sacred Flame'?'radiant':name==='Ray of Frost'?'cold':name==='Eldritch Blast'?'force':'piercing',raw,!w)],{critical:crit,cause:pc.id});if(name==='Ray of Frost')r.slowUntil=i;}
    hits.push({beam:n+1,...q,cover,critical:crit,raw,sneak});
   }
   return {target:id,range:distance,rank,hits};
  });return true;
 }
 function reportOrigin(pc){
  const k=knowledge.get(pc.id),recipient=byId.get('darathra');
  if(!k.origin||!able(recipient.actor)||!visible(pc,recipient)||range(pc,recipient)>60)return false;
  evidence={at:frame.now,from:pc.id,to:recipient.id,claim:'giants approached from northeast',basis:structuredClone(k.origin),range:range(pc,recipient),sourceRef:REF};
  note({action:'origin-delivered',...evidence});return true;
 }
 function pcTurn(_,i){
  const pc=pcs[i],a=pc.actor;if(!able(a))return true;
  let budget=currentSpeed(pc);if(a.prone&&budget>0){const cost=Math.floor(budget/2);budget-=cost;a.prone=false;note({action:'stand',id:pc.id,cost,sourceRef:ref('Prone')});}
  const v=view(i),choice=chooseGiantsAction(v);note({action:'pc-decision',id:pc.id,view:v,choice});
  if(choice.kind==='wait')return true;
  if(v.order.report!==false)reportOrigin(pc);
  if(choice.bonus?.name==='Healing Word'&&a.bonus){
   const t=byId.get(choice.bonus.target);if(t&&!t.actor.dead&&visible(pc,t)&&near(pc,t,60)){const rank=cast(i,'Healing Word');if(rank!==null){a.bonus=false;const before=life(t.actor),rolled=day.rd[i].sum(2*rank,4)+a.p.prime,restored=healAmount(t.actor,rolled);
    note({action:'Healing Word',id:pc.id,target:t.id,rank,rolled,restored,before,after:life(t.actor),sourceRef:ref('Healing Word')});}}
  }else if(choice.bonus?.name==='Cunning Action: Dash'&&a.bonus&&a.p.cls==='Rogue'){a.bonus=false;budget+=a.p.speed;note({action:'Cunning Action: Dash',id:pc.id,bonus:1,sourceRef:ref('Cunning Action')});}
  if(choice.main==='Command'){if(!command.cast(i,{word:choice.command,targetIds:[choice.target],rank:1}))note({action:'payment-refused',id:pc.id,name:'Command'});}
  else if(choice.main==='Dodge')own(i,pc.id,'Dodge',ref('Dodge'),()=>{pc.dodging=currentSpeed(pc)>0;return {until:'next actual owner turn'};});
  else if(choice.main==='Dash')own(i,pc.id,'Dash',ref('Dash'),()=>{budget+=a.p.speed;return {extraMovement:a.p.speed};});
  else if(choice.main==='Disengage')own(i,pc.id,'Disengage',ref('Disengage'),()=>({movementDoesNotProvoke:true}));
  else if(choice.main==='douse')own(i,pc.id,'douse',ref('Magmin'),()=>clearFire(pc));
  else if(choice.main==='Spare the Dying'){
   const t=byId.get(choice.target);if(t&&!t.actor.dead&&t.actor.hp===0&&near(pc,t,30)&&visible(pc,t)){
    const rank=cast(i,'Spare the Dying');if(rank!==null)own(i,pc.id,'Spare the Dying',ref('Spare the Dying'),()=>{t.actor.stable=true;t.actor.successes=0;t.actor.failures=0;return {target:t.id,range:range(pc,t)};});
   }
  }else if(choice.main!=='wait'&&choice.target)pcAttack(i,choice.main,choice.target);
  if(able(a)&&choice.goal&&!gaps.size)move(pc,choice.goal,budget,{desired:choice.desiredRange??0,disengage:choice.main==='Disengage'});
  return true;
 }
 const adapter={id:'giants-source',edition,sourceRef:ref('attack'),testRefs:TEST,propose:()=>[]};
 return Object.freeze({actors:rows.map(r=>r.registration),adapters:[adapter],itemEntities,
  open(id,z,now,positions){
   need(!started&&id==='triboar'&&z==='town'&&sourceStatus(),'unbound/unapproved Triboar entry');started=true;
   need(ids.every(id=>positions.find(p=>p.id===id)?.at==='town'),'party must start in town');
   return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),canSeeAttacker:()=>true,certify:({positions})=>bodies().every(r=>positions.find(p=>p.id===r.id)?.at===zone(r))},
    foes:rows.map(r=>r.e),options:{rounds:80,reach:120},partyPosition:(id,ps)=>ps.find(p=>p.id===id)?.at===zone(byId.get(id)),
    dispatch:{sceneInitiative:true,onTurn:pcTurn,enemyAction:npcTurn,finished(){
     if(gaps.size){stopReason='implementation-gap';return true;}
     const allGone=rows.filter(isEnemy).every(r=>r.actor.dead||r.departed),safe=pcs.every(r=>zone(r)==='south-safe'||r.actor.dead),civResolved=rows.filter(r=>r.job==='civilian').every(r=>r.actor.dead||zone(r)==='south-safe');
     if(allGone&&!safe&&pcs.some(r=>r.actor.hp===0&&!r.actor.dead)){missing('Living incapacitated member remains in town: transport and safe recovery amid unresolved fire consequences are unbound');stopReason='implementation-gap';return true;}
     if(allGone&&safe&&civResolved){done=true;stopReason='local-aftermath-reached';return true;}return false;
    },sceneSafe:()=>false},
    before(boundary,now,positions){frame={boundary,now,events:[],paid:false,interaction:false,mountPaid:false,sneak:false,before:pcs.map(r=>life(r.actor))};projected=structuredClone(positions);round=Math.max(round,boundary.round);
     for(const r of bodies())if(!able(r.actor)||currentSpeed(r)<=0)r.dodging=false;
     if(boundary.kind==='turn'){
      const r=boundary.index<4?pcs[boundary.index]:rows[boundary.index-16];if(r)r.dodging=false;
      if(boundary.index<4)for(const t of bodies())if(t.slowUntil===boundary.index)t.slowUntil=null;
     }publicObserve();
    },after(){
     if(frame.boundary.kind==='turn'){
      const r=frame.boundary.index<4?pcs[frame.boundary.index]:rows[frame.boundary.index-16];if(r&&!frame.movementUnresolved){burnEnd(r);if(r.mount)burnEnd(byId.get(r.mount));}
      if(frame.boundary.index<4&&frame.before[frame.boundary.index].hp===0&&!frame.before[frame.boundary.index].dead&&!frame.before[frame.boundary.index].stable)note({action:'death-save',id:r.id,before:frame.before[frame.boundary.index],after:life(r.actor),sourceRef:ref('life')});
     }
     trackLife();publicObserve();const events=frame.events;frame=null;projected=null;return events;
    }};
  },
  read:id=>view(ids.indexOf(id)),rows,pcs,history,byId,command,
  recover(now){for(const [id,due] of recovery)if(due<=now){const r=byId.get(id);if(r.actor.hp===0&&r.actor.stable&&!r.actor.dead)healAmount(r.actor,1);recovery.delete(id);}},
  recoveryDue:()=>Math.min(Infinity,...recovery.values()),
  status(){return {started,done,stopReason,round,fragment:{...structuredClone(fragment),xy:fragment.escapedAt===null?[...fragment.xy]:null,lastLocalPoint:fragment.escapedAt===null?null:[...fragment.xy]},retreat:structuredClone(retreat),evidence:structuredClone(evidence),material:[...gaps.values()],scopeGaps:structuredClone(scopes),
   npcs:rows.map(r=>({id:r.id,kind:r.kind,team:r.team,point:r.departed?null:[...r.xy],lastLocalPoint:r.departed?[...r.xy]:null,zone:zone(r),...life(r.actor),held:[...r.held],stock:{...r.stock},departed:r.departed,arrived:r.arrived??null,ownerPC:r.ownerPC??null,
    mountedOn:r.mount??null,controlledBy:r.controlledBy??null,burning:r.burning,rodCharges:r.rodCharges??null,sourceRef:r.m.sourceRef})),
   pcs:pcs.map(r=>({id:r.id,point:[...r.xy],zone:zone(r),...life(r.actor)})),buildings:structuredClone(buildings),command:command.audit(),
   knowledge:Object.fromEntries(ids.map(id=>[id,{origin:knowledge.get(id).origin,excavation:knowledge.get(id).excavation}]))};}
 });
}
