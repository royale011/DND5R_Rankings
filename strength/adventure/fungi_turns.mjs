// B6 authority. Uses the already-enrolled Day, Actor IO and initiative slots.
// Feet are an authored flat play surface, not coordinates read off a map.
import {readFileSync} from 'node:fs';
import {attackRoll,healAmount} from './native-battle.mjs';

const binding=JSON.parse(readFileSync(new URL('./fungi-binding.json',import.meta.url)));
export const ref=k=>binding.refs[k].ref;
export const picks=binding.picks;
export const selected=pick=>structuredClone(binding.qualified[pick]);
export const loanItem=name=>structuredClone(binding.gear[name]);
export const TEST=['tests/adventure_fungi.mjs'];
export const REF='project:1B-escorted-threshold-B6-v1';
export const obs=(subject,field,value)=>({kind:'observed',subject,field,value});
export const need=(x,m)=>{if(!x)throw Error(m);return x;};
export const able=a=>!a.dead&&a.hp>0&&!a.incapacitated&&!a.special.incapacitated;
const startPoints=[[0,-10],[5,-5],[0,10],[0,0]];
const gap=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const step=(from,to,d)=>{const r=gap(from,to);return r<=d?to:from.map((x,i)=>x+(to[i]-x)*d/r);};
const near=(a,b,feet=5)=>gap(a,b)<=feet+1e-8;
const B6='b6', VENT='vent', ROOM='b6-source', CLEAR='shatter-fire-crystal';
const health=a=>({hp:a.hp,temp:a.temp,stable:a.stable,successes:a.successes,failures:a.failures,dead:a.dead,prone:!!a.prone});
const part=(type,rolled,magical=false)=>({type,rolled,magical});

export function transfer(from,to,id,positions){
  const loads=positions.filter(p=>p.id===id||p.holder===id).map(p=>({id:p.id,units:p.kind==='item'?0:1}));
  return {kind:'transfer',mode:'movement',from,to,edgeId:`${from}>${to}`,ids:[id],capacity:loads.reduce((n,p)=>n+p.units,0),loads};
}

function defense(m){
  const a=m.actor, proof=binding.qualified[picks[a.p.level]?.[a.sccIndex]];
  need(proof?.profileRef===m.selection&&proof.modifiers.length===0&&!a.p.gear.size&&!a.p.publication&&
    !a.barrierPool&&!a.prayer&&!a.rageOn&&!a.con,
    `unbound 1B PC damage defense or effect for ${m.id}`);
  return proof;
}

function pcInjury(m,dice,parts,critical){
  const a=m.actor,before=health(a),proof=defense(m);
  const applied=parts.map(p=>{
    need(proof.types.includes(p.type),'unbound 1B PC damage typing');
    return {...p,applied:p.rolled};
  });
  const amount=applied.reduce((s,p)=>s+p.applied,0);
  if(amount>0&&!a.dead){
    if(a.hp>0){
      // Native hit already subtracts THP before testing positive-HP overflow.
      a.hit(amount,dice);
    }else{
      // Native hit returns early at 0 HP. Following the relocation reading of
      // XPHB, THP buffers HP loss, not Damage at 0 Hit Points. Use actual typed
      // damage (pre-THP) for the failure(s) and the max-HP death threshold.
      a.temp-=Math.min(a.temp,amount);
      if(a.stable){a.stable=false;a.successes=0;a.failures=0;}
      a.failures+=critical?2:1;
      a.dead=amount>=a.p.hp||a.failures>=3;
    }
  }
  if(a.hp<=0)a.prone=true;
  return {id:m.id,parts:applied,amount,critical,before,after:health(a),hpBefore:before.hp,hpAfter:a.hp,dead:a.dead,
    authority:{profileRef:proof.profileRef,originRefs:proof.originRefs,modifiers:proof.modifiers,
      ruleRefs:['hit points','temporary hp','death save','unconscious','prone'].map(ref)}};
}

