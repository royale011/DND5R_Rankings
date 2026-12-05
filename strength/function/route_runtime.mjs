/* Independent positions share a clock, not a character's resources.
   The caller passes the actual prepared and paid actor for that trial. */
export function level(p, cls) {
  return p.named ? p.named.class_levels[cls] || 0 : p.cls === cls ? p.level : 0;
}
function count(d, key, n=1) { d.w.sceneCount?.(key,n); }
const live = a => a.hp > 0 && !a.dead && !a.incapacitated && !a.special?.incapacitated;
const dashBonus = p => level(p,'Rogue')>=2 || level(p,'Monk')>=2 ||
  level(p,'Expert Sidekick')>=2 || level(p,'Treasure Hunter')>=2 ||
  level(p,'Ranger (Revised)')>=8 || level(p,'Champion')>=1;

export function roving(p) {
  // The Ranger loadout's non-heavy armour and +10 speed are already paid.
  return level(p,'Ranger')>=6 && p.speed>=40;
}

function useSpell(d,a,name,min=0) {
  const payment=a.can(name,min);
  if(!payment || !a.pay(name,payment))return false;
  count(d,name+'/'+payment[0]+'/'+payment[1]);
  return true;
}

export function arrive(d,a,dist) {
  // One announced setup turn at the starting point. On the clock the
  // operator must reach the site AND have an action left for the task.
  const p=a.p, speed=p.speed;
  if(!live(a))return 0;
  if(speed>=dist)return 1;
  const reach=(key)=>{count(d,key);return 1;};
  if(a.bonus&&dashBonus(p)&&2*speed>=dist){
    if(level(p,'Champion'))a.used.add('Surge of Vigour');
    a.bonus=false;return reach('bonusDash');
  }
  if(level(p,'Fighter')>=2&&a.surge&&2*speed>=dist){
    a.surge--;return reach('surgeDash');
  }
  if(level(p,'Fighter')>=5&&a.wind&&a.bonus&&speed*(a.surge?2:1)+Math.floor(speed/2)>=dist){
    if(speed+Math.floor(speed/2)<dist)a.surge--;
    a.wind--;a.bonus=false;return reach('shift');
  }
  if(level(p,'Barbarian')>=7&&a.rages&&a.bonus&&speed+Math.floor(speed/2)>=dist){
    a.rages--;a.bonus=false;a.rageOn=true;return reach('pounce');
  }
  if(d.window && level(p,'Paladin')>=5 && !a.used.has('Faithful Steed') && dist<=120){
    // Summon during setup and mount before the start. Mount spends its dash.
    a.used.add('Faithful Steed');return reach('steed');
  }
  if(level(p,'Druid')>=2&&a.wild&&a.bonus&&dist<=(level(p,'Druid')>=8?80:60)){
    // Same known ground/flight forms as the ordinary mobility panel.
    a.wild--;a.bonus=false;return reach('wildShape');
  }
  if(d.window&&speed+10>=dist&&useSpell(d,a,'Longstrider'))return 1;
  if(a.bonus){
    for(const [spell,feet] of [['Jump',speed+20],['Expeditious Retreat',2*speed],['Misty Step',speed+30]]){
      if(feet<dist)continue;
      const pay=a.can(spell);
      if(!pay || ['wish','wishArcanum','intervention','grand'].includes(pay[0]))continue;
      if(useSpell(d,a,spell)){a.bonus=false;return 1;}
    }
    if(p.flags?.teleport?.some(v=>speed+parseInt(v)>=dist)&&!a.used.has('jump')){
      a.used.add('jump');a.bonus=false;return reach('printedMove');
    }
  }
  if(d.window && dist<=60 && useSpell(d,a,'Fly'))return 1;
  if(d.window && 4*speed>=dist && useSpell(d,a,'Haste'))return 1;
  if(d.window && speed+10+30>=dist && a.can('Longstrider') && a.can('Misty Step')){
    if(useSpell(d,a,'Longstrider')){
      a.round();
      if(useSpell(d,a,'Misty Step')){a.bonus=false;return 1;}
    }
  }
  return 0;
}

