// Authority for bounded controlled scenes. No legacy panels or result tables are imported.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {loadEdition} from './native_source.mjs';
import {openParty} from './party_source.mjs';
import {Dice} from './native.mjs';
import {healAmount,endTurn} from './controlled-native.mjs';
import {atTrigger} from './controlled-trigger.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import * as policy from './controlled_policy.mjs';

const config=JSON.parse(readFileSync(new URL('./controlled.json',import.meta.url)));
const IDs=['Wizard','Cleric','Warlock','Rogue'];
const REF='P1/P2:controlled-fixture-v1';
const tier=l=>l<5?1:l<11?2:l<17?3:4;
const DC=[12,15,17,19], FOCUS=[10,10,11,11];
const nearRescue=[10,30,30,60], rescueLegs=[[30,40],[40,60],[45,75],[60,90]];
const short=[30,45,60,60], far=[45,60,80,100];
const healingGap=[12,35,55,90];
const rule=n=>{const r=config.rules[n];if(!r)throw Error('missing source: '+n);return r;};
const copy=x=>structuredClone(x);
const check=(yes,message)=>{if(!yes)throw Error(message);};
const frozen=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){Object.values(x).forEach(frozen);Object.freeze(x);}return x;};
const reason=(why,observed=null)=>({why,observed});

// Plain conditions included only as authored boundaries. Unsupported task
// subconditions never reach outcome settlement as if they had happened.
const gaps={
  '0.1':'没有覆盖半伤题的所有防御来源',
  '0.3':'真实专注失效后不再生成虚构检定；单次救济物品和其他底盘未绑定',
  '1.1':'没有绑定所有保护血线和转移组合',
  '1.2':'只核指定席本回合用法术解除中毒或魅惑；麻痹、震慑与其他手段未接',
  '1.3':'局部六伤位为同两名 PC 的三次实际医疗，不是原独立六人场和全道具池',
  '2.0':'只执行有路线或原地操作的 Halt；完整地形控制和替代动作未接',
  '2.1':'只执行多目标过隘；射手与物理隔断未接',
  '2.2':'已执行抗力、近触及远距补救；其他合法隔断和强迫位移未接',
  '2.3':'间隔与已有专注已执行；并未覆盖持续地形、再部署和全部控制',
  '3.3':'已核单次受伤与实在专注；其他武器及戏法的逐击路径未接',
  '4.0':'已执行下一次攻击；额外攻击和触发补打来源未接',
  '4.2':'仅核隐形术、个人敏捷和实际掷骰；没有穷举预见术、先攻交换及其他来源',
  '5.2':'任意门不能从远端捞人；全队跨水、飞行及其他合法运送未接',
  '6.1':'缺证人／遥视的实际知识来源', '6.2':'缺译读、问询或回望的信息链',
  '7.2':'暗示之后的履约与证词核实未绑定', '7.3':'没有双向心灵交流与译文申报',
  '8.2':'锁状态与盗贼工具保管、敲击术声音传播未绑定',
  '9.1':'没有容器、净水取得及交接', '9.2':'没有卷轴、工事和器具工期',
  '9.3':'只跑手工修补；未绑定损伤材质、工具和修复术用时',
  '10.0':'缺远端消息送达或受权者履约', '10.1':'缺跨位面、长途载荷与连续八岗',
  '10.2':'只核急救及一分钟内回生术；原各阶长时还魂等条件未接',
  '10.3':'没有绑定封锁与授权交接；不能把交涉成功当作交付',
};

