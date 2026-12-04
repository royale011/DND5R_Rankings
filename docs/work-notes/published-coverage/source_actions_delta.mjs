/* Optional, source-keyed extensions to the frozen day and field engine. */
import * as base from './source_actions_runtime.mjs';
import {readFileSync} from 'node:fs';
export * from './source_actions_runtime.mjs';

let bodyTable;
function monster(e){
  if(!bodyTable)bodyTable=JSON.parse(readFileSync(new URL('./source-effects-target-sizes.json',import.meta.url),'utf8'));
  return {...bodyTable[e.m.name],...e.m};
}
const book=new WeakMap();
function delta(a){
  if(!a?.p?.publication)return null;
  if(!book.has(a.p))book.set(a.p,new Map(a.p.publication.rules.filter(r=>r.deltaOwner).map(r=>[r.name,r])));
  return book.get(a.p);
}
function has(a,n){return delta(a)?.has(n)??false;}
const turn=a=>a.special.ownerTurns??0;
const stat=(a,i)=>a.p.stat[i];
const prime=a=>a.p.prime;
const alive=a=>a&&a.hp>0&&!a.dead&&!a.away;
function state(a){return a.special.sourceDelta??={};}
function bank(a){return a.special.pubUsed??={};}
function available(a,key,limit){return limit-(bank(a)[key]??0);}
function pay(a,key,limit,n=1){
  if(available(a,key,limit)<n)return false;
  bank(a)[key]=(bank(a)[key]??0)+n;a.spent++;return true;
}
function roleDia(a){return a.p.level>=17?12:a.p.level>=11?10:a.p.level>=5?8:6;}
function draugr(a){const p=a.p;return {cap:p.level>=17?12:p.level>=13?10:p.level>=9?8:p.level>=5?6:4,die:roleDia(a)};}
function qty(a){return Math.ceil(a.p.level/2);}
function sickTarget(e){const beast=monster(e);return (Array.isArray(beast.size)?beast.size:[beast.size]).some(x=>['L','H','G','Large','Huge','Gargantuan'].includes(x));}
function comp(a,j){return ['Skeleton','Zombie','Construct','Undead'].includes(a.p?.cls)||!alive(a);}
function onFocus(a){return Math.max(1,a.p.level>=17?12:a.p.level>=11?10:a.p.level>=5?8:6);}
function typeOfCheck(s){return {Athletics:0,Acrobatics:1,Stealth:1,Sleight:1,Tools:1,Investigation:3,Arcana:3,Nature:3,History:3,Religion:3,Survival:4,Insight:4,Perception:4,Medicine:4,Persuasion:5,Intimidation:5,Deception:5,Performance:5}[s];}
function adjacentParty(d,i,j){if(i===j)return 0;if(d.geometry?.distance)return d.geometry.distance(i,j);return (d.combatReach??30)<=30?15:Math.abs(j-i)<=1?25:45;}
function namedPrototypes(a){return (a.p.publication?.prototypes??[]).map(v=>Array.isArray(v)?v:[v.name,v.rank]);}
function deltaHit(d,ac,bonus){const n=d.die(20);return n===20?2:n===1?0:n+bonus>=ac?1:0;}