export function assist(d,a,dist) {
  const p=a.p, expert=level(p,'Expert Sidekick');
  // The ally attacks after the helper. Only an actually available scout can
  // start in position. A newly summoned Wild Companion pays for its own turn.
  if(expert && a.bonus && dist<=2*p.speed+(expert>=6?30:5)){
    a.bonus=false;count(d,'help/expert');
    if(dist>p.speed+(expert>=6?30:5))count(d,'help/dash');
    return {edge:true,add:expert>=11?d.r.sum(expert>=20?2:1,6):0};
  }
  if(d.window && (p.ritual.has('Find Familiar')||a.prepared.has('Find Familiar')||p.mastery.has('Find Familiar'))){
    count(d,'help/familiar');return {edge:true,add:0};
  }
  if(d.window && level(p,'Druid')>=2 && a.wild>0 && dist<=60){
    a.wild--;count(d,'help/wildCompanion');return {edge:true,add:0};
  }
  // The ordinary operator may spend the main action too. No additional
  // action is required on this attack-support post.
  if(dist<=p.speed+5 || (a.bonus&&dashBonus(p)&&dist<=2*p.speed+5)){
    if(dist>p.speed+5)a.bonus=false;
    count(d,'help/ordinary');return {edge:true,add:0};
  }
  return {edge:false,add:0};
}

export function wind(d,a){
  const p=a.p, fighter=level(p,'Fighter'),sidekick=level(p,'Warrior Sidekick');
  if(!live(a)||!a.bonus||a.hp>=p.hp)return;
  if(fighter&&a.wind>0)a.wind--;
  else if(sidekick>=2&&!a.used.has('postWind'))a.used.add('postWind');
  else return;
  a.bonus=false;const gain=Math.min(p.hp-a.hp,d.r.die(10)+(fighter||sidekick));
  a.hp+=gain;count(d,'wind');count(d,'windHP',gain);
}

export function dispel(d,a,rank){
  const old=a.can('Dispel Magic'),high=a.can('Dispel Magic',rank);
  if(old && old[1]<rank && high?.[0]==='slot' && high[1]>=rank){
    if(!a.pay('Dispel Magic',high))throw Error('unpaid high Dispel Magic');
    count(d,'dispel/'+high[1]);return true;
  }
  return false;
}