function open({level,subject,mode,seed,variant,quarter,holySymbol}) {
  const dice=new Dice(seed), bodies=new Map(), state=new Map(), log=[];
  let now=0, tick=0, current=null, serial=0;
  const clock=()=>now, emit=(kind,details={})=>log.push({at:now,kind,...copy(details)});
  const acting=mode==='joint'?IDs:[subject];
  const pick=id=>`${id}:${level}:0:0:0:0`;
  const member=id=>bodies.get(id), actor=id=>member(id)?.actor;
  const s=id=>state.get(id), able=id=>{const a=actor(id);return !!a && a.hp>0 && !a.dead && !a.incapacitated && !a.special.incapacitated;};
  const distance=(a,b)=>Math.abs(s(a).x-s(b).x);
  const worn={Wizard:false,Cleric:true,Warlock:true,Rogue:true};
  // Project budget: full sourced class-day balances, one already-owned pouch
  // per caster, one ten-use kit per enrolled PC, one actual 300 GP diamond
  // with the Cleric. Allies in the independent arm cannot spend their pools.
  const items=IDs.filter(id=>id!=='Rogue').map(id=>({id:'pouch:'+id,kind:'component-pouch',holder:id,sourceRef:rule('Component Pouch').ref}));
  // Bless requires a priced Holy Symbol. Its specific cost cannot be
  // replaced by the pouch. Supply a single actual held instance or none.
  if(holySymbol){
    const amulet=rule('Amulet'),component=rule('Bless').row.components.m;
    check(amulet.row.group.includes('Holy Symbol')&&amulet.row.value>=component.cost,'unqualified Holy Symbol');
    items.push({id:'cleric-amulet',uid:'Amulet|XPHB',kind:'material',holder:'Cleric',held:true,
      valueCp:amulet.row.value,componentText:component.text,sourceRef:amulet.ref});
  }
  items.push({id:'diamond',kind:'material',holder:'Cleric',valueCp:30000,
    componentText:rule('Revivify').row.components.m.text,sourceRef:REF});
  const inventory=createCastingInventory({clock,locate:id=>String(s(id)?.x??0),withinReach:()=>false,accepts:()=>false,
    actors:IDs.map(id=>({id,hands:2,canSpeak:true,wearingArmor:worn[id],sourceRef:REF})),items});
  const party=openParty({clock,dice,createInformationState,
    members:IDs.map(id=>({id,pick:pick(id),inventory:inventory.forActor(id),lastLongRestFinished:null})),
    bindInformation:st=>createInformationResolver({state:st,adapters:{now:clock}})});
  for(const m of party.actors){
    bodies.set(m.id,m);
    state.set(m.id,{x:0,main:false,move:0,turn:0,dodge:false,kit:10,deathAt:null,wakeAt:null,prone:false,
      armorUntil:0,shield:false,wardUntil:0,agathys:null,focus:null,fearUntil:0});
  }
  const features=(id,name)=>member(id).sourceInventory.some(r=>r.resource===name&&r.sourceRef.path?.includes('/class/'));
  const grants=(id,spell,route)=>member(id).sourceInventory.filter(g=>g.resource===spell&&g.families?.includes(route));
  const view=id=>{
    const a=actor(id), st=s(id), {state:own}=member(id).io.snapshot();
    return frozen({id,hp:a.hp,maxHp:a.p.hp,temp:a.temp,dead:a.dead,stable:a.stable,failures:a.failures,successes:a.successes,
      x:st.x,prone:st.prone,fear:st.fearUntil>now,kit:st.kit,concentrating:a.con||null,reaction:a.react,
      main:st.main,bonus:a.bonus,slots:own.slots,prepared:own.prepared,materials:own.inventory.onPerson,
      ac:ac(id)});
  };
  const roster=()=>Object.fromEntries(IDs.map(id=>[id,view(id)]));
  const before=frozen({publicBrief:'常设人员和装备；无休息、换备或隐藏题简报。',source:party.sourceSnapshot,
    budget:{kind:mode,payers:acting.slice(),allocations:Object.fromEntries(acting.map(id=>[id,{slots:actor(id).slots.slice(),kitUses:s(id).kit,
      diamondGp:id==='Cleric'?300:0}])),rest:false}, roster:roster()});

  function focusBuff(id,name,skill){
    return IDs.some(by=>{
      const f=s(by).focus;
      return able(by)&&actor(by).con===name&&f?.name===name&&now<f.until&&f.targets.includes(id)&&(skill===undefined||f.skill===skill);
    });
  }
  function save(id,attr,dc,cause,{edge=0}={}){
    const a=actor(id);
    if(a.dead) return false;
    if((attr===0||attr===1)&&a.hp===0){emit('save',{id,attr,dc,cause,automaticFailure:true});return false;}
    const faces=[dice.die(20)];if(edge)faces.push(dice.die(20));
    const face=edge>0?Math.max(...faces):Math.min(...faces);
    const bless=focusBuff(id,'Bless')?dice.die(4):0;
    const mod=a.p.save[attr]-2*a.exhaust, ok=face+bless+mod>=dc;
    emit('save',{id,attr,dc,cause,faces,mod,bless,ok});return ok;
  }
  function hit(id,amount,cause,{critical=false}={}){
    const a=actor(id), st=s(id), hp=a.hp,temp=a.temp, con=a.con, wasDead=a.dead;
    if(!amount||wasDead)return;
    // The wound is still taken with Death Ward (including a Con save if applicable).
    // Prevent native zero/death by bounding HP loss, but use full damage for its save.
    const ward=hp>0&&st.wardUntil>now&&amount-temp>=hp;
    atTrigger(a,{concentration:d=>save(id,2,Math.min(30,Math.max(10,Math.floor((ward?amount:d)/2))),cause)},
      ()=>a.hit(ward?Math.min(amount,temp+hp-1):amount,dice,false,{critical}));
    if(ward){
      if(hp===1&&amount>0&&!temp&&con&&!save(id,2,Math.min(30,Math.max(10,Math.floor(amount/2))),cause))a.con='';
      st.wardUntil=0;emit('ward-consumed',{id,cause});
    }
    if(hp>0&&a.hp===0){st.prone=true;a.react=false;a.bonus=false;}
    if(!a.stable)st.wakeAt=null;
    if(a.dead&&!wasDead)st.deathAt=now;
    if(!a.temp)st.agathys=null;
    emit('damage',{id,cause,amount,critical,hpBefore:hp,hpAfter:a.hp,tempBefore:temp,tempAfter:a.temp,conBefore:con,conAfter:a.con,
      dead:a.dead,failures:a.failures});
  }
  function heal(id,amount,source){
    const gained=healAmount(actor(id),amount);
    if(gained)s(id).wakeAt=null;
    emit('healing',{id,amount,gained,source});return gained;
  }
  function stable(id){const a=actor(id);a.stable=true;a.successes=a.failures=0;s(id).wakeAt=now+3600*dice.die(4);}
  function elapsed(seconds){
    const end=now+seconds;
    for(const due of [...new Set(IDs.map(id=>s(id).wakeAt).filter(at=>at!==null&&at<=end))].sort((a,b)=>a-b)){
      now=due;
      for(const id of IDs)if(s(id).wakeAt===due&&actor(id).stable&&!actor(id).dead)heal(id,1,'stable recovery');
    }
    now=end;
    for(const id of IDs){
      const f=s(id).focus;
      if(f&&f.until<=now&&actor(id).con===f.name)actor(id).con='';
    }
  }
  function turn(id,fn=()=>{}){
    const a=actor(id), st=s(id);
    check(current===null&&st.turn!==tick,'duplicate or overlapping controlled turn');
    st.turn=tick;st.dodge=st.shield=false;st.main=true;st.move=Math.max(0,a.p.speed-5*a.exhaust);
    a.round();current=id;
    try{
      if(!a.hp&&!a.dead&&!a.stable){
        a.deathSave(dice);
        if(a.stable)stable(id);
        if(a.dead)st.deathAt=now;
        emit('death-save',{id,hp:a.hp,dead:a.dead,stable:a.stable,failures:a.failures,successes:a.successes});
      }
      if(!able(id)) {a.react=false;a.bonus=false;return;}
      fn(id);
    }finally{endTurn(a);current=null;st.main=false;}
  }
  function round(actions={},after=()=>{}){tick++;for(const id of IDs)turn(id,actions[id]);after();elapsed(6);}
  function ac(id){
    const a=actor(id), st=s(id);
    const normal=id==='Wizard'?(st.armorUntil>now?13:10)+a.p.stat[1]:a.p.ac;
    return normal+(st.shield?5:0)+(focusBuff(id,'Shield of Faith')?2:0);
  }
  function options(id,spell,route){
    const {io}=member(id), snap=io.snapshot();
    return grants(id,spell,route).flatMap(g=>{
      const req={actorId:id,claim:{spell,route,grantId:g.grantId}};
      return io.enumerate(req,snap).map(q=>({req,ticket:{...q,expectedVersion:snap.version}}));
    }).sort((a,b)=>a.ticket.cost.rank-b.ticket.cost.rank);
  }
  function cast(id,spell,{target=id,targets=[target],range=0,valid=true,rank=0,trigger=false,apply=()=>{},preserve=false}={}){
    if(!acting.includes(id)||!able(id)||!valid||range>reach(spell,id))return false;
    if(preserve&&rule(spell).row.duration.some(d=>d.concentration)&&actor(id).con)return false;
    const route=rule(spell).row.level===0?'cantrip':'slot';
    const quotes=options(id,spell,route), eligible=quotes.filter(x=>x.ticket.cost.rank>=rank);
    const q=eligible[0]??quotes.at(-1);
    if(!q)return false;
    const c=q.ticket.cost, a=actor(id);
    if(trigger?c.channel!=='reaction':(current!==id||c.duration!==6||
      !(c.channel==='main'&&s(id).main||c.channel==='bonus'&&a.bonus)))return false;
    if(!member(id).io.commit(q.req,q.ticket))throw Error('current controlled payment rejected on commit');
    if(c.channel==='main')s(id).main=false;
    emit('payment',{id,spell,targets,rank:c.rank,route,channel:c.channel,slots:a.slots,source:rule(spell).ref});
    apply(c.rank);return true;
  }
  function reach(spell,id){
    if(spell==='Spare the Dying')return 15*2**(tier(actor(id).p.level)-1);
    const {distance:d}=rule(spell).row.range;
    return d.type==='touch'?5:d.type==='self'?0:d.amount;
  }
  function useMain(id,name,details={}){
    if(!acting.includes(id)||current!==id||!able(id)||!s(id).main)return false;
    s(id).main=false;emit('action',{id,name,...details});return true;
  }
  function dodge(id){if(useMain(id,'Dodge'))s(id).dodge=true;}
  function fillFocus(id,name,targets,duration,skill){s(id).focus={name,targets,until:now+duration,skill};}
  function buff(id,name,targets=[id],skill){
    if(name==='Dodge')return dodge(id);
    if(name==='Cure Wounds')return treat(id,id,false);
    const target=targets[0], st=s(target), range=Math.max(...targets.map(j=>distance(id,j)));
    return cast(id,name,{target,targets,range,preserve:['Bless','Guidance','Shield of Faith'].includes(name),apply(rank){
      if(name==='Armor of Agathys'){
        const a=actor(id);if(a.temp<=5*rank){a.temp=5*rank;st.agathys={rank,until:now+3600};}
      } else if(name==='Death Ward')st.wardUntil=now+28800;
      else if(name==='Mage Armor')st.armorUntil=now+28800;
      else fillFocus(id,name,targets,name==='Shield of Faith'?600:60,skill);
    }});
  }
  function warn(goal,ids=acting,targets){
    const actions={};
    for(const id of ids)actions[id]=()=>{
      const seen=frozen({...view(id),goal,available:[...actor(id).prepared]});
      const declared=policy.warning(seen);emit('declaration',{view:seen,declared});
      for(const name of declared)buff(id,name,targets);
    };
    round(actions);
  }
  function react(id,trigger,{visible=true,range=30}={}){
    // Cast choices only on the actual trigger; no future numbers in this view.
    if(!acting.includes(id)||!able(id)||!actor(id).react)return null;
    const v=frozen({id,trigger,visible,range,hasShield:actor(id).prepared.has('Shield'),shieldActive:s(id).shield,
      uncannyDodge:features(id,'Uncanny Dodge')});
    const spell=policy.react(v);emit('reaction-choice',{view:v,declared:spell});
    if(spell==='Uncanny Dodge'){
      actor(id).react=false;emit('reaction-paid',{id,spell,source:rule(spell).ref});return spell;
    }
    if(spell&&atTrigger(actor(id),{spell},()=>cast(id,spell,{trigger:true,range:spell==='Shield'?0:range,apply(){
      if(spell==='Shield')s(id).shield=true;
    }})))return spell;
    return null;
  }
  function strike(id,{visible=true,bonus=[4,7,10,13][tier(level)-1],dist=30,cause=`attack-${++serial}`,faces=8,count=tier(level),flat=2*tier(level)+1,attacker=null}={}){
    const a=actor(id), st=s(id);if(a.dead)return null;
    const plus=!a.hp||st.prone&&dist<=5, minus=st.prone&&dist>5||visible&&st.dodge&&able(id)&&st.move>0;
    let face=dice.die(20);
    if(plus!==minus)face=(plus?Math.max:Math.min)(face,dice.die(20));
    const hits=()=>face===20||face!==1&&face+bonus>=ac(id);
    const answer=hits()?react(id,'attack hit',{visible,range:dist}):null;
    const landed=hits(), critical=landed&&(face===20||!a.hp&&dist<=5);
    emit('attack',{id,cause,face,bonus,ac:ac(id),landed,critical,visible});
    if(landed){
      const amount=dice.sum(count*(critical?2:1),faces)+flat;
      if(dist<=5&&attacker&&st.agathys?.until>now&&a.temp>0){attacker.hp=Math.max(0,attacker.hp-5*st.agathys.rank);emit('retaliation',{cause,amount:5*st.agathys.rank});}
      hit(id,answer==='Uncanny Dodge'?Math.floor(amount/2):amount,cause,{critical});
    }
    return landed;
  }
  function pulse(ids,damage,dc){
    const cause=`wave-${++serial}`;
    emit('shared-cause',{cause,ids,damage,dc});
    for(const id of ids){
      const a=actor(id);if(a.dead)continue;
      const good=save(id,1,dc,cause,{edge:s(id).dodge&&able(id)&&s(id).move>0?1:0});
      const evasion=able(id)&&features(id,'Evasion');
      hit(id,good?(evasion?0:Math.floor(damage/2)):evasion?Math.floor(damage/2):damage,cause);
    }
  }
  function rollCheck(id,skill,attr,dc,tag,{edge=0}={}){
    if(!able(id))return false;
    const a=actor(id), faces=[dice.die(20)], frightened=s(id).fearUntil>now;
    if(frightened)edge=edge>0?0:-1;
    if(edge)faces.push(dice.die(20));
    const face=(edge>0?Math.max:Math.min)(...faces), floor=a.p.floor[skill]??1;
    const mod=(a.p.mod[skill]??a.p.stat[attr])-2*a.exhaust;
    const guidance=focusBuff(id,'Guidance',skill)?dice.die(4):0;
    const ok=Math.max(face,floor)+mod+guidance>=dc;
    emit('check',{id,skill,tag,faces,floor,mod,guidance,dc,ok});return ok;
  }
  function treat(id,target,wantStable){
    const a=actor(target), st=s(target), range=distance(id,target);
    for(const method of policy.care(frozen({dead:a.dead,hp:a.hp,missing:a.p.hp-a.hp,wantStable,range}))) {
      if(method==='First Aid'){
        if(range>5||a.dead||a.hp||!useMain(id, s(id).kit?'Healer\'s Kit':'Help: Medicine',{target}))continue;
        const kit=s(id).kit>0;
        if(kit){s(id).kit--;emit('item-debit',{id,item:'Healer\'s Kit',remaining:s(id).kit});}
        if(kit||rollCheck(id,'Medicine',4,10,'stabilize')){stable(target);return true;}
        continue;
      }
      const valid=method==='Revivify'?a.dead&&st.deathAt!==null&&now-st.deathAt<=60:
        !a.dead&&(method==='Spare the Dying'?a.hp===0&&!a.stable:a.hp<a.p.hp);
      if(cast(id,method,{target,range,valid,apply(rank){
        if(method==='Spare the Dying')stable(target);
        else if(method==='Revivify'){a.dead=false;st.deathAt=null;heal(target,1,method);}
        else {
          const h=method==='Heal'?70+10*(rank-6):dice.sum(2*rank,method==='Cure Wounds'?8:4)+actor(id).p.prime;
          heal(target,h,method);
          if(method==='Heal'){s(target).poisoned=false;}
        }
      }}))return true;
    }
    return false;
  }
  function stand(id){
    const st=s(id), price=Math.floor(Math.max(0,actor(id).p.speed-5*actor(id).exhaust)/2);
    if(st.prone&&st.move>=price){st.prone=false;st.move-=price;emit('stand',{id,feet:price});}
  }
  function walk(id,x,terrain=1){
    check(current===id&&acting.includes(id)&&able(id),'movement outside actual turn');
    stand(id);const st=s(id), from=st.x, cost=Math.abs(x-from)*terrain;
    const spent=Math.min(cost,st.move);st.move-=spent;st.x+=Math.sign(x-from)*spent/terrain;
    if(spent)emit('move',{id,from,to:st.x,spent,terrain});return st.x===x;
  }
  function approach(id,x,terrain=1,reachWithin=0){
    const st=s(id), dest=st.x+Math.sign(x-st.x)*Math.max(0,Math.abs(x-st.x)-reachWithin);
    if(walk(id,dest,terrain))return true;
    if(features(id,'Cunning Action')&&actor(id).bonus){
      actor(id).bonus=false;st.move+=Math.max(0,actor(id).p.speed-5*actor(id).exhaust);
      emit('action',{id,name:'Cunning Action: Dash'});if(walk(id,dest,terrain))return true;
    }
    const remaining=Math.abs(dest-st.x);
    if(remaining&&remaining<=30)cast(id,'Misty Step',{apply(){const from=st.x;st.x=dest;emit('teleport',{id,from,to:st.x,spell:'Misty Step'});}});
    return st.x===dest;
  }
  function station(id,x,name,terrain){return approach(id,x,terrain)&&useMain(id,name,{at:s(id).x});}
  function inject(id,amount,cause){
    // Explicit referee event, not an HP setter or refill. Nothing is restored
    // for a participant already injured, at zero or dead.
    hit(id,amount,cause);
  }
  if(quarter)for(const id of acting)inject(id,actor(id).p.hp-Math.ceil(actor(id).p.hp/4),'initial quarter-HP fixture');
  return {roster,before,log,party,at:()=>now,actor,s,able,dice,emit,save,hit,heal,pulse,round,elapsed,ac,cast,buff,warn,treat,
    react,focusBuff,strike,rollCheck,useMain,station,approach,distance,inject,acting,subject,mode,variant};
}

