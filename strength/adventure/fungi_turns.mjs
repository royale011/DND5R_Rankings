// B6 authority. Uses the already-enrolled Day, Actor IO and initiative slots.
// Feet are an authored flat play surface, not coordinates read off a map.
import {readFileSync} from 'node:fs';
import {bindCommands} from './command_effects.mjs';
import {attackRoll,healAmount} from './native-battle.mjs';
import {chooseFungiAction,fungiCandidates,moveOffer,movementCost} from './fungi_policy.mjs';

const binding=JSON.parse(readFileSync(new URL('./fungi-binding.json',import.meta.url)));
export const ref=k=>binding.refs[k]?.ref??binding.projectRefs[k];
export const picks=binding.picks;
export const selected=pick=>structuredClone(binding.qualified[pick]);
export const loanItem=name=>structuredClone(binding.gear[name]);
export const TEST=['tests/adventure_fungi.mjs','tests/adventure_fungi_gift.mjs','tests/adventure_command.mjs'];
export const REF='project:1B-escorted-threshold-B6-v1';
export const obs=(subject,field,value)=>({kind:'observed',subject,field,value});
export const need=(x,m)=>{if(!x)throw Error(m);return x;};
export const able=a=>!a.dead&&a.hp>0&&!a.incapacitated&&!a.special.incapacitated;
const startPoints=[[0,-10],[5,-5],[0,10],[0,0]];
const gap=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const step=(a,b,d)=>{const r=gap(a,b);return r<=d?b:a.map((x,i)=>x+(b[i]-x)*d/r);};
const near=(a,b,feet=5)=>gap(a,b)<=feet+1e-8;
const B6='b6', VENT='vent', ROOM='b6-source', CLEAR='shatter-fire-crystal', WORK='work-vent-blockage';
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

