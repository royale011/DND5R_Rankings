/* A recipient is an actual creature, with a distance, current HP and maximum.
   The origin may be included. A healing event never refunds its own cost. */
const diceMean=(n,s)=>n*(s+1)/2;
const levelOf=p=>p.mechanic?.domainLevel??p.level;
const domain=(a,name,min)=>a.p.short===name&&a.p.level>=min||
  a.p.mechanic?.domain===name&&a.p.level>=(min===3?6:min===6?10:min===17?14:min);
export const hasAtonement=a=>domain(a,'Discipline',3);
export function healAmount(target,points){
  if(target.dead||target.missing===0||points<=0)return 0;
  const maximum=target.p?.hp??target.maximum;
  const n=Math.max(0,Math.min(points,maximum-target.hp));
  if(n){target.hp+=n;target.stable=false;target.failures=0;target.successes=0;}
  return n;
}
export function blessHealed(caster,target,healed,rank){
  if(!hasAtonement(caster)||healed<=0||rank<1)return;
  (caster.special.atoned??=new Map()).set(target,(caster.special.ownerTurns||0)+1);
}
export function beginTurn(caster){caster.special.ownerTurns=(caster.special.ownerTurns||0)+1;caster.special.onTurn=true;}
export function endTurn(caster){
  caster.special.onTurn=false;
  const set=caster.special.atoned;if(!set)return;
  for(const [t,last] of set)if(last<=(caster.special.ownerTurns||0))set.delete(t);
}
function validBlessings(caster){
  const entries=caster.special.atoned;if(!entries)return [];
  return [...entries].filter(([t,last])=>!t.dead&&last>=(caster.special.ownerTurns||0)).map(([t])=>t);
}
export function damagingCast(caster,payment,damaged,previous){
  if(!damaged||payment[0]!=='slot'||!hasAtonement(caster))return 0;
  let total=0;
  for(const target of previous??validBlessings(caster))total+=healAmount(target,payment[1]);
  return total; // No new spell was cast for these feature restorations.
}
export function barrier(caster,targets=validBlessings(caster)){
  if(!domain(caster,'Discipline',6)||!caster.bonus||caster.channel<1)return false;
  const n=levelOf(caster.p)+caster.p.prime;
  const canReceive=targets.filter(t=>!t.dead&&((t.temp||0)<=n));
  if(!canReceive.length)return false;
  caster.bonus=false;caster.channel--;
  for(const t of canReceive){t.temp=n;t.barrierPool=n;}
  return true;
}
export function damageAfterBarrier(patient,amount,alreadyResisted=false){
  if(patient.barrierPool>0&&patient.temp===patient.barrierPool){
    const resisted=alreadyResisted?amount:Math.floor(amount/2);
    patient.barrierPool=Math.max(0,patient.barrierPool-resisted);
    return resisted;
  }
  patient.barrierPool=0;return amount;
}
export function replaceTemp(patient,amount,barrierSource=false){
  if(amount<=patient.temp)return;
  patient.temp=amount;patient.barrierPool=barrierSource?amount:0;
}
export function placePrayer(caster,payment,first,position){
  if(!first||first.dead)return false;
  const ward={caster,payment,position,remaining:payment[1]+2,
    until:(caster.special.ownerTurns||0)+10,ledger:caster.special};
  // Identical ongoing spells use their most potent application.
  if(first.prayer&&first.prayer.remaining>ward.remaining)return false;
  caster.pay('Prayer of Mending',payment);first.prayer=ward;return true;
}
export function resolvePrayer(patient,damage,dice){
  const ward=patient.prayer;if(!ward||damage<=0)return 0;
  delete patient.prayer;
  const a=ward.caster,rank=ward.payment[1];
  if(a.special!==ward.ledger||a.special.ownerTurns>=ward.until||ward.remaining<=0)return 0;
  const bonus=domain(a,'Life',3)&&ward.payment[0]==='slot'&&a.special.onTurn&&a.special.ownerTurns+10===ward.until?2+rank:0;
  const heal=healAmount(patient,(domain(a,'Life',17)||patient.beaconActive?8:dice.die(8))+a.p.prime+bonus);
  blessHealed(a,patient,heal,rank);
  if(--ward.remaining>0){
    const positions=ward.position(),x=positions.find(entry=>entry.target===patient)?.x;
    const next=positions.filter(e=>e.target!==patient&&!e.target.dead&&Math.abs(e.x-x)<=30)
      .sort((m,n)=>(n.target.p.hp-n.target.hp)-(m.target.p.hp-m.target.hp))[0]?.target;
    if(next&&(!next.prayer||next.prayer.remaining<=ward.remaining))next.prayer=ward;
  }
  return heal;
}
export function singleSpellHealing(a,patient,payment,raw,maximumRoll=raw){
  const rank=payment[1],ordinary=payment[0]==='slot';
  const result=domain(a,'Grave',3)&&patient.hp===0?maximumRoll:raw;
  const points=healAmount(patient,result+(domain(a,'Life',3)&&ordinary?rank+2:0));
  blessHealed(a,patient,points,rank);
  if(points&&patient!==a&&domain(a,'Life',6)&&ordinary)healAmount(a,rank+2);
  return points;
}
export function nova(caster,pay,allies,enemies,dice,options={}){
  // Attack targets and all other creatures are disjoint. Passing a neutral
  // or enemy in the untreated cohort really heals them if they are wounded.
  const chosen=enemies.filter(e=>!e.dead&&e.distance<=30);
  const patients=allies.filter(e=>!e.dead&&e.distance<=30&&!chosen.some(x=>x.target===e.target));
  const before=validBlessings(caster);
  const rank=pay[1],hDice=rank-1,dDice=rank+1;
  const boosted=domain(caster,'Life',17),life=domain(caster,'Life',3)&&pay[0]==='slot'?rank+2:0;
  const raw=dice.sum(dDice,6);
  let dm=0,hr=0,other=false;
  for(const e of chosen){
    const save=e.save(caster.p.dc),roll=save?Math.floor(raw/2):raw;
    dm+=e.take(roll,'radiant');
  }
  const shared=boosted?6*hDice:dice.sum(hDice,6);
  for(const x of patients){
    const total=(x.beacon||domain(caster,'Grave',3)&&x.target.hp===0?6*hDice:options.separateRolls&&!boosted?dice.sum(hDice,6):shared)+life;
    const h=healAmount(x.target,total);hr+=h;
    if(x.target!==caster&&h>0)other=true;blessHealed(caster,x.target,h,rank);
  }
  const secondary=damagingCast(caster,pay,dm>0,options.immediate?undefined:before);
  const self=other&&domain(caster,'Life',6)&&pay[0]==='slot'?healAmount(caster,rank+2):0;
  return {damage:dm,healing:hr,atonement:secondary,self,healed:patients.length};
}
export function novaValue(caster,rank,allies,enemies,paidWithSlot=true){
  const heal=(domain(caster,'Life',17)?6*(rank-1):diceMean(rank-1,6))+(domain(caster,'Life',3)&&paidWithSlot?rank+2:0);
  return allies.reduce((s,x)=>s+(x.distance<=30&&!x.target.dead?Math.min(heal,x.target.p.hp-x.target.hp):0),0)
    +enemies.reduce((s,e)=>s+(e.distance<=30?Math.min(e.target.hp,diceMean(rank+1,6)*e.factor):0),0);
}
const massRules=[
  ['Holy Nova',4,6,30,Infinity,false],['Mass Healing Word',3,4,60,6,true],
  ['Mass Cure Wounds',5,8,30,6,false],['Mass Heal',9,0,60,Infinity,false]
];
const expectations=new Map();
function effectiveDice(n,sides,flat,gap,maximized){
  if(maximized)return Math.min(gap,n*sides+flat);
  const key=[n,sides,flat,gap].join('/');
  if(!expectations.has(key)){
    let p=[1];for(let i=0;i<n;i++){const next=Array(p.length+sides).fill(0);
      for(let a=0;a<p.length;a++)for(let j=1;j<=sides;j++)next[a+j]+=p[a]/sides;p=next;}
    expectations.set(key,p.reduce((a,x,i)=>a+x*Math.min(gap,i+flat),0));
  }
  return expectations.get(key);
}
export function massPlan(a,positions,origin,main,bonus,allow){
  const injured=positions.filter(x=>!x.target.dead&&x.target.hp<x.target.p.hp);
  if(!injured.length)return null;
  let best=null;
  for(const [name,base,sides,reach,limit,isBonus] of massRules){
    if(!allow.includes(name)||!a.w.spells[name])continue;
    if(!a.can(name,base))continue;
    const seen=new Set();
    for(let minimum=base;minimum<=9;minimum++){
      const pay=a.can(name,minimum);if(!pay)continue;
      const rank=pay[1],ba=isBonus&&!['intervention','grand','wish','wishArcanum'].includes(pay[0]);
      const payment=pay[0]+rank;if(seen.has(payment))continue;seen.add(payment);
      if(ba?!(a.bonus&&bonus):!main)continue;
      const dice=name==='Holy Nova'?rank-1:name==='Mass Healing Word'?rank-1:rank;
      const flat=(name==='Holy Nova'?0:a.p.prime)+(domain(a,'Life',3)&&pay[0]==='slot'?rank+2:0);
      const centers=name==='Mass Cure Wounds'?new Set([origin,...injured.flatMap(x=>[x.x,x.x-30,x.x+30]).filter(x=>Math.abs(x-origin)<=60)]):[origin];
      for(const center of centers){
        const patients=injured.filter(x=>Math.abs(x.x-center)<=reach)
          .sort((x,y)=>(y.target.p.hp-y.target.hp)-(x.target.p.hp-x.target.hp)).slice(0,limit);
        if(!patients.length)continue;
        let value=patients.reduce((sum,x)=>sum+(sides?effectiveDice(dice,sides,flat,x.target.p.hp-x.target.hp,
          domain(a,'Life',17)||x.beacon||domain(a,'Grave',3)&&x.target.hp===0):x.target.p.hp-x.target.hp),0);
        if(!sides)value=Math.min(700,value);
        // One slot and either the actor's main or bonus action. Resolve competing
        // non-area actions outside this function; break ties with the cheaper slot.
        const price=pay[0]==='slot'?rank:pay[0]==='intervention'?6:10;
        if(!best||value>best.value+1e-8||Math.abs(value-best.value)<=1e-8&&price<best.price)
          best={name,rank,pay,patients,ba,dice,sides,flat,value,price};
      }
    }
  }
  return best;
}
export function groupCast(a,plan,dice){
  a.pay(plan.name,plan.pay);if(plan.ba)a.bonus=false;
  const max=domain(a,'Life',17),rolled=plan.sides?(max?plan.dice*plan.sides:dice.sum(plan.dice,plan.sides)):0;
  let left=700,total=0,other=false;
  for(const p of plan.patients){
    const pts=plan.sides?(p.beacon||domain(a,'Grave',3)&&p.target.hp===0?plan.dice*plan.sides:rolled)+plan.flat:left;
    const got=healAmount(p.target,pts);if(!plan.sides)left-=got;total+=got;
    blessHealed(a,p.target,got,plan.rank);other||=got>0&&p.target!==a;
  }
  if(other&&domain(a,'Life',6)&&plan.pay[0]==='slot')healAmount(a,plan.rank+2);
  return total;
}
