// One source-enrolled Day, one initiative, persistent source NPCs and ledger.
import {readFileSync} from 'node:fs';
import {healAmount} from './native-battle.mjs';
import {chooseMountainAction} from './mountain_policy.mjs';
export const binding=JSON.parse(readFileSync(new URL('./mountain-binding.json',import.meta.url)));
export const REF='project:1E-front-door-west-hall-v1',TEST=['tests/adventure_mountain.mjs'];
export const need=(x,m)=>{if(!x)throw Error(m);return x;};
export const ref=k=>binding.refs[k].ref;
export const able=a=>!a.dead&&a.hp>0&&!a.incapacitated&&!a.special?.incapacitated;
export const health=a=>({hp:a.hp,temp:a.temp,dead:!!a.dead,stable:!!a.stable,failures:a.failures,successes:a.successes,prone:!!a.prone});
export const zones=['outside','ramp','fort','bridge','east','cave5','archers-north','archers-south','secret-route','room14','room11','ulfe','route14','route11','route-ulfe','river'];
export const links=[['outside','ramp'],['ramp','fort'],['fort','bridge'],['bridge','east'],['east','cave5'],['archers-north','secret-route'],['secret-route','fort'],['archers-south','fort'],['room14','route14'],['route14','cave5'],['room11','route11'],['route11','cave5'],['ulfe','route-ulfe'],['route-ulfe','cave5'],['bridge','river']];
const lanes=[-7.5,-2.5,2.5,7.5];
const point=(x,lane=0)=>[x,x>=110&&x<=140?0:x>105&&x<110?lane*(110-x)/5:x>140&&x<145?lane*(x-140)/5:x>=87.5&&x<=92.5?0:x>80&&x<87.5?lane*(87.5-x)/7.5:x>92.5&&x<100?lane*(x-92.5)/7.5:lane,0],distance=(a,b)=>Math.hypot(...a.map((n,i)=>n-b[i]));
const overlap=(a,b,ha=6,hb=6,wa=5,wb=5)=>Math.abs(a[0]-b[0])<(wa+wb)/2-1e-8&&Math.abs(a[1]-b[1])<(wa+wb)/2-1e-8&&a[2]<b[2]+hb-1e-8&&b[2]<a[2]+ha-1e-8;
const freeze=x=>{if(x&&typeof x==='object'){Object.values(x).forEach(freeze);Object.freeze(x);}return x;};
const zone=x=>x<=20?'outside':x<90?'ramp':x<=110?'fort':x<140?'bridge':x<160?'east':'cave5';
function roll(d,modifier,ac,edge=0){const faces=[d.die(20)];if(edge)faces.push(d.die(20));
  const face=edge>0?Math.max(...faces):Math.min(...faces);return {faces,face,modifier,ac,edge,hit:face===20||face!==1&&face+modifier>=ac,critical:face===20};}

// Conservative portal proof. A convex opening passes the entire target box
// when one mid-height source corner sees all target corners. If no ray from
// either full body box passes, the stone wall is Total Cover. Intermediate
// clipping is explicitly unresolved, not silently assigned +2 or +5.
export function doorwayVisibility(from,to,fromHeight=6,toHeight=6,fromWidth=5,toWidth=5,open=true){
  const corners=(p,w,h,mid=false)=>[-1,1].flatMap(x=>[-1,1].flatMap(y=>(mid?[h/2]:[1e-6,h-1e-6]).map(z=>[p[0]+x*(w/2-1e-6),p[1]+y*(w/2-1e-6),p[2]+z])));
  const inside=p=>Math.abs(p[1])<=4+1e-8&&p[2]>=-1e-8&&p[2]<=9.5+1e-8;
  const ray=(a,b)=>{
    if((a[0]-90)*(b[0]-90)>0)return true;
    if(!open)return false;
    const dx=b[0]-a[0];if(Math.abs(dx)<1e-10)return inside(a)&&inside(b);
    const t=(90-a[0])/dx;if(t<0||t>1)return true;
    return inside([90,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t]);
  };
  const targets=corners(to,toWidth,toHeight),sources=corners(from,fromWidth,fromHeight);
  const possible=sources.flatMap(a=>targets.map(b=>ray(a,b))).filter(Boolean).length;
  const clear=corners(from,fromWidth,fromHeight,true).some(a=>targets.every(b=>ray(a,b)));
  return {visibility:clear?'clear':possible?'partial':'none',possibleRays:possible,fullBodyRays:64,plane:{x:90,y:[-4,4],height:9.5},sourceRef:ref('door')};
}