export function crew(d,a,spread,missing,dc,fn){
  const {fresh,healing,area,castGroup,medicine,endTurn}=fn;
  const p=a.p,max=2*missing;
  const group=[0,1,2].map(i=>({x:spread?(i-1)*45:10,target:{p:{hp:max},hp:missing,dead:false}}));
  let here=0;
  const gap=x=>Math.max(0,x.target.p.hp-x.target.hp);
  const move=(to,speed)=>here+Math.sign(to-here)*Math.min(speed,Math.abs(to-here));
  const plan=d.w.crewPolicy??0;
  for(let turn=0;turn<3;turn++){
    const open=group.filter(x=>gap(x)>0);
    if(!open.length||!live(a))break;
    fresh(d);
    let best=null,where=here;
    if(plan!==2)for(const pos of new Set([here,...group.map(v=>move(v.x,p.speed))])){
      const option=area(group,pos);
      if(option&&(!best||option.value>best.value)){best=option;where=pos;}
    }
    // Select among largest deficit, nearest first and a sweep from one end.
    // Each route carries its own physical position and remaining pool forward.
    const order=plan===1?(x,y)=>Math.abs(x.x-here)-Math.abs(y.x-here)||gap(y)-gap(x):
      plan===2?(x,y)=>x.x-y.x:(x,y)=>gap(y)-gap(x);
    const v=open.sort(order)[0];
    if(best&&best.patients.length>=2&&best.value>Math.min(gap(v),8+p.prime)){
      here=where;castGroup(best);count(d,'groupCast');
    }else{
      const start=here;here=move(v.x,p.speed);
      let main=true;
      const canDash=a.lay>0 || (p.gear.has('potion')&&!a.used.has('potion'));
      if(Math.abs(here-v.x)>5 && a.bonus && canDash && Math.abs(here-v.x)<=p.speed+5 &&
         (a.lay>0||(!a.can('Healing Word')&&!a.can('Heal')&&!a.can('Power Word Heal')))){
        here=move(v.x,p.speed);main=false;count(d,'healingDash');
      }
      if(Math.abs(here-start)>p.speed*(main?1:2))throw Error('movement overrun');
      const dist=Math.abs(here-v.x),before=a.lay;
      // A Dash spends the main action. In this branch the only remaining
      // actions are the explicitly paid bonus-action touch abilities.
      let h=0;
      if(!main){
        if(dist>5||!a.bonus)throw Error('unreachable bonus heal');
        if(a.lay){h=Math.min(gap(v),a.lay);a.lay-=h;}
        else {a.used.add('potion');h=Math.min(gap(v),d.r.sum(2,4)+2);count(d,'potion');}
        a.bonus=false;
      }else{
        h=healing(v,dist);
        if(!h&&dist<=5&&p.short==='Mercy'&&level(p,'Monk')>=3&&a.focus){
          a.focus--;h=d.r.die(6+2*[5,11,17].filter(x=>level(p,'Monk')>=x).length)+p.stat[4];
        }
        if(!h&&dist<=5&&medicine(dc))h=1;
      }
      if(before>a.lay){count(d,'lay');count(d,'layHP',before-a.lay);}
      if(a.lastMaxLoss&&main)v.target.p.hp=Math.max(1,v.target.p.hp-a.lastMaxLoss);
      v.target.hp=Math.min(v.target.p.hp,v.target.hp+h);
    }
    endTurn(a);
  }
  return group.reduce((sum,x)=>sum+Math.min(missing,Math.max(0,x.target.hp-missing)),0)/(3*missing);
}

export function dexHalf(d,a,damage,test){
  const p=a.p, fighter=level(p,'Fighter'),monk=level(p,'Monk'),warrior=level(p,'Warrior Sidekick');
  const ready=live(a),advantage=ready&&level(p,'Barbarian')>=2;
  if(advantage)count(d,'danger');
  let ok=test(p.save[1],Number(advantage));
  if(!ok&&ready){
    const spent=a.special.routeRerolls??0;
    if(fighter>=9&&spent<1+Number(fighter>=13)+Number(fighter>=17)){
      a.special.routeRerolls=spent+1;count(d,'indomitable');ok=test(p.save[1]+fighter,0);
    }else if(warrior>=11&&spent<1+Number(warrior>=18)){
      a.special.routeRerolls=spent+1;count(d,'warriorReroll');ok=test(p.save[1],0);
    }else if(monk>=14&&a.focus>0&&d.w.extraFocus){
      a.focus--;count(d,'focusReroll');ok=test(p.save[1],0);
    }
  }
  if(ready&&Math.max(monk,level(p,'Rogue'),level(p,'Expert Sidekick'),level(p,'Gunslinger'))>=7){
    count(d,'evasion');return ok?0:Math.floor(damage/2);
  }
  return ok?Math.floor(damage/2):damage;
}

export function rite(d){
  const a=d.party[0],lv=level(a.p,'Warlock');
  if(!lv||lv<2||!live(a)||a.used.has('routeCunning'))return false;
  const max=a.p.named?a.p.named.pact.count:a.p.slots.reduce((x,y)=>x+y,0);
  const idx=a.p.named?-1:a.slots.findIndex((v,i)=>v<a.p.slots[i]);
  const left=a.p.named?a.namedPact:idx<0?max:a.slots[idx];
  const add=Math.min(max-left,Math.ceil(max/2));
  if(add<=0)return false;
  a.used.add('routeCunning');d.tick();
  if(a.p.named)a.namedPact+=add;else a.slots[idx]+=add;
  count(d,'magicalCunning');count(d,'pactSlots',add);return true;
}