export function fungiRegistry(day,roster,{edition,ventFeet,poison,stock,policy,onClear,sourceStatus}){
  const ids=roster.map(m=>m.id),operator=ids[3],vent=[ventFeet,0],work=[ventFeet-5,0];
  const pc=startPoints.map(p=>[...p]), fume=day.lv===1?2:3;
  for(const m of roster)m.actor.prone=!!m.actor.prone;
  let frame=null,started=false,openedAt=null,lastRound=0,verifiedFinish=false;
  const adapter=(id,sourceRef,observes)=>Object.freeze({id,edition,sourceRef,testRefs:TEST,observes,propose:()=>[]});
  const adapters=[adapter(ROOM,ref('B6'),['approach','air','light','obstruction','presence']),
    adapter(CLEAR,ref('crystal'),['obstruction','air','light','crystal']),
    ...['Fume Drake','Fire Snake'].map(n=>adapter(n,ref(n),[]))];
  const world=(effects,detail,adapterId=ROOM)=>({adapterId,effects,detail});
  const entries=[...Array.from({length:fume},(_,i)=>['Fume Drake',`drake-${i+1}`,[15+i*5,[-10,5,15][i]],false]),
    ['Fire Snake','fire-snake',vent,true],
    ...(day.lv===2?[['Fume Drake','drake-4',[15,-10],true],['Fume Drake','drake-5',[20,10],true]]:[])];
  const rows=entries.map(([name,id,xy,dormant])=>{
    const m=binding.monsters[name],e={m,hp:m.hp,lr:0,stopped:0,sealed:false,sight:true,reactions:0,dormant};
    const r={id,name,xy:[...xy],e,charged:true,lastTurn:0,speedUntil:null};
    const io={enumerate:()=>[],commit:()=>false,snapshot(){
      const state={id,hp:e.hp,dead:!e.dormant&&e.hp<=0,active:!e.dormant,sourceRef:m.sourceRef,
        initiative:e.order??null,position:e.dormant?null:r.xy,breathReady:name==='Fume Drake'?r.charged:null,speed:e.m.speed-(r.speedUntil===null?0:10)};
      return {version:JSON.stringify(state),state};
    }};
    r.actor=Object.freeze({id,role:'npc',identity:name,zone:B6,io});return r;
  });
  const foeBy=new Map(rows.map(r=>[r.e,r]));
  const active=()=>rows.filter(r=>!r.e.dormant&&r.e.hp>0);
  const fromPC=i=>({id:ids[i],i,xy:pc[i]});
  const victims=()=>[...day.party.flatMap((a,i)=>a.dead?[]:[fromPC(i)]),...active()];
  const position=id=>frame.positions.find(p=>p.id===id);
  const closeHostiles=(point,range=5)=>active().some(r=>near(r.xy,point,range));
  function note(detail,adapterId=ROOM){frame.events.push(world([],detail,adapterId));}
  function save(t,ability,dc){
    const modifier=t.e?t.e.m.save[ability]:day.party[t.i].p.save[ability];
    const a=t.e?null:day.party[t.i];
    const automaticFailure=!!a&&a.hp<=0&&(ability===0||ability===1);
    const face=automaticFailure?null:day.r.die(20);
    return {ability,dc,modifier,face,passed:face!==null&&face+modifier>=dc,
      ...(automaticFailure&&{automaticFailure,ruleRef:ref('unconscious')})};
  }
  function injury(t,parts,{critical=false}={}){
    return t.e?enemyDamage(t,parts):pcInjury(roster[t.i],day.rd[t.i],parts,critical);
  }
  function enemyDamage(r,parts){
    const {e}=r, hp=e.hp;
    need(!e.dormant,'cannot select an unhatched monster');
    const applied=parts.map(p=>{
      const rule=e.m.immune.includes(p.type)?'immune':
        e.m.resist.includes('mundane')&&!p.magical&&['piercing','bludgeoning','slashing'].includes(p.type)?'resistant':
        e.m.vulnerable.includes(p.type)?'vulnerable':null;
      return {...p,rule,applied:rule==='immune'?0:rule==='resistant'?Math.floor(p.rolled/2):rule==='vulnerable'?2*p.rolled:p.rolled};
    });
    const amount=applied.reduce((s,p)=>s+p.applied,0);
    e.hp=Math.max(0,hp-amount);
    if(hp>0&&e.hp===0&&r.name==='Fume Drake'){
      const targets=victims().filter(t=>near(t.xy,r.xy));
      const raw=targets.length?day.r.die(8):null;
      const results=targets.map(t=>{const roll=save(t,2,11);
        return {...injury(t,[part('poison',roll.passed?0:raw)]),save:roll};});
      note({action:'Death Burst',sourceRef:ref(r.name),actorId:r.id,point:r.xy,range:5,raw,targets:results},r.name);
    }
    return {id:r.id,parts:applied,amount,hpBefore:hp,hpAfter:e.hp};
  }
  function own(index,id,action,path,effect,observations=[]){
    need(frame.boundary.kind==='turn'&&frame.boundary.index===index&&!frame.paid,'unbound or spent 1B own main');
    frame.paid=true;
    const detail=effect();
    frame.events.push({adapterId:action==='Shatter Fire Crystal'?CLEAR:rows[index-16]?.name??ROOM,actorId:id,
      payment:{paid:true,claim:action,path,timing:'native-own-turn',cost:{main:1}},effects:observations,detail:{action,sourceRef:path,...detail}});
  }
  function enemyMove(r,t,distance){
    const limit=r.e.m.speed-(r.speedUntil===null?0:10),old=r.xy;
    const want=Math.min(limit,Math.max(0,gap(old,t.xy)-distance));
    if(want<=0||victims().some(p=>p.i!==undefined&&near(old,p.xy)))return;
    r.xy=step(old,t.xy,want);
    note({action:'movement',actorId:r.id,from:old,to:r.xy,feet:want,limit});
  }
  function cone(apex,aim,point){
    const d=gap(apex,aim);if(d===0)return false;
    const ux=(aim[0]-apex[0])/d,uy=(aim[1]-apex[1])/d;
    const x=point[0]-apex[0],y=point[1]-apex[1],long=x*ux+y*uy;
    return long>0&&long<=15+1e-8&&Math.abs(x*uy-y*ux)<=long/2+1e-8;
  }
  function enemyTurn(_,e,round){
    const r=foeBy.get(e),index=16+rows.indexOf(r);
    need(!e.dormant&&frame.boundary.index===index&&r.lastTurn<round,'wrong B6 NPC initiative');
    r.lastTurn=round;
    if(e.hp<=0)return true;
    need(!e.stopped&&!e.sealed,'unbound B6 NPC condition');
    const targets=day.party.flatMap((a,i)=>able(a)?[fromPC(i)]:[]).sort((a,b)=>gap(a.xy,r.xy)-gap(b.xy,r.xy));
    if(!targets.length)return true;
    const drake=r.name==='Fume Drake',t=targets[0];
    if(drake&&!r.charged){
      const face=day.r.die(6);r.charged=face>=r.e.m.recharge;
      note({action:'Recharge',actorId:r.id,face,charged:r.charged},r.name);
    }
    enemyMove(r,t,drake&&r.charged?10:5);
    if(drake&&r.charged&&cone(r.xy,t.xy,t.xy)){
      own(index,r.id,'Scalding Breath',ref(r.name),()=>{
        r.charged=false;
        const raw=day.r.die(8);
        const results=victims().filter(p=>p.id!==r.id&&cone(r.xy,t.xy,p.xy)).map(p=>{
          const roll=save(p,1,11);
          return {...injury(p,[part('fire',roll.passed?Math.floor(raw/2):raw)]),save:roll};
        });
        return {point:r.xy,aim:t.xy,length:15,raw,targets:results};
      });
    }else if(near(r.xy,t.xy)){
      own(index,r.id,drake?'Bite':'Multiattack',ref(r.name),()=>{
        const attacks=[];
        for(const [label,type] of drake?[['Bite','fire']]:[['Bite','piercing'],['Tail','bludgeoning']]){
          if(day.party[t.i].dead)break;
          const a=day.party[t.i],face=day.r.die(20),bonus=drake?4:3,ac=a.p.ac;
          const edge=a.hp<=0||a.prone?1:0,second=edge?day.r.die(20):null;
          const final=edge?Math.max(face,second):face;
          const hit=final===20||final!==1&&final+bonus>=ac,crit=hit&&(final===20||a.hp<=0),n=crit?2:1;
          const damage=hit?[part(type,day.r.sum(n,4)+(drake?2:1)),...(drake?[]:[part('fire',day.r.sum(n,6))])]:[];
          attacks.push({label,face:final,rolls:second===null?[face]:[face,second],edge,bonus,ac,hit,crit,...injury(t,damage,{critical:crit})});
        }
        return {attacks,reach:gap(r.xy,t.xy)};
      });
    }
    return true;
  }
  function cast(i,name,rank){
    const {actor:a}=roster[i];
    const family=rank?'slot':'cantrip',q=a.can(name,rank,{adventureFamily:family});
    if(!q||q[0]!==family)return null;
    need(a.pay(name,q),'unpaid spell effect');
    return q[1];
  }
  function fight(i){
    const a=day.party[i],d=day.rd[i],p=a.p;
    const t=active().sort((x,y)=>gap(pc[i],x.xy)-gap(pc[i],y.xy))[0];
    if(i===1){
      const patient=day.party.findIndex((b,j)=>!b.dead&&b.hp<=0&&near(pc[i],pc[j],60));
      if(patient>=0&&a.bonus){
        const rank=cast(i,'Healing Word',1);
        if(rank){
          const points=d.sum(2*rank,4)+p.prime;
          const target=day.party[patient],before=health(target),healed=healAmount(target,points);
          note({action:'Healing Word',actorId:ids[i],channel:'bonus',rank,points,healed,before,after:health(target),target:ids[patient],sourceRef:ref('Healing Word')});
        }
      }
    }
    if(!t)return;
    const range=gap(pc[i],t.xy),rangedEdge=a.prone||poison.has(ids[i])||closeHostiles(pc[i])?-1:0;
    if(i===3){
      const melee=range<=5+1e-8,name=melee?'Rapier':'Shortbow';
      if(range>(melee?5+1e-8:80)||position(name)?.holder!==ids[i]||!melee&&(stock.arrows===0||position('Arrows (20)')?.holder!==ids[i]))return;
      own(i,ids[i],name,ref(name),()=>{
        if(!melee)stock.arrows--;
        const edge=melee?(a.prone||poison.has(ids[i])?-1:0):rangedEdge;
        const h=attackRoll(d,p.stat[1]+p.pb,t.e.m.ac,edge,20,a,t.e);
        const sneak=h&&edge>=0&&day.party.some((b,j)=>j!==i&&able(b)&&near(pc[j],t.xy));
        const damage=h?enemyDamage(t,[part('piercing',d.sum(h,melee?8:6)+p.stat[1]+(sneak?d.sum(h,6):0))]):null;
        if(h&&melee&&t.name==='Fire Snake')note({action:'Heated Body',actorId:t.id,sourceRef:ref(t.name),
          ...injury(fromPC(i),[part('fire',day.r.die(6))])},t.name);
        return {target:t.id,range,hit:!!h,critical:h===2,sneak:!!sneak,edge,damage,...(!melee&&{arrowsLeft:stock.arrows})};
      });
      return;
    }
    if(i===0&&range<=120&&t.e.hp>=5){
      const rank=cast(i,'Magic Missile',1);
      if(rank){own(i,ids[i],'Magic Missile',ref('Magic Missile'),()=>{
        const darts=Array.from({length:rank+2},()=>d.die(4)+1);
        return {target:t.id,range,rank,darts,damage:enemyDamage(t,[part('force',darts.reduce((n,x)=>n+x,0),true)])};
      });return;}
    }
    const name=['Ray of Frost','Sacred Flame','Eldritch Blast'][i],type=['cold','radiant','force'][i];
    if(range>(i===2?120:60)||cast(i,name,0)===null)return;
    own(i,ids[i],name,ref(name),()=>{
      const roll=i===1?save(t,1,p.dc):null;
      const h=roll?Number(!roll.passed):attackRoll(d,p.prime+p.pb,t.e.m.ac,rangedEdge,20,a,t.e);
      if(h&&i===0)t.speedUntil=i;
      return {target:t.id,range,edge:roll?null:rangedEdge,save:roll,hit:!!h,critical:h===2,
        damage:h?enemyDamage(t,[part(type,d.sum(h,i===2?10:8),true)]):null};
    });
  }
  function pcTurn(_,i,round,foes,join){
    const id=ids[i],a=day.party[i];
    if(frame.down&&a.hp>0){
      note({action:'native-death-save',sourceRef:ref('death save'),actorId:id,before:frame.down,after:health(a)});
      frame.down=null;
    }
    if(!able(a))return true;
    let movement=a.p.speed;
    // Regaining HP (including a natural 20) ends Unconscious, not Prone.
    // This fixed native tactic stands at the start of an able own turn.
    if(a.prone&&movement>0){
      const spent=Math.floor(movement/2);a.prone=false;movement-=spent;
      note({action:'Stand Up',actorId:id,sourceRef:ref('prone'),movementSpent:spent,speed:a.p.speed,remainingMovement:movement});
    }
    const pending=openedAt===null&&id===operator&&(policy==='rush'||!active().length);
    if(pending){
      const old=pc[i],limit=movement,next=step(old,work,limit);
      const inPath=active().some(r=>Math.abs(r.xy[1])<=5&&r.xy[0]>=old[0]-5&&r.xy[0]<=next[0]+5);
      if(!closeHostiles(old)&&!inPath&&gap(old,next)>0){
        pc[i]=next;
        const arrived=near(next,vent)&&near(next,work,0);
        frame.events.push(world(arrived?[transfer(B6,VENT,id,frame.positions),obs('vent','approach','safe')]:[],
          {action:'approach',actorId:id,from:old,to:next,feet:gap(old,next),speed:a.p.speed,movementAvailable:limit,arrived}));
      }
      const reach=gap(pc[i],vent),tool=position('crowbar');
      if(reach>5+1e-8||tool?.holder!==id){
        note({action:'crystal-refused',actorId:id,reach,blocked:inPath||closeHostiles(old),reason:reach>5+1e-8?'out-of-reach':'tool-not-held'});
      }else{
        own(i,id,'Shatter Fire Crystal',ref('crystal'),()=>{
          const spawned=rows.filter(r=>r.e.dormant);
          for(const r of spawned)r.e.dormant=false;
          const hatchOrder=join();
          openedAt=frame.now;onClear(frame.now);
          return {tool:'crowbar',reach,weaponOrTool:ref('crowbar'),actionRule:ref('utilize'),
            point:pc[i],crystal:vent,initiative:hatchOrder,
            hatched:spawned.map(r=>({id:r.id,initiative:r.e.order,sourceRef:r.e.m.sourceRef}))};
        },[obs('vent','obstruction','cleared'),obs('vent','crystal','shattered'),obs('cave','air','clear'),obs('b6','light','bright-sunlight')]);
        return true;
      }
    }
    fight(i);return true;
  }
  function open(id,zone,now,positions){
    need(id==='seagrow-b6'&&zone===B6&&!started&&ids.every(i=>positions.some(p=>p.id===i&&p.at===B6)),
      'B6 needs one assembled source approach');
    need(sourceStatus(),'unseen or uncertified B6 source');
    for(const m of roster){defense(m);if(m.actor.hp<=0)m.actor.prone=true;}
    started=true;
    const arena={sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),
      sightRef:ref('B6'),canSeeAttacker:({attacker,defenderId})=>foeBy.has(attacker)&&ids.includes(defenderId),
      certify:({positions:p})=>rows.every(r=>p.some(q=>q.id===r.id&&q.at===B6))};
    return {arena,foes:rows.map(r=>r.e),options:{rounds:24,reach:30},
      partyPosition:(id,p)=>p.find(x=>x.id===id)?.at===(near(pc[ids.indexOf(id)],work,0)?VENT:B6),
      dispatch:{sceneInitiative:true,onTurn:pcTurn,enemyAction:enemyTurn,
        finished:()=>{
          const unsettled=day.party.some(a=>a.hp<=0&&!a.stable&&!a.dead);
          if(unsettled)return false;
          if(!day.party.some(able)||!active().length&&(openedAt!==null||!able(day.party[3]))){
            verifiedFinish=true;return true;
          }
          return false;
        }},
      before(boundary,now,positions){
        frame={boundary,now,positions,events:[],paid:false,down:null};
        if(boundary.kind==='encounter')frame.events.push(world([obs('vent','obstruction','intact'),
          obs('cave','air','smoky'),obs('b6','light','smoky-orange')],{initial:active().map(r=>r.id)}));
        if(boundary.kind==='turn'){
          lastRound=boundary.round;
          const a=day.party[boundary.index];
          if(a&&a.hp<=0)a.prone=true;
          if(a&&a.hp<=0&&!a.dead&&!a.stable)frame.down=health(a);
          if(boundary.index===3&&day.party[3].hp<=0&&openedAt===null)
            note({action:'operator-down-at-turn-start',actorId:operator,round:boundary.round,reach:gap(pc[3],vent)});
          if(boundary.index<ids.length)for(const r of rows)if(r.speedUntil===boundary.index)r.speedUntil=null;
        }
      },after(){
        if(frame.down){
          const i=frame.boundary.index,a=day.party[i];
          if(a.stable){a.successes=0;a.failures=0;}
          const after=health(a);
          if(JSON.stringify(frame.down)!==JSON.stringify(after))note({action:'native-death-save',sourceRef:ref('death save'),
            actorId:ids[i],before:frame.down,after});
        }
        const events=frame.events;frame=null;return events;
      }};
  }
  return Object.freeze({actors:rows.map(r=>r.actor),adapters,open,started:()=>started,
    returnToEntrance(id){
      const i=ids.indexOf(id);
      need(i>=0&&verifiedFinish&&!active().length&&near(pc[i],work,0),'unbound completed vent return');
      pc[i]=[0,0];
    },
    read:id=>({light:openedAt===null?'smoky-orange':'bright-sunlight',crystal:openedAt===null?'intact':'shattered',
      ventDistance:gap(pc[ids.indexOf(id)],vent),point:[...pc[ids.indexOf(id)]],foes:active().map(r=>({id:r.id,name:r.name,point:[...r.xy]}))}),
    exitFeet:id=>Math.ceil(gap(pc[ids.indexOf(id)],[0,0])),
    state:()=>({started,openedAt,rounds:lastRound,verifiedFinish,active:active().map(r=>r.id),npcs:rows.map(r=>r.actor.io.snapshot().state)})});
}