function perform(w,task,option){
  const {axis,branch,tier:t}=task, index=t-1, {subject:id,actor,s,able,emit,dice,acting}=w;
  const dc=DC[index], scenario=`${axis}.${branch}`, structural=w.variant==='structural';
  const care=acting.includes('Cleric')?'Cleric':id;
  const patient=IDs.find(j=>j!==care&&(w.mode==='independent'||j!==id))??'Rogue';
  const origin=()=>s(id).x;
  const alt=option==='alternate';
  const ok=(value,detail)=>reason(detail,value);
  const checkTurn=(person,action,skill,attr,DC,tag,options)=>w.useMain(person,action,{tag})&&w.rollCheck(person,skill,attr,DC,tag,options);
  const enemy=(x,lr=0)=>({x,lr,hp:[10,30,45,60][index],halt:false,hold:true});
  function halt(...enemies){
    const visible=enemies.filter(e=>Math.abs(e.x-s(care).x)<=rule('Command').row.range.distance.amount);
    if(!visible.length)return;
    const ranks=w.options(care,'Command','slot').map(q=>q.ticket.cost.rank);
    const rank=ranks.find(n=>n>=visible.length)??ranks.at(-1);
    if(!rank)return;
    const chosen=visible.slice(0,rank),targets=chosen.map(e=>'opponent-'+enemies.indexOf(e));
    w.cast(care,'Command',{targets,rank,range:Math.max(...chosen.map(e=>Math.abs(e.x-s(care).x))),preserve:true,apply(paid){
      check(paid>=chosen.length,'insufficient Command rank');
      for(const [i,e] of chosen.entries()){
        const face=dice.die(20), resisted=face+[1,2,4,6][index]>=8+actor(care).p.pb+actor(care).p.prime;
        if(!resisted&&e.lr){e.lr--;emit('legendary-resistance',{remaining:e.lr});}
        else if(!resisted)e.halt=true;
        emit('enemy-save',{spell:'Command',face,resisted,halt:e.halt,target:targets[i]});
      }
    }});
  }
  function enemyCast(target,{components=true,x=origin()+30,spell='Magic Missile',after=()=>{}}={}){
    // Incoming caster fixture has one actual attempt/slot. A countered slot
    // remains available for a legally different action, not a free extra turn.
    const cause=`enemy-cast-${w.log.length}`, paid={action:true,slot:1};
    emit('casting-started',{cause,spell,x,components});
    if(components)for(const by of acting){
      const range=Math.abs(x-s(by).x);
      if(range>60||structural)continue;
      if(w.react(by,'visible casting with components',{range})!=='Counterspell')continue;
      const face=dice.die(20), mod=[1,2,4,6][index];
      const ok=face+mod>=8+actor(by).p.pb+actor(by).p.prime;
      emit('enemy-save',{cause,spell:'Counterspell',face,mod,ok});
      if(!ok){emit('enemy-cast-result',{cause,countered:true,...paid});return true;}
    }
    paid.slot--;
    emit('enemy-cast-result',{cause,countered:false,...paid});
    if(spell==='Magic Missile'&&!actor(target).dead) {
      w.react(target,'Magic Missile targeting');
      if(!s(target).shield)w.hit(target,3*(dice.die(4)+1),cause);
    }
    after();return false;
  }
  switch(scenario){
    case '0.0': {
      if(alt)w.warn('endure a visible weapon',acting);
      const hadTurn=able(id);
      // Cold gets no own turn before the attack. The alternative world can
      // change the attacker, but it is not forecast to the policy.
      const x=origin()+30, hostile=enemy(x);
      if(hadTurn)w.strike(id,{visible:!structural,dist:structural?5:30,attacker:hostile});
      else emit('opportunity',{reason:'already unable to face attack',id});
      const continued=hadTurn&&able(id);
      w.round(); // real next own turn, not a retroactive survival award on a nat 20
      return ok(continued,'打击后仍能行动（不是仅未死亡）');
    }
    case '0.1': {
      if(alt)w.warn('face a Dexterity hazard',[id]);
      w.pulse([id],[12,20,36,54][index],dc);
      const continued=able(id);w.round();return ok(continued,'敏捷半伤后的实际行动能力');
    }
    case '0.2': {
      const saved=w.save(id,4,dc,alt?'frightening sight':'mental hazard');
      if(!saved&&alt&&able(id))s(id).fearUntil=w.at()+6;
      w.round();return ok(saved,'本人感知豁免（恐慌与普通心智分开）');
    }
    case '0.3': {
      w.warn('keep a spell',[id]);
      if(!actor(id).con){emit('opportunity',{reason:'no paid concentration effect',id});return reason('没有本次可维持的已付专注，未生成三次假检定');}
      const keep=actor(id).con, marks=[];
      for(let i=0;i<3;i++)w.round({},()=>{
        if(actor(id).con===keep)w.hit(id,FOCUS[index]*2- (index<2?19:0),'focus pressure '+(i+1));
        marks.push(actor(id).con===keep);
      });
      return ok(marks.every(Boolean),'同一专注跨三次真实受伤；失败不重开');
    }
    case '1.0': {
      const x=s(care).x+(alt?rescueLegs[index][structural?1:0]:nearRescue[index]);
      // Patient was stationed here by the local fixture only at entry to an
      // independent arm. In joint play use the existing live position.
      if(w.mode==='independent')s(patient).x=x;
      w.inject(patient,actor(patient).hp,'separate patient downed by fixture');
      let help=false;
      w.round({[care]:()=>{
        if(alt)w.approach(care,s(patient).x,1,5);
        help=w.treat(care,patient,alt);
      }});
      const p=actor(patient);
      return ok(help&&!p.dead&&(p.hp>0||alt&&p.stable),alt?'按时抵达并稳定／唤醒':'患者确实恢复 HP');
    }
    case '1.1': {
      const patients=[id,patient], d=[4,6,12,20][index];
      w.round({[care]:()=>w.buff(care,'Death Ward',[patient])});
      w.pulse([...new Set(patients)],d*2,dc);
      return ok(patients.every(able),'同一次危险后两名原成员均可行动；未代办转移');
    }
    case '1.2': {
      if(t!==1&&t!==3)return reason(gaps[scenario]);
      if(!able(patient))return reason('该队员已经失能，本片段未处理复合状态');
      const condition=t===1?'Poisoned':'Charmed', key=t===1?'poisoned':'charmed';
      // One externally imposed, observable round. No hostile action or
      // check against the source of Charm occurs in this window.
      s(patient)[key]=true;
      emit('condition-start',{patient,condition,source:rule(condition).ref});
      w.round({[care]:()=>{
        const methods=t===1?['Lesser Restoration','Heal']:['Greater Restoration'];
        for(const spell of methods){
          if(w.cast(care,spell,{target:patient,range:w.distance(care,patient),apply(rank){
            if(spell==='Heal')w.heal(patient,70+10*(rank-6),spell);
            s(patient)[key]=false;
            emit('condition-removed',{patient,condition,spell});
          }}))break;
        }
      }});
      const removed=!s(patient)[key];
      if(!removed){emit('condition-expired',{patient,condition});s(patient)[key]=false;}
      return ok(removed,'在一轮症状自行消退前实际解除；没有花费的自然结束单独记录');
    }
    case '1.3': {
      const other=IDs.find(j=>j!==care&&j!==patient), cases=[];
      for(let i=0;i<3;i++){
        for(const target of [patient,other])w.inject(target,Math.min(Math.max(0,actor(target).hp-1),healingGap[index]),'care arrival '+(i+1));
        for(const target of [patient,other])w.round({[care]:()=>{w.approach(care,s(target).x,1,5);w.treat(care,target,false);}});
        cases.push([patient,other].map(j=>({id:j,hp:actor(j).hp,maxHp:actor(j).p.hp})));
        if(i<2)w.elapsed(3600);
      }
      return ok(cases,'三次实际缺口及付费治疗；没有额外恢复术位');
    }
    case '2.0': case '2.1': case '2.3': {
      const passes=branch===3?3:1, count=branch===1?[2,3,3,4][index]:1, deliveries=[];
      for(let j=0;j<passes;j++){
        const enemies=Array.from({length:count},(_,k)=>enemy(origin()+20+k*5));
        w.round({[care]:()=>halt(...enemies)},()=>{
          for(const e of enemies){if(!e.halt&&!alt)e.x+=30;e.delivered=!e.halt&&(alt||e.x>=origin()+50);}
          emit('enemy-delivery',{operation:alt?'stationary lever':'cross gate',positions:enemies.map(e=>e.x),delivered:enemies.map(e=>e.delivered)});
        });
        deliveries.push(enemies.every(e=>!e.delivered));if(j+1<passes)w.elapsed(3600);
      }
      return ok(deliveries.every(Boolean),'目标实际未能操作或通过（不是仅施法）');
    }
    case '2.2': {
      const e=enemy(origin()+5,[0,1,1,2][index]);let healed=false;
      w.round({[care]:()=>halt(e)},()=>{
        if(e.halt){emit('enemy-turn',{action:'Halt',x:e.x});return;}
        if(!enemyCast(patient,{x:e.x,spell:'Cure Wounds',after:()=>{healed=true;emit('enemy-healing',{spell:'Cure Wounds',x:e.x});}})&&alt)return;
        if(alt&&!healed)enemyCast(patient,{x:e.x,spell:'Healing Word',after:()=>{healed=true;emit('enemy-healing',{spell:'Healing Word',x:e.x});}});
      });
      return ok(!healed,'观察近触施法与远距补救的实际行为');
    }
    case '3.0': {
      let stopped=false;w.round({},()=>{stopped=enemyCast(id,{components:!(t>=3&&alt)});});
      return ok(stopped,'仅真实可见且有成分的施法允许反制');
    }
    case '3.1': case '3.2': {
      const target={spellRank:Math.min(9,[1,3,5,7][index]+(branch===2?2:0)),active:true,x:origin()+20};
      const attempt=Object.fromEntries(acting.map(by=>[by,()=>{
        w.cast(by,'Dispel Magic',{range:Math.abs(s(by).x-target.x),valid:target.active,rank:target.spellRank,apply(rank){
          const auto=target.spellRank<=Math.max(3,rank);
          target.active=!(auto||w.rollCheck(by,'Spellcasting',by==='Wizard'?3:by==='Cleric'?4:5,10+target.spellRank,'dispel'));
          emit('spell-effect',{targetRank:target.spellRank,active:target.active,automatic:auto});
        }});
      }]));
      w.round(attempt);
      return ok(!target.active,'在期限内真正结束指定等级的已有法术');
    }
    case '3.3': {
      const e=enemy(origin()+25);
      w.round({[id]:()=>w.cast(id,'Magic Missile',{range:Math.abs(e.x-origin()),apply(rank){
        const damage=(2+rank)*(dice.die(4)+1);e.hp=Math.max(0,e.hp-damage);
        // All darts strike simultaneously. One damage event here, not three
        // independent chances from this project interpretation.
        e.hold=e.hp>0&&dice.test(Math.min(30,Math.max(10,Math.floor(damage/2))),[1,2,4,6][index]);
        emit('enemy-damage',{spell:'Magic Missile',damage,hp:e.hp,concentrating:e.hold});
      }})});
      return ok(!e.hold,'敌方现有专注因实际受伤或死亡解除');
    }
    case '4.0': {
      const ally=IDs.find(j=>j!==id), x=origin()+(alt?60:5);
      let edge=false,good=false;
      w.round({[id]:()=>{
        if(Math.abs(x-origin())<=5)edge=w.useMain(id,'Help: attack');
        else w.buff(id,'Bless',[ally]);
      }},()=>{
        if(!able(ally))return;
        const face=edge?Math.max(dice.die(20),dice.die(20)):dice.die(20);
        const blessing=w.focusBuff(ally,'Bless')?dice.die(4):0;
        good=face===20||face!==1&&face+actor(ally).p.stat[1]+actor(ally).p.pb+blessing>=dc;
        emit('ally-attack',{id:ally,face,edge,blessing,good});
      });return ok(good,'实际同伴的下一击');
    }
    case '4.1': {
      const targets=IDs.filter(j=>j!==care).slice(0,3);
      if(alt&&w.mode==='independent')s(targets[0]).x=s(care).x+65;
      w.warn('support the group',[care],targets.filter(j=>w.distance(care,j)<=30));
      const results=[];const cause='shared-mind-wave-'+w.log.length;
      emit('shared-cause',{cause,ids:targets,dc});
      for(const target of targets){
        const saved=w.save(target,4,dc,cause);
        if(!saved&&alt&&able(target))s(target).fearUntil=w.at()+6;
        results.push(saved);
      }
      return ok(results.every(Boolean),'同一波压力下的真实联合结果，不乘各人边际率');
    }
    case '4.2': {
      const allies=IDs.filter(j=>j!==id);
      if(structural&&w.mode==='independent')s(allies[2]).x=origin()+25;
      if(alt)w.round({[id]:()=>{
        const near=allies.filter(j=>able(j)&&w.distance(id,j)<=5);
        const ranks=w.options(id,'Invisibility','slot').map(q=>q.ticket.cost.rank);
        const rank=ranks.find(n=>n>near.length)??ranks.at(-1);
        if(!near.length||!rank||actor(id).con)return;
        const targets=near.slice(0,rank-1);
        w.cast(id,'Invisibility',{targets,rank,range:Math.max(...targets.map(j=>w.distance(id,j))),preserve:true,
          apply(paid){
            check(paid>targets.length,'insufficient Invisibility rank');
            actor(id).con='Invisibility';w.fillFocus(id,'Invisibility',targets,3600);
          }});
      }});
      // Same first die in the paired reading. Do not reroll on a poor
      // outcome. This fixture gives the opposing creature a tie.
      const first=IDs.map(j=>({id:j,face:dice.die(20)})), opposition=dice.die(20)+2;
      const order=first.map(({id:j,face})=>{
        const a=actor(j), mod=a.p.stat[1]-2*a.exhaust, edge=w.focusBuff(j,'Invisibility');
        const second=edge?dice.die(20):null;
        return {id:j,able:able(j),face,second,mod,before:face+mod,total:Math.max(face,second??face)+mod};
      });
      const changed=order.filter(o=>o.id!==id&&o.able&&o.before<=opposition&&o.total>opposition).map(o=>o.id);
      emit('initiative',{order,opposition,changed,source:rule('Initiative').ref,advantage:rule('Invisible').ref});
      if(actor(id).con==='Invisibility'){
        actor(id).con='';s(id).focus=null;emit('end-concentration',{id,spell:'Invisibility'});
      }
      return ok(changed.length>0,'同伴中有几人由后手变为先手；同骰子核对，先攻后自愿结束本次隐形术');
    }
    case '4.3': {
      const ally=IDs.find(j=>j!==care), outcomes=[];
      for(let i=0;i<3;i++)w.round({[care]:()=>w.buff(care,'Guidance',[ally],'Investigation')},()=>{
        outcomes.push(w.rollCheck(ally,'Investigation',3,dc,'external check '+(i+1)));
      });
      return ok(outcomes.every(Boolean),'三次外部检定；受助者真实掷骰');
    }
    case '5.0': case '5.3': {
      const outcomes=[];
      for(let i=0;i<(branch===0?1:3);i++){
        const x=origin()+(alt?far[index]:short[index]);
        w.round({[id]:()=>outcomes.push(w.station(id,x,'operate arrived station',structural?2:1))});
      }
      return ok(outcomes.length===(branch===0?1:3)&&outcomes.every(Boolean),'实际到位再付主动作；侧重保留动作的路线');
    }
    case '5.1': case '5.2': {
      const ally=IDs.find(j=>j!==id), x=origin()+[35,50,80,100][index];
      if(w.mode==='independent'&&branch===2)s(ally).x=origin()+60;
      if(branch===2&&alt)w.round({[id]:()=>{
        const terrain=structural?2:1;
        if(!w.walk(id,s(ally).x,terrain)&&w.useMain(id,'Dash')){
          s(id).move+=Math.max(0,actor(id).p.speed-5*actor(id).exhaust);
          w.walk(id,s(ally).x,terrain);
        }
      }});
      w.round({[id]:()=>w.cast(id,'Dimension Door',{target:ally,range:Math.abs(x-origin()),
        valid:able(ally)&&w.distance(id,ally)<=5,apply(){
          s(id).x=s(ally).x=x;emit('arrival',{ids:[id,ally],x,spell:'Dimension Door'});
        }})});
      return ok(s(ally).x===x&&s(id).x===x,'指定原乘员与操作者实际抵达');
    }
    case '6.0': case '6.3': {
      const times=branch===0?1:3, delivered=[];
      for(let i=0;i<times;i++)w.round({[id]:()=>{
        const found=checkTurn(id,branch===0?'Search':'Study',branch===0?'Perception':'Investigation',branch===0?4:3,
          branch===0?dc:[15,20,22,24][index],`clue-${i}`);
        delivered.push(!!found);if(found)emit('evidence-found',{id,object:`authenticated-clue-${i}`});
      }});
      return ok(delivered.length===times&&delivered.every(Boolean),'按人取得实际线索，不以法术或职业名称认领');
    }
    case '7.0': case '7.1': {
      const accepted=[], count=branch===1?2:1;
      for(let i=0;i<count;i++)w.round({[id]:()=>{
        const officer=`official-${i+1}`;
        if(!w.useMain(id,'Influence',{officer}))return;
        const attitude=structural&&i===count-1?'unwilling':alt&&i===0?'willing':'hesitant';
        const agree=attitude==='willing'||attitude==='hesitant'&&w.rollCheck(id,'Persuasion',5,dc,officer);
        if(agree)accepted.push(officer);
        emit('official-decision',{officer,attitude,agree});
      }});
      return ok(accepted.length===count,'逐位当事人接受，不代作第二人的同意');
    }
    case '8.0': case '8.1': {
      // The caster starts beyond audible range. The declared landing zone
      // has room for two. No roll is waived for a person left at the entry.
      const bypass=new Set(), destination=origin()+180;
      if(alt)w.round({[id]:()=>{
        const ally=IDs.find(j=>j!==id&&able(j)&&w.distance(id,j)<=5);
        const knownLanding=structural?null:destination;
        emit('prior-survey',{id,knownLanding});
        if(!ally||knownLanding===null)return;
        w.cast(id,'Dimension Door',{target:ally,targets:[id,ally],range:180,apply(){
          for(const j of [id,ally]){s(j).x=destination;bypass.add(j);}
          emit('arrival',{ids:[id,ally],x:destination,spell:'Dimension Door'});
        }});
      }});
      const successes=IDs.filter(by=>bypass.has(by)||w.rollCheck(by,'Stealth',1,dc,'pass shared corridor'));
      emit('passage',{successes,bypass:[...bypass]});return ok(successes.length>=(branch===1?4:2),'实际绕过听哨的人另计，剩余队员逐人检定');
    }
    case '8.3': case '9.0': case '9.3': {
      let done=false;
      w.round({[id]:()=>{done=!!checkTurn(id,axis===9&&branch===3?'repair':'Search',branch===3&&axis===9?'Tools':'Survival',
        branch===3&&axis===9?1:4,dc,scenario==='9.0'?'cached food':'work site');}});
      if(scenario==='9.0'){
        const total=[4,8,12,20][index], delivered=done?total:1;
        emit('supply-received',{cache:done?total-1:0,alreadyOwned:1,delivered});return ok(delivered===total,'按实际找回寄存粮结算');
      }
      return ok(done,'实际修补或找到可用路线');
    }
    case '10.2': {
      if(t===1&&!alt){
        w.inject(patient,actor(patient).hp,'witness injury');
        w.round({[care]:()=>w.treat(care,patient,true)});
        return ok(!actor(patient).dead&&(actor(patient).hp>0||actor(patient).stable),'证人实际稳定或醒转');
      }
      w.inject(patient,actor(patient).hp+actor(patient).p.hp+actor(patient).temp,'fatal event');
      if(structural)for(let i=0;i<11;i++)w.round();
      w.round({[care]:()=>{w.approach(care,s(patient).x,1,5);w.treat(care,patient,false);}});
      return ok(able(patient),'同一实际死者、实际时间和材料');
    }
    default:return reason(gaps[scenario]);
  }
}