export function fungiRegistry(day,roster,{edition,ventFeet,poison,stock,pursuit,policy,command,equipment,onClear,sourceStatus,blockage}){
  const ids=roster.map(m=>m.id),vent=[ventFeet,0],project=blockage==='project';
  const pc=startPoints.map(p=>[...p]), fume=day.lv===1?2:3;
  for(const m of roster)m.actor.prone=!!m.actor.prone;
  let frame=null,projected=null,started=false,openedAt=null,lastRound=0,verifiedFinish=false,workDone=0;
  const workName='Work Vent Blockage',clearName='Shatter Fire Crystal';
  const atVent=new Set(),candidateGaps=new Set(),fixtureNotes=[];
  const adapter=(id,sourceRef,observes)=>Object.freeze({id,edition,sourceRef,testRefs:TEST,observes,propose:()=>[]});
  const adapters=[adapter(ROOM,ref('B6'),['approach','air','light','obstruction','presence']),
    adapter(CLEAR,ref('crystal'),['obstruction','air','light','crystal']),
    ...(project?[adapter(WORK,ref('two-action-blockage'),['work','obstruction','air','light','crystal'])]:[]),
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
  const commands=bindCommands({source:binding.commandSource,roster,targets:rows,frame:()=>frame,
    visible:(i,t)=>near(pc[i],t.xy,60),save,ownMain:own});
  const foeBy=new Map(rows.map(r=>[r.e,r]));
  const active=()=>rows.filter(r=>!r.e.dormant&&r.e.hp>0);
  const fromPC=i=>({id:ids[i],i,xy:pc[i]});
  const victims=()=>[...day.party.flatMap((a,i)=>a.dead?[]:[fromPC(i)]),...active()];
  const position=id=>projected?.find(p=>p.id===id);
  // A prospective view of this one native step's ordered effects, rebuilt
  // from Session positions at every boundary. Session remains the sole
  // persistent custody ledger and validates/commits these same effects.
  function stage(effects){
    for(const e of effects){
      if(e.kind==='custody'){const p=position(e.entityId);need(p&&p.holder===e.fromHolder&&p.at===e.at,'native custody precondition');
        if(e.toHolder!==null)need(position(e.toHolder)?.at===e.at,'native custody reach zone');
        Object.assign(p,{holder:e.toHolder,zone:e.toHolder===null?e.at:null});
      }else if(e.kind==='transfer'){for(const id of e.ids){const p=position(id);need(p?.holder===null&&p.at===e.from,'native transfer precondition');p.zone=e.to;}}
      for(const p of projected){let root=p;while(root.holder!==null)root=position(root.holder);p.at=root.zone;}
    }
  }
  function emit(effects,detail,adapterId=ROOM){stage(effects);frame.events.push(world(effects,detail,adapterId));}
  function dropHands(i){
    if(!equipment.hands(ids[i]).length)return;
    const q=equipment.drop(ids[i]);emit(q.effects,q.detail);
  }
  const closeHostiles=(point,range=5)=>active().some(r=>near(point,r.xy,range));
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
    if(t.e)return enemyDamage(t,parts);
    const outcome=pcInjury(roster[t.i],day.rd[t.i],parts,critical);
    if(day.party[t.i].hp<=0)dropHands(t.i);
    return outcome;
  }
  function enemyDamage(r,parts){
    const {e}=r, hp=e.hp;
    need(!e.dormant,'cannot select an unhatched monster');
    const applied=parts.map(p=>{
      const rule=e.m.immune.includes(p.type)?'immune':
        e.m.resist.includes('mundane')&&!p.magical&&['piercing','bludgeoning','slashing'].includes(p.type)?'resistant':
        e.m.vulnerable.includes(p.type)?'vulnerable':null;
      return {...p,rule,applied:rule==='immune'?0:rule==='resistant'?Math.floor(p.rolled/2):rule==='vulnerable'?p.rolled*2:p.rolled};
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
    frame.events.push({adapterId:action===clearName?CLEAR:action===workName?WORK:rows[index-16]?.name??ROOM,actorId:id,
      payment:{paid:true,claim:action,path,timing:'native-own-turn',cost:{main:1}},effects:observations,detail:{action,sourceRef:path,...detail}});
  }
  function enemyMove(r,t,distance){
    const limit=r.e.m.speed-(r.speedUntil===null?0:10),old=r.xy;
    const want=Math.min(limit,Math.max(0,gap(old,t.xy)-distance));
    if(want<=0)return;
    const adjacent=victims().filter(p=>p.i!==undefined&&near(old,p.xy));
    // 'hold' reproduces the historical stand-by-the-body policy. The new
    // route distinguishes a creature's space from its ability to react.
    if(adjacent.length&&(pursuit==='hold'||adjacent.some(p=>able(day.party[p.i]))))return;
    let next=step(old,t.xy,want);
    if(adjacent.length){
      // Keep newly opened paths outside other bodies, without treating a
      // downed PC as threatening. Do not model a free pass through their space.
      const others=victims().filter(u=>u.id!==r.id);
      const free=end=>others.every(u=>{
        const dx=end[0]-old[0],dy=end[1]-old[1],d2=dx*dx+dy*dy;
        if(!d2)return false;
        const f=Math.max(0,Math.min(1,((u.xy[0]-old[0])*dx+(u.xy[1]-old[1])*dy)/d2));
        const nearest=[old[0]+f*dx,old[1]+f*dy];
        return gap(u.xy,end)>=5-1e-7&&gap(u.xy,nearest)>=Math.min(5,gap(u.xy,old))-1e-7;
      });
      if(!free(next)){
        const angle=Math.atan2(t.xy[1]-old[1],t.xy[0]-old[0]);
        const paths=[];
        for(let i=-5;i<=5;i++){
          const a=angle+i*Math.PI/12;
          for(const n of [want,limit,limit/2,5])if(n>0&&n<=limit){
            const xy=[old[0]+Math.cos(a)*n,old[1]+Math.sin(a)*n];
            if(free(xy)&&gap(xy,t.xy)<gap(old,t.xy)-1e-7)paths.push(xy);
          }
        }
        if(!paths.length)return;
        next=paths.sort((a,b)=>gap(a,t.xy)-gap(b,t.xy)||gap(a,old)-gap(b,old))[0];
      }
    }
    r.xy=next;
    note({action:'movement',actorId:r.id,from:old,to:r.xy,feet:gap(old,r.xy),limit});
  }
  function cone(apex,aim,point){
    const dx=aim[0]-apex[0],dy=aim[1]-apex[1],n=Math.hypot(dx,dy);
    if(n===0)return false;
    const x=point[0]-apex[0],y=point[1]-apex[1],long=(x*dx+y*dy)/n;
    return long>0&&long<=15+1e-8&&Math.abs(x*dy-y*dx)/n<=long/2+1e-8;
  }
  function enemyTurn(_,e,round){
    const r=foeBy.get(e),index=16+rows.indexOf(r);
    need(!e.dormant&&frame.boundary.index===index&&r.lastTurn<round,'wrong B6 NPC initiative');
    r.lastTurn=round;
    if(e.hp<=0)return true;
    need(!e.stopped&&!e.sealed,'unbound B6 NPC condition');
    const drake=r.name==='Fume Drake';
    if(drake&&!r.charged){
      const face=day.r.die(6);r.charged=face>=r.e.m.recharge;
      note({action:'Recharge',actorId:r.id,face,charged:r.charged},r.name);
    }
    const imposed=commands.nextTurn(r.id);
    if(imposed){
      const held=frame.positions.filter(p=>p.holder===r.id&&p.kind==='item');
      need(!imposed.dropHeld||held.length===0,'Command Drop needs real NPC held-item release binding');
      note({action:'Command turn',actorId:r.id,...imposed,dropped:[],position:[...r.xy]},r.name);
      return true;
    }
    const targets=day.party.flatMap((a,i)=>able(a)?[fromPC(i)]:[]).sort((a,b)=>gap(a.xy,r.xy)-gap(b.xy,r.xy));
    if(!targets.length)return true;
    const t=targets[0];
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
          const final=second===null?face:Math.max(face,second);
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
  const implemented=new Set(['Command','Magic Missile','Ray of Frost','Sacred Flame','Eldritch Blast','Healing Word']);
  const freeze=x=>{if(x&&typeof x==='object'){for(const v of Object.values(x))freeze(v);Object.freeze(x);}return x;};
  function spellOptions(i){
    const m=roster[i],a=m.actor,free=equipment.freeHands(m.id),access=m.access();
    return Object.entries(binding.spells).flatMap(([name,rule])=>{
      const family=rule.level?'slot':'cantrip';
      const grants=[...new Map([
        ...m.sourceInventory.filter(g=>g.resource===name&&g.families?.includes(family)).map(g=>[g.grantId,g]),
        ...(access.grants??[]).filter(g=>g.resource===name&&g.acquisition!=='eligible').map(g=>[g.id,{grantId:g.id}]),
      ]).values()].filter(g=>typeof g.grantId==='string');
      if(!grants.length)return [];
      // Independent prepared cantrip lanes (e.g. a bound Tome) do not have to
      // be duplicated into the old p.known export. IO remains final authority.
      const prepared=a.prepared.has(name)||['prepared','ordinaryPrepared','alwaysPrepared','fixedPrepared'].some(k=>access[k]?.includes(name));
      const chosen=rule.level?prepared:a.p.known.has(name)||access.classCantrips?.includes(name)||prepared;
      const eligible=chosen&&(!rule.level||!a.slotTurn&&a.slots.some((n,j)=>n>0&&j+1>=rule.level));
      const ready=eligible&&grants.some(g=>m.io.enumerate({actorId:m.id,claim:{spell:name,route:family,grantId:g.grantId}},m.io.snapshot()).some(q=>q.cost.duration===6));
      return [{name,sourceRef:rule.sourceRef,family,selection:chosen?'selected':'not-currently-selected',range:rule.range,channel:rule.channel,eligible,ready:ready&&implemented.has(name),
        handsBlocked:eligible&&!!rule.components.s&&free===0,status:implemented.has(name)?name==='Command'?'partial':'bound':'effect-unbound',...(name==='Command'&&{boundOptions:['Halt','Drop']})}];
    });
  }
  function turnView(i,forTurn=true){
    const id=ids[i],a=day.party[i];
    // Only local visible identities/positions and the party's declared shared
    // kit. Exact NPC HP/AC/resistances, dormant bodies and future dice stay out.
    return freeze(structuredClone({actorId:id,...(forTurn?{now:frame.now}:{}),preference:policy,commandPreference:command,canAct:able(a),point:pc[i],
      speed:a.p.speed,movement:forTurn?frame.movement:0,main:forTurn&&!frame.paid,bonus:a.bonus,objectUsed:forTurn?frame.objectUsed:true,prone:!!a.prone,
      hands:equipment.hands(id),freeHands:equipment.freeHands(id),
      own:{hp:a.hp,slots:[...a.slots],slotTurn:!!a.slotTurn},
      vent:{point:vent,condition:openedAt===null?'intact':'shattered',...(project&&{work:{done:workDone,required:2}})},
      allies:roster.map((m,j)=>({id:m.id,point:pc[j],canAct:able(m.actor),down:m.actor.hp<=0,dead:m.actor.dead,
        hands:equipment.hands(m.id),freeHands:equipment.freeHands(m.id)})),
      foes:active().map(r=>({id:r.id,name:r.name,point:r.xy})),items:equipment.items(id),spells:spellOptions(i),
      sourceGaps:roster[i].sourceInventory.filter(g=>g.handler===null&&!g.families?.length).map(g=>({resource:g.resource,basis:g.basis??g.profileField??'feature',sourceRef:g.sourceRef?.sourceId??null,status:'source-or-effect-unbound'})),
      // These two weapon attacks retain the reviewed Rogue source binding.
      // Strong-whack use is independent of this ordinary attack qualification.
      weapons:a.p.cls==='Rogue'?[{id:'Rapier',name:'Rapier',range:5,hands:1,ready:true},{id:'Shortbow',name:'Shortbow',range:80,hands:2,ready:stock.arrows>0&&position('Arrows (20)')?.holder===id,ammunition:{entityId:'Arrows (20)',onPerson:position('Arrows (20)')?.holder===id,count:position('Arrows (20)')?.holder===id?stock.arrows:0}}]:[]}));
  }
  function manipulate(i,d,attackPart=false){
    const id=ids[i],op=equipment.manipulate(id,d.kind,d.item,d.to);
    const perform=()=>{op.apply();stage(op.effects);return {...op.detail,cost:attackPart?{attackWeaponInteraction:1}:d.channel==='object'?{objectInteraction:1}:{main:1}};};
    if(attackPart){
      need(frame.paid&&!frame.attackObjectUsed,'weapon handling must belong to this actual Attack');frame.attackObjectUsed=true;
      frame.events.push(world(op.effects,{...perform(),sourceRef:ref('attack'),timing:'native-own-turn'}));
    }else if(d.channel==='object'){
      need(!frame.objectUsed,'own free interaction already used');frame.objectUsed=true;
      frame.events.push(world(op.effects,{...perform(),timing:'native-own-turn'}));
    }else own(i,id,'Utilize: '+d.kind,ref('utilize'),perform,op.effects);
  }
  function attack(i,d){
    const a=day.party[i],p=a.p,die=day.rd[i],t=active().find(r=>r.id===d.target),name=d.item;
    need(t&&['Rapier','Shortbow'].includes(name)&&a.p.cls==='Rogue','unbound weapon attack source');
    const melee=name==='Rapier',range=gap(pc[i],t.xy);
    need(range<=(melee?5+1e-8:80),'weapon out of range');
    own(i,ids[i],name,ref(name),()=>{
      if(!equipment.hands(ids[i]).includes(name))manipulate(i,{kind:position(name).holder===ids[i]?'draw':'take',item:name},true);
      need(position(name).holder===ids[i]&&equipment.hands(ids[i]).includes(name),'weapon not actually held');
      need(melee||equipment.freeHands(ids[i])>=1,'Shortbow requires two hands during the attack');
      if(!melee){need(stock.arrows>0&&position('Arrows (20)').holder===ids[i],'no actual arrows');stock.arrows--;}
      const edge=a.prone||poison.has(ids[i])||!melee&&closeHostiles(pc[i])?-1:0;
      const h=attackRoll(die,p.stat[1]+p.pb,t.e.m.ac,edge,20,a,t.e);
      const sneak=h&&edge>=0&&day.party.some((b,j)=>j!==i&&able(b)&&near(pc[j],t.xy));
      const damage=h?enemyDamage(t,[part('piercing',die.sum(h,melee?8:6)+p.stat[1]+(sneak?die.sum(h,6):0))]):null;
      if(h&&melee&&t.name==='Fire Snake')note({action:'Heated Body',actorId:t.id,sourceRef:ref(t.name),...injury(fromPC(i),[part('fire',day.r.die(6))])},t.name);
      return {target:t.id,range,hit:!!h,critical:h===2,sneak:!!sneak,edge,damage,handUse:melee?1:2,...(!melee&&{arrowsLeft:stock.arrows})};
    });
  }
  function executeCast(i,d){
    const id=ids[i],a=day.party[i],p=a.p,die=day.rd[i],name=d.spell;
    need(implemented.has(name),'effect not bound');
    if(name==='Command'){
      need(commands.cast(i,{word:d.word,targetIds:[d.target],rank:1}),'Command payment unavailable');
      return;
    }
    const rank=cast(i,name,binding.spells[name].level);
    need(rank!==null,'observed spell payment became unavailable');
    if(name==='Healing Word'){
      const j=ids.indexOf(d.target),target=day.party[j];need(j>=0&&!target.dead&&near(pc[i],pc[j],60),'healing target not in range');
      const points=die.sum(2*rank,4)+p.prime,before=health(target),healed=healAmount(target,points);
      note({action:name,actorId:id,channel:'bonus',rank,points,healed,before,after:health(target),target:ids[j],sourceRef:ref(name)});return;
    }
    const t=active().find(r=>r.id===d.target);need(t&&gap(pc[i],t.xy)<=binding.spells[name].range,'unbound creature target or range');
    own(i,id,name,ref(name),()=>{
      const range=gap(pc[i],t.xy);
      if(name==='Magic Missile'){
        const darts=Array.from({length:rank+2},()=>die.die(4)+1);
        return {target:t.id,range,rank,darts,damage:enemyDamage(t,[part('force',darts.reduce((n,x)=>n+x,0),true)])};
      }
      const sacred=name==='Sacred Flame',edge=a.prone||poison.has(id)||closeHostiles(pc[i])?-1:0;
      const roll=sacred?save(t,1,p.dc):null;
      const h=roll?Number(!roll.passed):attackRoll(die,p.prime+p.pb,t.e.m.ac,edge,20,a,t.e);
      if(h&&name==='Ray of Frost')t.speedUntil=i;
      const type={'Ray of Frost':'cold','Sacred Flame':'radiant','Eldritch Blast':'force'}[name];
      return {target:t.id,range,edge:sacred?null:edge,save:roll,hit:!!h,critical:h===2,
        damage:h?enemyDamage(t,[part(type,die.sum(h,name==='Eldritch Blast'?10:8),true)]):null};
    });
  }
  function workVent(i,d,join){
    const id=ids[i],reach=gap(pc[i],vent);
    need(openedAt===null&&reach<=5+1e-8&&equipment.canWhack(id,d.item),'no held qualifying weapon/tool at the crystal');
    const finished=!project||workDone===1;
    const effects=project?[obs('vent','work',finished?'second-action':'first-action')]:[];
    if(finished)effects.push(obs('vent','obstruction','cleared'),obs('vent','crystal','shattered'),
      obs('cave','air','clear'),obs('b6','light','bright-sunlight'));
    own(i,id,project?workName:clearName,ref(project?'two-action-blockage':'crystal'),()=>{
      const detail={tool:d.item,reach,weaponOrTool:ref(d.item),actionRule:ref('utilize'),point:pc[i],crystal:vent,
        ...(d.item==='Shortbow'&&{improvisedWhackRule:ref('improvised')}),
        ...(project&&{work:{done:++workDone,required:2}})};
      if(!finished)return detail;
      const spawned=rows.filter(r=>r.e.dormant);for(const r of spawned)r.e.dormant=false;
      const hatchOrder=join();openedAt=frame.now;onClear(frame.now);
      return {...detail,...(project&&{clearanceEffectsRef:ref('crystal')}),initiative:hatchOrder,
        hatched:spawned.map(r=>({id:r.id,initiative:r.e.order,sourceRef:r.e.m.sourceRef}))};
    },effects);
  }
  function pcTurn(_,i,round,foes,join){
    const id=ids[i],a=day.party[i];
    if(frame.down&&a.hp>0){note({action:'native-death-save',sourceRef:ref('death save'),actorId:id,before:frame.down,after:health(a)});frame.down=null;}
    if(!able(a))return true;
    frame.movement=a.p.speed;
    for(let count=0;count<12;count++){
      const view=turnView(i),candidates=fungiCandidates(view),decision=chooseFungiAction(view);
      for(const q of candidates.filter(q=>q.status==='unbound'))candidateGaps.add(q.reason);
      note({action:'pc-decision',actorId:id,observation:view,decision});
      if(decision.kind==='wait')break;
      if(decision.kind==='stand'){
        const spent=Math.floor(a.p.speed/2);need(a.prone&&frame.movement>=spent,'cannot stand');a.prone=false;frame.movement-=spent;
        note({action:'Stand Up',actorId:id,sourceRef:ref('prone'),movementSpent:spent,speed:a.p.speed,remainingMovement:frame.movement});
      }else if(decision.kind==='move'){
        const q=moveOffer(view,decision.to);need(q?.status==='ready'&&gap(q.to,decision.to)<1e-6,'unsupported or changed movement');
        const old=pc[i],cost=movementCost(view,decision.to);need(cost<=frame.movement+1e-7,'overspent movement');
        frame.movement=Math.max(0,frame.movement-cost);if(frame.movement<1e-6)frame.movement=0;pc[i]=[...decision.to];
        const arrived=near(pc[i],vent)&&!atVent.has(id),effects=[];
        if(arrived){effects.push(transfer(B6,VENT,id,projected),obs('vent','approach','safe'));atVent.add(id);}
        emit(effects,{action:'approach',actorId:id,from:old,to:pc[i],feet:gap(old,pc[i]),movementCost:cost,spaceRuleRef:ref('creature-space'),speed:a.p.speed,
          movementAvailable:view.movement,remainingMovement:frame.movement,arrived});
      }else if(['draw','stow','take','give'].includes(decision.kind))manipulate(i,decision);
      else if(decision.kind==='whack')workVent(i,decision,join);
      else if(decision.kind==='cast')executeCast(i,decision);
      else if(decision.kind==='attack')attack(i,decision);
      else throw Error('unbound player decision');
      if(count===11)throw Error('non-progressing own-turn policy');
    }
    return true;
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
      partyPosition:(id,p)=>p.find(x=>x.id===id)?.at===(atVent.has(id)?VENT:B6),
      dispatch:{sceneInitiative:true,onTurn:pcTurn,enemyAction:enemyTurn,
        finished:()=>{
          const unsettled=day.party.some(a=>a.hp<=0&&!a.stable&&!a.dead);
          if(unsettled)return false;
          if(!day.party.some(able)||!active().length&&openedAt!==null){
            verifiedFinish=true;return true;
          }
          return false;
        }},
      before(boundary,now,positions){
        projected=structuredClone(positions);
        for(const id of ids)for(const item of equipment.hands(id))need(position(item)?.holder===id,'held-item custody did not commit');
        frame={boundary,now,positions:projected,events:[],paid:false,objectUsed:false,attackObjectUsed:false,down:null,movement:0};
        for(const [i,a] of day.party.entries())if(a.hp<=0){a.prone=true;dropHands(i);}
        if(boundary.kind==='encounter')frame.events.push(world([obs('vent','obstruction','intact'),
          obs('cave','air','smoky'),obs('b6','light','smoky-orange')],{initial:active().map(r=>r.id)}));
        if(boundary.kind==='turn'){
          lastRound=boundary.round;
          const a=day.party[boundary.index];
          if(a&&a.hp<=0)a.prone=true;
          if(a&&a.hp<=0&&!a.dead&&!a.stable)frame.down=health(a);
          if(boundary.index<ids.length)for(const r of rows)if(r.speedUntil===boundary.index)r.speedUntil=null;
        }
      },after(){
        if(frame.down){
          const i=frame.boundary.index,a=day.party[i];
          if(a.stable){a.successes=0;a.failures=0;}
          const after=health(a);
          if(JSON.stringify(frame.down)!==JSON.stringify(after))note({action:'native-death-save',sourceRef:ref('death save'),actorId:ids[i],before:frame.down,after});
        }
        const events=frame.events;frame=null;return events;
      }};
  }
  return Object.freeze({position,
    setInitialArrows(n){need(!started&&Number.isInteger(n)&&n>=0&&n<=20,'only a prior ammunition boundary fixture');stock.arrows=n;fixtureNotes.push({arrows:n,sourceRef:'test:prior-ammunition-balance'});},
    setHiddenNpcHp(id,hp){need(!started&&Number.isInteger(hp)&&hp>0,'only a prior private wound fixture');const r=rows.find(r=>r.id===id);need(r&&hp<=r.e.m.hp,'invalid private wound');r.e.hp=hp;fixtureNotes.push({id,hp,sourceRef:'test:private-prior-wound'});},
    point:id=>[...pc[ids.indexOf(id)]],
    coverage:()=>({testingOnly:fixtureNotes.length>0,fixtureNotes:[...fixtureNotes],candidateGaps:[...candidateGaps],unimplemented:['Command Approach/Flee/Grovel, overlapping commands and NPC held-item Drop','Eldritch Blast object-break adjudication','unresolved invocation/focus grants','shield/armor handling and unbound control/opportunity routes']}),
    actors:rows.map(r=>r.actor),adapters,open,started:()=>started,
    returnToEntrance(id){
      const i=ids.indexOf(id);
      need(i>=0&&verifiedFinish&&!active().length&&atVent.has(id),'unbound completed vent return');
      pc[i]=[0,0];atVent.delete(id);
    },
    read:id=>({observation:turnView(ids.indexOf(id),false),light:openedAt===null?'smoky-orange':'bright-sunlight',crystal:openedAt===null?'intact':'shattered',
      ventDistance:gap(pc[ids.indexOf(id)],vent),point:[...pc[ids.indexOf(id)]],foes:active().map(r=>({id:r.id,name:r.name,point:[...r.xy]}))}),
    exitFeet:id=>Math.ceil(gap(pc[ids.indexOf(id)],[0,0])),
    state:()=>({started,openedAt,rounds:lastRound,verifiedFinish,active:active().map(r=>r.id),npcs:rows.map(r=>r.actor.io.snapshot().state)})});
}
