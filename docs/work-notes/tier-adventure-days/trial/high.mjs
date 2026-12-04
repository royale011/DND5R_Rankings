import {all} from './actions.mjs';
import {enemy,object,offense,control} from './combat.mjs';
import {teams,fight,hold,document,procure,identify,out} from './scenes.mjs';
import {attuneRod,layout,staffReach,steps,walkTo,newTurn} from './finale.mjs';
import {nova,barrier,blessHealed,healAmount} from './healing.mjs';
import {plainAbility} from '../../published-coverage/official_feat_runtime.mjs';
const avg=(a,b)=>(Number(a)+Number(b))/2;
function healDragon(d,i,maxDice,patient,foes){
  const missing=patient.p.hp-patient.hp;
  const a=d.party[i],p=a.p;if(!missing)return 0;
  let best=null;
  function add(value,name,pay,n,s,flat,bonus=false){
    if(bonus&&!a.bonus)return;
    const useful=Math.min(value,missing);
    if(!best||useful>best.useful)best={useful,name,pay,n,s,flat,bonus};
  }
  for(const [name,k,face,fixed] of [['Power Word Heal',0,0,222],['Mass Heal',0,0,700],['Heal',0,0,70],
     ['Cure Wounds',2,8,0],['Healing Word',2,4,0]]){
    for(let r=d.w.spells[name].level;r<=9;r++){
      const pay=a.can(name,r);if(!pay)continue;const rank=pay[1];
      const n=k*rank;let flat=fixed||p.prime;
      if(name==='Heal')flat+=10*(rank-6);
      if(p.short==='Life'&&pay[0]==='slot')flat+=2+rank;
      if(p.short==='Alchemist'&&p.level>=5&&pay[0]==='slot')flat+=p.stat[3];
      add(flat+(maxDice||p.short==='Life'&&p.level>=17?face:(face+1)/2)*n,
          name,pay,n,face,flat,name==='Healing Word'&&pay[0]==='slot');
    }
  }
  if(a.lay)add(a.lay,'lay',null,0,0,a.lay,true);
  const charge=a.can('Holy Nova');
  if(charge){
    const rank=charge[1],n=rank-1,flat=p.short==='Life'&&charge[0]==='slot'?rank+2:0;
    add(n*(maxDice||p.short==='Life'&&p.level>=17?6:3.5)+flat,'Holy Nova',charge,n,6,flat);
  }
  if(a.healPool){const n=Math.min(a.healPool,p.short==='Celestial'?Math.max(1,p.stat[5]):Math.floor(p.level/2));add(n*(maxDice?6:3.5),'pool',null,n,6,0,true);}
  if(p.gear.has('potion')&&!a.used.has('potion'))add(maxDice?10:7,'potion',null,2,4,2);
  if(!best)return 0;
  if(best.name==='Holy Nova'){
    const before=patient.hp;
    a.pay(best.name,best.pay);const near=(d.battleIds||all).filter(j=>!d.party[j].away)
      .map(j=>({target:d.party[j],distance:j===i?0:15}));
    const enemies=foes.filter(e=>e.hp>0).map(e=>({target:e,distance:d.combatReach??30,
      save:dc=>simpleEnemySave(d,e,dc,2,i,true),
      take:amt=>{if(e.m.immune.includes('radiant'))return 0;const old=e.hp;
        e.hp=Math.max(0,e.hp-Math.floor(amt*(e.m.resist.includes('radiant')?.5:1)));return old-e.hp;}}));
    nova(a,best.pay,[{target:patient,distance:5,beacon:maxDice},...near],enemies,d.rd[i]);
    if(a.policy!==2)barrier(a);
    d.assigned(i,'dragon');return patient.hp-before;
  }
  if(best.pay)a.pay(best.name,best.pay);
  if(best.bonus)a.bonus=false;
  let n=best.flat+(maxDice||p.short==='Life'&&p.level>=17&&best.pay?best.n*best.s:d.rd[i].sum(best.n,best.s));
  n=Math.min(n,missing);if(best.name==='lay')a.lay-=n;if(best.name==='pool')a.healPool-=best.n;
  if(best.name==='potion')a.used.add('potion');
  healAmount(patient,n);
  if(best.pay){
    blessHealed(a,patient,n,best.pay[1]);
    if(n&&p.short==='Life'&&p.level>=6&&best.pay[0]==='slot')healAmount(a,best.pay[1]+2);
  }
  a.healBonus=best.bonus;d.assigned(i,'dragon');return n;
}
function icecrown(d){
  const participants=d.party.length===5?[0,1,2,3,4]:all;
  const intel=d.scout(all,18,{visible:true});
    if(!intel&&d.condition==='rush')fight(d,['Sister Svalna'],2);
  d.rest();let freed=false,portal=false;const aliveInitially=2;
  const dragon={p:{hp:222},hp:111,temp:0,dead:false};
  const foes=[enemy(d,'Lich'),enemy(d,'Lich')];
  let round=-1;const dreamTurn=new Map();
  const result=fight(d,foes,6,participants,{urgent:true,forceClose:false,
    operate:(day,i,r,enemies)=>{
      if(round!==r){round=r;portal=r>=2;
        if(freed&&enemies.length){for(let j=0;j<3;j++){
          const target=enemies.find(x=>x.hp>0);if(!target)break;
          const face=day.r.die(20);if(face===20||face!==1&&face+15>=target.m.ac)
            target.hp=Math.max(0,target.hp-day.r.sum(face===20?10:5,6)-9);
        }}
      }
      if(dragon.hp<=0||freed)return false;
      const a=day.party[i],max=dreamTurn.get(i)===r;
      const able=a.lay||a.healPool||a.can('Heal')||a.can('Cure Wounds')||a.can('Healing Word')||a.can('Mass Heal')||a.can('Power Word Heal')||a.can('Holy Nova');
      if(!max&&portal&&able&&d.policy===2&&!a.used.has('dream')&&!a.can('Heal')&&!a.lay){dreamTurn.set(i,r+1);a.used.add('dream');a.away=true;return true;}
      if(able&&(i===0||i===3)||max||a.p.gear.has('potion')&&d.policy===1){
        a.healBonus=false;const addition=healDragon(day,i,max,dragon,enemies);
        if(dragon.hp>=222)freed=true;
        if(max){a.away=false;return true;}
        return addition>0&&!a.healBonus;
      }
      return false;
    },
    enemyAction:(day,e,r)=>{
      if(dragon.hp>0&&!freed&&!e.lightning){
        // Each lich has one 2024 Chain Lightning casting here. It includes the
        // captive and up to three active heroes. Paid Counterspell is resolved first.
        e.lightning=true;let canceled=false;
        for(const i of day.choices(all)){
          const a=day.party[i];if(a.away||!a.react)continue;
          const q=a.can('Counterspell');if(!q)continue;
          a.pay('Counterspell',q);a.react=false;
          if(!simpleEnemySave(day,e,a.p.dc,2,-1,false,{urgent:true})){if(e.lr){e.lr--;usedLegendary(day,e);}else canceled=true;}break;
        }
        if(!canceled){const dam=day.r.sum(10,8),dealt=day.r.test(20,8)?Math.floor(dam/2):dam;
          const resisted=dragon.barrierPool>0&&dragon.temp===dragon.barrierPool?Math.floor(dealt/2):dealt;
          const temp=Math.min(dragon.temp,resisted);dragon.temp-=temp;dragon.barrierPool=dragon.temp;
          dragon.hp=Math.max(0,dragon.hp-resisted+temp);dragon.dead=!dragon.hp;
          for(const i of day.choices(all).filter(j=>!day.party[j].away).slice(0,3)){
            const a=day.party[i];a.hit(barbsTest(a,day.r,20,a.p.save[1])?Math.floor(dam/2):dam,day.r);
          }}
        return true;
      }return false;
    }});
  if(result.won&&dragon.hp>0&&!freed)for(let r=0;r<3&&dragon.hp<222;r++){
    d.tick();for(const i of d.choices(all))healDragon(d,i,false,dragon,[]);
  }
  freed=freed||dragon.hp>=222;
  const safe=result.foes.filter(e=>e.hp<=0).length===aliveInitially&&d.choices(all).length>0;
  const token=freed&&safe&&d.choices(all).length>0;
  return out(avg(freed,safe),token,freed,safe);
}
function truce(d){
  const [first,second]=teams(d);
  const needs=document(d,all,18), pledge=procure(d,first,17)||needs&&d.check(first,'Insight',17);
  let market=pledge&&d.talk(first,19,Number(needs),'market');
  if(!market&&d.policy===3){d.overnight();}else d.rest();
  const rights=identify(d,second,17)||d.scout(second,18,{visible:true});
  let hostages=rights&&d.talk(second,19,Number(needs),'hostages');
  if(!hostages&&d.policy===1)hostages=d.stealth(second,19)&&d.move(second,90,2);
  const neutral=market&&hostages&&!d.long&&(d.check(all,'Insight',18)||d.send(all,18));
  return out(0,.25*Number(market)+.25*Number(hostages)+.50*Number(neutral),market,hostages);
}
function evac(d){
  const [front,back]=teams(d);
  const routes=d.scout(all,17,{track:true,fallback:true});
  const ahead=routes||hold(d,front,['Gibbering Mouther'],3);
  const guard=hold(d,back,['Gibbering Mouther',...(d.condition==='rush'?['Gibbering Mouther']:[])],4);
  // Public narrow portal takes days. In the 24-hour project window 250 can pass
  // unescorted or 400 with the mouth secured. The wide toll gate delivers 500/750.
  const narrow=ahead?(guard?400:250):0;
  const deal=routes&&d.talk(all,20,0,'ferry');let bodies=ahead?(deal?750:500):narrow;
  if(!routes)bodies=narrow;
  // Only extra evacuees not already delivered count. Distinct exits require an
  // attuned fork, or a real diamond supplied on the open-equipment comparison.
  let more=0;d.tick();
  for(const i of d.choices(all)){
    const a=d.party[i];
    if(d.condition==='open'&&routes){
      const gate=a.can('Gate',0,{material:true});
      if(gate){a.pay('Gate',gate);more+=200;d.tick();}
    }
    if(routes)for(let k=0;k<4;k++){
      const shift=a.can('Plane Shift',0,{material:d.condition==='open'});
      if(!shift)break;a.pay('Plane Shift',shift);more+=8;d.tick();
      // The caster also crosses. A return journey must be paid before another load.
      const back=a.can('Plane Shift',0,{material:d.condition==='open'});if(!back)break;
      a.pay('Plane Shift',back);d.tick();
    }
  }
  bodies=Math.min(1000,bodies+more);return out(avg(ahead,guard),bodies/1000,guard,bodies/1000);
}
function workshop(d){
  const [body,front]=teams(d);const mapped=d.scout(body,18,{visible:true})||identify(d,body,20);d.rest();
  const b=enemy(d,'Archmage',{hp:99,unconscious:true});
  b.m={...b.m,hp:99,ac:12};const pillar=object(d,80,17,10),golem=enemy(d,'Iron Golem');
  let broken=false,bodyGone=false,ordinary=false,route=false;
  for(let r=1;r<=5;r++){
    d.tick();
    for(const i of d.choices(body)){
      if(!mapped&&r<3)continue;
      if(b.hp>0){offense(d,i,[b],true,{round:r,urgent:r>=4,ally:false,present:body});bodyGone=b.hp<=0;}
    }
    for(const i of d.choices(front)){
      const a=d.party[i];
      if(!broken){
        const pay=a.can('Dispel Magic');
        if(pay){a.pay('Dispel Magic',pay);if(plainAbility(a,19,a.p.prime+(a.p.short==='Abjurer'&&a.p.level>=10?a.p.pb:0),d.rd[i]))broken=true;}
        else if(d.policy===3&&a.can('Telekinesis')&&!golem.m.condition.includes('restrained')){
          const use=a.can('Telekinesis');a.pay('Telekinesis',use);
          broken=!simpleEnemySave(d,golem,a.p.dc,0,i,true,{urgent:true,ids:front,distance:30});
        }
        else{offense(d,i,[pillar],true,{round:r,urgent:r>=4,ally:false,present:front});broken=pillar.hp<=0;}
        if(broken){ordinary=true;d.assigned(i,'pillar');}continue;
      }
      if(ordinary&&!route&&(r>=4||d.policy===2)){
        route=a.p.speed>=45||d.check([i],'Athletics',16,{time:false})||!!d.cast([i],'Dimension Door',{job:'exit'});
      }else if(ordinary)offense(d,i,[golem],true,{round:r,urgent:r>=4,present:front});
    }
    if(golem.hp>0){
      const ids=d.choices(front);if(ids.length){
        const a=d.party[ids[d.r.die(ids.length)-1]];
        if(!ordinary){
          const dam=r===1?d.r.sum(10,8):d.r.sum(8,6);
          for(const j of ids){const target=d.party[j];target.hit(barbsTest(target,d.r,20,target.p.save[1])?Math.floor(dam/2):dam,d.r);}
        }else for(let n=0;n<2;n++){
          let face=d.r.die(20);const hit=f=>f===20||f!==1&&f+13>=a.p.ac;
          if(hit(face))face=sccSuccess(d,{kind:'attack',face,success:true,hostile:true,ids,target:golem,distance:5,
            alliesTogether:true,turnOwner:-1,critical:face===20,urgent:a.hp<=a.p.hp*.5,test:hit});
          if(hit(face))a.hit(d.r.sum(face===20?6:3,8)+7,d.r);
        }
      }
    }
    if(broken&&golem.hp<=0)route=true;
    if(broken&&bodyGone&&route)break;
  }
  return out(avg(broken,route),bodyGone&&broken,broken,bodyGone&&broken);
}
function relicChase(d){
  if(d.lv===17){
    const horn=d.talk(all,30,Number(d.condition==='open'&&d.party[0].p.gear.has('ring')),'unicorn');
    d.rest('safe');
    const casino=d.talk(all,19)||d.stealth(all,19);
    let piece=casino&&d.talk(all,22,0,'piece');
    if(!piece)piece=fight(d,['Windfall'],6,all,{urgent:true}).won;
    return out(piece,horn,piece,horn);
  }
  if(d.lv===18){
    const secret=d.talk(all,17)||d.check(all,'Insight',18);
    const trail=d.scout(all,18,{track:true,fallback:true,job:'trail'});
    if(!trail&&d.policy===3)d.rest();
    const ridge=trail&&d.stealth(all,17)||fight(d,['Glabrezu'],5,all).won;
    return out(ridge,secret,ridge,secret);
  }
  if(d.lv===19){
    const tower=d.policy===1||d.policy===3;
    let fallen=false;if(tower)fallen=identify(d,all,18)&&fight(d,['Thayan Warrior','Thayan Warrior'],3,all).won;
    const sealed=d.check(all,'Athletics',fallen?10:25,{job:'seal'});
    if(!fallen)d.rest();
    const kas=fight(d,['Kas the Betrayer'],6,all,{until:50,urgent:true,rod:sealed?1:-1});
    const bell=kas.won&&d.choices(all).length>=1&&d.move(all,65,1,'bell');
    return out(bell,sealed,bell,sealed);
  }
  // Retaining keys that are not the character's own property prevents attributing
  // the Rod, Chime, the known link to Grasp or a free plot transport to a class.
  let rod=7, bell=true;
  const holder=d.policy===2?0:1;let chimer=holder===0?3:2;
  attuneRod(d.party[holder]);
  if(d.condition==='rush'||d.condition==='beforeDawn'){
    // Party departs before dawn after having just used the Chime on Kas.
    bell=false;rod=4;
  }
  if(d.condition==='rodTwo')rod=2;
  let touched=0,chargesPaid=0,slotsPaid=0;
  function payGate(){
    if(rod>0){rod--;chargesPaid++;return true;}
    for(const i of d.choices(all)){
      const a=d.party[i];for(let r=6;r<a.slots.length;r++)if(a.slots[r]>0){a.slots[r]--;a.spent++;slotsPaid++;return true;}
    }
    return false;
  }
  const truth=document(d,all,18)||d.talk(all,25);
  if(truth&&payGate())touched++;
  const lord=enemy(d,'Death Knight');let reached=false;
  const crown=fight(d,[lord],6,all,{urgent:true,finished:()=>reached,
    onTurn:(day,i,r)=>{
      if(lord.hp<=0||lord.stunnedBy!==undefined&&day.party[lord.stunnedBy].con==='Hold Monster'){reached=true;return true;}
      if(r>2||day.policy===1||lord.m.condition.includes('paralyzed'))return false;
      const a=day.party[i],pay=a.can('Hold Monster');
      if(!pay)return false;a.pay('Hold Monster',pay);
      const save=simpleEnemySave(day,lord,a.p.dc,4,i,true,{urgent:true});
      if(!save){if(lord.lr){lord.lr--;usedLegendary(day,lord);}else{lord.stunnedBy=i;lord.stopped=1;}}
      return true;
    }});
  if((crown.won||reached)&&payGate())touched++;
  if(d.policy!==1)d.rest('safe');
  // Finding the feather in the expelled contents after one hour is an explicit fallback.
  if(d.choices(all).length&&payGate())touched++;
  d.gates=touched;d.gatePay=chargesPaid+slotsPaid;
  if(touched!==3||!bell)return out(0,0,touched/3,0,0);
  const kept=d.condition==='secretHigh'?15:d.condition==='secretLow'?2:[2,5,8,12][d.envSeed%4];
  const doors=identify(d,all,18)||d.check(all,'Investigation',18);
  for(const a of d.party){a.storyInspiration=kept>=3;a.storyHaste=kept>=11;a.storyCon=kept>=15;}
  // The prepared party may spread out to deny Vile Teleport a nearby victim. Once
  // a melee Rod wielder closes the gap a victim is present again.
  const board=layout(holder,chimer,doors);
  const vec=enemy(d,'Vecna the Archlich',{nearParty:true,sight:true,board});
  let canRing=false,line=doors,threshold=false;
  fight(d,[vec],doors?6:4,all,{until:50,urgent:true,rod:holder,finished:()=>canRing,
    onTurn:(day,i,r)=>{
      newTurn(day,vec,i);
      threshold||=vec.hp<=50;
      const a=day.party[i];
      if(day.party[chimer].hp<=0&&vec.hp<=50&&bell&&i!==chimer&&walkTo(board,i,board.pos[chimer],5))chimer=i;
      if(i===chimer){
        if(!line){line=kept>=7||day.check([i],'Investigation',16,{time:false})||r>=2;board.inRoom[i]=line;return true;}
        if(vec.hp<=50&&bell&&board.inRoom[i]){
          let close=walkTo(board,i,board.x,30);
          if(!close&&a.storyHaste){board.walk[i]+=2*a.p.speed;a.hasteStamp=day.at;close=walkTo(board,i,board.x,30);}
          if(close){canRing=true;bell=false;day.assigned(i,'chime');return true;}
        }
      }
      if(i===holder&&vec.hp>50&&!staffReach(day,vec,i)){
        // Normal Dash is the main action. A separate legal extra action can still
        // be used for an attack. Haste's extra Attack is restricted to a single hit.
        board.walk[i]+=a.p.speed*(a.storyHaste?2:1);
        const close=staffReach(day,vec,i,false);
        if(close&&a.storyHaste){a.hasteStamp=day.at;return false;}
        if(close&&a.surge){a.surge--;a.surgesUsed++;a.surgeStamp=day.at;return false;}
        return true;
      }
      return false;
    }});
  d.rodSwings=board.swings;d.teleportChases=board.chases;d.teleportHeals=board.heals;
  d.damaged=threshold||vec.hp<=50;d.ring=canRing;
  return out(canRing,canRing,touched/3,canRing,canRing);
}
function silver(d){
  const cult=d.stealth(all,13)||fight(d,['Cultist Fanatic','Ghoul'],3).won;
  const discern=d.check(all,'Insight',15)||d.talk(all,16);
  const orders=discern||cult&&procure(d,all,13)&&d.move(all,55,1);
  return out(cult,orders,cult,orders);
}
function amber(d){
  const statue=d.scout(all,17,{visible:true});if(statue)d.rest();
  const safe=d.stealth(all,17)||hold(d,all,['Arcanaloth'],3);
  const lore=safe&&(identify(d,all,17)||fight(d,['Flameskull','Flameskull','Flameskull'],4).won);
  return out(safe,lore,safe,lore);
}
function far(d){
  const road=d.scout(all,17,{track:true});if(!road)d.rest();
  const hero=fight(d,['Mind Flayer Prophet'],4,all,{urgent:true}).won||hold(d,all,['Mind Flayer'],3);
  const intact=hero&&(document(d,all,17)||d.move(all,85,2));
  return out(hero,intact,hero,intact);
}
function contracts(d){
  const terms=document(d,all,20);const fee=terms&&d.talk(all,20);
  const safe=d.stealth(all,18)||fight(d,['Horned Devil'],5).won;
  const free=fee||safe&&d.check(all,'Investigation',21,{job:'contract'});
  return out(safe,free,safe,free);
}
export const highScenes=[icecrown,truce,evac,workshop,relicChase];
export const outsideScenes=[silver,amber,far,contracts];
import {barbsTest,simpleEnemySave,sccSuccess,usedLegendary} from './barbs.mjs';