export function runControlled({level=1,subject='Wizard',mode='independent',seed=1,variant='reference',tasks=[],arm='both',holySymbol=true}={}) {
  const edition=loadEdition().address;
  check(config.levels.includes(level)&&IDs.includes(subject)&&['independent','joint'].includes(mode)&&
    Number.isSafeInteger(seed)&&seed>=0&&seed<=0xffffffff&&['reference','structural'].includes(variant)&&
    ['both','primary','alternate'].includes(arm),'invalid controlled run inputs');
  const rows=config.tasks.filter(x=>x.tier===tier(level));
  const wanted=tasks.length?tasks.map(key=>rows.find(x=>x.key===key||`control.${x.axis}.${x.branch}`===key)):rows;
  check(wanted.every(Boolean)&&new Set(wanted).size===wanted.length,'unknown, wrong-tier or duplicate controlled task');
  check(typeof holySymbol==='boolean','invalid initial Holy Symbol condition');
  const opts={level,subject,mode,seed,variant,holySymbol};
  const joint=mode==='joint'?open({...opts,quarter:true}):null;
  const receipts=wanted.map(task=>{
    const scenario=`${task.axis}.${task.branch}`, options=arm==='both'&&mode==='independent'&&
      ['0.0','0.1','0.2','1.0','2.0','2.1','2.2','2.3','3.0','4.0','4.1','4.2','5.0','5.2','8.0','8.1','5.3','7.0','10.2'].includes(scenario)
      ?['primary','alternate']:[arm==='alternate'?'alternate':'primary'];
    const outcomes=options.map(option=>{
      const w=joint??open({...opts,quarter:['0.0','0.1'].includes(scenario)}), start=w.log.length;
      const entry={at:w.at(),actors:w.roster()};
      const observed=perform(w,task,option);
      const status=gaps[scenario]||observed.observed===null?'incomplete':observed.observed===true?'delivered':'not-delivered';
      return {option,before:w.before,entry,exit:{at:w.at(),actors:w.roster()},status,score:null,
        observed:observed.observed,detail:observed.why,gap:gaps[scenario]??null,events:w.log.slice(start)};
    });
    return {key:task.key,source:task.source,prompt:task.prompt,outcomes};
  });
  return {edition,level,subject,mode,seed,variant,holySymbol,registeredKeys:config.tasks.length,rankEligible:false,score:null,receipts};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const {levels,...opts}=JSON.parse(process.argv[2]);
  for(const level of levels){
    const tasks=opts.tasks.filter(key=>!key.startsWith('T')||key.startsWith(`T${tier(level)}.`));
    if(!opts.tasks.length||tasks.length)console.log(JSON.stringify(runControlled({...opts,level,tasks})));
  }
}