export function mountainRegistry(day,roster,{edition,sourceStatus,variant,gear,orders,lightUntil,clock}){
  for(const a of day.party)a.prone=!!a.prone;
  const ids=roster.map(m=>m.id),pc=ids.map(()=>0),crossed=new Map(),reached=new Map(),departed=new Map(),recoveries=new Map();
  const arrivalsSeen=new Map(ids.map(id=>[id,new Map()]));
  const eastReceipts=new Map(),gaps=new Map(),history=[],seen=new Map(ids.map(id=>[id,new Set()]));
  let frame=null,projected=null,started=false,finished=false,stopReason=null,lastRound=0,phase='entry',retreatAt=null,alarm=null,relay=null,entryClock=null;
  const door={open:true,barred:false,changedBy:null},ropes=[8,8];
  const entries=[['Wark','sentry',60,'ramp'],['Thark','sentry',60,'ramp'],
    ['archer-1','closer',75,'archers-north'],['archer-2','archer',75,'archers-north'],['archer-3','archer',75,'archers-north'],['archer-4','archer',80,'archers-south'],
    ['east-runner','east-runner',145,'east'],['rope-cutter','cutter',145,'east'],
    ['Yarrack','reserve14',170,'room14','Orog'],...Array.from({length:4},(_,i)=>[`reserve14-${i+1}`,'reserve14',170,'room14']),
    ...Array.from({length:4},(_,i)=>[`reserve11-${i+1}`,'reserve11',170,'room11']),['Great Ulfe','ulfe',170,'ulfe','Great Ulfe']];
  const rows=entries.map(([id,role,x,z,name='Orc'],ordinal)=>{
    const m=structuredClone(binding.monsters[name]),e={m,hp:m.hp,lr:0,stopped:0,sealed:false,sight:true};
    const lane=role==='sentry'?(id==='Wark'?-12.5:12.5):role==='east-runner'?-5:role==='cutter'?0:0;
    const r={id,role,x,lane,archer:['closer','archer'].includes(role),weapon:['closer','archer'].includes(role)?'Longbow':['east-runner','cutter'].includes(role)?'Javelin':'Greataxe',zone:z,point:point(x,lane),e,progress:0,routeFeet:role==='reserve14'?(variant==='card'?60:120):role==='ulfe'?320:240,
      ammo:{arrows:['closer','archer'].includes(role)?20:0,javelins:['closer','archer'].includes(role)?0:4},step:0,react:true,slowedBy:null,heldAxe:false,lastTurn:0};
    if(role==='sentry')m.passive-=2;
    if(role==='closer'||role==='archer')r.point=[x,role==='archer'&&z==='archers-south'?-15:15+5*Number(id.slice(-1)),15];
    if(['reserve14','reserve11','ulfe'].includes(role)){r.offset=role==='ulfe'?50:(ordinal-8)*5;r.point=[170+r.offset,-r.routeFeet,0];}
    const io={enumerate:()=>[],commit:()=>false,snapshot(){const state={id,name,sourceRef:m.sourceRef,hp:e.hp,dead:e.hp<=0,zone:r.zone,
      point:[...r.point],progress:r.progress,heldWeapon:r.weapon,ammunition:{...r.ammo},reactionAvailable:r.react,initiative:e.order??null,role:r.role};return {version:JSON.stringify(state),state};}};
    r.actor={id,role:'npc',identity:name,zone:z,io};return r;
  });
  const pcPoint=i=>point(pc[i],lanes[i]),pcHeight=i=>day.party[i].prone||day.party[i].dead?1:6;
  const npcHeight=r=>r.e.hp<=0?1:r.role==='ulfe'?10:6,npcWidth=r=>r.role==='ulfe'?10:5;
  const pcOverlaps=(i,p,height=6,width=5)=>overlap(pcPoint(i),p,pcHeight(i),height,5,width);
  const npcOverlaps=(r,p,height=6,width=5)=>overlap(r.point,p,npcHeight(r),height,npcWidth(r),width);
  const portal=(from,to,fromHeight=6,toHeight=6,fromWidth=5,toWidth=5)=>doorwayVisibility(from,to,fromHeight,toHeight,fromWidth,toWidth,door.open);
  const doorDistance=i=>Math.hypot(pc[i]-90,pcPoint(i)[1]);
  const aware=i=>!day.party[i].dead&&day.party[i].hp>0;
  function paidLightCovers(target,height,width){
    if(lightUntil()<=clock())return false;
    const origin=pcPoint(1).map((n,k)=>n+(k===2?pcHeight(1)/2:0));
    const half=width/2,closest=target.map((n,k)=>Math.max(n-(k===2?0:half),Math.min(origin[k],n+(k===2?height:half))));
    if(distance(origin,closest)>40)return false;
    const dx=closest[0]-origin[0];if((origin[0]-90)*(closest[0]-90)>0||Math.abs(dx)<1e-9)return true;
    if(!door.open)return false;const t=(90-origin[0])/dx;
    if(t<0||t>1)return true;const y=origin[1]+(closest[1]-origin[1])*t,z=origin[2]+(closest[2]-origin[2])*t;
    return Math.abs(y)<=4&&z>=0&&z<=9.5;
  }
  function illumination(p,height=6,width=5){
    if(p[0]<90)return {kind:'daylight',sourceRef:REF};
    if(p[0]<110)return {kind:'western-braziers',sourceRef:ref('rift')};
    return {kind:paidLightCovers(p,height,width)?'paid-light':'dark',sourceRef:ref('Light')};
  }
  function companionVisible(i,j){
    if(i===j)return true; // Own sheet/experience is not a report about a companion.
    if(!aware(i))return false;
    if(pc[i]<=20||pc[j]<=20)return pc[i]<=20&&pc[j]<=20;
    return illumination(pcPoint(j),pcHeight(j)).kind!=='dark'&&portal(pcPoint(i),pcPoint(j),pcHeight(i),pcHeight(j)).visibility!=='none';
  }
  function rememberArrival(i,j,now,via){
    const known=arrivalsSeen.get(ids[i]);if(known.has(ids[j]))return;
    const proof={observer:ids[i],subject:ids[j],at:now,point:pcPoint(j),via,sourceRef:REF};known.set(ids[j],proof);
    const detail={action:'arrival-observed',...proof};if(frame)record(detail);else history.push(detail);
  }
  function observeArrivals(now){
    for(let i=0;i<4;i++)if(aware(i))for(let j=0;j<4;j++)if(pc[j]===100&&companionVisible(i,j))rememberArrival(i,j,now,i===j?'own-experience':'visible-at-waypoint');
  }
  const byId=new Map(rows.map(r=>[r.id,r])),byEnemy=new Map(rows.map(r=>[r.e,r]));
  function missing(reason){gaps.set(reason,{reason,sourceRef:REF});}
  const record=(detail,effects=[])=>{need(frame,'mountain effect outside native frame');stage(effects);frame.events.push({adapterId:'mountain-source',effects,detail});history.push({at:frame.now,...structuredClone(detail)});};
  function stage(effects){
    for(const e of effects){
      const p=projected.find(p=>p.id===(e.entityId??e.ids?.[0]));need(p,'missing mountain entity');
      if(e.kind==='custody'){need(p.holder===e.fromHolder&&p.at===e.at,'invalid native custody');p.holder=e.toHolder;p.zone=e.toHolder===null?e.at:null;}
      if(e.kind==='transfer'){for(const id of e.ids){const q=projected.find(p=>p.id===id);need(q.at===e.from&&q.holder===null,'invalid native movement');q.zone=e.to;}}
      for(const q of projected){let root=q;while(root.holder!==null)root=projected.find(p=>p.id===root.holder);q.at=root.zone;}
    }
  }
  function transfer(id,from,to){
    const loads=projected.filter(p=>{let root=p;while(root.holder!==null)root=projected.find(q=>q.id===root.holder);return root.id===id;}).map(p=>({id:p.id,units:p.kind==='item'?0:1}));
    return {kind:'transfer',mode:'movement',edgeId:from+'>'+to,from,to,ids:[id],capacity:1,loads};
  }
  function migrate(id,from,to,detail){if(from!==to)record(detail,[transfer(id,from,to)]);}
  function actorMain(i,name,sourceRef,apply){
    need(frame.boundary.kind==='turn'&&frame.boundary.index===i&&!frame.main,'duplicate/foreign mountain main');frame.main=true;
    const detail=apply()??{};frame.events.push({adapterId:'mountain-source',actorId:ids[i]??rows[i-16]?.id,
      payment:{paid:true,claim:name,path:sourceRef,timing:'native-own-turn',cost:{main:1}},effects:[],detail:{action:name,sourceRef,...detail}});
    history.push({at:frame.now,action:name,actorId:ids[i]??rows[i-16]?.id,...structuredClone(detail)});
  }
  function npcMain(r,name,k,fn){actorMain(16+rows.indexOf(r),name,ref(k),fn);}
  function sight(i,r){
    if(r.e.hp<=0||!aware(i)||pc[i]<=20||r.zone==='river')return false;
    if(['reserve14','reserve11','ulfe'].includes(r.role)||r.zone==='cave5')return false;
    if(r.zone==='secret-route'&&r.progress<35)return false;
    if(r.zone.startsWith('archers'))return pc[i]>=55&&pc[i]<90&&seen.get(ids[i]).has(r.id);
    if(portal(pcPoint(i),r.point,pcHeight(i),npcHeight(r),5,npcWidth(r)).visibility==='none')return false;
    if(illumination(r.point,npcHeight(r),npcWidth(r)).kind==='dark')return false;
    return distance(pcPoint(i),r.point)<=120;
  }
  function npcSees(r,i,x=pc[i]){
    if(day.party[i].dead||x<=20||r.e.hp<=0)return false;
    if(r.zone==='secret-route'&&r.progress<35)return false;
    if(r.zone.startsWith('archers'))return x>= (r.id==='archer-4'?75:55)&&x<90;
    if(['reserve14','reserve11','ulfe'].includes(r.role)||r.zone==='cave5')return false;
    if(portal(r.point,point(x,lanes[i]),npcHeight(r),pcHeight(i),npcWidth(r),5).visibility==='none')return false;
    return distance(point(x,lanes[i]),r.point)<=120;
  }
  function discover(){for(let i=0;i<4;i++)for(const r of rows)if(!r.zone.startsWith('archers')&&sight(i,r))seen.get(ids[i]).add(r.id);}
  function drop(i){const q=gear.drop(ids[i],pc[i],zone(pc[i]));if(q.effects.length){q.apply();record(q.detail,q.effects);}}
  function endDodge(i,reason){const a=day.party[i];if(a.mountainDodging){a.mountainDodging=false;record({action:'Dodge-ended',id:ids[i],reason,sourceRef:ref('Dodge')});}}
  function injury(i,amount,critical,source){
    const a=day.party[i],before=health(a);
    need(!a.con&&!a.prayer&&!a.barrierPool&&!a.rageOn,'unbound Mountain Door damage modifier');
    if(amount>0&&!a.dead){
      if(a.hp>0)a.hit(amount,day.rd[i]);
      else{a.temp-=Math.min(a.temp,amount);if(a.stable){a.stable=false;a.successes=0;a.failures=0;}
        a.failures+=critical?2:1;a.dead=amount>=a.p.hp||a.failures>=3;}
      if(a.hp===0){endDodge(i,'incapacitated');a.prone=true;drop(i);recoveries.delete(ids[i]);}
    }
    record({action:'injury',actorId:ids[i],source,amount,critical,before,after:health(a),sourceRef:ref('life')});
  }
  function heal(i,points){const before=health(day.party[i]),dodgeBefore=!!day.party[i].mountainDodging;healAmount(day.party[i],points);recoveries.delete(ids[i]);
    record({action:'hp-restored',actorId:ids[i],points,before,after:health(day.party[i]),dodgeBefore,dodgeAfter:!!day.party[i].mountainDodging,sourceRef:ref('Healing Word')});}
  function damage(r,amount){const before=r.e.hp;r.e.hp=Math.max(0,r.e.hp-amount);
    record({action:'npc-damage',id:r.id,before,after:r.e.hp,amount});}
  // Declared P2 body geometry: Medium standing bodies occupy five-foot
  // squares, six feet high; prone bodies one foot high. A ray through an
  // intervening body grants source Half Cover, never stacks with the slits.
  function bodyCover(from,to,exclude,fromHeight=6,toHeight=6){
    const a=from.map((n,i)=>n+(i===2?fromHeight/2:0)),b=to.map((n,i)=>n+(i===2?toHeight/2:0));
    const bodies=[...ids.map((id,i)=>({id,p:pcPoint(i),height:pcHeight(i),width:5})),
      ...rows.filter(r=>['ramp','fort','bridge','east','secret-route'].includes(r.zone)).map(r=>({id:r.id,p:r.point,height:npcHeight(r),width:npcWidth(r)}))];
    const blockers=bodies.filter(o=>{
      if(exclude.includes(o.id))return false;let low=0,high=1;
      for(let k=0;k<3;k++){
        const min=o.p[k]-(k===2?0:o.width/2),max=o.p[k]+(k===2?o.height:o.width/2),d=b[k]-a[k];
        if(Math.abs(d)<1e-9){if(a[k]<=min||a[k]>=max)return false;continue;}
        const u=(min-a[k])/d,v=(max-a[k])/d;low=Math.max(low,Math.min(u,v));high=Math.min(high,Math.max(u,v));
        if(low>=high-1e-9)return false;
      }
      return low<1-1e-7&&high>1e-7;
    }).map(o=>o.id);
    return {bonus:blockers.length?2:0,blockers,sourceRef:ref('cover detail')};
  }
  function equipNPC(r,weapon){
    if(r.weapon===weapon)return;
    need(frame.boundary.kind==='turn'&&frame.boundary.index===16+rows.indexOf(r),'NPC equipment outside its actual turn');
    const before=r.weapon;r.weapon=weapon;
    record({action:'npc-weapon-switch',actorId:r.id,before,after:weapon,attackEquip:1,freeInteraction:before===null?0:1,sourceRef:ref('Attack')});
  }
  function attackPC(r,i,{opportunity=false}={}){
    const a=day.party[i],d=distance(r.point,pcPoint(i)),melee=opportunity||d<=5+1e-8;
    if(opportunity&&d>5+1e-8)return;
    const weapon=opportunity?(['Greataxe','Javelin'].includes(r.weapon)?r.weapon:'Unarmed Strike'):melee?'Greataxe':r.archer?'Longbow':'Javelin';
    const bow=weapon==='Longbow',unarmed=weapon==='Unarmed Strike';
    if(d>(bow?600:melee?5+1e-8:120))return;
    const doorway=portal(r.point,pcPoint(i),npcHeight(r),pcHeight(i),npcWidth(r),5);
    if(doorway.visibility!=='clear'){if(doorway.visibility==='partial'){missing('Partial doorway cover degree for a weapon attack is unbound');record({action:'unresolved-door-cover',actorId:r.id,target:ids[i],doorway});}return;}
    const ammo=bow?'arrows':weapon==='Javelin'&&!melee?'javelins':null;
    if(ammo&&r.ammo[ammo]<=0){missing('NPC projectile stock exhausted: resupply/alternate attack route is unbound');record({action:'npc-ammunition-exhausted',actorId:r.id,weapon});return;}
    if(!opportunity)equipNPC(r,weapon);
    if(ammo){r.ammo[ammo]--;record({action:'npc-projectile-spent',actorId:r.id,weapon,remaining:r.ammo[ammo],condition:REF});}
    const attackerVisible=sight(i,r),advantage=!attackerVisible||a.hp===0||a.prone&&d<=5;
    const disadvantage=a.prone&&d>5||bow&&d>150||!bow&&!melee&&d>30||a.mountainDodging&&able(a)&&a.p.speed>0&&attackerVisible||bow&&pc.some((_,j)=>able(day.party[j])&&distance(pcPoint(j),r.point)<=5&&sight(j,r));
    const edge=Number(!!advantage)-Number(!!disadvantage),cover=bodyCover(r.point,pcPoint(i),[r.id,ids[i]],npcHeight(r),pcHeight(i)),q=roll(day.r,bow?3:5,a.p.ac+cover.bonus,edge);
    const critical=q.critical||q.hit&&a.hp===0&&d<=5;
    const raw=q.hit?(unarmed?4:day.r.sum(critical?2:1,bow?8:weapon==='Greataxe'?12:6)+(bow?1:3)):0;
    record({action:opportunity?'Opportunity Attack':weapon,weapon,heldWeapon:r.weapon,actorId:r.id,target:ids[i],range:d,attackerPoint:[...r.point],targetPoint:pcPoint(i),attackerVisible,targetProne:!!a.prone,targetUnconscious:a.hp===0,dodgeActive:!!a.mountainDodging,currentSpeed:a.p.speed,cover,...q,critical,raw,...(opportunity&&{reaction:1,reactionRemaining:false}),sourceRef:ref(unarmed?'Unarmed Strike':bow?'archers':'Orc')});
    if(q.hit)injury(i,raw,critical,r.id);
    if(weapon==='Javelin'&&!melee){r.weapon=null;record({action:'javelin-thrown',actorId:r.id,heldWeapon:null,sourceRef:ref('Orc')});}
    if(bow)for(let j=0;j<4;j++)if(npcSees(r,j)&&able(day.party[j]))seen.get(ids[j]).add(r.id);
  }
  function relocate(i,from,dest){
    const sign=Math.sign(dest-from),route=sign>=0?[20,90,100]:[90,20,0];let at=from;
    for(const mark of route)if(sign>0?mark>at&&mark<=dest:mark<at&&mark>=dest){
      const old=zone(at),next=zone(mark+(sign>0&&mark===20?0.001:sign<0&&mark===90?-0.001:0));
      migrate(ids[i],old,next,{action:'move-zone',id:ids[i],from:at,to:mark,sourceRef:REF});at=mark+(mark===20&&sign>0?0.001:mark===90&&sign<0?-0.001:0);
    }
    migrate(ids[i],zone(at),zone(dest),{action:'move-zone',id:ids[i],from:at,to:dest,sourceRef:REF});
    pc[i]=dest;
  }
  function movePC(i,to,budget,disengage=false){
    const from=pc[i],sign=Math.sign(to-from);
    let dest=from,spent=0,feet=0;
    // Walk the actual polyline into/out of the 8-foot doorway. Other PCs
    // occupy distinct 5-foot lanes; only the doorway converges to one lane.
    // Allies are NOT Difficult Terrain in XPHB; occupied endpoints remain illegal.
    while(Math.abs(to-dest)>1e-8){
      const nx=dest+sign*Math.min(0.5,Math.abs(to-dest));
      if(!door.open&&((dest<90&&nx>87.5)||(dest>=90&&nx<92.5)))break;
      const p=point(nx,lanes[i]),length=distance(point(dest,lanes[i]),p);
      if(rows.some(r=>r.e.hp>0&&!r.zone.startsWith('archers')&&['ramp','fort','secret-route'].includes(r.zone)&&npcOverlaps(r,p,pcHeight(i))))break;
      const cost=length;
      if(spent+cost>budget+1e-8)break;
      spent+=cost;feet+=length;dest=nx;
    }
    while(dest!==from&&pc.some((_,j)=>j!==i&&pcOverlaps(j,point(dest,lanes[i]),pcHeight(i))))dest-=sign*Math.min(0.5,Math.abs(dest-from));
    // Recompute only the executed prefix after endpoint trimming.
    spent=0;feet=0;
    for(let x=from;Math.abs(dest-x)>1e-8;){const nx=x+sign*Math.min(0.5,Math.abs(dest-x)),p=point(nx,lanes[i]),length=distance(point(x,lanes[i]),p);
      spent+=length;feet+=length;x=nx;}
    // OAs occur just before leaving reach, including entering and leaving it
    // in this move. Downing damage therefore stops the real moving member.
    for(let x=from;Math.abs(dest-x)>1e-8;){
      const nx=x+sign*Math.min(0.5,Math.abs(dest-x)),oldPoint=point(x,lanes[i]),newPoint=point(nx,lanes[i]);
      if(!disengage)for(const r of rows.filter(r=>r.e.hp>0&&r.react&&!r.zone.startsWith('archers'))){
        if(distance(r.point,oldPoint)<=5+1e-8&&distance(r.point,newPoint)>5+1e-8&&npcSees(r,i,x)){
          // Move to the provoking point before the strike; normal transfers
          // below commit this prefix even if the strike prevents the rest.
          relocate(i,pc[i],x);r.react=false;attackPC(r,i,{opportunity:true});
          if(!able(day.party[i])||gaps.size){dest=x;break;}
        }
      }
      if(!able(day.party[i])||gaps.size)break;x=nx;
    }
    relocate(i,pc[i],dest);
    pc[i]=dest;
    if(from<90&&dest>=90){crossed.set(ids[i],frame.now);entryClock??=frame.now;record({action:'passed-door',id:ids[i],widthFeet:8,sourceRef:ref('door')});}
    if(dest===100&&!reached.has(ids[i])){reached.set(ids[i],frame.now);rememberArrival(i,i,frame.now,'own-experience');record({action:'reached-west-hall',id:ids[i]});}
    if(reached.has(ids[i])&&dest<=20&&!departed.has(ids[i])){departed.set(ids[i],frame.now);record({action:'withdrew',id:ids[i]});}
    spent=0;feet=0;for(let x=from;Math.abs(dest-x)>1e-8;){const nx=x+sign*Math.min(0.5,Math.abs(dest-x)),p=point(nx,lanes[i]),d=distance(point(x,lanes[i]),p);feet+=d;spent+=d;x=nx;}
    record({action:'movement',id:ids[i],from,to:dest,point:pcPoint(i),feet,cost:spent,budget,sourceRef:ref('movement')});
    return Math.abs(dest-from);
  }
  function npcMove(r,to,budget){
    const before=r.x,s=Math.sign(to-before);let dest=before,d=0;
    while(Math.abs(to-dest)>1e-8){const nx=dest+s*Math.min(0.5,Math.abs(to-dest)),p=point(nx,r.lane),cost=distance(point(dest,r.lane),p);
      if(!door.open&&((dest<90&&nx>87.5)||(dest>=90&&nx<92.5)))break;
      if(d+cost>budget+1e-8||pc.some((_,i)=>able(day.party[i])&&pcOverlaps(i,p,npcHeight(r),npcWidth(r))))break;
      const incapacitatedEnemy=pc.some((_,i)=>!day.party[i].dead&&!able(day.party[i])&&pcOverlaps(i,p,npcHeight(r),npcWidth(r)));
      const paid=cost*(incapacitatedEnemy?2:1);if(d+paid>budget+1e-8)break;
      d+=paid;dest=nx;}
    while(dest!==before&&rows.some(o=>o!==r&&o.e.hp>0&&!o.zone.startsWith('archers')&&['ramp','fort','bridge','east','secret-route'].includes(o.zone)&&npcOverlaps(o,point(dest,r.lane),npcHeight(r),npcWidth(r))))dest-=s*Math.min(0.5,Math.abs(dest-before));


    let feet=0;d=0;for(let x=before;Math.abs(dest-x)>1e-8;){const nx=x+s*Math.min(0.5,Math.abs(dest-x)),p=point(nx,r.lane),n=distance(point(x,r.lane),p);feet+=n;d+=n*(pc.some((_,i)=>!day.party[i].dead&&!able(day.party[i])&&pcOverlaps(i,p,npcHeight(r),npcWidth(r)))?2:1);x=nx;}
    // Existing bridge can be used; a severed bridge is not repaired on a timer.
    if(ropes.every(h=>h<=0)&&before<140&&dest>110)return 0;
    const marks=s>0?[90,110,140,160]:[160,140,110,90];let at=before;
    for(const mark of marks)if(s>0?mark>at&&mark<=dest:mark<at&&mark>=dest){
      const a=zone(at),b=zone(mark+(s>0&&mark===110?0.001:s<0&&[90,140,160].includes(mark)?-0.001:0));
      migrate(r.id,a,b,{action:'npc-move-zone',id:r.id,from:at,to:mark});at=mark+(s>0&&mark===110?0.001:s<0&&[90,140,160].includes(mark)?-0.001:0);
    }
    migrate(r.id,zone(at),zone(dest),{action:'npc-move-zone',id:r.id,from:at,to:dest});
    r.x=dest;r.zone=zone(dest);r.point=point(dest,r.lane);
    record({action:'npc-movement',id:r.id,from:before,to:dest,feet,cost:d,budget});return d;
  }
  function sound(r){
    if(alarm!==null)return;
    alarm={at:frame.now,round:frame.boundary.round,actorId:r.id};
    record({action:'alarm-call',actorId:r.id,recipients:rows.filter(r=>r.zone.startsWith('archers')).map(r=>r.id),sourceRef:ref('sentries')});
  }
  function warnEast(r){
    if(!alarm||!['fort','bridge','east'].includes(r.zone)||r.e.hp<=0)return;
    for(const target of rows.filter(n=>['east-runner','cutter'].includes(n.role)&&n.e.hp>0)){
      const range=distance(r.point,target.point);
      if(eastReceipts.has(target.id)||range>60)continue;
      const receipt={from:r.id,to:target.id,at:frame.now,range,fromPoint:[...r.point],toPoint:[...target.point],cutNotBeforeRound:alarm.round+4,
        channel:'brief warning on sender turn; clear 60-foot Orc darkvision/speech line',sourceRef:ref('turn')};
      eastReceipts.set(target.id,receipt);record({action:'east-warning-received',...receipt});
    }
  }
  function relayAlarm(r){if(relay!==null)return;relay={at:frame.now,round:frame.boundary.round,actorId:r.id};
    record({action:'alarm-relay',actorId:r.id,recipients:rows.filter(n=>['reserve14','reserve11','ulfe'].includes(n.role)).map(n=>n.id),sourceRef:ref('sentries')});}
  function reserveTurn(r){
    if(!relay)return;
    const bookRounds=r.role==='reserve14'?4:8;
    const release=r.role==='reserve14'&&variant==='card'&&entryClock!==null?entryClock+24:relay.at+bookRounds*6;
    const old=r.progress;r.progress=Math.min(r.routeFeet-(frame.now<release?5:0),r.progress+r.e.m.speed);
    const route=r.role==='reserve14'?'route14':r.role==='reserve11'?'route11':'route-ulfe';
    if(r.progress>0&&!r.zone.startsWith('route')){migrate(r.id,r.zone,route,{action:'reinforcement-departed',id:r.id});r.zone=route;}
    r.point=[170+r.offset,-(r.routeFeet-r.progress),0];
    record({action:'reinforcement-march',id:r.id,from:old,to:r.progress,feet:r.progress-old,speed:r.e.m.speed,
      routeFeet:r.routeFeet,alarmBy:relay.actorId,notBefore:release,condition:variant,sourceRef:ref('sentries')});
    if(r.progress===r.routeFeet&&frame.now>=release){
      migrate(r.id,r.zone,'cave5',{action:'reinforcement-arrived',id:r.id,hp:r.e.hp,feet:r.progress,sourceRef:ref('sentries')});
      r.zone='cave5';r.point=[170+r.offset,0,0];r.x=170;
      if(pc.some((x,i)=>!day.party[i].dead&&x>20&&distance(r.point,pcPoint(i))<=120&&portal(r.point,pcPoint(i),npcHeight(r),pcHeight(i),npcWidth(r),5).visibility!=='none'))missing('Arrived area-5 reinforcement may make a ranged counterattack; its room/door/action continuation is unbound even if the bridge is cut');
    }
  }
  function moveCloser(r,target,budget){
    const before=r.progress,sign=Math.sign(target-before),path=p=>p<=20?[75+p,20,15]:[95,20-(p-20)*0.8,15-(p-20)*0.6];
    const occupied=p=>pc.some((_,i)=>pcOverlaps(i,p,npcHeight(r),npcWidth(r)))||rows.some(o=>o!==r&&o.e.hp>0&&npcOverlaps(o,p,npcHeight(r),npcWidth(r)));
    let spent=0,blockedBy=null,progress=before,lastClear=before;
    while(Math.abs(target-progress)>1e-8){
      const next=progress+sign*Math.min(0.5,Math.abs(target-progress)),p=path(next);
      const obstruction=pc.findIndex((_,i)=>able(day.party[i])&&pcOverlaps(i,p,npcHeight(r),npcWidth(r)));
      if(obstruction>=0){blockedBy=ids[obstruction];break;}
      const cost=Math.abs(next-progress)*(pc.some((_,i)=>!day.party[i].dead&&!able(day.party[i])&&pcOverlaps(i,p,npcHeight(r),npcWidth(r)))?2:1);
      if(spent+cost>budget+1e-8)break;spent+=cost;progress=next;
      if(!occupied(p))lastClear=progress;
    }
    progress=lastClear;
    if(progress!==before){
      const destination=progress===45?'fort':progress===0?'archers-north':'secret-route';
      if(r.zone!==destination){
        if(r.zone!=='secret-route'&&destination!=='secret-route'){
          migrate(r.id,r.zone,'secret-route',{action:'closer-enter-passage',id:r.id});r.zone='secret-route';
        }
        migrate(r.id,r.zone,destination,{action:destination==='fort'?'closer-arrived':destination==='archers-north'?'closer-returned':'closer-enter-passage',id:r.id});r.zone=destination;
      }
      r.progress=progress;r.point=path(progress);r.x=r.point[0];
    }
    record({action:r.returning?'closer-return':'closer-movement',id:r.id,from:before,to:r.progress,feet:Math.abs(r.progress-before),budget,routeFeet:45,point:[...r.point],blockedBy});
    if(blockedBy)record({action:'closer-path-blocked',actorId:r.id,blockedBy,point:[...r.point],sourceRef:ref('movement')});
  }
  function npcTurn(_,e,round){
    const r=byEnemy.get(e);need(r&&frame.boundary.index===16+rows.indexOf(r),'foreign NPC turn');r.lastTurn=round;r.react=true;
    if(e.hp<=0)return true;
    if(e.stopped||e.sealed){missing('A control effect needs its own duration/turn binding');return true;}
    const speed=Math.max(0,e.m.speed-(r.slowedBy===null?0:10));
    if(['reserve14','reserve11','ulfe'].includes(r.role)){if(r.zone!=='cave5')reserveTurn(r);return true;}
    if(r.role==='sentry'){
      if(!alarm&&(r.attacked||pc.filter((x,i)=>x>20&&able(day.party[i])).length>1))sound(r);
      if(!alarm)return true;
      warnEast(r);const waypoints=[85,100,145,170];
      const next=point(r.x+0.5,r.lane),adjacent=pc.findIndex((_,i)=>able(day.party[i])&&npcSees(r,i)&&pcOverlaps(i,next,npcHeight(r),npcWidth(r)));
      if(adjacent>=0){npcMain(r,'blocked messenger attack','Orc',()=>attackPC(r,adjacent));return true;}
      npcMain(r,'Dash','Dash',()=>({movement:speed}));
      npcMove(r,waypoints[Math.min(3,round-alarm.round)],speed*2);r.step=waypoints.filter(x=>r.x>=x).length;warnEast(r);
      if(r.step===4){relayAlarm(r);r.role='returned-sentry';}
      return true;
    }
    if(r.role==='returned-sentry')return true;
    const alarmRound=alarm===null?null:round-alarm.round+1;
    if(r.role==='closer'&&alarmRound>=3){
      if(r.zone==='archers-north'||r.zone==='secret-route'&&!r.returning){
        const budget=speed+(45-r.progress>speed?speed:0);
        if(budget>speed)npcMain(r,'Dash','Dash',()=>({movement:speed,purpose:'reach inner door side'}));
        moveCloser(r,45,budget);
        if(r.progress<45||frame.main)return true;
      }
      if(r.zone==='fort'&&!r.returning){
        if(!door.barred){
          // Presence within reach is not occupying the opening. The actual
          // five-foot footprint must intersect the eight-foot aperture.
          const blocking=pc.findIndex((x,i)=>Math.abs(x-90)<2.5-1e-8&&Math.abs(pcPoint(i)[1])<6.5);
          if(blocking>=0){
            if(!able(day.party[blocking])){missing('Moving an incapacitated body clear of the doorway needs a custody/load binding');return true;}
            npcMain(r,'contest doorway','archers',()=>{attackPC(r,blocking);return {blockedBy:ids[blocking],point:[...r.point],opening:[90,-4,4]};});return true;
          }
          npcMain(r,'close-and-bar','turn',()=>{door.open=false;door.barred=true;door.changedBy=r.id;
            return {actorId:r.id,freeInteraction:'close door',main:'place bar',point:[...r.point],reach:5,sourceRef:ref('door')};});return true;
        }
        r.returning=true;
      }
      if(r.returning){
        const budget=speed+(r.progress>speed?speed:0);
        if(budget>speed)npcMain(r,'Dash','Dash',()=>({movement:speed,purpose:'return to archers station'}));
        moveCloser(r,0,budget);if(r.progress===0){r.role='archer';r.returning=false;}
        return true;
      }
    }
    if(['cutter','east-runner'].includes(r.role)&&eastReceipts.has(r.id)&&round>=eastReceipts.get(r.id).cutNotBeforeRound){
      const anchors=[[140,0,0],[145,-5,0]],index=ropes.map((h,i)=>({h,i,d:distance(r.point,anchors[i])})).filter(q=>q.h>0).sort((a,b)=>a.d-b.d)[0]?.i;
      if(index!==undefined){
        const anchor=anchors[index];if(distance(r.point,anchor)>5)npcMove(r,anchor[0],speed);
        if(distance(r.point,anchor)<=5)npcMain(r,'cut-support-rope','rift',()=>{equipNPC(r,'Greataxe');const q=roll(day.r,5,11),raw=q.hit?day.r.sum(q.critical?2:1,12)+3:0,before=ropes[index];
          ropes[index]=Math.max(0,before-raw);if(before>0&&ropes[index]===0&&rows.some(n=>n.e.hp>0&&n.zone==='bridge'))missing('A living NPC occupies the damaged bridge: fall/clinging/rescue lifetime is unbound; this run is not certifiable');return {actorId:r.id,rope:index,anchor,reach:distance(r.point,anchor),before,after:ropes[index],...q,raw,sourceRef:ref('rift')};});
      }
      return true;
    }
    if((r.role==='archer'||r.role==='closer')&&!alarm)return true;
    const target=pc.map((x,i)=>({i,d:distance(pcPoint(i),r.point)})).filter(t=>npcSees(r,t.i)&&able(day.party[t.i])&&(!['east-runner','cutter'].includes(r.role)||pc[t.i]>=90)).sort((a,b)=>a.d-b.d||a.i-b.i)[0];
    if(target)npcMain(r,'attack','Orc',()=>{attackPC(r,target.i);});return true;
  }
  function spellReady(i,name){const m=roster[i],route=binding.spells[name].level?'slot':'cantrip';
    return m.sourceInventory.some(g=>g.resource===name&&g.families?.includes(route)&&m.io.enumerate({actorId:m.id,claim:{spell:name,route,grantId:g.grantId}},m.io.snapshot()).length);}
  function cast(i,name){const a=day.party[i],family=binding.spells[name].level?'slot':'cantrip',q=a.can(name,0,{adventureFamily:family});
    if(!q)return null;need(q[0]===family,'foreign spell family');a.pay(name,q);return q[1];}
  function view(i){discover();const a=day.party[i],x=pc[i];
    const foes=rows.filter(r=>sight(i,r)).map(r=>({id:r.id,name:r.e.m.name,point:[...r.point],distance:distance(pcPoint(i),r.point)}));
    const known=new Set(arrivalsSeen.get(ids[i]).keys());
    // Current direct sight is sufficient even before the next event records
    // that observation; the projection itself does not mutate history.
    if(aware(i))for(let j=0;j<4;j++)if(pc[j]===100&&companionVisible(i,j))known.add(ids[j]);
    const localPhase=ids.every(id=>known.has(id))?'retreat':'entry';
    const companions=ids.map((id,j)=>{
      const visible=companionVisible(i,j),base={id,visible,arrivalKnown:known.has(id)};
      return visible?{...base,point:pc[j],physicalPoint:pcPoint(j),down:!day.party[j].dead&&day.party[j].hp===0,dead:!!day.party[j].dead,
        distance:distance(pcPoint(j),pcPoint(i)),illumination:illumination(pcPoint(j),pcHeight(j)).kind}:base;
    });
    return freeze({light:lightUntil()>clock(),illumination:illumination(pcPoint(i),pcHeight(i)),lightingScope:'Daylight approach and source-lit western Rift Hall; bridge/night extensions require separate binding',
      at:clock(),id:ids[i],point:x,physicalPoint:pcPoint(i),phase:localPhase,knownArrivals:[...known],
      order:{...orders[ids[i]],goal:orders[ids[i]].goal??(localPhase==='retreat'?'withdraw':'enter')},
      own:{able:able(a),hp:a.hp,prone:!!a.prone,bonus:a.bonus,speed:a.p.speed,cunning:a.p.cls==='Rogue'&&a.p.level>=2},
      door:{blocked:x>=75&&!door.open,distance:doorDistance(i)},foes,allies:companions,
      spells:Object.keys(binding.spells).filter(n=>n!=='Light'&&spellReady(i,n)),weapons:gear.weapons(ids[i],x,zone(x))});
  }
  function pcAttack(i,name,target){
    if(!['Shortbow','Rapier'].includes(name)&&!binding.spells[name])return false;
    let r=byId.get(target);if(!r||!sight(i,r))return false;
    const a=day.party[i],p=a.p,d=day.rd[i],range=distance(pcPoint(i),r.point),weapon=['Shortbow','Rapier'].includes(name);
    const max=name==='Shortbow'?320:name==='Rapier'?5:binding.spells[name]?.range;
    if(range>max)return false;
    const doorway=portal(pcPoint(i),r.point,pcHeight(i),npcHeight(r),5,npcWidth(r));
    if(doorway.visibility==='partial'&&!['Magic Missile','Sacred Flame'].includes(name)){missing('Partial doorway cover degree for an attack roll is unbound');record({action:'unresolved-door-cover',actorId:ids[i],target,spell:name,doorway});return false;}
    const bonus=weapon?p.stat[1]+p.pb:p.prime+p.pb;
    let rank=0;
    if(weapon){const q=gear.equip(ids[i],name,pc[i],zone(pc[i]),!frame.interaction);if(!q)return false;
      if(q.interaction)frame.interaction=true;q.apply();if(q.effects.length)record(q.detail,q.effects);
      if(name==='Shortbow'&&!gear.arrow(ids[i]))return false;
    }else{rank=cast(i,name);if(rank===null){record({action:'payment-refused',id:ids[i],name});return false;}}
    actorMain(i,name,ref(name),()=>{
      const bodies=bodyCover(pcPoint(i),r.point,[ids[i],r.id],pcHeight(i),npcHeight(r)),cover=Math.max(r.zone.startsWith('archers')?5:r.zone==='east'?2:0,bodies.bonus);
      const nearEnemy=rows.some(r=>r.e.hp>0&&!r.zone.startsWith('archers')&&npcSees(r,i)&&distance(r.point,pcPoint(i))<=5);
      const edge=a.prone||name!=='Rapier'&&nearEnemy||name==='Shortbow'&&range>80?-1:0;
      if(name==='Magic Missile'){const darts=Array.from({length:rank+2},()=>d.die(4)+1);damage(r,darts.reduce((n,x)=>n+x,0));return {target,range,rank,darts};}
      const q=name==='Sacred Flame'?{faces:[day.r.die(20)]}:roll(d,bonus,r.e.m.ac+cover,edge);
      if(name==='Sacred Flame')Object.assign(q,{hit:q.faces[0]+r.e.m.save[1]<p.dc,critical:false,dc:p.dc,coverIgnored:cover});
      const sneak=weapon&&q.hit&&edge>=0&&day.party.some((ally,j)=>j!==i&&able(ally)&&distance(pcPoint(j),r.point)<=5&&!r.zone.startsWith('archers'));
      const raw=q.hit?d.sum(q.critical?2:1,name==='Eldritch Blast'?10:name==='Shortbow'?6:8)+(weapon?p.stat[1]:0)+(sneak?d.sum(q.critical?4:2,6):0):0;
      if(q.hit){damage(r,raw);if(name==='Ray of Frost')r.slowedBy=i;}
      return {target,range,rank,cover,bodyCover:bodies,...q,sneak,raw};
    });
    if(r.role==='sentry'&&r.e.hp>0)r.attacked=true; // shout on this guard's actual next turn
    return true;
  }
  function pcTurn(_,i){
    const a=day.party[i];if(!able(a))return true;
    const v=view(i),choice=chooseMountainAction(v);record({action:'pc-decision',id:ids[i],view:v,choice});
    if(choice.kind==='wait')return true;
    let budget=a.p.speed;
    if(a.prone&&a.p.speed>0){budget-=Math.floor(a.p.speed/2);a.prone=false;record({action:'stand',id:ids[i],spent:Math.floor(a.p.speed/2),sourceRef:ref('Prone')});}
    if(choice.bonus?.name==='Healing Word'){
      const j=ids.indexOf(choice.bonus.target);
      if(j>=0&&!day.party[j].dead&&distance(pcPoint(j),pcPoint(i))<=60&&v.allies[j].visible&&a.bonus){
        const rank=cast(i,'Healing Word');if(rank!==null){a.bonus=false;heal(j,day.rd[i].sum(2*rank,4)+a.p.prime);}
      }
    }else if(choice.bonus?.name==='Cunning Action: Dash'&&a.p.cls==='Rogue'&&a.bonus){a.bonus=false;budget+=a.p.speed;
      record({action:'Cunning Action: Dash',id:ids[i],bonus:1,sourceRef:ref('Cunning Action')});}
    if(choice.main==='Dash')actorMain(i,'Dash',ref('Dash'),()=>{budget+=a.p.speed;return {movement:a.p.speed};});
    else if(choice.main==='Dodge')actorMain(i,'Dodge',ref('Dodge'),()=>{a.mountainDodging=able(a)&&a.p.speed>0;return {benefits:a.mountainDodging,until:'next actual owner turn or loss of eligibility'};});
    else if(['force-door','unbar'].includes(choice.main))actorMain(i,choice.main,ref('door'),()=>{
      if(doorDistance(i)>5)return {passed:false,reason:'not at the door'};
      const face=choice.main==='unbar'?null:day.rd[i].die(20),modifier=a.p.stat[0],passed=face===null||face+modifier>=20;
      if(passed){door.open=true;door.barred=false;door.changedBy=ids[i];frame.interaction=true;}
      return {face,modifier,dc:face===null?null:20,passed,ability:'Strength, no Athletics proficiency',freeInteraction:passed?'open door':null};
    });
    // Attack before moving uses the frozen observed target/range. A missed or
    // unpaid spell never resolves damage; movement is still independently legal.
    else if(choice.target)pcAttack(i,choice.main,choice.target);
    if(gaps.size)return true;
    if(able(a))movePC(i,choice.goal,budget);
    if(reached.size===4&&phase==='entry'){phase='retreat';retreatAt=frame.now;record({action:'all-four-reached',ids:[...ids],sourceRef:REF});}
    return true;
  }
  function trackLife(now){
    for(const [i,id] of ids.entries()){
      const a=day.party[i];if(a.hp>0||a.dead){recoveries.delete(id);continue;}
      if(a.stable){a.successes=0;a.failures=0;if(!recoveries.has(id)){const hours=day.rd[i].die(4);recoveries.set(id,now+hours*3600);record({action:'stable-recovery-scheduled',id,hours,due:now+hours*3600,sourceRef:ref('life')});}}
    }
  }
  const adapter={id:'mountain-source',edition,sourceRef:ref('sentries'),testRefs:TEST,observes:[],propose:()=>[]};
  return Object.freeze({actors:rows.map(r=>r.actor),adapters:[adapter],
    open(id,z,now,positions){
      need(!started&&id==='front-door'&&z==='outside'&&sourceStatus(),'unbound/unverified Mountain Door entry');started=true;
      need(ids.every(id=>positions.find(p=>p.id===id)?.at==='outside'),'party must start at the actual exterior');
      return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),sightRef:ref('archers'),canSeeAttacker:()=>true,certify:()=>true},
        foes:rows.map(r=>r.e),options:{rounds:80,reach:30},partyPosition:(id,ps)=>ps.find(p=>p.id===id)?.at===zone(pc[ids.indexOf(id)]),
        dispatch:{sceneInitiative:true,onTurn:pcTurn,enemyAction:npcTurn,finished(){
          if(gaps.size){stopReason='implementation-gap';return true;}
          if(departed.size===4&&ids.every((id,i)=>zone(pc[i])==='outside'&&!day.party[i].dead)){finished=true;stopReason='all-four-withdrew';return true;}
          if(!day.party.some(able)&&day.party.every(a=>a.dead||a.stable)){finished=true;stopReason='party-no-longer-active';return true;}return false;},sceneSafe:()=>departed.size===4},
        before(boundary,at,positions){lastRound=Math.max(lastRound,boundary.round);frame={boundary,now:at,events:[],main:false,interaction:false,before:day.party.map(health)};
          projected=structuredClone(positions);observeArrivals(at);
          for(let i=0;i<4;i++)if(!able(day.party[i])||day.party[i].p.speed<=0)endDodge(i,!able(day.party[i])?'incapacitated':'speed-zero');
          if(boundary.kind==='turn'&&boundary.index<4){for(const r of rows)if(r.slowedBy===boundary.index)r.slowedBy=null;
            endDodge(boundary.index,'next-owner-turn');}
        },after(){
          for(const [i,b] of frame.before.entries()){const a=day.party[i];if(b.hp===0&&frame.boundary.index===i&&JSON.stringify(b)!==JSON.stringify(health(a)))record({action:'death-save',id:ids[i],before:b,after:health(a),sourceRef:ref('life')});}
          trackLife(frame.now);observeArrivals(frame.now);const events=frame.events;frame=null;projected=null;return events;
        }};
    },
    read:id=>view(ids.indexOf(id)),point:id=>pc[ids.indexOf(id)],positions:()=>ids.map((id,i)=>({id,point:pcPoint(i),routeCoordinate:pc[i],zone:zone(pc[i])})),
    // Referee-only references support boundary tests; never reach player views.
    rows,door,ropes,history,
    recover(now){for(const [id,due] of recoveries)if(due<=now){const a=day.party[ids.indexOf(id)];if(a.hp===0&&a.stable&&!a.dead){healAmount(a,1);a.successes=0;a.failures=0;}recoveries.delete(id);}observeArrivals(now);},
    recoveryDue:()=>Math.min(Infinity,...recoveries.values()),
    status(){return {started,finished,stopReason,lastRound,phase,retreatAt,entryClock,alarm:structuredClone(alarm),relay:structuredClone(relay),eastReceipts:Object.fromEntries(eastReceipts),door:{...door},ropes:[...ropes],
      crossed:Object.fromEntries(crossed),reached:Object.fromEntries(reached),departed:Object.fromEntries(departed),material:[...gaps.values()],
      observedArrivals:Object.fromEntries(ids.map(id=>[id,[...arrivalsSeen.get(id).values()].map(p=>structuredClone(p))])),
      npcs:rows.map(r=>({id:r.id,role:r.role,zone:r.zone,point:[...r.point],hp:r.e.hp,progress:r.progress,heldWeapon:r.weapon,ammunition:{...r.ammo},sourceRef:r.e.m.sourceRef}))};}
  });
}