// Return null to use the normal check. Fortune substitutes a distinct Luck
// check before any dice; it cannot receive Guidance, Help or other modifiers.
export function directSkill(day,ids,i,skill,dc,opt={}){
  const a=day.party[i];
  if(!alive(a)||!has(a,'Beyond Coincidence'))return null;
  const mod=stat(a,5)+2*a.p.pb,old=a.p.mod[skill]??0;
  if(mod<=old||a.p.floor[skill]+old>=dc||available(a,'lr/fortune',qty(a))<1)return null;
  pay(a,'lr/fortune',qty(a));const face=day.rd[i].die(20);
  if(face===20&&has(a,'Cup Half Full'))bank(a)['lr/fortune']=Math.max(0,bank(a)['lr/fortune']-1);
  return face+mod>=dc;
}
export function beforeSkill(day,ids,i,skill,dc,opt={}){
  const o=base.beforeSkill(day,ids,i,skill,dc,opt),a=day.party[i];
  if(!alive(a)||!delta(a)?.size)return o;
  if(has(a,'Instinctual Divination')&&['Arcana','Religion'].includes(skill)&&
     (opt.job==='evidence'||opt.study===true)){
    o.mod+=Math.max(0,(a.p.mod.Survival??0)-(a.p.mod[skill]??0));
  }
  const k=typeOfCheck(skill);
  if(has(a,'Virtuoso Skill')&&k!==undefined&&k!==5&&stat(a,5)>stat(a,k)&&
     state(a).virtuosoTurn!==turn(a)&&dc>(a.p.floor[skill]??1)+(a.p.mod[skill]??0)&&
     pay(a,'lr/virtuoso',Math.max(1,stat(a,5)))){
    state(a).virtuosoTurn=turn(a);o.mod+=stat(a,5)-stat(a,k);
  }
  if(has(a,'Siphoning Souls')&&dc>8+(a.p.mod[skill]??0)&&available(a,'lr/draugr',draugr(a).cap)>0){
    pay(a,'lr/draugr',draugr(a).cap);o.mod+=day.rd[i].die(draugr(a).die);
  }
  return o;
}
export const afterSkill=base.afterSkill;
export function fieldAid(a,dist,missing,main,bonus,d){
  const options=[base.fieldAid(a,dist,missing,main,bonus,d)].filter(Boolean);
  if(alive(a)&&has(a,'Aid Not Given')&&bonus&&a.bonus&&dist<=5){
    const die=onFocus(a),val=(die+1)/2+stat(a,4);
    options.push({name:'Aid Not Given',value:Math.min(missing,val),run(){if(!a.bonus)return 0;a.bonus=false;return Math.max(0,d.die(die)+stat(a,4));}});
  }
  return options.sort((u,v)=>v.value-u.value)[0]??null;
}
function recoverLiving(a,n){if(a.dead)return;const old=a.hp;a.hp=Math.min(a.p.hp,a.hp+n);if(a.hp>old){a.stable=false;a.failures=0;a.successes=0;}}
export function beforeAction(day,i,foes,near,opt={},helpers={}){
  const a=day.party[i],e=foes.find(q=>q.hp>0&&q.m.type!=='object');
  if(a?.p?.publication&&delta(a)?.size&&alive(a)&&!opt.extra&&!opt.rod&&e){
    const st=state(a),l=a.p.level,d=day.rd[i];
    if(st.lastStart!==turn(a)){
      st.lastStart=turn(a);
      if(has(a,'Survivor')&&a.hp<=a.p.hp/2)recoverLiving(a,Math.max(1,5+stat(a,2)));
    }
    if(has(a,'Eclipse of Ill Omen')&&a.bonus&&!a.con&&(near||day.combatReach<=60)&&
       (foes.length>=2||e.m.hp>=70)&&pay(a,'lr/eclipse',1)){
      a.bonus=false;a.con='Eclipse of Ill Omen';st.eclipseUntil=turn(a)+10;
    }
    if(has(a,'Aid Not Given')&&a.bonus){
      const ids=day.battleIds??[];const patients=ids.filter(j=>j!==i&&!day.party[j].dead&&day.party[j].hp<day.party[j].p.hp*.6&&adjacentParty(day,i,j)<=5)
        .sort((j,k)=>day.party[j].hp-day.party[k].hp);
      if(patients.length){a.bonus=false;recoverLiving(day.party[patients[0]],d.die(onFocus(a))+stat(a,4));}
      else if(a.hp<=a.p.hp*.65){a.bonus=false;recoverLiving(a,d.die(onFocus(a))+stat(a,4));}
    }
    if(has(a,'Finish the Hunt')&&sickTarget(e)&&(near||day.combatReach<=60)&&!e.invisible&&!e.sealed&&!e.board&&
       (e.hp<=100||e.hp>135)&&pay(a,'lr/finishHunt',1)){
      if(e.hp<=100)e.hp=0;else helpers.damage(e,d.sum(10,10)+30,'piercing');
      return true;
    }
    if(has(a,'Copycat')&&day.publicSite?.witnessIdentity&&a.inspire>0&&!st.copycat&&a.hp<=a.p.hp*.5){
      a.inspire--;a.spent++;a.temp=Math.max(a.temp,5);st.copycat=true;return true;
    }
  }
  return base.beforeAction(day,i,foes,near,opt,helpers);
}
export function weaponAdjust(day,i,e,near,opt={}){
  const o=base.weaponAdjust(day,i,e,near,opt),a=day.party[i];
  if(has(a,'Game Hunter')&&!opt.rod&&e&&sickTarget(e))state(a).confrontedSet=true;
  return o;
}
export function afterStrike(day,i,e,near,res,h={}){
  const a=day.party[i];
  if(alive(a)&&delta(a)?.size&&e&&e.m?.type!=='object'&&!res.rod&&e.hp>0&&res.previousHP>e.hp){
    const d=day.rd[i],p=a.p,l=p.level,critical=res.critical===true||res.critical===2?2:1,st=state(a),type=res.damageType||'mundane';
    if(has(a,'Brute Force')){const die=l>=20?10:l>=16?8:l>=10?6:4;h.damage(e,d.sum(critical,die),type);}
    if(has(a,'Devastating Critical')&&critical===2)h.damage(e,l,type);
    if(has(a,'Game Hunter')&&!near&&sickTarget(e)){
      if(st.gameTurn!==turn(a)){st.gameTurn=turn(a);st.gameHits=0;}
      if(st.gameHits<2){
        st.gameHits++;const raw=monster(e).size,sz=Array.isArray(raw)?raw:[raw];
        const picked=p.mode?.includes('Gargantuan')?'G':p.mode?.includes('Huge')?'H':'L';
        h.damage(e,d.sum(critical,sz.includes(picked)?8:4),'piercing');
      }
    }
    if(has(a,'Channel Essence')){
      const limit=4+[7,10,15,18].filter(k=>l>=k).length;
      if(pay(a,'sr/essence',limit))h.damage(e,d.sum(critical,6),type);
    }
    if(has(a,'Spell Hammer')&&near&&a.rageOn&&st.hammerTurn!==turn(a)){
      st.hammerTurn=turn(a);
      const old=a.tab['Rage Damage']||2,t=monster(e);
      // The normal Rage bonus is already part of the triggering weapon hit.
      h.damage(e,old*(t.legendary||t.spellcaster||e.summoned?2:1),type);
    }
    if(has(a,'Empower Sneak Attack')&&res.first&&st.absorbed&&st.absorbed.expires>=turn(a)&&res.sneakEligible===true){
      h.damage(e,d.sum(critical*st.absorbed.rank,6),'force');delete st.absorbed;
    }
  }
  base.afterStrike(day,i,e,near,res,h);
}
export function incomingDamage(day,i,amount,ctx={}){
  const ids=day.battleIds??[],a=day.party[i],d=day.rd[i];
  if(alive(a)&&has(a,'Death Knight')&&a.react&&amount>5&&pay(a,'lr/draugr',draugr(a).cap)){
    a.react=false;amount=Math.max(0,amount-d.die(draugr(a).die)-stat(a,2));
  }
  if(amount>5){
    for(const j of ids){
      const b=day.party[j];
      if(!alive(b)||!b.react||!has(b,'Bolstering Howl')||b.deafened||ctx.hearing===false)continue;
      b.react=false;amount=Math.floor(amount/2);break;
    }
  }
  return base.incomingDamage(day,i,amount,ctx);
}
export function saveAdjust(day,i,j,dc,roll,d,opt={}){
  // j is the ability-index; replace roll only when a feature explicitly names
  // the die, preserving the actual modifier and impossible-DC failures.
  const a=day.party[i],p=a.p;if(!alive(a))return roll;
  let out=roll;
  if(has(a,'Brutish Durability'))out+=d.die(6);
  if(has(a,'Increased Threshold')&&j===2&&!['Sorcerer','Fighter','Artificer'].includes(p.cls)&&!p.publication?.baseConProficient)out+=p.pb;
  const ids=day.battleIds??(opt.solo?[i]:day.party.map((_,j)=>j));
  if([3,4,5].includes(j)&&ids.some(k=>has(day.party[k],'Gestalt Anchor')&&alive(day.party[k])&&adjacentParty(day,i,k)<=10))out+=2;
  if(opt.spell)out+=Math.max(0,...ids.filter(k=>has(day.party[k],'Spell Shield')&&day.party[k].rageOn&&adjacentParty(day,i,k)<=30).map(k=>day.party[k].tab['Rage Damage']||2));
  if(out<dc){
    const k=ids.find(k=>k!==i&&alive(day.party[k])&&has(day.party[k],'Bend Reality')&&adjacentParty(day,i,k)<=30&&available(day.party[k],'sr/bendReality',1)>0);
    const replacement=20+(p.save[j]??0)-2*(a.exhaust??0);
    if(k!==undefined&&replacement>=dc&&pay(day.party[k],'sr/bendReality',1))out=replacement;
  }
  return out;
}
export function enemySaveFlags(day,e,caster,statIndex,ctx={}){
  let dis=false;
  const ids=day.battleIds??day.party.map((_,j)=>j);
  if((ctx.distance??day.combatReach??30)<=60)dis=ids.some(i=>{const a=day.party[i];return alive(a)&&has(a,'Eclipse of Ill Omen')&&a.con==='Eclipse of Ill Omen'&&state(a).eclipseUntil>turn(a);});
  return {disadvantage:dis};
}
export function afterEnemySave(day,e,statIndex,dc,originalPassed,d,ctx={}){
  if(!originalPassed||statIndex!==4)return originalPassed;
  const ids=day.battleIds??[];
  for(const i of ids){
    const a=day.party[i];if(!alive(a)||!a.react||a.channel<=0||!has(a,'Psychic Feedback')||(ctx.distance??day.combatReach??60)>30)continue;
    a.react=false;a.channel--;a.spent++;
    return d.die(20)+e.m.save[4]>=dc;
  }
  return originalPassed;
}
export function onLevelledCast(day,caster,rank,dist=30){
  const ids=day.battleIds??day.party.map((_,j)=>j);
  if(rank<1||dist>30)return;
  for(const i of ids){
    const a=day.party[i],st=state(a);
    if(!alive(a)||!a.react||!has(a,'Empower Sneak Attack')||st.absorbed?.rank>=rank&&st.absorbed.expires>=turn(a))continue;
    if(!pay(a,'lr/empowerSneak',Math.max(1,stat(a,3))))continue;
    a.react=false;st.absorbed={rank,expires:turn(a)+1};
  }
}
export function shortRestDelta(a){
  base.sourceRest(a);if(!a.p.publication)return;
  if(has(a,'Death Knight')&&bank(a)['lr/draugr']>0)bank(a)['lr/draugr']--;
}
export function offerSourceCast(a,n,min=0,opt={}){
  const sp=a?.w?.spells[n];
  if(sp&&has(a,'Arcane Prototype')&&(!a.rageOn&&a.hp>0)&&!(min>sp.level)){
    const entry=namedPrototypes(a).find(([name,rank])=>name===n&&rank>=min&&available(a,'lr/prototype/'+name,1)>0);
    if(entry)return ['deltaPrototype',entry[1],n];
  }
  // An optional chassis replacement requires a specifically declared sheet.
  if(sp&&has(a,'Variant Capstone: Improved Genius')&&a.p.publication.capstone==='Improved Genius'&&sp.level<=8&&sp.level>=min&&!a.rageOn&&available(a,'lr/maverickGenius',1)>0)return ['deltaGenius',sp.level,n];
  if(sp&&n==='Counterspell'&&a.rageOn&&has(a,'Sunder the Weave')&&a.react&&available(a,'sr/sunder',1)>0)return ['deltaSunder',3,n];
  return base.offerSourceCast(a,n,min,opt);
}
export function paySourceCast(a,n,payment){
  const [kind]=payment??[];
  if(!['deltaPrototype','deltaGenius','deltaSunder'].includes(kind))return base.paySourceCast(a,n,payment);
  if(kind==='deltaPrototype')pay(a,'lr/prototype/'+n,1);
  if(kind==='deltaGenius')pay(a,'lr/maverickGenius',1);
  if(kind==='deltaSunder'){pay(a,'sr/sunder',1);a.react=false;}
  if(a.w.spells[n]?.conc){a.con=n;a.rageOn=false;}
  return true;
}

