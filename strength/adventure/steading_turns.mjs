import {readFileSync} from 'node:fs';
import {healAmount} from './native-battle.mjs';
import {makeGeometry,distance,intersects,gap,spaceFeet,reachDistance,creatureCover,approachPoint,passageCost,otherSpaceCost,segmentSphere,EPS} from './steading_geometry.mjs';
import {makeEffects} from './steading_effects.mjs';
import {bindSteadingActor} from './steading_context.mjs';
import {chooseSteading} from './steading_policy.mjs';
export const data=JSON.parse(readFileSync(new URL('./steading-binding.json',import.meta.url)));
export const REF='project:3A-steading-local-v1',TEST=['tests/adventure_steading.mjs'];
export const need=(b,m)=>{if(!b)throw Error(m);return b;};
export const ref=name=>{const keys=Object.keys(data.refs).filter(k=>k===name||k.endsWith(':'+name)),ids=new Set(keys.map(k=>data.refs[k].sourceId));need(ids.size===1,'missing or ambiguous rule '+name);return data.refs[keys[0]].sourceId;};
export const able=a=>a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated;
const life=a=>({hp:a.hp,temp:a.temp??0,dead:!!a.dead,stable:!!a.stable,successes:a.successes??0,failures:a.failures??0,prone:!!a.prone,exhaust:a.exhaust??0});
const freeze=o=>{if(o&&typeof o==='object'){Object.values(o).forEach(freeze);Object.freeze(o);}return o;};
export const EPOCH=3630;
const BOUND=new Set(['Eldritch Blast','Ray of Frost','Sacred Flame','Healing Word','Hex','Hypnotic Pattern','Invisibility','Mage Hand','Light']);
export function executionCoverageFor(member){const a=member.access(),prepared=[...new Set([...(a.prepared??[]),...(a.classCantrips??[]),...(a.arcanum??[]),...(a.alwaysPrepared??[]),...(a.fixedPrepared??[]),...(a.pactBookPrepared??[])])].sort(),p=data.qualified[data.picks.find(p=>data.qualified[p].cls===member.identity)];return {actorId:member.id,prepared,boundPrepared:prepared.filter(n=>BOUND.has(n)),unboundPrepared:prepared.filter(n=>!BOUND.has(n)).map(resource=>({resource,sourceRefs:member.sourceInventory.filter(g=>g.resource===resource).map(g=>g.sourceRef)})),selectedInvocations:p?.invocations?.known??[],characterComplete:false,scope:'Current acquired/prepared resources only; prospective class-list/Tome/library candidates are not asserted as current grants.'};}
export function steadingRegistry(day,roster,{edition,clock,variant,orders,stock,sourceStatus}){
 const ids=roster.map(m=>m.id),geometry=makeGeometry({split:variant==='split',bridgeSpan:variant==='short-bridge'?15:30});
 const pcs=roster.map((m,i)=>({id:m.id,actor:m.actor,pc:i,team:'party',size:'M',width:5,height:6,xy:[[597.5,-897.5,0],[602.5,-897.5,0],[597.5,-902.5,0],[602.5,-902.5,0]][i],node:'camp',area:'camp',turn:0,hidden:null,invisible:false,steps:0}));
 const rows=[],history=[],gaps=new Map(),knowledge=new Map(ids.map(id=>[id,{seen:new Set(),actions:new Map(),places:new Set(['camp','junction','gateOut']),search:new Set(),reports:[],lastFoes:[],healing:new Map(),formations:new Set(),halted:new Set()}])) ,ground=new Map([['d33-rift-map',[...geometry.points.cask]]]);
 const doors=new Map(geometry.edges.filter(e=>e.gate).map(e=>[e.gate,{open:e.gate==='bridge'||e.gate==='pit-cover',revealed:!['u10-secret','d33-secret'].includes(e.gate)}]));
 let frame=null,started=false,done=false,stopReason=null,round=0,authority=null,alarm=null,recovery=new Map(),mapOpened=false,mapUnveiled=false,mapReceipt=null,firstSeenHalt=false;
 const force2release=r=>r?.alarmAt===undefined?EPOCH+6000:Math.min(EPOCH+6000,Math.max(EPOCH+600,r.alarmAt)+18);
 const gift={used:false,history:'project:new episode initial unused since actual prior long rest; not inferred from book creation',bookId:null,names:new Set()};
 const forceIds=variant==='asymmetric'?[[1,2,3].map(i=>'u11-hill-0'+i).concat('u11-ogre-01'),['u11-hill-04','u11-ogre-02','u11-ogre-03','u11-ogre-04']]:[['u11-hill-01','u11-ogre-01','u11-hill-02','u11-ogre-02'],['u11-hill-03','u11-ogre-03','u11-hill-04','u11-ogre-04']];
 function add(id,kind,xy,extra={}){const m=structuredClone(data.models[kind]),a={hp:m.hp,temp:0,p:{hp:m.hp},dead:false,stable:false,successes:0,failures:0,prone:false,exhaust:0,special:{}};
  const r={id,kind,m,actor:a,team:'steading',size:m.size,width:spaceFeet(m.size),height:m.size==='H'?18:m.size==='L'?9:6,xy:[...xy],node:'hall',area:'hall',react:true,turn:0,held:[],items:[],...extra};
  r.e={m,hp:m.hp,lr:0,stopped:0,sealed:false,sight:true,sceneFriendly:r.team!=='steading'};Object.defineProperty(a,'hp',{enumerable:true,get:()=>r.e.hp,set:n=>{r.e.hp=n;}});
  r.io={enumerate:()=>[],commit:()=>false,snapshot(){const state={hp:a.hp,dead:a.dead,incapacitated:!!r.sleep||hypnotized(r)||!!a.incapacitated,prone:a.prone,stable:a.stable};
   // The immutable source/model and fine physical ledger are recorded once
   // and by actual scene events, not duplicated in every Session snapshot.
   const version=JSON.stringify([state,r.xy,r.area,r.turn,r.react,!!r.departed,r.load?.holder??null,r.items.map(x=>[x.id,!!x.held,x.quantity??1,x.litAt??null,x.until??null,x.point??null])]);return {version,state};}};
  rows.push(r);return r;
 }
 const initial={'u11-hill-01':[-90,140,0],'u11-ogre-01':[-90,160,0],'u11-hill-02':[-90,180,0],'u11-ogre-02':[-90,200,0],'u11-hill-03':[-55,140,0],'u11-ogre-03':[-55,160,0],'u11-hill-04':[-55,180,0],'u11-ogre-04':[-55,200,0]};
 for(let f=0;f<2;f++)for(let j=0;j<4;j++){
  const id=forceIds[f][j],kind=id.includes('hill')?'Hill Giant':'Ogre';const r=add(id,kind,initial[id],{force:f+1,formation:j,otherKitUpperLb:100,assembly:false,released:false,passedLast:null});
  r.held=['greatclub'];r.items=[{id:id+'-greatclub',name:'Greatclub',held:true,handsWhileCarried:1,handsForAttack:2}];
  if(kind==='Ogre'){r.items.push({id:id+'-javelin',name:'Javelin',held:false,quantity:1});r.items.push({id:id+'-tinderbox',name:'Tinderbox',held:false});r.items.push({id:id+'-torch',name:'Torch',held:false,litAt:null,until:null,condition:'finite project provision torch; real own Bonus Action after hand setup before dispatch'});}
  if(f===0&&['u11-hill-01','u11-hill-02'].includes(id))r.load={id:id+'-provision',lb:200,holder:null,point:[...geometry.points.store]};
 }
 add('u01-gate-hill-01','Hill Giant',[-35,-15,0],{node:'gateIn',area:'foyer',sleep:true});add('u01-gate-hill-02','Hill Giant',[-65,-15,0],{node:'gateIn',area:'foyer',sleep:true});
 add('u01b-tower-hill-01','Hill Giant',geometry.points.tower,{node:'tower',area:'tower',drowsy:true,held:['empty-flagon']});
 add('camp-guide-01','Commoner',[610,-900,0],{node:'camp',area:'camp',team:'camp',items:[{id:'guide-lantern',name:'Hooded Lantern',held:true,litAt:0,until:21600,fuel:'one actual Oil flask, prefilled and lit before initial clock',valueCp:500},{id:'guide-oil-1',name:'Oil',loadedInto:'guide-lantern',quantity:1,valueCp:10}]});
 for(let j=0;j<4;j++)add('camp-mount-'+(j+1),'Warhorse',[630,-920-j*12,0],{node:'camp',area:'camp',team:'camp',uncommitted:true});
 for(let j=0;j<14;j++){const xy=[26+12*(j%7),268+24*Math.floor(j/7),0];add('u22-dire-wolf-'+String(j+1).padStart(2,'0'),'Dire Wolf',xy,{node:'yard',area:'yard',height:4,home:xy});}
 const byId=new Map([...pcs,...rows].map(r=>[r.id,r]));
 for(const r of rows.filter(r=>r.id.startsWith('u01-gate'))){r.items=[{id:r.id+'-greatclub',name:'Greatclub',held:false,point:[...r.xy],handsWhileCarried:1,handsForAttack:2}];}
 const stableOrder=new Map(Object.keys(initial).map((id,i)=>[id,i]));rows.sort((a,b)=>(stableOrder.get(a.id)??1000)-(stableOrder.get(b.id)??1000));
 const activeRows=rows.filter(r=>!r.uncommitted),byEnemy=new Map(activeRows.map(r=>[r.e,r]));
 const bodies=()=>[...pcs,...rows].filter(r=>!r.departed);
 const missing=reason=>gaps.set(reason,{reason,sourceRef:REF});
 function note(detail,effects=[]){const row={at:clock(),...structuredClone(detail)};history.push(row);if(frame)frame.events.push({adapterId:'steading-source',effects,detail:row});}
 const effects=makeEffects({clock,note});
 function sourceKey(n){return data.qualified[data.picks[2]].invocationRules[n]?.ref.sourceId;}
 function concentration(a,amount,dice){need(Number.isSafeInteger(a.exhaust)&&a.exhaust>=0&&a.exhaust<=5,'unbound actual Exhaustion');
  const dc=Math.min(30,Math.max(10,Math.floor(amount/2))),modifier=a.p.save[2]-2*a.exhaust,adv=a===pcs[2].actor&&!!sourceKey('Eldritch Mind'),faces=[dice.die(20)];if(adv)faces.push(dice.die(20));const total=Math.max(...faces)+modifier;
  note({action:'concentration-save',id:pcs.find(r=>r.actor===a).id,spell:a.con,dc,faces,modifier,total,advantage:adv,sourceRef:adv?sourceKey('Eldritch Mind'):ref('Concentration')});return total>=dc;
 }
 for(const p of pcs)bindSteadingActor(p.actor,{concentration:(n,d)=>concentration(p.actor,n,d),hpFloor(next,dead){
  const b=authority?.party.actors[2].tome.view().book;if(next!==0||dead||gift.used||!b||!stock.inventory.inspect(b.id)?.alive||b.id!==gift.bookId||!gift.names.has(p.id))return next;
  gift.used=true;note({action:'Gift of the Protectors',protected:p.id,creator:pcs[2].id,bookId:b.id,before:p.actor.hp,after:1,sourceRef:sourceKey('Gift of the Protectors')});return 1;
 },shortConcentration(){const h=effects.current('Hex').find(e=>e.caster===p);if(p.actor.con==='Hex'&&h&&effects.live(h))return 'Hex';if(p.actor.con)missing('Short Rest continuation of '+p.actor.con+' needs a separate effect binding');return '';}});
 function currentSpeed(r){return r.sleep||hypnotized(r)?0:Math.max(0,(r.pc!==undefined?r.actor.p.speed:r.m.speed)-5*(r.actor.exhaust??0)-(r.slow?10:0));}
 const near=(a,b,n=5)=>reachDistance(a,b)<=n+EPS;
 function own(r,name,source,fn,channel='main'){
  need(frame?.boundary.kind==='turn'&&frame.boundary.index===(r.pc??16+activeRows.indexOf(r)),'foreign/non-own action');
  need(able(r.actor)&&!r.sleep&&!hypnotized(r),'incapacitated action');
  need(!frame[channel], 'duplicate '+channel+' action');if(channel==='bonus')need(r.actor.bonus||frame.nativeBonus===name,'spent actual bonus');frame[channel]=true;if(channel==='bonus')r.actor.bonus=false;
  const detail=fn?.()??{};if(frame.spellEnding?.name===name){for(const e of effects.current('Invisibility'))if(frame.spellEnding.existing.includes(e.id)&&e.targets.delete(r.id))note({action:'invisibility-ended-for-target',id:r.id,event:'spell-completed',effectId:e.id});frame.spellEnding=null;}note({action:name,id:r.id,channel,...detail});frame.events.push({adapterId:'steading-source',actorId:r.id,payment:{paid:true,claim:name,path:source,timing:'native-own-turn',cost:{[channel]:1}},effects:[],detail:{action:name,...detail}});return detail;
 }
 function interrupted(r){return r.actor.dead||r.actor.hp===0||r.sleep||hypnotized(r)||r.actor.incapacitated||r.actor.special?.incapacitated;}
 function hypnotized(r){return effects.current('Hypnotic Pattern').some(e=>e.targets.has(r.id));}
 function invisible(r){return effects.current('Invisibility').some(e=>e.targets.has(r.id));}
 function silenceAt(p){return effects.current('Silence').some(e=>distance(p,e.centre)<=20+EPS);}
 function blockedSound(a,b){return effects.current('Silence').some(e=>segmentSphere(a,b,e.centre,20));}
 function region(r){return r.area;}
 function structuralSight(a,b){
  if(a===b)return true;
  if(a.area==='outside'||a.area==='camp'){
   if(b.area==='outside'||b.area==='camp')return true;
   if(b.area==='foyer'&&doors.get('front-gate').open){const t=(0-a.xy[0])/(b.xy[0]-a.xy[0]);return t>=0&&t<=1&&Math.abs(a.xy[1]+t*(b.xy[1]-a.xy[1]))<=7;}
   return false;
  }
  if(b.area==='outside'||b.area==='camp')return structuralSight(b,a);
  if(a.area===b.area)return true;
  // Opaque log/stone walls and bends. Adjacency does not remove them.
  if(a.area==='foyer'&&b.area==='tower'||a.area==='tower'&&b.area==='foyer')return false;
  return false;
 }
 function illuminated(r){if(['hall','foyer','gallery','dining','secret','treasure','tower','service'].includes(r.area))return true; // explicit finite fixed brazier layout condition
  if(['outside','camp','yard'].includes(r.area)&&clock()<EPOCH+1800)return true;
  if(effects.current('Light').some(e=>{const item=stock.inventory?.inspect(e.itemId),holder=item?.holder&&byId.get(item.holder),xy=holder?.xy??ground.get(e.itemId);return xy&&distance(xy,r.xy)<=40&&structuralSight(holder??{xy,area:r.area},r);}))return true;
  return rows.some(n=>n.items.some(x=>['Torch','Hooded Lantern'].includes(x.name)&&x.litAt!==null&&clock()<x.until&&(x.held||x.point)&&distance(x.held?n.xy:x.point,r.xy)<=(x.name==='Torch'?40:60)&&structuralSight({...n,xy:x.held?n.xy:x.point},r)));
 }
 function visible(a,b){if(a.actor.dead||a.sleep||a.actor.hp<=0||b.departed||!structuralSight(a,b)||invisible(b))return false;
  if(distance(a.xy,b.xy)>120&&['outside','camp'].includes(a.area))return false;
  if(creatureCover(a,b,bodies()).total)return false;
  if(a===pcs[2]&&sourceKey("Devil's Sight")&&distance(a.xy,b.xy)<=120)return true;
  if(a.kind==='Ogre'&&distance(a.xy,b.xy)<=60)return true; // exact MM senses, not a universal giant sense
  return illuminated(b)&&(distance(a.xy,b.xy)<=120||a.area===b.area&&!['outside','camp'].includes(a.area));
 }
 function observe(){for(const p of pcs)if(p.actor.hp>0&&!p.actor.dead){
  const k=knowledge.get(p.id);k.places.add(p.node);if(['secret','treasure'].includes(p.area))k.search.add('entered-secret-route');
  for(let i=0;i<2;i++){const group=forceIds[i].map(id=>byId.get(id));if(group.every(r=>visible(p,r)))k.formations.add(i+1);if(group.every(r=>k.actions.get(r.id)?.dead===true))k.halted.add('force'+(i+1));}
  for(const r of rows)if(visible(p,r)){k.seen.add(r.id);k.actions.set(r.id,{at:clock(),stupor:hypnotized(r),down:r.actor.hp===0,dead:r.actor.dead,action:r.lastAction??null});}
 }}
 function drop(r){if(r.pc!==undefined){const q=stock.drops?.[r.pc]?.apply();if(q?.status==='gap'){missing(q.reason);return;}for(const id of q?.droppedIds??q?.ids??[])ground.set(id,[...r.xy]);if(q?.status==='dropped'&&q.ids.length)note({action:'drop-held',id:r.id,...q,point:[...r.xy]});}
  else{for(const n of r.items)if(n.held){n.held=false;n.point=[...r.xy];}r.held=[];if(r.load?.holder===r.id){r.load.holder=null;r.load.point=[...r.xy];}note({action:'npc-drop-held',id:r.id,point:[...r.xy]});}
 }
 function damage(r,amount,{type='force',critical=false,cause,parts=null}={}){
  const a=r.actor,before=life(a),witnesses=pcs.filter(p=>visible(p,r));if(amount>0&&r.id.startsWith('u01-gate')&&r.attackedAt===undefined){r.attackedAt=clock();r.attackedTurn=r.turn;r.sleep=false;}need(Number.isSafeInteger(amount)&&amount>=0,'bad damage');if(!amount||a.dead)return;
  if(r.pc!==undefined){need(!a.prayer&&!a.barrierPool&&!a.rageOn,'unbound additional native damage modification');
   if(a.hp>0)a.hit(amount,day.rd[r.pc]);else{a.temp-=Math.min(a.temp,amount);if(a.stable){a.stable=false;a.successes=0;a.failures=0;}a.failures+=(critical?2:1);a.dead=amount>=a.p.hp||a.failures>=3;}
  }else{const absorbed=Math.min(a.temp,amount);a.temp-=absorbed;a.hp=Math.max(0,a.hp-amount+absorbed);if(!a.hp)a.dead=true;}
  for(const e of effects.current('Hypnotic Pattern'))e.targets.delete(r.id);
  if(a.hp===0){a.prone=true;r.dodge=false;drop(r);recovery.delete(r.id);}if(!able(a))r.dodge=false;
  if(r.pc===undefined&&before.hp>0&&a.dead)for(const p of witnesses)knowledge.get(p.id).actions.set(r.id,{at:clock(),dead:true,down:true,stupor:false,action:'witnessed lethal transition'});
  note({action:'damage',id:r.id,amount,type,parts,critical,cause,before,after:life(a),witnesses:witnesses.map(p=>p.id)});effects.expire();
 }
 function save(r,index,dc){const auto=(r.sleep||r.actor.hp===0)&&[0,1].includes(index),mod=(r.pc!==undefined?r.actor.p.save[index]-2*r.actor.exhaust:r.m.save[index]),faces=auto?[]:[day.r.die(20)];
  if(!auto&&index===1&&r.dodge&&able(r.actor)&&currentSpeed(r)>0)faces.push(day.r.die(20));const face=faces.length?Math.max(...faces):null;return {dc,faces,modifier:mod,automaticFailure:auto,passed:!auto&&face+mod>=dc};}
 function attackRoll(d,mod,ac,adv,dis){const edge=Number(!!adv)-Number(!!dis),faces=[d.die(20)];if(edge)faces.push(d.die(20));const face=edge>0?Math.max(...faces):Math.min(...faces);return {faces,face,edge,modifier:mod,ac,hit:face===20||face!==1&&face+mod>=ac,critical:face===20};}
 function weapon(r,target,opportunity=false){
  const dist=reachDistance(r,target),huge=r.kind==='Hill Giant';let ranged=dist>(huge?10:5),javelin=r.items.find(x=>x.name==='Javelin'&&x.quantity>0);
  if(ranged&&(!javelin||dist>120))return false;
  if(!ranged&&!r.items.some(x=>x.name==='Greatclub'&&x.held))return false;
  if(opportunity&&(r.load?.holder===r.id||r.items.some(x=>x.name==='Torch'&&x.held))){missing('Actual opportunity needs a different melee choice with occupied hands; off-turn object interaction is not free');return false;}
  if(r.load?.holder===r.id){if(frame.free)return false;own(r,'drop provisions',ref('Utilize'),()=>{r.load.holder=null;r.load.point=[...r.xy];return {itemId:r.load.id,pounds:200,point:r.xy};},'free');}
  for(const t of r.items.filter(x=>x.name==='Torch'&&x.held)){if(frame.free)return false;own(r,'drop torch',ref('Utilize'),()=>{t.held=false;t.point=[...r.xy];return {itemId:t.id,point:r.xy};},'free');}
  const visibleTarget=visible(r,target),seenAttacker=visible(target,r),cover=creatureCover(r,target,bodies()),q=attackRoll(day.r,huge?8:6,(target.pc!==undefined?target.actor.p.ac:target.m.ac)+cover.bonus,
   (!seenAttacker||target.sleep||target.actor.hp===0||target.actor.prone&&dist<=5),!visibleTarget||r.actor.prone||target.actor.prone&&dist>5||ranged&&dist>30||target.dodge&&seenAttacker);
  if(ranged){need(r.items.filter(x=>x.held).length+Number(r.load?.holder===r.id)<2,'Javelin draw has no actual free hand');javelin.quantity--;note({action:'Thrown weapon draw and release',id:r.id,itemId:javelin.id,quantity:javelin.quantity,sourceRef:ref('Thrown')});}
  let raw=q.hit?day.r.sum((huge?3:2)*(q.critical||target.actor.hp===0&&dist<=5?2:1),ranged?6:8)+(huge?5:4):0;
  const uncanny=q.hit&&target.pc===3&&target.actor.react&&able(target.actor)&&seenAttacker;
  if(uncanny){target.actor.react=false;raw=Math.floor(raw/2);note({action:'Uncanny Dodge',id:target.id,sourceRef:data.characterRules.uncannyDodge.ref.sourceId});}
  note({action:ranged?'Javelin':'Greatclub',id:r.id,target:target.id,range:dist,opportunity,...q,cover,damage:raw,uncanny});
  if(raw)damage(target,raw,{type:ranged?'piercing':'bludgeoning',critical:q.critical||target.actor.hp===0&&dist<=5,cause:r.id});return true;
 }
 function effectBreaksInvisible(r,event){for(const e of effects.current('Invisibility'))if(e.targets.delete(r.id)){note({action:'invisibility-ended-for-target',id:r.id,event});}if(event==='attack'||event==='verbal-spell')r.hidden=null;}
 function spellReady(i,n,min=0){const m=roster[i],s=m.io.snapshot(),row=data.spells[n];if(!row||!able(m.actor))return false;const route=row.level?'slot':'cantrip';return m.sourceInventory.some(g=>g.resource===n&&g.families?.includes(route)&&m.io.enumerate({actorId:m.id,claim:{spell:n,route,grantId:g.grantId,rank:min||undefined}},s).some(q=>q.cost.rank>=min));}
 function cast(r,n,min=0){need(frame?.boundary.index===r.pc,'non-own cast');const route=data.spells[n].level?'slot':'cantrip',p=r.actor.can(n,min,{adventureFamily:route});if(!p)return null;
  const beforeBonus=r.actor.bonus,invisBefore=effects.current('Invisibility').filter(e=>e.targets.has(r.id)).map(e=>e.id);need(p[0]===route&&r.actor.pay(n,p),'unpaid spell effect');if(beforeBonus&&!r.actor.bonus)frame.nativeBonus=n;if(data.spells[n].concentration){for(const e of effects.all().filter(e=>e.caster===r&&e.concentration))effects.end(e,'new concentration spell');r.actor.con=n;}frame.spellEnding={name:n,existing:invisBefore};if(data.spells[n].components.v){r.hidden=null;sound(r,'verbal-spell');}return p[1];}
 function heal(r,target,n,bonus=false){if(!target||target.actor.dead||!visible(r,target)||!near(r,target,60))return false;const rank=cast(r,n);if(rank===null)return false;
  own(r,n,ref(n),()=>{const before=life(target.actor),rolled=day.rd[r.pc].sum(2*rank,4)+r.actor.p.prime,restored=healAmount(target.actor,rolled);recovery.delete(target.id);return {target:target.id,rank,rolled,restored,before,after:life(target.actor)};},bonus?'bonus':'main');return true;}
 function pcAttack(r,name,target){if(!target||!visible(r,target)||target.actor.dead)return false;const dist=reachDistance(r,target),d=day.rd[r.pc],bow=name==='Shortbow',rapier=name==='Rapier',weapon=bow||rapier;
  if(dist>(bow?320:rapier?5:name==='Eldritch Blast'?120:60))return false;
  if(bow){const inv=stock.inventory.forActor(r.id).read();if(!inv.held.some(x=>x.id==='rogue-shortbow')||!inv.freeHand||stock.inventory.inspect('rogue-quiver')?.holder!==r.id)return false;
   const q=stock.arrows[r.pc].quote({itemId:'rogue-arrows',quantity:1});if(q.status!=='quoted'){note({action:'ammunition-unavailable',id:r.id,result:q});return false;}
   need(!frame.main,'main already spent before arrow');const receipt=stock.arrows[r.pc].commit(q.ticket);need(receipt.status==='paid','synchronous arrow commit changed');note({action:'arrow-paid',id:r.id,receipt});
  }
  if(rapier&&!stock.inventory.inspect('rogue-rapier')?.held){
   const adapter=stock.itemAdapters.find(a=>a.id==='inventory:hold'),d={adapterId:adapter.id,itemId:'rogue-rapier'},ctx={actorId:r.id,now:clock(),attempt:d,phase:'resolve',actionId:'steading-attack-equip:'+r.id+':'+r.turn};
   if(frame.main||frame.attackEquip)return false;adapter.precheck({actorId:r.id,now:clock()},d);if(!adapter.resolve(ctx).ok)return false;adapter.apply(ctx);frame.attackEquip=true;note({action:'equip as part of Attack',id:r.id,itemId:d.itemId,inventoryActionId:ctx.actionId,ordinaryInteraction:0,attackEquip:1,sourceRef:ref('Attack')});
  }
  const rank=weapon?0:cast(r,name);if(rank===null)return false;
  if(target.id.startsWith('u01-gate')&&target.attackedAt===undefined){target.attackedAt=clock();target.attackedTurn=target.turn;note({action:'guard-targeted',id:target.id,by:r.id,sourceRef:ref('1. Front Gate and Foyer')});}sound(r,'attack');own(r,name,weapon?ref(name):ref(name),()=>{
   const hits=[],num=name==='Eldritch Blast'?3:1;
   for(let i=0;i<num&&!target.actor.dead;i++){
    const close=rows.some(n=>n.team==='steading'&&able(n.actor)&&!hypnotized(n)&&visible(n,r)&&near(n,r));
    const vex=r.vex?.id===target.id&&r.vex.until>=r.turn;const adv=r.aim||vex||target.sleep||target.actor.hp===0||target.actor.prone&&dist<=5||!visible(target,r);
    const dis=r.actor.prone||!rapier&&close||target.actor.prone&&dist>5||bow&&dist>80;
    const q=name==='Sacred Flame'?save(target,1,r.actor.p.dc):attackRoll(d,(weapon?r.actor.p.stat[1]:r.actor.p.prime)+r.actor.p.pb-2*r.actor.exhaust,target.m.ac+creatureCover(r,target,bodies()).bonus,adv,dis);
    if(name==='Sacred Flame')q.hit=!q.passed;else effectBreaksInvisible(r,'attack');
    const crit=name!=='Sacred Flame'&&q.hit&&(q.critical||target.actor.hp===0&&dist<=5),sneak=weapon&&r.pc===3&&q.hit&&!frame.sneak&&q.edge>=0&&(q.edge>0||pcs.some(p=>p!==r&&able(p.actor)&&near(p,target)));
    if(vex)r.vex=null;
    const raw=q.hit?d.sum((name==='Eldritch Blast'||weapon?1:3)*(crit?2:1),name==='Eldritch Blast'?10:bow?6:8)+(weapon?r.actor.p.stat[1]:name==='Eldritch Blast'?5:name==='Sacred Flame'?5:0)+(sneak?d.sum(6*(crit?2:1),6):0):0;
    if(sneak)frame.sneak=true;
    const hex=q.hit&&name!=='Sacred Flame'&&effects.current('Hex').find(e=>e.caster===r&&e.target===target.id),hexRaw=hex?d.sum(crit?2:1,6):0;
    if(raw){const baseType=weapon?'piercing':name==='Eldritch Blast'?'force':name==='Ray of Frost'?'cold':'radiant';damage(target,raw+hexRaw,{type:hexRaw?'mixed':baseType,parts:[{type:baseType,amount:raw},...(hexRaw?[{type:'necrotic',amount:hexRaw}]:[])],critical:crit,cause:r.id});effectBreaksInvisible(r,'damage');
     if(name==='Ray of Frost')target.slow={owner:r.id,until:r.turn+1};
     if(weapon)r.vex={id:target.id,until:r.turn+1};
     if(name==='Eldritch Blast'&&target.size!=='H'&&sourceKey('Repelling Blast')&&!target.actor.dead)push(target,r,10);
    }
    hits.push({...q,critical:crit,raw,hexRaw,sneak});
   }
   return {target:target.id,range:dist,rank,hits};
  });return true;
 }
 function classify(xy,fallback='outside'){
  const [x,y,z]=xy;if(y<-150)return 'camp';if(z<0)return x>=-110?'treasure':'secret';
  if(x>=0&&y<40||x>=110)return 'outside';if(y<=40)return 'foyer';if(x<-90&&y<235)return 'service';if(x<0&&y>=190)return 'dining';if(x<0&&y>=100&&y<190)return 'hall';return fallback==='outside'?'gallery':fallback;
 }
 function moveBody(r,to,budget,{forced=false,disengage=false,area=null,rate=1,continuation=[],edge=null}={}){
  if(!forced&&(!able(r.actor)||r.sleep||hypnotized(r)))return 0;
  if(r.pc!==undefined&&stock.inventory){const carried=stock.inventory.forActor(r.id).read().onPerson.map(x=>stock.inventory.inspect(x.id));let mass=5;for(const x of carried){const lb=x.kind==='book-of-shadows'?3:x.lb;if(!Number.isFinite(lb)||lb<0){missing('Actual carried mass is unbound for '+x.id);return 0;}mass+=lb*x.quantity;}const capacity=data.qualified[data.picks[r.pc]].strength*15;if(mass>capacity){missing('Carried mass exceeds the actual Strength capacity; dropping/redistribution must be executed');return 0;}r.carriedMass={lb:mass,capacity,garmentsUpperBound:5,tomePhysicalCondition:3};}
  const start=[...r.xy],length=distance(start,to);if(length<EPS)return 0;let spent=0,feet=0;
  const unit=to.map((x,i)=>(x-start[i])/length),max=Math.min(length,budget/rate),path=[];
  function contacts(p){return bodies().filter(b=>b!==r&&intersects({...r,xy:p},b));}
  for(let d=Math.min(.5,max);d<=max+EPS;d=Math.min(max,d+.5)){
   const q=start.map((x,i)=>x+unit[i]*d),prev=[...r.xy],c=contacts(q),hard=c.filter(b=>!otherSpaceCost(r,b).pass),cost=(d-feet)*Math.max(rate,c.some(b=>otherSpaceCost(r,b).extra)?2:1);
   if(hard.length||spent+cost>budget+EPS)break;
   if(c.some(b=>!b.actor.dead&&!contacts(prev).some(old=>old.id===b.id&&!old.actor.dead))){
    if(c.some(b=>b.team!==r.team&&!visible(r,b))){missing('Actual contact with a still-unseen creature needs a bound contact observation; no private route planning');break;}
    const known=new Set(bodies().filter(b=>visible(r,b)||b.team===r.team&&distance(r.xy,b.xy)<=30).map(b=>b.id));
    let future=[...q],reserve=cost,escaped=false,blocked=false;
    for(const end of [to,...continuation]){
     const length=distance(future,end),origin=[...future];if(length<EPS)continue;
     for(let k=Math.min(.5,length);k<=length+EPS;k=Math.min(length,k+.5)){
      const next=origin.map((x,j)=>x+(end[j]-x)*k/length),seen=contacts(next).filter(b=>known.has(b.id));
      if(seen.some(b=>!otherSpaceCost(r,b).pass)){blocked=true;break;}
      reserve+=distance(future,next)*2; // conservative upper bound across known door/corridor and creature-space terrain
      future=next;
      if(spent+reserve>budget+EPS){blocked=true;break;}
      if(!seen.some(b=>!b.actor.dead)){escaped=true;break;}if(k>=length-EPS)break;
     }
     if(escaped||blocked)break;
    }
    if(!escaped||blocked)break;
   }
   if(!forced&&!disengage)for(const n of bodies().filter(b=>b.team!==r.team&&b.team==='steading'&&able(b.actor)&&!b.sleep&&!hypnotized(b)&&b.react)){
    const reach=n.kind==='Hill Giant'?10:5;
    if(near(r,n,reach)&&reachDistance({...r,xy:q},n)>reach+EPS&&visible(n,r)){n.react=false;weapon(n,r,true);if(!able(r.actor)||gaps.size)break;}
   }
   if(!forced&&!able(r.actor)||gaps.size)break;
   r.xy=q;if(r.force&&r.leftGateAt===undefined){const plane=variant==='split'&&r.force===2?110:0;if(prev[0]<plane&&q[0]>=plane&&r.released){r.leftGateAt=clock();note({action:'actual gate departure',id:r.id,force:r.force,point:[...q],permission:r.force===1?EPOCH+600:force2release(r)});}}if(r.area==='yard'&&q[0]>=110)r.area='outside';if(r.area==='foyer'&&q[0]>=0&&q[2]===0)r.area='outside';else if(r.area==='outside'&&q[0]<0&&q[1]<50&&q[2]===0)r.area='foyer';spent+=cost;const walked=d-feet;feet=d;path.push(q);if(!forced){frame.runById??=new Map();frame.runById.set(r.id,unit[0]>.999999?((frame.runById.get(r.id)??0)+walked):0);}
   if(r.force&&!r.departed&&r.area==='outside'){const limit=variant==='split'&&r.force===2?770:660;if(prev[0]<limit&&q[0]>=limit){r.departed=true;r.passedLast=clock();r.e.sceneDeparted=true;note({action:'passed-last-intercept',id:r.id,force:r.force,point:r.xy,forced,crossing:'actual ground reference reached the exit plane'});break;}}if(d>=max-EPS)break;
  }
  if(feet){if(area&&distance(r.xy,to)<EPS)r.area=area;r.steps+=feet;note({action:forced?'forced-move':'movement',id:r.id,from:start,to:[...r.xy],feet,cost:spent,budget,disengage,area:r.area,...(edge?.gate?{edge:edge.id,gate:edge.gate,open:doors.get(edge.gate).open,rate,load:r.load?.holder===r.id?r.load.id:null}:{})});}
  if(contacts(r.xy).some(b=>!b.actor.dead)&&!forced&&able(r.actor)&&!continuation.length){missing('Movement ended inside another creature; further legal continuation is unbound');}
  return spent;
 }
 function push(r,from,n){const l=distance(r.xy,from.xy);if(!l)return;const to=r.xy.map((x,i)=>x+n*(x-from.xy[i])/l);if(r.area!=='outside'){missing('Repelling Blast destination across an interior wall/door needs another route binding');return;}moveBody(r,to,n,{forced:true});}
 function navigate(r,way,budget){
  let used=0;
  function onward(from,remaining){const points=[];for(const next of remaining){if(Array.isArray(next)){points.push(next);return points;}const links=geometry.route(from,next);if(!links)return points;for(const link of links){const e=link.edge;if(e.gate&&(['bridge','pit-cover'].includes(e.gate)&&!doors.get(e.gate).open||!['bridge','pit-cover'].includes(e.gate)&&(!doors.get(e.gate).open||!doors.get(e.gate).revealed)))return points;points.push(...(link.reverse?[...e.points].reverse():e.points).slice(1));}from=next;}return points;}
  while(way.length&&used<budget-EPS){const next=way[0],point=Array.isArray(next)?next:geometry.points[next];need(point,'unknown waypoint');
   if(typeof next==='string'&&r.node!==next&&!geometry.graph.get(r.node)?.some(q=>q.to===next)){const sub=geometry.route(r.node,next);if(!sub){missing('No bound physical route to this observed destination');break;}way.splice(0,1,...sub.map(q=>q.to));continue;}
   if(distance(r.xy,point)<EPS){if(typeof next==='string'){r.node=next;r.area=nodeArea(next);}way.shift();continue;}
   // Open an actually reachable upcoming door before committing a path
   // through another friendly control space. This is a real item action,
   // not a forecast of a future open door.
   if(typeof next==='string'){
    const links=geometry.route(r.node,next)??[];let from=next;
    for(const later of way.slice(1)){if(Array.isArray(later))break;links.push(...(geometry.route(from,later)??[]));from=later;}
    const gate=links.map(x=>x.edge).find(e=>e.gate&&!['bridge','pit-cover'].includes(e.gate)&&!doors.get(e.gate).open);
    if(gate&&gap(r,{xy:geometry.along(gate,gate.length/2),width:0,height:0})<=5+EPS)openDoor(r,gate.gate);
   }
   // Hall-side arrivals keep the service entrance clear for their supply
   // detail. Approach the latch from inside the foyer before taking station.
   if(Array.isArray(next)&&r.force===1&&!r.released&&r.node==='foyerMain'&&!doors.get('foyer-west-door').open){
    const threshold=geometry.edges.find(e=>e.gate==='foyer-west-door'),latch={xy:geometry.along(threshold,threshold.length/2),width:0,height:0};
    if(!near(r,latch))used+=moveBody(r,geometry.points[threshold.b],budget-used,{area:'foyer'});
    if(!near(r,latch)||!openDoor(r,threshold.gate)||used>=budget-EPS)break;
   }
   const fromNode=r.node,edge=typeof next==='string'?geometry.graph.get(fromNode)?.find(e=>e.to===next)?.edge:null;
   if(edge?.gate==='pit-cover'){missing('Actual pit crossing/shim/fall or a different landing route is not bound; the selected retrieval stops on the safe near side');break;}
   // An absent bridge is physically observed from this reviewed straight approach.
   // Reserve an actual ten-foot run-up without adding control-space width to
   // the source jump-distance requirement.
   if(r.force&&next==='bridgeW'&&!doors.get('bridge').open&&distance(r.xy,geometry.points.bridgeW)<=120&&r.jumpReady!==r.turn){
    const launch=[geometry.points.bridgeW[0]-10,0,0],landing=geometry.points.bridgeE;
    if(bodies().some(b=>b!==r&&!b.actor.dead&&visible(r,b)&&intersects({...r,xy:landing},b)))break;
    if(r.jumpReady===undefined){used+=moveBody(r,launch,budget-used,{area:'outside'});if(distance(r.xy,launch)<=EPS)r.jumpReady=r.turn;break;}
   }
   if(edge?.gate==='bridge'&&!doors.get('bridge').open){
    if(!r.force){missing('Player jump/flight/bridge repair route is a candidate awaiting its own execution binding');break;}
    const span=geometry.bridgeSpan,run=frame.runById?.get(r.id)??0;
    if(span>r.m.strength){missing('Destroyed bridge is not a halt: climbing, repair or bypass by this living cohort remains unresolved');break;}
    if(run<10-EPS){missing('Jump reached the bank without the actual ten-foot run-up; no free standing-to-running upgrade');break;}
    if(budget-used<span-EPS)break;
    if(bodies().some(b=>b!==r&&!b.actor.dead&&intersects({...r,xy:point},b))){missing('The actual jump landing is occupied; hidden contact/continuation is unresolved');break;}
    const before=[...r.xy],paid=moveBody(r,point,span,{area:'outside'});used+=paid;note({action:'running Long Jump',id:r.id,from:before,to:[...r.xy],runup:run,gapFeet:span,movement:paid,strength:r.m.strength,sourceRef:ref('Long Jump')});
    if(distance(r.xy,point)>EPS)break;r.node=next;r.area='outside';r.segment=null;way.shift();delete r.jumpReady;continue;
   }
   if(edge?.gate&&!doors.get(edge.gate).open){if(!openDoor(r,edge.gate))break;}
   const costRate=edge?passageCost(r,edge):1;if(costRate===null){missing('Creature passage through '+edge.id+' needs a sourced physical clearance ruling');break;}
   if(edge){
    if(!r.segment||r.segment.edge!==edge.id||r.segment.to!==next){const path=(edge.a===fromNode?edge.points:[...edge.points].reverse()).slice(1);r.segment={edge:edge.id,to:next,points:path.map(p=>[...p])};}
    while(r.segment.points.length&&used<budget-EPS){const p=r.segment.points[0],n=moveBody(r,p,budget-used,{edge,rate:costRate,continuation:[...r.segment.points.slice(1),...onward(next,way.slice(1))]});used+=n;if(distance(r.xy,p)>EPS)break;r.segment.points.shift();}
    if(r.segment.points.length)break;r.segment=null;
   }else{const usedHere=moveBody(r,point,budget-used,{rate:costRate,area:typeof next==='string'?nodeArea(next):r.area,continuation:typeof next==='string'?onward(next,way.slice(1)):way.slice(1).filter(Array.isArray)});used+=usedHere;}
   if(distance(r.xy,point)>EPS)break;
   if(typeof next==='string'){r.node=next;r.area=nodeArea(next);}way.shift();
  }
  if(able(r.actor)&&bodies().some(b=>b!==r&&!b.actor.dead&&intersects(r,b)))missing('Route ended in another live control space; actual continuation is unresolved');
  return used;
 }
 function logicalNode(n){return geometry.nodeParents[n]?logicalNode(geometry.nodeParents[n]):n;}
 function nodeArea(n){if(geometry.nodeParents[n])return nodeArea(geometry.nodeParents[n]);if(['yardSouth','yardAisle','yard','yardGateIn'].includes(n))return 'yard';if(['camp'].includes(n))return 'camp';if(['hall','hallSouth','hallEast'].includes(n))return 'hall';if(['service','store','frontWest'].includes(n))return 'service';if(['gateIn','foyerMain','foyerNE','towerBase'].includes(n))return 'foyer';if(n==='tower')return 'tower';if(['secretUpper','stairTop','secretLower','lowerNorth','secretDoorWest'].includes(n))return 'secret';if(['secretDoorEast','pitWest','pitEast','treasure','cask'].includes(n))return 'treasure';if(['dining','diningEast','hide'].includes(n))return 'dining';if(['eastLower','eastCorner','eastGallery','northGallery','yardSouth','yard','yardGateIn'].includes(n))return 'gallery';return 'outside';}
 function route(r,to){return (geometry.route(r.node,to)??[]).map(q=>q.to);}
 function check(r,skill,dc){need(r.pc!==undefined,'unbound NPC skill');const a=r.actor,d=day.rd[r.pc],mod=skill==='Strength'?a.p.stat[0]:a.p.mod[skill];need(Number.isFinite(mod)&&Number.isSafeInteger(a.exhaust)&&a.exhaust>=0&&a.exhaust<=5,'unbound actual check modifier '+skill);
  const faces=[d.die(20)],adv=!!a.p.adv[skill];if(adv)faces.push(d.die(20));const face=Math.max(...faces),floor=a.p.floor[skill]??1,total=Math.max(floor,face)+mod-2*a.exhaust;return {skill,dc,faces,face,floor,modifier:mod,exhaustion:a.exhaust,total,passed:total>=dc};}
 function item(r,kind,itemId,to=null,{main=false}={}){
  const adapter=stock.itemAdapters?.find(a=>a.id==='inventory:'+kind);need(adapter,'missing same-stock interaction');
  need(frame?.boundary.index===r.pc&&able(r.actor),'not current actual item owner turn');const d={adapterId:adapter.id,itemId,...(to?{to}: {})},channel=main?'main':'free';
  if(frame[channel])return false;
  const before=roster[r.pc].io.snapshot(),ctx={actorId:r.id,now:clock(),at:clock(),attempt:d,phase:'resolve',actionId:'steading-item:'+r.id+':'+r.turn+':'+channel};
  let plan;try{plan=adapter.precheck({actorId:r.id,now:clock(),own:before.state},d);}catch(error){note({action:'item-unavailable',id:r.id,kind,itemId,reason:error.message});return false;}
  const decision=adapter.resolve(ctx);if(!decision.ok)return false;
  own(r,kind+' '+itemId,ref('Utilize'),()=>{adapter.apply(ctx);if(kind==='drop')ground.set(itemId,[...r.xy]);if(kind==='take')ground.delete(itemId);return {itemId,to,inventoryActionId:ctx.actionId,beforeVersion:before.version,afterVersion:roster[r.pc].io.snapshot().version,declaredPlan:plan};},channel);
  return true;
 }
 function openDoor(r,key){const d=doors.get(key);if(d.open)return true;if(!d.revealed&&r.pc!==undefined)return false;
  const threshold=geometry.edges.find(e=>e.gate===key),doorPoint=geometry.along(threshold,threshold.length/2),reach=gap(r,{xy:doorPoint,width:0,height:0});
  if(reach>5+EPS){missing('Door operation requires reaching the actual threshold; this route has not done so');return false;}
  if(r.pc!==undefined){if(!stock.inventory.forActor(r.id).read().freeHand){missing('This bound latch operation needs a free hand; other bodily door manipulation is unbound, not prohibited');return false;}if(frame.main)return false;own(r,'open-door',ref('Doors'),()=>{const q=check(r,'Athletics',10);if(q.passed)d.open=true;return {door:key,point:[...r.xy],doorPoint,reach,...q};});return d.open;}
  const grip=()=>r.items.filter(x=>x.held).length+Number(r.load?.holder===r.id);
  if(grip()>=2){const club=r.items.find(x=>x.name==='Greatclub'&&x.held),channel=frame.free?'main':'free';if(!club||frame[channel])return false;own(r,'stow Greatclub for door',ref('Utilize'),()=>{club.held=false;return {itemId:club.id};},channel);}
  const channel=frame.free?'main':'free';if(frame[channel])return false;own(r,'open-door',ref('Doors'),()=>{need(grip()<2,'unbound occupied NPC hand');d.open=true;return {door:key,point:[...r.xy],doorPoint,reach};},channel);return true;
 }
 function alarmReceipt(from,why,recipient){if(!recipient||recipient.released||recipient.actor.dead||recipient.alarmAt!==undefined)return;recipient.alarmAt=clock();alarm??={at:clock(),from,why,receipts:[]};alarm.receipts.push({at:clock(),from,to:recipient.id});note({action:'alarm-received',from,recipient:recipient.id,secondRelease:force2release(recipient),sourceRef:REF});}
 function sound(r,kind){if(silenceAt(r.xy)){note({action:'sound-suppressed',id:r.id,kind});return;}
  for(const n of rows){if(n===r||n.actor.dead||n.area==='camp'||!structuralSight(r,n)||distance(r.xy,n.xy)>120||blockedSound(r.xy,n.xy))continue;
   if(r.pc!==undefined&&['attack','verbal-spell'].includes(kind)){n.lastKnown??=new Map();n.lastKnown.set(r.id,{point:[...r.xy],at:clock(),basis:'actual audible action at this point'});}
   if(n.sleep){n.sleep=false;note({action:'guard-awakened',id:n.id,by:r.id,kind});}if(n.force===2&&!n.released&&kind==='alarm')alarmReceipt(r.id,'actual audible shout within declared clear 120-foot hearing',n);}
  if(kind==='guard-alarm'){
   const tower=byId.get('u01b-tower-hill-01');if(!tower.actor.dead&&!blockedSound(r.xy,tower.xy)){tower.alerted=true;note({action:'tower-received-guard-alarm',from:r.id,recipient:tower.id,sourceRef:ref('1. Front Gate and Foyer')});}
  }
 }
 function sourceRandom(){
  const hour=Math.floor(clock()/3600);if(hour===0)return;
  for(const zone of ['upper','lower']){if(sourceRandom.checked?.[zone]===hour)continue;
   const people=pcs.filter(p=>zone==='lower'?p.xy[2]<0:!['outside','camp'].includes(p.area)&&p.xy[2]>=0);if(!people.length)continue;
   sourceRandom.checked??={};sourceRandom.checked[zone]=hour;if(clock()%3600!==0)continue;
   const face=day.r.die(zone==='upper'?6:12);note({action:'source-random-encounter-check',zone,face,hour,sourceRef:ref(zone==='upper'?'Upper Works: General Features':'Dungeon Level: General Features')});if(face===1)missing('Printed random encounter selected from the existing '+zone+' roster needs its actual route/actions; no duplicate or silent omission');
  }
 }
 function npcTurn(_,e){const r=byEnemy.get(e);need(r&&frame.boundary.index===16+activeRows.indexOf(r),'NPC identity mismatch');r.react=true;
  if(r.actor.dead||r.departed)return true;
  if(r.kind==='Dire Wolf'){
   if(pcs.some(p=>p.area==='yard'&&visible(r,p))){missing('Source U22 wolf response to the actual humanoid entrant, including the authentic U19 whip/horn path, requires another bound combat/command route');return true;}
   const to=[r.home[0],r.home[1]+(r.turn%2?4:0),0];moveBody(r,to,r.m.speed,{area:'yard'});return true;
  }
  if(r.id==='camp-guide-01'){
   const map=stock.inventory.inspect('d33-rift-map');const p=map?.holder&&byId.get(map.holder),point=p?.xy??ground.get('d33-rift-map');
   if(!mapReceipt&&map?.alive&&point&&stock.presented&&distance(r.xy,point)<=120){
    if(gap(r,{xy:point,width:.1,height:.1})>5)moveBody(r,point,r.m.speed,{area:'camp'});
    if(gap(r,{xy:point,width:.1,height:.1})<=5&&illuminated(r)&&mapOpened&&(!p||visible(r,p)))own(r,'read Frost Rift locator',ref("33. Chief's Secret Treasure Room"),()=>{mapReceipt={at:clock(),recipient:r.id,itemId:map.id,from:stock.presented.from,point:[...point],reliable:true,sourceRef:ref("33. Chief's Secret Treasure Room")};note({action:'usable-locator-received',...mapReceipt},[
     {kind:'observed',subject:map.id,field:'locator-target',value:'frost-rift'},
     {kind:'observed',subject:map.id,field:'locator-evidence',value:'reliable-location'},
     {kind:'observed',subject:'locator-recipient',field:'accepted-locator-source',value:map.id},
     {kind:'observed',subject:'locator-recipient',field:'locator-receipt',value:'accepted-usable-location'}]);return mapReceipt;});
   }
   return true;
  }
  if(r.id==='u01b-tower-hill-01'){
   if(r.alerted&&!r.alarmDone){own(r,'strike alarm hoop',ref('1B. Tower Guard'),()=>{if(!silenceAt(r.xy)){r.alarmDone=true;for(const n of rows.filter(n=>n.force===2&&!['outside','camp','secret','treasure'].includes(n.area)&&!silenceAt(n.xy)))alarmReceipt(r.id,'source hoop audible to this actual upper-level recipient',n);missing('The actual upper-level alarm also mobilizes the remaining source hall/cloud residents; their full response is not bound');}return {audible:!silenceAt(r.xy)};});}return true;
  }
  if(r.sleep)return true;
  if(hypnotized(r)){r.dodge=false;r.lastAction='stupor';return true;}
  r.lastKnown??=new Map();for(const p of pcs)if(visible(r,p))r.lastKnown.set(p.id,{point:[...p.xy],at:clock(),basis:'actual sight'});
  const seen=pcs.filter(p=>able(p.actor)&&visible(r,p)).sort((a,b)=>gap(r,a)-gap(r,b)||a.id.localeCompare(b.id));
  if(!seen.length&&r.area==='outside')for(const [id,k] of r.lastKnown){const p=byId.get(id);if(distance(p.xy,k.point)>EPS){missing('Attack/search at the last heard point of a moving unseen creature is not bound; no referee-current-position pursuit');break;}if(!p.actor.dead)seen.push(p);}
  if(!r.force){if(r.attackedAt!==undefined&&clock()>=r.attackedAt+6&&!r.alerted){sound(r,'guard-alarm');r.alerted=true;}if(seen[0]){const club=r.items.find(x=>x.name==='Greatclub');if(club&&!club.held&&!frame.free&&distance(r.xy,club.point)<=10)own(r,'pick up dropped Greatclub',ref('Utilize'),()=>{club.held=true;delete club.point;return {itemId:club.id};},'free');const target=seen[0];const point=approachPoint(r,target,10);if(point)moveBody(r,point,currentSpeed(r),{area:r.area});else missing('Three-dimensional combat approach is unbound');own(r,'Multiattack',ref('Hill Giant'),()=>{for(let i=0;i<2&&able(target.actor);i++)weapon(r,target);});}return true;}
  if(r.force===2&&r.alarmAt!==undefined&&!r.relayed){sound(r,'alarm');r.relayed=true;}
  const release=r.force===1?EPOCH+600:force2release(r),assembly=r.force===1?EPOCH+120:r.alarmAt??EPOCH+5880;
  if(!r.assembly&&clock()>=assembly){r.assembly=true;r.stagePoint=variant==='split'&&r.force===2?[92-r.formation*20,252,0]:[-20-r.formation*20,r.force===1&&r.formation>=2?32:10,0];r.path=r.load?['service','store']:variant==='split'&&r.force===2?['hallEast','eastGallery','northGallery','yardSouth',[r.stagePoint[0],235,0],r.stagePoint]:['hallSouth','foyerMain',[r.stagePoint[0],32,0],r.stagePoint];note({action:'assembly-started',id:r.id,force:r.force,point:r.xy});}
  if(!r.assembly)return true;
  if(r.released&&r.area==='outside'){const club=r.items.find(x=>x.name==='Greatclub');if(club&&!club.held&&!frame.free&&r.items.filter(x=>x.held).length+Number(r.load?.holder===r.id)<2)own(r,'draw Greatclub',ref('Utilize'),()=>{club.held=true;return {itemId:club.id};},'free');}
  if(seen.length&&r.area==='outside'){
   r.engaged=true;const target=seen[0];sound(r,'alarm');
   const ally=rows.find(n=>n!==r&&n.force===r.force&&hypnotized(n)&&visible(r,n)&&near(r,n));
   if(ally&&!near(r,target,r.kind==='Hill Giant'?10:5)){own(r,'shake ally awake',ref('Hypnotic Pattern'),()=>{for(const e of effects.current('Hypnotic Pattern'))e.targets.delete(ally.id);return {target:ally.id};});return true;}
   if(!near(r,target,r.kind==='Hill Giant'?10:5)){const point=approachPoint(r,target,r.kind==='Hill Giant'?10:5);if(point)moveBody(r,point,currentSpeed(r),{area:'outside'});else missing('Three-dimensional combat approach is unbound');}
   if(gap(r,target)<= (r.kind==='Hill Giant'?10:120))own(r,r.kind==='Hill Giant'?'Multiattack':'Attack',ref(r.kind),()=>{for(let j=0;j<(r.kind==='Hill Giant'?2:1)&&able(target.actor);j++)weapon(r,target);});
   else own(r,'Dash',ref('Dash'),()=>{const point=approachPoint(r,target,r.kind==='Hill Giant'?10:5);if(point)moveBody(r,point,currentSpeed(r),{area:'outside'});else missing('Three-dimensional combat approach is unbound');return {};});return true;
  }
  if(r.engaged&&r.area==='outside'){r.engaged=false;r.path=[variant==='split'&&r.force===2?'junction2':'junction',variant==='split'&&r.force===2?'exit2':'exit'];}
  if(r.path?.length){const congested=rows.some(n=>n!==r&&!n.actor.dead&&structuralSight(r,n)&&distance(n.xy,r.xy)<50);if(congested&&!frame.main)own(r,'Dash',ref('Dash'),()=>{navigate(r,r.path,currentSpeed(r)*2);return {purpose:'clear actual friendly congestion'};});else navigate(r,r.path,30);}
  if(r.load&&!r.load.holder&&r.node==='store'&&!r.path.length){const channel=frame.free?'main':'free';if(!frame[channel])own(r,'pick up provisions',ref('18. Kitchen Workroom'),()=>{need(r.load.lb+r.otherKitUpperLb<=r.m.strength*15*4,'declared giant carried load exceeds actual capacity');r.load.holder=r.id;r.path=['service','frontWest','door:foyer-west-door:b',[r.stagePoint[0],32,0],r.stagePoint];return {itemId:r.load.id,pounds:200,otherKitUpperLb:r.otherKitUpperLb,kitWeightBasis:REF,capacity:r.m.strength*15*4};},channel);}
  if(r.path?.length)return true;
  if(!r.released&&!r.assembled&&(!r.load||r.load.holder===r.id)){r.assembled=true;r.area=variant==='split'&&r.force===2?'yard':'foyer';r.node=variant==='split'&&r.force===2?'yardAisle':'gateIn';r.segment=null;note({action:'assembly-arrived',id:r.id,point:r.xy});}
  if(!r.released&&r.assembled&&r.kind==='Hill Giant'){const club=r.items.find(x=>x.name==='Greatclub'),channel=frame.free?'main':'free';if(club&&!club.held&&!frame[channel])own(r,'draw Greatclub',ref('Utilize'),()=>{club.held=true;return {itemId:club.id};},channel);}
  if(!r.released&&r.assembled&&r.kind==='Ogre'&&!r.torchReady){
   const torch=r.items.find(x=>x.name==='Torch'),box=r.items.find(x=>x.name==='Tinderbox'),club=r.items.find(x=>x.name==='Greatclub');
   const handle=(x,on)=>{const channel=frame.free?'main':'free';if(frame[channel])return false;own(r,(on?'draw ':'stow ')+x.name,ref('Utilize'),()=>{x.held=on;return {itemId:x.id,held:on};},channel);return true;};
   if(torch.litAt===null){if(club.held)handle(club,false);if(!torch.held)handle(torch,true);if(!box.held)handle(box,true);
    if(torch.held&&box.held&&!frame.bonus){r.actor.bonus=true;own(r,'light finite torch',ref('Tinderbox'),()=>{torch.litAt=clock();torch.until=clock()+3600;return {itemId:torch.id,tinderbox:box.id,until:torch.until};},'bonus');}}
   else{if(box.held)handle(box,false);if(!club.held)handle(club,true);r.torchReady=club.held&&!box.held&&torch.held;}
   return true;
  }
  if(!r.released&&r.assembled&&rows.filter(n=>n.force===r.force).every(n=>n.assembled&&(n.kind!=='Ogre'||n.torchReady))&&clock()>=release){
   r.released=true;r.path=variant==='split'&&r.force===2?['yardGateIn','yardOut','ridge','junction2','exit2']:['gateIn','gateOut','road','bridgeW','bridgeE','junction','exit'];note({action:'dispatch-authorized',id:r.id,force:r.force,earliest:release,actualPoint:r.xy});
  }
  if(r.released&&!r.departed&&(r.node==='exit'||r.node==='exit2')){r.departed=true;r.passedLast=clock();r.e.sceneDeparted=true;note({action:'passed-last-intercept',id:r.id,force:r.force,point:r.xy});}
  return true;
 }
 const corridor=['gateIn','foyerNE','eastLower','eastCorner','eastGallery','northGallery','diningEast','dining','hide','secretUpper','stairTop','secretLower','lowerNorth','secretDoorWest','secretDoorEast','pitWest'];
 function looseMap(r){
  const map=stock.inventory.inspect('d33-rift-map'),point=ground.get('d33-rift-map');
  if(!mapOpened||!knowledge.get(r.id).search.has('cask')||!map?.alive||map.holder!==null||map.zone!=='world'||!point||!Number.isFinite(map.lb)||map.lb<0||map.lb*map.quantity>10)return null;
  // Only the visible, open D33 floor on this level is bound. Its ground
  // ledger can move independently of the now-open original container.
  const target={xy:point,area:classify(point),width:.1,height:.1};
  if(r.area!=='treasure'||point[2]!==r.xy[2]||!structuralSight(r,target)||!illuminated(target)||distance(point,r.xy)>30+EPS||!stock.inventory.forActor(r.id).read().freeHand)return null;
  return {map,point:[...point]};
 }
 function explorationMenu(r){
  const k=knowledge.get(r.id),list=[],node=logicalNode(r.node);if(r.area==='camp'&&stock.presented)list.push({kind:'present',label:'把已持有的定位图展开给接应者'});
  if(!['explore','return'].includes(orders[r.id].goal))return list;
  if(orders[r.id].goal==='return'){if(['secret','treasure'].includes(r.area)&&!invisible(r))list.push({kind:'prepare-infiltration',label:'在已检查的石墙遮挡处重新准备隐形'});else if(['secret','treasure'].includes(r.area)&&r.hidden===null)list.push({kind:'hide',label:'在石墙总遮挡下重新隐藏'});else list.push({kind:'route',handle:'camp',label:'沿已走过的路返回营地'});return list;}
  if(!k.search.has('entered-secret-route')&&!invisible(r)&&!r.actor.prepared.has('Invisibility'))list.push({kind:'candidate-gap',label:'普通潜行、陪同隐形或另一入口需要独立效果/协作接线；并非角色不能探索'});
  if(!k.search.has('entered-secret-route')&&!invisible(r))list.push({kind:'prepare-infiltration',label:'在掩蔽处准备隐形潜行'});
  if(!k.search.has('entered-secret-route')&&invisible(r)&&r.hidden===null)list.push({kind:'hide',label:'在营地/路旁实体岩块掩蔽后隐藏'});
  if(r.hidden===null&&!k.search.has('entered-secret-route'))return list;
  if(!corridor.includes(node)){list.push({kind:'route',handle:'gateIn',label:'沿已知道路前往正门'});return list;}
  const idx=corridor.indexOf(node),next=corridor[idx+1];
  if(node==='dining'&&!k.search.has('wall-hanging'))list.push({kind:'inspect-hide',label:'查看屋内悬挂的蝎狮兽皮'});
  else if(node==='hide'&&!doors.get('u10-secret').revealed)list.push({kind:'inspect-hide',label:'掀看近处的壁挂兽皮'});
  else if(node==='secretDoorWest'&&!doors.get('d33-secret').open&&!k.search.has('d33-secret'))list.push({kind:'search-wall',label:'搜索通道尽头的墙面'});
  else if(node==='pitWest'){
   if(!k.search.has('pit'))list.push({kind:'search-floor',label:'检查门后可见地板'});
   if(!k.search.has('cask'))list.push({kind:'study-barrel',label:'研究东南角看起来破损的木桶'});
   else if(!mapOpened)list.push({kind:'hand-open',label:'用真实法师之手打开可见的防水木桶'});
   else if(stock.inventory.inspect('d33-rift-map')?.holder===r.id)list.push({kind:'read-map',label:'阅读实际持有的地图'});
   else if(looseMap(r)&&(effects.current('Mage Hand').some(e=>e.caster===r)||spellReady(r.pc,'Mage Hand')))list.push({kind:'hand-retrieve',label:'用法师之手将眼前可操作的原图带回手边'});
   else list.push({kind:'candidate-gap',label:'眼前无可用法师之手取得的原图；另行搜索或接手未绑定'});
  }else if(next)list.push({kind:'route',handle:next,label:next==='foyerNE'?'走向远离宴饮声的东侧通路':next==='hide'?'靠近壁挂兽皮':next==='secretUpper'?'进入已发现的隐藏通路':next==='secretDoorEast'?'穿过已发现的暗门':'沿眼前连续通道继续探索'});
  return list;
 }
 function mapAction(r,choice,budget){const k=knowledge.get(r.id);if(choice.kind==='candidate-gap'){missing(choice.label);return false;}
  if(choice.kind==='prepare-infiltration'){
   if(!spellReady(r.pc,'Invisibility',2))return false;
   const nearby=pcs.filter(p=>['explore','return'].includes(orders[p.id].goal)&&near(r,p)&&able(p.actor));
   if(!nearby.length)return false;const rank=cast(r,'Invisibility',nearby.length+1);if(rank===null)return false;
   own(r,'Invisibility',ref('Invisibility'),()=>{effects.add('Invisibility',r,clock()+3600,{concentration:true,targets:new Set(nearby.map(p=>p.id))});return {rank,targets:nearby.map(p=>p.id),until:clock()+3600};});return true;
  }
  if(choice.kind==='hide'){
   if(!['outside','camp','secret','treasure'].includes(r.area)){missing('Hiding requires an actual qualifying cover position; no unseen interior cover has been supplied');return false;}
   own(r,'Hide',ref('Hide'),()=>{const q=check(r,'Stealth',15);r.hidden=q.passed?q.total:null;return {...q,cover:'declared solid roadside boulder outside enemy sight',point:r.xy};});return true;
  }
  if(choice.kind==='route'){
   const target=choice.handle;
   if(target==='camp'){
    if(['secret','treasure','dining','gallery','foyer'].includes(r.area)){const i=corridor.indexOf(logicalNode(r.node));if(i>0)navigate(r,route(r,corridor[i-1]),budget);else navigate(r,route(r,'gateOut'),budget);}
    else if(r.node==='camp'){if(stock.inventory.inspect('d33-rift-map')?.holder===r.id){
     // Carried equipment shares the caster's Invisible condition. Set the
     // actually read paper down face-up through the sole stock before anyone
     // can read it; arrival/telepathy is not a receipt.
     if(item(r,'drop','d33-rift-map')){stock.presented={from:r.id,at:clock()};note({action:'present locator',id:r.id,itemId:'d33-rift-map',recipient:'camp-guide-01',point:[...r.xy],holder:null});moveBody(r,[r.xy[0]-5,r.xy[1],r.xy[2]],budget,{area:'camp'});}
    }}
    else{r.returnPath??=route(r,'camp');navigate(r,r.returnPath,budget);}return true;
   }
   if(target==='gateIn'&&!corridor.includes(r.node)){r.explorePath??=route(r,'gateIn');navigate(r,r.explorePath,budget);return true;}

   navigate(r,route(r,target),budget);return true;
  }
  if(choice.kind==='inspect-hide'){own(r,'inspect wall hanging',ref('10. Small Dining Room'),()=>{k.search.add('wall-hanging');if(r.node==='hide'||near(r,{xy:geometry.points.hide,width:1,height:10})){doors.get('u10-secret').revealed=true;for(const p of pcs)if(p===r||visible(p,r))knowledge.get(p.id).search.add('wall-hanging');return {found:'concealed door',method:'actual handling/looking behind hide; no added check'};}return {observed:'wall hanging location'};});return true;}
  if(choice.kind==='search-wall'){own(r,'Search wall',ref('Dungeon Level: General Features'),()=>{const q=check(r,'Perception',20);if(q.passed){doors.get('d33-secret').revealed=true;k.search.add('d33-secret');}return q;});return true;}
  if(choice.kind==='search-floor'){own(r,'Search floor',ref("33. Chief's Secret Treasure Room"),()=>{const q=check(r,'Perception',15);if(q.passed)k.search.add('pit');return {...q,found:q.passed?'trapdoor edge':null};});return true;}
  if(choice.kind==='study-barrel'){own(r,'Study barrel image',ref("33. Chief's Secret Treasure Room"),()=>{const q=check(r,'Investigation',15);if(q.passed){mapUnveiled=true;k.search.add('cask');}return {...q,interpretation:'The second illusion uses the room printed Investigation/physical-inspection handling; explicit local interpretation.'};});return true;}
  if(choice.kind==='hand-open'||choice.kind==='hand-retrieve'){
   const opening=choice.kind==='hand-open',loose=opening?null:looseMap(r),target=opening?geometry.points.cask:loose?.point;
   if(!target||distance(r.xy,target)>30+EPS||!k.search.has('cask')){missing('Observed Mage Hand interaction no longer available');return false;}
   let hand=effects.current('Mage Hand').find(e=>e.caster===r);
   if(!hand){const rank=cast(r,'Mage Hand');if(rank===null){missing('No available cast for the selected Mage Hand operation');return false;}own(r,'Mage Hand',ref('Mage Hand'),()=>{hand=effects.add('Mage Hand',r,clock()+60,{point:[...target]});if(opening)mapOpened=true;return {createdAt:target,interaction:opening?'open unlocked cask':'position at visible paper',noAttack:true,until:hand.until};});return true;}
   own(r,'control Mage Hand',ref('Mage Hand'),()=>{
    const start=[...hand.point],approach=distance(start,target),step=Math.min(30,approach);
    hand.point=step===approach?[...target]:start.map((x,i)=>x+(target[i]-x)*step/approach);
    if(step<approach||!opening&&step+distance(target,r.xy)>30+EPS)return {interaction:'approach',from:start,to:[...hand.point],feet:step};
    if(opening){mapOpened=true;return {interaction:'open unlocked cask',feet:step};}
    const {map}=loose,feet=step+distance(target,r.xy);hand.point=[...r.xy];ground.set(map.id,[...hand.point]);
    const a=stock.itemAdapters.find(x=>x.id==='inventory:take'),d={adapterId:a.id,itemId:map.id},ctx={actorId:r.id,now:clock(),attempt:d,phase:'resolve',actionId:'steading-hand:'+r.id+':'+r.turn};
    const trip={itemId:map.id,handFrom:start,from:target,to:[...hand.point],feet,pounds:map.lb*map.quantity,sourceRef:ref('Mage Hand')};
    if(!a.resolve(ctx).ok){missing('Paper delivered to ground but custody handoff unavailable');return {...trip,received:false};}
    a.precheck({actorId:r.id,now:clock()},d);a.apply(ctx);ground.delete(map.id);return {...trip,received:true,inventoryActionId:ctx.actionId};});return true;
  }
  if(choice.kind==='read-map'){own(r,'read acquired map',ref("33. Chief's Secret Treasure Room"),()=>{need(stock.inventory.inspect('d33-rift-map')?.holder===r.id,'unheld locator');k.search.add('frost-rift-locator');orders[r.id].goal='return';for(const p of pcs)if(p!==r&&visible(r,p)&&gap(r,p)<=60&&!blockedSound(r.xy,p.xy)){knowledge.get(p.id).reports.push({at:clock(),from:r.id,claim:'acquired usable Frost Rift locator'});if(orders[p.id].goal==='explore')orders[p.id].goal='return';}return {itemId:'d33-rift-map',content:'Frost Rift location'};});return true;}
  return false;
 }
 function view(i){const p=pcs[i],a=p.actor,k=knowledge.get(p.id),foes=rows.filter(r=>r.team==='steading'&&!r.actor.dead&&visible(p,r)).map(r=>({id:r.id,visible:true,aliveObserved:true,kind:r.kind,space:r.width,point:[...r.xy],distance:reachDistance(p,r),stuporObserved:hypnotized(r),sleepObserved:!!r.sleep,lastAction:k.actions.get(r.id)?.action??null}));
  const ally=pcs.map(r=>r===p||visible(p,r)?{id:r.id,visible:true,point:[...r.xy],distance:reachDistance(p,r),down:r.actor.hp===0&&!r.actor.dead,dead:r.actor.dead,needsHealing:r===p?a.hp<a.p.hp/2:(k.healing.get(r.id)?.need===true&&clock()-k.healing.get(r.id).at<=12)}:{id:r.id,visible:false});
  const hex=effects.current('Hex').find(e=>e.caster===p),hexOld=hex&&byId.get(hex.target),hexCan=hex&&k.actions.get(hex.target)?.dead===true&&hex.zeroTurn!==undefined&&p.turn>hex.zeroTurn;
  const arrows=stock.arrows?.[i]?.view(),inv=stock.inventory?.forActor(p.id).read(),weapons=inv?.held.some(x=>x.id==='rogue-shortbow')&&inv.freeHand&&stock.inventory.inspect('rogue-quiver')?.holder===p.id&&arrows?.status==='known'&&arrows.quantity>0?['Shortbow']:[];
  if(i===3&&stock.inventory?.inspect('rogue-rapier')?.holder===p.id&&(stock.inventory.inspect('rogue-rapier').held||inv.freeHand))weapons.push('Rapier');
  if(arrows?.status==='gap')missing(arrows.reason);
  return freeze({at:clock(),id:p.id,order:{...orders[p.id]},own:{able:able(a)&&!hypnotized(p),hp:a.hp,prone:!!a.prone,point:[...p.xy],speed:currentSpeed(p),bonus:a.bonus,concentration:a.con,canAim:i===3&&a.bonus,hexRetarget:!!hexCan,hidden:p.hidden,invisible:invisible(p)},
   environment:{illuminated:illuminated(p),lightBasis:'source dusk/actual Light/finite torches/declared fixed interior braziers'},foes,allies:ally,spells:Object.keys(data.spells).filter(n=>BOUND.has(n)&&spellReady(i,n)),weapons,ammunition:arrows??null,exploration:explorationMenu(p),knowledge:{places:[...k.places],reports:structuredClone(k.reports),haltedForces:[...k.halted]},
   coverageGaps:executionCoverageFor(roster[i]).unboundPrepared.map(g=>g.resource)});
 }
 function bonusAction(r,q){if(!q||frame.bonus||!r.actor.bonus)return;
  const target=byId.get(q.target);if(q.name==='Healing Word'){heal(r,target,q.name,true);return;}
  if(['Hex','retarget Hex'].includes(q.name)&&target&&visible(r,target)&&near(r,target,90)){
   if(q.name==='Hex'){const rank=cast(r,'Hex');if(rank===null)return;own(r,'Hex',ref('Hex'),()=>{const until=clock()+(rank>=5?86400:rank>=3?28800:rank===2?14400:3600);effects.add('Hex',r,until,{concentration:true,target:target.id,ability:'Wisdom'});return {target:target.id,rank,until,ability:'Wisdom'};},'bonus');}
   else{const h=effects.current('Hex').find(e=>e.caster===r);if(h&&h.zeroTurn!==undefined&&r.turn>h.zeroTurn)own(r,'retarget Hex',ref('Hex'),()=>{h.target=target.id;delete h.zeroTurn;return {target:target.id,until:h.until};},'bonus');}
  }
 }
 function pcTurn(_,i){const r=pcs[i],a=r.actor;if(!able(a)||hypnotized(r))return true;r.aim=false;r.dodge=false;
  for(const n of rows)if(n.slow?.owner===r.id&&n.slow.until<=r.turn)n.slow=null;
  if(orders[r.id].releaseConcentration){const spell=a.con;a.con='';orders[r.id].releaseConcentration=false;effects.expire();note({action:'voluntary concentration end',id:r.id,spell,sourceRef:ref('Concentration'),actionCost:0});}
  if(orders[r.id].challenge){orders[r.id].challenge=false;if(stock.inventory.forActor(r.id).read().canSpeak){r.hidden=null;sound(r,'challenge');note({action:'audible challenge',id:r.id,sourceRef:REF,actionCost:0});}}
  let budget=currentSpeed(r);if(a.prone&&budget>0){const cost=budget/2;budget-=cost;a.prone=false;note({action:'stand',id:r.id,cost});}
  if(!silenceAt(r.xy)){for(const p of pcs)if(p!==r&&gap(r,p)<=60&&structuralSight(r,p)&&!blockedSound(r.xy,p.xy)){knowledge.get(p.id).healing.set(r.id,{need:a.hp<a.p.hp/2,at:clock()});}}
  const v=view(i);let choice=chooseSteading(v);
  if(['explore','return'].includes(v.order.goal)&&(v.own.invisible||!v.foes.some(f=>f.distance<60&&!f.stuporObserved&&!f.sleepObserved))){
   const menu=v.exploration;choice=menu.find(x=>x.kind==='prepare-infiltration'&&v.spells.includes('Invisibility'))??menu.find(x=>x.kind==='hide')??menu.find(x=>!['prepare-infiltration','hide'].includes(x.kind))??{kind:'wait'};
   note({action:'pc-decision',id:r.id,choice,view:v});mapAction(r,choice,budget);return true;
  }
  if(choice.kind!=='travel'||v.foes.length||r.node==='camp')note({action:'pc-decision',id:r.id,choice,view:v});
  bonusAction(r,choice.bonus);
  if(choice.kind==='light'){const id=r.id+'-pouch',it=stock.inventory.inspect(id);if(it?.holder===r.id){const rank=cast(r,'Light');if(rank!==null)own(r,'Light',ref('Light'),()=>{for(const e of effects.current('Light').filter(e=>e.caster===r))effects.end(e,'recast');effects.add('Light',r,clock()+3600,{itemId:id});return {itemId:id,until:clock()+3600};});}return true;}
  if(choice.kind==='pattern'){
   const centre=choice.centre,targets=rows.filter(n=>!n.actor.dead&&n.area==='outside'&&n.xy.every((x,k)=>Math.abs(x-centre[k])<=15+(k===2?0:n.width/2))&&!n.sleep&&structuralSight(n,{xy:centre,area:'outside'}));
   if(distance(r.xy,centre)<=120){const rank=cast(r,'Hypnotic Pattern');if(rank!==null)own(r,'Hypnotic Pattern',ref('Hypnotic Pattern'),()=>{const friends=pcs.filter(p=>p.xy.every((x,k)=>Math.abs(x-centre[k])<=15+(k===2?0:p.width/2)));if(friends.length){missing('The paid Hypnotic Pattern intersects a PC: independent PC condition/hand/turn lifecycle is not yet bound');return {centre,rank,pendingTargets:friends.map(p=>p.id),applied:false};}const affected=new Set(),saves=targets.map(n=>{const q=save(n,4,a.p.dc);if(!q.passed)affected.add(n.id);return {target:n.id,...q};});effects.add('Hypnotic Pattern',r,clock()+60,{concentration:true,targets:affected,centre});return {centre,rank,saves,until:clock()+60};});}return true;
  }
  if(choice.kind==='attack'){
   if(choice.aim&&a.bonus&&!frame.bonus){own(r,'Steady Aim',data.characterRules.steadyAim.ref.sourceId,()=>{r.aim=true;budget=0;return {};},'bonus');}
   pcAttack(r,choice.name,byId.get(choice.target));return true;
  }
  if(choice.kind==='dodge'){own(r,'Dodge',ref('Dodge'),()=>{r.dodge=true;return {};});return true;}
  if(choice.kind==='approach'){const t=byId.get(choice.target);if(t){const to=approachPoint(r,t,choice.desired??50);if(to)moveBody(r,to,budget,{area:'outside'});else missing('Three-dimensional combat approach is unbound');}return true;}
  if(choice.kind==='travel'&&orders[r.id].goal==='intercept'){
   const goal=orders[r.id].watchPoint??'junction',base=geometry.points[goal],offset=[[-15,-35],[0,-25],[15,-35],[30,-25]][i],target=[base[0]+offset[0],base[1]+offset[1],0];
   if(goal==='junction2'&&r.node!=='junction2'){r.secondPath??=[...route(r,'camp'),...geometry.route('camp','junction2').map(q=>q.to)];navigate(r,r.secondPath,budget);}
   else if(r.area==='camp'&&r.node!=='junction'){r.approachPath??=route(r,'junction');navigate(r,r.approachPath,budget);}
   else if(distance(r.xy,target)>EPS){moveBody(r,target,budget,{area:'outside'});if(distance(r.xy,target)<EPS)r.node=goal;}
  }
  return true;
 }
 const adapter={id:'steading-source',edition,sourceRef:ref('Running the Adventure'),testRefs:TEST,observes:['march','locator-target','locator-evidence','accepted-locator-source','locator-receipt'],propose:()=>[]};
 function status(){const forces=forceIds.map((members,i)=>({id:'force'+(i+1),members,halted:members.every(id=>byId.get(id).actor.dead)&&members.every(id=>byId.get(id).passedLast===null),passed:members.filter(id=>byId.get(id).passedLast!==null)}));
  return {started,done,stopReason,round,forces,alarm:structuredClone(alarm),mapReceipt:structuredClone(mapReceipt),material:[...gaps.values()],gift:{...gift,names:[...gift.names]},
   pcs:pcs.map(p=>({id:p.id,...life(p.actor),point:[...p.xy],node:p.node,area:p.area,turn:p.turn,carriedMass:structuredClone(p.carriedMass??null)})),npcs:rows.map(r=>({id:r.id,kind:r.kind,...life(r.actor),point:r.departed?null:[...r.xy],lastLocalPoint:r.departed?[...r.xy]:null,area:r.area,node:r.node,force:r.force??null,release:r.released,leftGateAt:r.leftGateAt??null,passedLast:r.passedLast??null,sleep:!!r.sleep,stupor:hypnotized(r),items:structuredClone(r.items),load:structuredClone(r.load??null)})),
   effects:effects.all().map(e=>({id:e.id,spell:e.spell,caster:e.caster.id,until:e.until,targets:e.targets?[...e.targets]:null,target:e.target??null})),doors:[...doors].map(([id,d])=>({id,...d})),mapOpened,mapUnveiled};}
 return Object.freeze({actors:rows.map(r=>({id:r.id,role:'npc',identity:r.kind,zone:'world',io:r.io})),adapters:[adapter],rows,pcs,byId,history,ground,gift,effects,doors,
  attach(h){need(!authority,'duplicate scene host');authority=h;},silenceAt,visible,withinReach:({actorId,recipientId,itemId})=>{const r=byId.get(actorId);if(!r)return false;const t=recipientId?byId.get(recipientId):stock.inventory?.inspect(itemId)?.holder?byId.get(stock.inventory.inspect(itemId).holder):ground.has(itemId)?{xy:ground.get(itemId),width:.1,height:.1,area:r.area}:null;
   return !!t&&near(r,t)&& (recipientId?structuralSight(r,t):itemId!=='d33-rift-map'||mapOpened);},
  writeName(id){const r=byId.get(id),b=authority.party.actors[2].tome.view().book;need(b&&stock.inventory.inspect(b.id)?.alive&&b.onPerson&&stock.inventory.inspect(b.id).holder===ids[2]&&gift.names.size<5&&!gift.names.has(id)&&near(r,pcs[2]),'unbound Gift writing');if(gift.bookId!==b.id){gift.names.clear();gift.bookId=b.id;}gift.names.add(id);note({action:'write Gift name',id,bookId:b.id,sourceRef:sourceKey('Gift of the Protectors')});},
  read:id=>view(ids.indexOf(id)),status,record:note,
  open(id,zone,now,positions){need(id==='steading'&&!started&&zone==='world'&&now===EPOCH&&sourceStatus(),'unbound scene entry');started=true;
   return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),canSeeAttacker:({attacker,defenderId})=>visible(byId.get(defenderId),byEnemy.get(attacker)),certify:()=>true},foes:activeRows.map(r=>r.e),options:{rounds:2400,reach:120},dispatch:{sceneInitiative:true,onTurn:pcTurn,enemyAction:npcTurn,sceneSafe:()=>false,finished(){
    if(gaps.size){stopReason='implementation-gap';return true;}if(status().forces.some(f=>f.passed.length)){stopReason='passed-last-intercept';return true;}
    if(mapReceipt&&status().forces.every(f=>f.halted)){done=true;stopReason='local-chain-complete';return true;}if(pcs.every(p=>p.actor.dead)){stopReason='party-dead';return true;}return false;},},
    before(boundary,t){frame={boundary,now:t,events:[],lifeBefore:pcs.map(p=>life(p.actor)),main:false,free:false,bonus:false,sneak:false};round=Math.max(round,boundary.round);effects.expire();
     for(const r of bodies())if(interrupted(r)||currentSpeed(r)===0)r.dodge=false;
     if(boundary.kind==='turn'){const r=boundary.index<4?pcs[boundary.index]:activeRows[boundary.index-16];if(r){r.turn++;r.dodge=false;if(r.pc!==undefined)for(const n of rows)if(n.slow?.owner===r.id&&n.slow.until<=r.turn)n.slow=null;}}observe();sourceRandom();
    },after(){
     if(frame.boundary.kind==='turn'&&frame.boundary.index<4){const i=frame.boundary.index,b=frame.lifeBefore[i];if(b.hp===0&&!b.dead&&!b.stable)note({action:'native death save resolved',id:pcs[i].id,before:b,after:life(pcs[i].actor),sourceRef:ref('life'),dice:'original Actor.deathSave on this actual owner turn'});}
     for(const h of effects.current('Hex')){const t=byId.get(h.target);if(t.actor.hp===0&&h.zeroTurn===undefined)h.zeroTurn=h.caster.turn;}
     for(const r of pcs){if(r.actor.hp===0&&!r.actor.dead){drop(r);if(r.actor.stable&&!recovery.has(r.id)){const hours=day.r.die(4);recovery.set(r.id,clock()+3600*hours);note({action:'stable-recovery-scheduled',id:r.id,hours,due:recovery.get(r.id)});}if(recovery.get(r.id)<=clock()&&r.actor.stable){healAmount(r.actor,1);recovery.delete(r.id);note({action:'stable-recovery',id:r.id,hp:r.actor.hp});}}else recovery.delete(r.id);}
     const f=status().forces;if(!firstSeenHalt&&f[0].halted){firstSeenHalt=pcs.every(p=>forceIds[0].every(id=>visible(p,byId.get(id))));}
     for(const q of f)if(q.halted&&!q.recorded&&forceIds[Number(q.id.at(-1))-1].every(id=>byId.get(id).haltRecorded!==true)){
      for(const id of q.members)byId.get(id).haltRecorded=true;note({action:'force-terminally-intercepted',force:q.id,members:q.members},[{kind:'observed',subject:q.id,field:'march',value:'halted'}]);}
     if(frame.boundary.kind==='turn'&&frame.boundary.index<4){const p=pcs[frame.boundary.index];p.aim=false;if(p.vex?.until<=p.turn)p.vex=null;}observe();const out=frame.events;frame=null;return out;
    }};
  }
 });
}
