/* Bounded encounter slices. Each participant has a position, one normal turn
   and a shared day ledger; reaching a mission deadline can beat fighting to 0. */
import {clip} from './actors.mjs';
import * as parity from '../../published-coverage/parity_actions.mjs';
import {plan as parityPlan,feature as parityState,turn as parityTurn,ownerTurns as parityTurnOwner,gap as parityGap,resist as parityResist,sourceData as printedTarget} from '../../published-coverage/parity_pool.mjs';
import * as wl from '../../published-coverage/warlord_runtime.mjs';
import {summerReady,summerPlan,summerCast} from '../../published-coverage/book-extra-wind.mjs';
import {massPlan as ordinaryHealingPlan} from './healing.mjs';
import {encounterPets,companionTurn,intercept} from '../../published-coverage/companions.mjs';
import {holds} from '../../published-coverage/concentration.mjs';
import {finishCommandedTurn} from '../../published-coverage/commanded_turn.mjs';
import {beforeAction,weaponAdjust,afterStrike,nextAttackEdge,incomingDamage,incomingAttack,enemySaveFlags,afterEnemySave,onLevelledCast,damageTaken,enemyStart,allowSneak,spellDC,extraCantripTargets} from '../../published-coverage/source_actions_delta3.mjs';
import {all} from './actions.mjs';
import {staffReach,rebuke,vileTeleport,steps,walkTo} from './finale.mjs';
import {nova,novaValue,barrier,healAmount,singleSpellHealing,placePrayer,hasAtonement,damagingCast,endTurn} from './healing.mjs';
import {barbs,spendBarbsAdv} from './published-spells.mjs';
import {barbsAvailable,barbsFace,barbsTest,barbsTurn,hostileCheck,sccSuccess,simpleEnemySave,usedLegendary} from './barbs.mjs';
import {barbsMode} from './barbs-profiles.mjs';
import {resetTactical,bufferingStrike,paidChoice} from '../../published-coverage/official_feat_runtime.mjs';
const FULL=new Set(['Bard','Cleric','Druid','Sorcerer','Warlock','Wizard','Artificer']);
const STR=new Set(['Barbarian','Paladin','Guard']);
const ray = {
  'Meteor Swarm':[9,40,6,0,0,'dex','meteor',true,4], 'Disintegrate':[6,10,6,3,40,'dex','force',false,1],
  'Chain Lightning':[6,10,8,0,0,'dex','lightning',true,4], 'Fireball':[3,8,6,1,0,'dex','fire',true,6],
  'Lightning Bolt':[3,8,6,1,0,'dex','lightning',true,2],
  'Synaptic Static':[5,8,6,0,0,'int','psychic',true,5], 'Shatter':[2,3,8,1,0,'con','thunder',true,3],
  'Conjure Barrage':[3,5,8,1,0,'dex','force',true,5],
  'Dissonant Whispers':[1,3,6,1,0,'wis','psychic',true,1],
  'Magic Missile':[1,3,4,1,1,'auto','force',false,1],
  'Astral Flood':[3,4,10,1,0,'dex','radiant',true,3],
  'Magnify Gravity':[1,2,8,1,0,'con','force',true,3],
  'Gravity Sinkhole':[4,5,10,1,0,'con','force',true,4]
};
const statIndex={str:0,dex:1,con:2,int:3,wis:4,cha:5};
const natHit=(face,bonus,ac)=>face===20||face!==1&&face+bonus>=ac;
function effect(m,type){
  if(type==='meteor')return (effect(m,'fire')+effect(m,'bludgeoning'))/2;
  return (m.immune.includes(type)?0:m.resist.includes(type)?.5:1)*(m.windowVulnerable?.includes(type)?2:1);
}
function reduceHP(e,hp,type,owner='self',flags={}){
  const factor=e.parityDay?.parityActive&&hp>0?parity.damageFactor(e,type,effect(e.m,type),flags):effect(e.m,type);
  const dmg=wl.absorbGraceTemp(e,damageTaken(e,Math.floor(Math.max(0,hp)*factor),type));
  if(dmg<(e.threshold||0))return 0;
  const was=e.hp;e.hp=Math.max(0,e.hp-dmg);if(e.lossLedger)e.lossLedger[owner]+=(was-e.hp);
  if(e.parityDay?.parityActive&&was>e.hp)parity.afterDamage(e,was-e.hp,flags,parityHooks(e.parityDay));
  if(dmg>0&&e.stingSleep)e.stingSleep=false;
  if(type==='radiant'&&dmg)e.radiant=true;return dmg;
}
const bodyDamage=(e,amount,type)=>reduceHP(e,amount,type,'body');
function attackRoll(d,bonus,ac,adv=0,crit=20,actor=null,target=null){
  if(actor?.special?.precognition)bonus+=parity.psi.precognition(actor);
  const n=barbsFace(actor,d,adv);
  if(target&&actor&&n>1&&n<crit&&n+bonus<ac&&parity.attackMiss(actor,target,n,bonus,ac))return 1;
  const result=n>=crit?2:natHit(n,bonus,ac)?1:0;
  if(!result&&actor)parity.kindred.failedTest(actor);return result;
}
export {attackRoll,reduceHP};
function monsterSave(day,e,dc,attribute,magic=false,owner=-1,spell=''){
  day.sccReversedSave=null;
  if(day.parityActive)dc=parity.savePressure(day,e,dc,attribute,magic,owner,spell);
  if(e.parityScream&&(attribute===0||attribute===1))return false;
  if(e.stingSleep&&(attribute===0||attribute===1))return false;
  if(day.warlordActive&&wl.terrorState(e)==='paralyze'&&(attribute===0||attribute===1))return false;
  let n=day.r.die(20);
  const initialPassed=n+e.m.save[attribute]>=dc;
  const dread=e.dreadOwner&&e.dreadOwner.special.ownerTurns<e.dreadUntil;
  const maul=(attribute===0||attribute===2)&&e.parityFleshMaulExpiry>(e.parityStarts||0);
  if(maul)delete e.parityFleshMaulExpiry;
  const opposite=maul||day.publicParty&&enemySaveFlags(day,e,owner,attribute).disadvantage||
    day.parityActive&&(parity.ill.hasSaveDisadvantage(e,attribute)||spell&&
      (parity.other.eye(day.party[owner],e,spell)||parity.bh.sapping(day.party[owner],e,spell)))||
    e.parityRabbit&&parityTurnOwner(e.parityRabbit.by)<e.parityRabbit.until;
  if(dread||opposite){if(dread)e.dreadOwner=null;if(!(magic&&e.m.mr))n=Math.min(n,day.r.die(20));}
  else if(magic&&e.m.mr&&n+e.m.save[attribute]<dc)n=Math.max(n,day.r.die(20));
  if(n+e.m.save[attribute]>=dc&&day.canBarb){
    const mode=barbsMode(day.w);
    if(mode==='legacy'&&(day.combatReach??60)<=60)n=barbs(day,day.r,owner,n,day.battleIds||[owner].filter(i=>i>=0));
    if(mode==='on')n=sccSuccess(day,{kind:'save',target:e,board:e.board,face:n,success:true,hostile:true,
      urgent:e.hp>0&&e.m.cr>=day.lv/2,unresolvedAdvantage:!dread&&!opposite&&magic&&e.m.mr&&initialPassed,
      turnOwner:day.sccTurn??owner,test:face=>face+e.m.save[attribute]>=dc});
  }
  const passed=n+e.m.save[attribute]>=dc;
  return day.publicParty?afterEnemySave(day,e,attribute,dc,passed,day.r):passed;
}
function parityHooks(day){
  return day.parityHandlers??={damage:reduceHP,estimate:damageEstimate,attack:attackRoll,markSpell:spellHit,
    save:(e,dc,attr,magic,i,opt={})=>{
      const ok=monsterSave(day,e,dc,attr,magic,i,opt.spell||'');
      if(!ok&&e.lr&&(opt.hard||opt.expected>=e.hp*.35)){e.lr--;usedLegendary(day,e);return true;}
      return ok;
    },
    strike:(d,i,e,near)=>physical(d,i,e,near,{extra:'single',round:d.parityRound||1}),
    canStrike:(d,i,e,near)=>{
      const a=d.party[i],close=near??parityGap(d,i,e,false)<=5,w=rawAttack(a.p,close);
      return close||!w&&parityGap(d,i,e,false)<=80||w&&w.range>=parityGap(d,i,e,false);
    },
    reactionCantrip:(d,i,e)=>{
      const a=d.party[i],near=parityGap(d,i,e,false)<=5;
      const q=attackCantrip(d,i,[e],near);if(!q||!q[1]||q[1][1]*(q[1][2]+1)/2<=damageEstimate(a.p,near,e.m))return false;
      doAttackCantrip(d,i,[e],near,q,d.parityRound||1);return true;
    }};
}
function partySave(day,i,d,dc,modifier,attribute,ctx={}){
  const a=day.party[i];if(!day.parityActive)return barbsTest(a,d,dc,modifier);
  const face=barbsFace(a,d,parity.saveEdge(a,attribute,ctx));
  return parity.afterSave(day,i,face,modifier,dc,{attribute,...ctx})>=dc;
}
function cantrip(p){
  const multi=1+[5,11,17].filter(k=>p.level>=k).length;
  if(p.cls==='Warlock')return [multi,1,10,p.level>=2?p.prime:0,'force','attack'];
  if(p.cls==='Cleric')return [1,multi,8,p.level>=7?p.prime:0,'radiant','dex'];
  if(p.cls==='Bard')return [1,multi,6,0,'psychic','wis'];
  if(p.cls==='Druid')return [1,multi,8,p.level>=7?p.prime:0,'radiant','attack'];
  return [1,multi,p.cls==='Wizard'?8:10,0,p.cls==='Wizard'?'cold':'fire','attack'];
}
function weapon(p,near){
  const w=rawAttack(p,near);if(w)return [w.flat,w.die];
  let mod=p.stat[STR.has(p.cls)?0:1],die=near?8:6;
  if(p.cls==='Barbarian')die=near?12:6;
  if(p.cls==='Monk')die=near?6+2*[5,11,17].filter(l=>p.level>=l).length:6;
  if(p.cls==='Fighter'||p.cls==='Ranger'||p.cls==='Guard')die=8;
  if(['Artificer','Wizard','Sorcerer','Cleric','Druid','Warlock','Bard'].includes(p.cls))mod=near?Math.max(p.stat[0],p.stat[1]):p.stat[1];
  if(p.short==='Armorer'||p.short==='Battle Smith')mod=p.prime;
  if(p.short==='Bladesinger'&&p.level>=3&&near)mod=p.prime;
  if(p.cls==='Ref'||p.cls==='Guide')die=6;
  return [mod,die];
}
const has=(p,tag)=>p.tags.has(tag);
function damageEstimate(p,near,target){
  const [m,d]=weapon(p,near);
  let base=p.atts*(d/2+.5+m)*(clip((21+p.pb+m-target.ac)/20,.05,.95));
  if(p.cls==='Rogue')base+=3.5*Math.ceil(p.level/2)*.70;
  if(p.cls==='Monk'&&near)base+=d/2+m;
  if(FULL.has(p.cls)){const [n,k,s,f,type]=cantrip(p);base=Math.max(base,.65*n*(k*(s+1)/2+f)*effect(target,type));}
  return base;
}
function chooseSpell(a,foes,near,desperate,reach){
  const p=a.p,target=foes[0].m;
  const base=damageEstimate(p,near,target);
  const limit=a.policy===2&&!desperate?Math.max(1,Math.floor(p.level/4)):9;
  let best=null,value=base*1.04;
  // Always choose using visible enemies and remaining slots before seeing a save.
  for(const [n,rule] of p.offense){
    const [min,dice,sides,up,flat,stat,ty,half,cap]=rule;
    if((n==='Magnify Gravity'||n==='Gravity Sinkhole')&&
        (p.short!=='Graviturgy'||!a.prepared.has(n)))continue;
    if(rule[9]!==undefined&&rule[9]<(a.windowTargetGap??(near?5:reach??60)))continue;
    if(n==='Astral Flood'&&!near)continue;
    if(min>limit)continue;
    const ordinary=a.can(n);if(!ordinary)continue;
    const surge=p.publication?.magusSurge&&up>0&&(desperate||a.policy===1)?a.can(n,0,{surgeOnly:true}):null;
    const payments=surge&&ordinary[0]!==surge[0]&&surge[1]>ordinary[1]?[ordinary,surge]:[ordinary];
    let eligible=rule[11]?.length?foes.filter(e=>rule[11].includes(e.m.type)):foes;
    if(n==='Psychic Scream')eligible=eligible.filter(e=>e.sight!==false&&e.m.type!=='object'&&(e.m.int??printedTarget(e).int??10)>2);
    const count=Math.min(eligible.length,cap);if(!count)continue;
    const enemy=eligible[0],defender=enemy.m;
    const f=stat==='auto'?1:stat==='attack'?clip((21+p.prime+p.pb-defender.ac)/20,.05,.95):clip((p.dc-1-defender.save[statIndex[stat]])/20);
    for(const pay of payments){
      if(['wish','wishArcanum','grand'].includes(pay[0])&&!desperate)continue;
      const faces=(dice+up*Math.floor((pay[1]-min)/(rule[10]||1)))*(sides+1)/2+flat;
      const v=Math.min(enemy.hp,faces*(f+(half?.5:0)*(1-f))*effect(defender,ty))*count;
      const price=.45*pay[1]*(desperate?.25:a.policy===1?.5:1);
      if(v-price>value){best=[n,rule,pay];value=v-price;}
    }
  }
  return best;
}
export function readyCombat(p){
  p.offense=Object.entries(ray).filter(([n])=>p.known.has(n)||p.flex.has(n)||p.longBook.includes(n)||p.shortBook.includes(n)||
    p.readyDI||p.known.has('Wish')||p.arcanum.has('Wish'));
  if(p.publication){
    const existing=new Set(p.offense.map(row=>row[0]));
    for(const r of p.publication.rays){
      if(existing.has(r.name)||r.action!=='action')continue;
      const gates=Object.keys(r.levelDice||{}).map(Number).filter(l=>l<=p.level);
      const dice=gates.length?r.levelDice[Math.max(...gates)]:r.dice*(r.scale?1+[5,11,17].filter(l=>p.level>=l).length:1);
      const canBonus=r.rank===0&&p.cls==='Spellcaster Sidekick'&&p.level>=6?p.prime:0;
      p.offense.push([r.name,[r.rank,dice,r.faces,r.up,canBonus,r.stat,r.type,r.half,r.cap,r.reach,r.upEvery||1,r.allowedTypes]]);
    }
  }
  if(p.known.has('Psychic Scream')||p.flex.has('Psychic Scream')||p.longBook.includes('Psychic Scream')){
    p.offense=p.offense.filter(([name])=>name!=='Psychic Scream');
    p.offense.push(['Psychic Scream',[9,14,6,0,0,'int','psychic',true,10,90]]);
  }
}
function spellHit(day,i,choice,foes){
  const a=day.party[i],p=a.p,d=day.rd[i], [n,s,pay]=choice;
  if(n==='Psychic Scream')foes=foes.filter(e=>e.sight!==false&&e.m.type!=='object'&&(e.m.int??printedTarget(e).int??10)>2);
  if(s[11]?.length)foes=foes.filter(e=>s[11].includes(e.m.type));
  if(!foes.length)return;
  if(day.recordArea&&foes.length>=2&&s[8]>1)day.areaAttempted=true;
  a.pay(n,pay);const [min,k,die,up,flat,stat,ty,half,count]=s;
  const actualCount=day.publicParty&&min===0?extraCantripTargets(a,{isApothecary:p.cls==='Apothecary',baseTargets:count,damageType:ty,visibleInRange:foes.length}):count;
  if(day.recordArea&&foes.length>=2&&actualCount>1)day.areaAttempted=true;
  const currentDC=p.publication?spellDC(a,n,p.dc,{singleTarget:actualCount===1,requiresSave:!['attack','auto'].includes(stat),important:foes[0].m.cr>=p.level/2}):p.dc;
  if(day.publicParty)onLevelledCast(day,i,pay[1],day.combatReach??30,{paymentType:pay[0]});
  const rank=pay[1];const targ=foes[0];
  if(targ.m.name==='Vecna the Archlich'&&targ.reactions>0&&targ.sight&&!targ.reacted){
    targ.reactions--;targ.reacted=true;
    if(rank<=4||hostileCheck(day,targ,day.r,6,10+rank,{turnOwner:i})){a.hit(day.r.sum(3,6),d);return;}
  }
  const extraDarts=n==='Magic Missile'&&p.publication?Math.max(0,...p.publication.rules.filter(q=>q.kind==='spellRider'&&q.spell===n).map(q=>q.extraProjectiles||0)):0;
  const dice=k+up*Math.floor((rank-min)/(s[10]||1))+extraDarts;
  let dmg=stat==='auto'?dice*(d.die(die)+flat):(parityPlan(a)?.family==='psion'?parity.psi.psychicRoll(day,i,dice,die,targ,ty):d.sum(dice,die))+flat;
  if(p.short==='Evoker'&&p.level>=10&&['Magic Missile','Shatter','Fireball','Lightning Bolt','Chain Lightning','Meteor Swarm'].includes(n))dmg+=p.stat[3];
  if(p.short==='Artillerist'&&p.level>=5&&a.prepared.has(n)&&n!=='Wish')dmg+=d.die(8);
  if(p.short==='Tempest'&&a.channel>0&&['lightning','thunder'].includes(ty)){a.channel--;dmg=dice*die+flat;}
  let dealt=0;
  const enervatingCandidate=min>0&&parityPlan(a)?.family==='illrigger'?foes[0]:null;
  for(let z=0;z<Math.min(actualCount,foes.length);z++){
    if(stat==='attack'){
      const e=foes[z],h=attackRoll(d,p.prime+p.pb,e.m.ac,0,20,a,e);
      if(h){const was=e.hp,enervating=e===enervatingCandidate&&parity.ill.enervate(a,n,e,rank,dmg);
        dealt+=reduceHP(e,(h===2?d.sum(2*dice,die)+flat:dmg)+parity.bh.hexblade(a,e),ty,'self',{owner:i,enervating});
        if(day.warlordActive)wl.afterDamage(day,i,e,{actual:was-e.hp,type:ty,weapon:false,attackRoll:true,critical:h===2,damageRolled:true},{damage:reduceHP});}
      continue;
    }
    const e=foes[z];let saved=stat!=='auto'&&monsterSave(day,e,currentDC,statIndex[stat],true,i,n);
    if(!saved&&e.lr&&dmg>=e.hp*.35){e.lr--;usedLegendary(day,e);saved=true;}
    const type=n==='Astral Flood'&&effect(e.m,'radiant')===0?'cold':ty;
    const points=saved?(half?Math.floor(dmg/2):0):dmg,former=e.hp;
    const enervating=e===enervatingCandidate&&points>0&&parity.ill.enervate(a,n,e,rank,dmg);
    dealt+=reduceHP(e,points,type,'self',{owner:i,enervating,ignoreResistance:type==='psychic'&&parity.psi.sharpened(a)});
    if(parityPlan(a)?.family==='psion')parity.psi.spellRider(day,i,e,n,parityHooks(day));
    if(!saved&&e.hp>0&&!e.m.condition.includes('stunned')){
      if(n==='Psychic Scream'){e.parityScream=a;e.stopped=Math.max(e.stopped||0,1);}
      if(n==='Psionic Blast')e.stopped=Math.max(e.stopped||0,1);
    }
    if(day.warlordActive)wl.afterDamage(day,i,e,{actual:former-e.hp,type,weapon:false,damageRolled:true},{damage:reduceHP});
    if(n==='Astral Flood'&&!saved&&type==='radiant'&&!e.m.condition.includes('blinded')){
      e.blind=true;e.blindOwner=a;e.blindUntil=(a.special.ownerTurns||0)+1;
    }
  }
  damagingCast(a,pay,dealt>0);
}
function attackCantrip(day,i,foes,near){
  const a=day.party[i],p=a.p,e=foes.find(f=>f.hp>0);if(!e)return null;
  let best=null,score=0;
  for(const [n,rule] of p.offense){
    if(rule[0]!==0||!a.prepared.has(n)||rule[9]!==undefined&&rule[9]<(near?5:day.combatReach??60))continue;
    const price=a.can(n);if(!price)continue;
    const chance=rule[5]==='attack'?clip((21+p.pb+p.prime-e.m.ac)/20,.05,.95):clip((p.dc-1-e.m.save[statIndex[rule[5]]])/20);
    const v=Math.min(e.hp,rule[1]*(rule[2]+1)/2+rule[4])*effect(e.m,rule[6])*(chance+(rule[7]?.5:0)*(1-chance));
    if(v>score){score=v;best=[n,rule,price];}
  }
  const w=rawAttack(p,near);
  if(a.prepared.has('True Strike')&&w?.range&&(near||w.range>=(day.combatReach??60))){
    const h=clip((21+p.pb+p.prime-e.m.ac)/20,.05,.95);
    const q=h*(p.prime+w.dice*(w.die+1)/2+[5,11,17].filter(l=>p.level>=l).length*3.5)*Math.max(effect(e.m,'radiant'),effect(e.m,w.type||'mundane'));
    if(q>score)best=['True Strike',null,a.can('True Strike')];
  }
  return best;
}
function doAttackCantrip(day,i,foes,near,choice,round){
  if(!choice)return;
  if(choice[0]==='True Strike'){
    const e=foes.find(f=>f.hp>0);if(e){day.party[i].pay('True Strike',choice[2]);physical(day,i,e,near,{extra:'trueStrike',round});}
  }else spellHit(day,i,choice,foes.filter(e=>e.hp>0));
}
function physical(day,i,e,near,{ally=true,rod=false,extra=false,round=1}={}){
  const a=day.party[i],p=a.p,d=day.rd[i],m=e.m;
  if(rod&&e.board){if(!staffReach(day,e,i))return;near=true;}
  let [mod,die]=weapon(p,near);
  const bonded=day.pets?.find(pet=>pet.kind==='wolf'&&pet.owner===i);
  if(bonded&&!rod){a.special.ownerNear=near;bonded.ownerTookAttack=true;companionTurn(day,bonded,[e],{attack:attackRoll,damage:bodyDamage},'coordinated');}
  let atts=extra==='haste'||extra==='single'||extra==='trueStrike'?1:Math.max(1,p.atts),acc=mod+p.pb,flat=mod,edge=0,crit=20;
  if(!extra&&p.cls==='Kindred'&&p.level>=5&&parity.kindred.beastAdvantage(a))atts=Math.max(2,atts);
  if(!extra&&parity.ill.frenzied(a))atts++;
  const declaration=rawAttack(p,near),printed=declaration?
    parity.psi.organic(a,parity.bh.adjustWeapon(a,declaration,near),near,ally&&near&&(day.combatReach??30)<=5):null;
  if(printed&&!rod){if(!printed.range)return;acc=printed.hit;flat=printed.flat;die=printed.die;crit=printed.crit;edge=printed.edge;}
  if(extra==='trueStrike'&&printed){
    const base=printed.organic?p.stat[3]:p.cls==='Illrigger'&&near&&parityPlan(a)?.mastery==='Lies'?p.stat[5]:
      printed.name==='Rapier'||printed.name==='Longbow'||printed.name==='Dagger'?p.stat[1]:p.stat[0];
    acc+=p.prime-base;flat+=p.prime-base;
  }
  let extraCantrip=null;
  if(!extra&&!rod&&(p.cls==='Magus'&&p.level>=5&&atts===1||p.publication?.form==='Metamorph'&&p.level>=6||
      p.publication?.form==='Architect of Ruin'&&p.level>=7)){
    extraCantrip=attackCantrip(day,i,day.parityFoes||[e],near);
    if(extraCantrip&&p.cls!=='Magus')atts=Math.max(0,atts-1);
  }
  if(!rod&&parityPlan(a)?.family==='pugilist'){parity.pug.beforeAttackAction(day,i,near,extra);crit=Math.min(crit,parity.pug.criticalFloor(a,printed));}
  if(printed?.packTactics&&ally&&near)edge++;
  if(parity.bh.activeSoul(a)||parity.bh.isHybrid(a)&&p.level>=15&&e.parityBrand===a)edge++;
  if(!rod&&parityPlan(a)){crit=Math.min(crit,parity.other.crit(a,e,near));edge+=parity.other.attackEdge(a,e,round);}
  if(p.publication&&!rod){
    if(parityPlan(a)?.family==='bloodHunter'){
      parity.bh.weaponRite(a,printed,near,d,day);
      parity.bh.prepareCurse(day,i,e,printed,near,{urgent:day.parityUrgent,save:(dc,s)=>monsterSave(day,e,dc,s,false,i)});
    }else beforeStrikes(a,d,near);
  }
  if(p.publication?.feat==='Focused Critical')crit=Math.min(crit,19);
  if(day.publicParty&&!rod){
    const changes=[];
    if(!wl.isWarlord(a))changes.push(weaponAdjust(day,i,e,near,{round,ally,extra}));
    if(day.warlordActive)changes.push(wl.weaponAdjust(day,i,e,near,{round,ally,extra}));
    for(const adj of changes){
      edge+=adj.edge;acc+=adj.hit;flat+=adj.flat;crit=Math.min(crit,adj.critical);
      if(!extra)atts+=adj.extraAttacks;
    }
  }
  const l=p.level,s=p.short;
  const monk=p.cls==='Monk',pal=p.cls==='Paladin',bar=p.cls==='Barbarian',rogue=p.cls==='Rogue';
  if(!near&&(p.cls==='Fighter'||p.cls==='Ranger'&&l>=2))acc+=2;
  if(!near&&(bar||pal))edge--;
  if(bar&&near&&l>=2)edge++;
  if(bar&&near&&a.rageOn)flat+=a.tab['Rage Damage']||2;
  if(s==='Champion')crit=l>=15?18:19;
  if(extra!=='haste'&&s==='Echo Knight'&&near&&!a.used.has('echo-done-'+day.at)&&(a.special.echo||0)<Math.max(1,p.stat[2])){
    if(!a.special.echoReady&&a.bonus){a.bonus=false;a.special.echoReady=true;}
    if(a.special.echoReady){a.special.echo=(a.special.echo||0)+1;atts++;a.used.add('echo-done-'+day.at);}
  }
  if(rogue&&l>=3&&a.bonus&&!near){edge++;a.bonus=false;}
  if(s==='Assassin'&&round===1&&e.late)edge++;
  if(s==='Samurai'&&near&&a.bonus&&a.schoolUses<3){edge++;a.bonus=false;a.schoolUses++;}
  if(p.short==='Vengeance'&&a.channel>0&&round===1){a.channel--;a.vow=e;}if(a.vow===e)edge++;
  if(s==='Devotion'&&round===1&&a.channel){a.channel--;a.sacred=true;}if(a.sacred)acc+=Math.max(1,p.stat[5]);
  if(e.blind||e.prone&&near||e.unconscious)edge++;
  if(day.warlordActive&&wl.terrorState(e)==='paralyze')edge++;
  if(rod){mod=p.stat[0];flat=mod+3;acc=p.pb+mod+3;die=6;}
  const primaryEnchanted=a.magicPrimary&&!rod&&!printed?.magic&&!printed?.unarmed&&
    (printed?.primary??(near!==['Fighter','Ranger','Guide','Rogue'].includes(p.cls)));
  if(primaryEnchanted){flat++;acc++;}
  const magical=rod||a.sacred||p.magicWeapons||primaryEnchanted||printed?.magic||!!parity.bh.activeRite(a,printed)||s==='Armorer'||s==='Hexblade'||
    monk&&l>=6||s==='Bladesinger'&&p.gear.has('weapon');
  const exceptional=printed?.type&&!['piercing','slashing','bludgeoning'].includes(printed.type);
  let type=exceptional?printed.type:s==='Soulknife'&&m.type!=='object'?'psychic':magical?(monk&&l>=6?'force':printed?.type||'bludgeoning'):'mundane';
  if(printed?.unarmed&&p.cls==='Pugilist'&&l>=6&&effect(m,'force')>=effect(m,'mundane'))type='force';
  if(!magical&&printed?.type&&effect(m,printed.type)<effect(m,type))type=printed.type;
  if(extra==='trueStrike'&&effect(m,'radiant')>=effect(m,type))type='radiant';
  if(p.cls==='Magus'&&a.special.parity?.Enspell&&effect(m,a.special.parity.Enspell.type)>effect(m,type))type=a.special.parity.Enspell.type;
  let first=true,missed=false;
  for(let j=0;j<atts&&e.hp>0;j++){
    if(e.board&&e.hp<=50)break;
    if(rod&&e.board){
      if(!staffReach(day,e,i))break;
      if(steps(e.board,i)>5){e.board.farSwings++;throw Error('staff out of reach');}
      e.board.swings++;
    }
    const inspired=a.storyInspiration&&m.name==='Vecna the Archlich';
    if(inspired)a.storyInspiration=false;
    const bless=a.blessedBy?.con==='Bless'?d.die(4):0;
    let aidEdge=day.publicParty?nextAttackEdge(day,i,e):0;
    if(day.warlordActive)aidEdge+=wl.nextWeaponEdge(day,i,e,{round,attackIndex:j,near});
    if(!rod&&a.special.weaponVex===e&&a.special.weaponVexUntil>=(a.special.ownerTurns??0)){aidEdge++;a.special.weaponVex=null;}
    const illStrike=!rod&&parityPlan(a)?.family==='illrigger'?parity.ill.preStrike(day,i,e,near):null;
    const dogHelps=!rod&&parity.hound.assist(a,e);
    const declared=!rod&&parity.pug.attackStart(a,printed,{hit:acc+bless,ac:m.ac,urgent:day.parityUrgent});
    const attackEdge=edge+aidEdge+(illStrike?.edge||0)+Number(dogHelps)+parity.pug.weaponEdge(a,e,printed)+Number(e.parityLow&&parityTurnOwner(e.parityLow.by)<e.parityLow.until||false)+Number(!!e.stingSleep)+Number(!!inspired)+Number(!!a.special.barbsAdv&&spendBarbsAdv(a))+(p.cls==='Fighter'&&l>=13&&missed?1:0);
    let h=attackRoll(d,acc+bless,m.ac,attackEdge,Math.min(crit,illStrike?.crit??20),a,e);
    if(!h&&parity.pug.retryMiss(day,i,printed))h=attackRoll(d,acc+bless,m.ac,attackEdge,crit,a,e);
    const maximal=parity.pug.attackOutcome(a,declared,h)||!!(h&&e.parityEndangered);if(h&&e.parityEndangered)delete e.parityEndangered;
    if(illStrike)h=parity.ill.beforeHit(day,i,e,h,near,parityHooks(day));
    missed=!h;if(!h){if(!rod&&parityPlan(a))parity.other.missGraze(day,i,e,near,parityHooks(day));continue;}
    if(printed?.unarmed&&p.cls==='Pugilist'&&l>=10&&m.type==='object')h=2;
    if(near&&(e.unconscious||e.stingSleep||day.warlordActive&&wl.terrorState(e)==='paralyze'))h=2;
    if(!rod&&parityPlan(a)?.family==='pugilist')h=parity.pug.criticalCount(day,i,e,printed,h);
    if(!rod&&printed?.mastery==='Vex'){a.special.weaponVex=e;a.special.weaponVexUntil=(a.special.ownerTurns??0)+1;}
    if(!rod&&printed?.mastery==='Sap')e.publicSap=true;
    if(!rod&&printed?.mastery==='Slow'){e.slowed=10;e.publicSlowOwner=a;e.publicSlowEnds=(a.special.ownerTurns??0)+1;}
    const diceCount=h*(printed&&!rod?printed.dice:1);
    const weaponDice=parity.pug.rolledWeapon(a,printed,d,diceCount,die,maximal);
    let raw=weaponDice+flat+(dogHelps?parity.hound.coordinated(d,h,maximal):0)+parity.bh.hexblade(a,e);let rider=0;
    if(extra==='trueStrike')reduceHP(e,d.sum(h*[5,11,17].filter(x=>l>=x).length,6),'radiant');
    if(paidChoice(p)==='Tactical Combatant')bufferingStrike(a,weaponDice);
    if(printed?.bonusDie&&!rod)rider+=d.sum(h,printed.bonusDie)*effect(m,'radiant');
    if(s==='Sorrow Knight'&&a.sorrow&&m.type!=='object'){
      a.sorrow--;reduceHP(e,d.sum(h,l>=15?12:l>=10?10:8),'psychic');
      const dc=8+p.stat[4]+p.pb;
      if(l>=10&&(!e.stopped||e.lr)&&!m.condition.includes('incapacitated')){
        const saved=monsterSave(day,e,dc,4,false,i);
        if(!saved){if(e.lr){e.lr--;usedLegendary(day,e);}else{e.stopped=1;e.owner=i;e.spell='';e.sorrowBy=a;e.sorrowUntil=a.special.ownerTurns+1;}}
      }else{e.dreadOwner=a;e.dreadUntil=(a.special.ownerTurns||0)+1;}
    }
    if(first&&rogue&&m.type!=='object'&&((ally||edge>0)&&edge>=0||p.publication&&allowSneak(a,e,{edge,usualOtherCondition:ally||edge>0,movedFeet:near&&round===1?Math.min(p.speed,day.combatReach??0):0}))){
      raw+=d.sum(h*Math.ceil(l/2),6);if(s==='Assassin'&&round===1)raw+=l;
    }
    if(first&&s==='Zealot'&&a.rageOn){rider+=d.sum(h,6)+Math.floor(l/2);}
    if(first&&s==='Berserker'&&a.rageOn&&near)raw+=d.sum(h*(a.tab['Rage Damage']||2),6);
    if(first&&s==='Gloom Stalker'&&m.type!=='object'&&(a.special.dread||0)<Math.max(1,p.stat[4])){
      a.special.dread=(a.special.dread||0)+1;rider+=d.sum(h*(l>=11?3:2),6)*effect(m,'psychic');
    }
    if(s==='Giant'&&l>=6&&a.rageOn)rider+=d.sum(h,6);
    if(first&&s==='Hunter'&&m.type!=='object'&&e.hp<m.hp)raw+=d.sum(h,8);
    if(first&&s==='Swarmkeeper'&&m.type!=='object')raw+=d.sum(h,l>=11?8:6);
    if(first&&s==='Horizon Walker'&&a.bonus&&near){a.bonus=false;rider+=d.sum(h*(l>=11?2:1),8);}
    if(first&&s==='Psi Warrior'&&a.psi>0){a.psi--;rider+=d.die(6+2*[5,11,17].filter(k=>l>=k).length)+p.stat[3];}
    if(first&&s==='Battle Master'&&a.maneuver>0){a.maneuver--;raw+=d.sum(h,l>=18?12:l>=10?10:8);}
    if(pal&&near&&l>=11)rider+=d.sum(h,8);
    if(pal&&near&&a.bonus&&m.type!=='object'&&!a.slotTurn&&a.policy!==2&&p.short!=='Ebon Blade'){
      const ix=a.slots.findIndex(v=>v>0);
      if(ix>=0&&l>=1&&p.level>=2){a.slots[ix]--;a.spent++;a.slotTurn=true;a.bonus=false;rider+=d.sum(h*(ix+2+Number(m.type==='undead'||m.type==='fiend')),8);}
    }
    if(p.cls==='Ranger'&&a.con==='Hunter\'s Mark'&&a.mark===e)rider+=d.sum(h,l===20?10:6);
    if(rod&&m.name==='Vecna the Archlich')rider+=d.sum(10*h,6)*effect(m,'psychic');
    if(first&&s==='Whispers'&&a.inspire&&m.type!=='object'){a.inspire--;rider+=d.sum(h*(l>=15?8:l>=10?5:l>=5?3:2),6)*effect(m,'psychic');}
    const extras=[];
    if(!rod&&parityPlan(a)){
      extras.push(...parity.pug.damageOptions(day,i,e,printed,h,maximal,d));
      extras.push(...parity.bh.damage(a,e,printed,h,d,day));
      extras.push(...parity.ill.weaponDamage(day,i,e,near,h,attackEdge,day.publicSite?.dark||e.dark,d));
      extras.push(...parity.other.weaponRider(day,i,e,near,h,first));
      extras.push(...parity.psi.organicRiders(day,i,e,printed,h));
    }
    const hpBefore=e.hp;reduceHP(e,raw,type);reduceHP(e,rider,pal?'radiant':'force');
    for(const [hp,ty] of extras)reduceHP(e,hp,ty==='weapon'?type:ty);
    if(!rod&&parityPlan(a)){
      parity.bh.brand(a,e,printed,hpBefore-e.hp);
      if(!(p.publication.form==='Sweet Science'&&l>=6))parity.pug.heavyHitter(day,i,e,printed,d);
      parity.pug.afterHit(day,i,e,printed,h,parityHooks(day));
      parity.other.finishHit(day,i,e,h>=2,hpBefore-e.hp,parityHooks(day));
    }
    if(p.publication&&!rod)for(const [value,ty] of extraDamage(a,e,near,h,first,d,{weapon:true,edge,ally,distance:near?5:day.combatReach??60}))reduceHP(e,value,ty);
    if(day.publicParty&&!rod)afterStrike(day,i,e,near,{critical:h===2,first,previousHP:hpBefore,damage:hpBefore-e.hp,damageType:type},{damage:reduceHP});
    if(day.warlordActive)wl.afterDamage(day,i,e,{actual:hpBefore-e.hp,type,weapon:true,critical:h===2,damageRolled:true,near,attackIndex:j},{damage:reduceHP});
    if(hpBefore>e.hp){a.hits++;day.assigned(i,'combat');}
    first=false;
    if(e.hp>0&&m.name==='Vecna the Archlich'&&e.reactions&&!e.reacted){
      e.reactions--;e.reacted=true;a.hit(day.r.sum(3,6),d);rebuke(e,i);
      if(a.hp<=0||near&&e.board&&!staffReach(day,e,i))break;
    }
  }
  if(extraCantrip)doAttackCantrip(day,i,day.parityFoes||[e],near,extraCantrip,round);
  if(parityPlan(a)?.family==='pugilist'&&(near||parity.hound.near(a))&&a.bonus&&!extra){
    const [n]=bonusSwings(a,true),w=parity.pug.unarmed(a);
    for(let j=0;j<n;j++){
      const t=(day.parityFoes||[e]).find(q=>q.hp>0&&!q.barrier);if(!t)break;
      if(parity.hound.near(a)&&(!near||a.p.mode==='犬伴进攻')){
        parity.hound.bite(day,i,t,parityHooks(day),{useAction:n===1});continue;
      }
      if(!near||parityGap(day,i,t,true)>5)break;
      const hold=parity.pug.attackStart(a,w,{hit:w.hit,ac:t.m.ac,urgent:day.parityUrgent});
      const bEdge=Number(!!t.prone||!!t.stingSleep)+parity.pug.weaponEdge(a,t,w),bCrit=parity.pug.criticalFloor(a,w);
      let roll=attackRoll(d,w.hit,t.m.ac,bEdge,bCrit,a,t);
      if(!roll&&parity.pug.retryMiss(day,i,w))roll=attackRoll(d,w.hit,t.m.ac,bEdge,bCrit,a,t);
      const max=parity.pug.attackOutcome(a,hold,roll);
      if(!roll)continue;
      if(t.unconscious||t.stingSleep||p.level>=10&&t.m.type==='object')roll=2;
      roll=parity.pug.criticalCount(day,i,t,w,roll);
      const ty=p.level>=6&&effect(t.m,'force')>=effect(t.m,'mundane')?'force':'mundane';
      reduceHP(t,parity.pug.rolledWeapon(a,w,d,roll*w.dice,w.die,max)+w.flat,ty);
      for(const [v,dt] of parity.pug.damageOptions(day,i,t,w,roll,max,d))reduceHP(t,v,dt);
      if(!(p.publication.form==='Sweet Science'&&l>=6))parity.pug.heavyHitter(day,i,t,w,d);
      parity.pug.afterHit(day,i,t,w,roll,parityHooks(day));a.hits++;
    }
  }else if(p.publication&&printed&&a.bonus&&e.hp>0&&!extra){
    const [n,bEdge]=bonusSwings(a,near);
    for(let j=0;j<n&&e.hp>0;j++){const h=attackRoll(d,acc,m.ac,bEdge||edge,crit,a);if(h)reduceHP(e,d.sum(h*printed.dice,die)+flat,type);}
  }
  if(monk&&near&&a.bonus&&e.hp>0&&!extra){
    a.bonus=false;const flurry=a.focus>0&&a.policy!==2;if(flurry)a.focus--;
    const n=flurry?(l>=10?3:2):1;
    for(let j=0;j<n&&e.hp>0;j++){const h=attackRoll(d,acc,m.ac,edge,20,a);if(h){
      reduceHP(e,d.sum(h,die)+mod,l>=6?'force':'mundane');
      if(s==='Mercy'&&j===0&&a.focus){if(!(flurry&&l>=11))a.focus--;reduceHP(e,d.sum(h,die)+p.stat[4],'necrotic');}
    }}
  }
}
function blastOrWeapon(day,i,e,near,opt){
  const a=day.party[i],p=a.p;
  if(!FULL.has(p.cls)||opt.rod||e.m.type==='object'&&['Bard','Cleric','Wizard'].includes(p.cls)){
    physical(day,i,e,near,opt);return;
  }
  const d=day.rd[i], [n,k,s,f,type,kind]=cantrip(p);
  const [mod,wd]=weapon(p,near);
  if(p.atts>1&&p.atts*(mod+(wd+1)/2)*effect(e.m,'mundane')>n*(k*(s+1)/2+f)*effect(e.m,type)){
    physical(day,i,e,near,opt);return;
  }
  if(e.m.name==='Vecna the Archlich'&&e.reactions&&e.sight&&!e.reacted){e.reactions--;e.reacted=true;a.hit(day.r.sum(3,6),d);return;}
  for(let j=0;j<n&&e.hp>0;j++){
    const blessed=a.blessedBy?.con==='Bless'?d.die(4):0;
    const h=kind==='attack'?attackRoll(d,p.prime+p.pb+blessed,e.m.ac,0,20,a):Number(!simpleEnemySave(day,e,p.dc,statIndex[kind],i));
    if(h){reduceHP(e,d.sum(h*k,s)+f,type);a.hits++;day.assigned(i,'combat');}
  }
}
function reaction(day,i,amount,m,physical,critical=false,attack=false,damageType=''){
  const a=day.party[i],p=a.p,d=day.rd[i];
  const attacker=day.currentAttacker?.m===m?day.currentAttacker:null;
  const dtype=damageType||m.printedType||(physical?'mundane':'');
  const grim=p.short==='Sorrow Knight'&&p.level>=15&&['necrotic','psychic'].includes(damageType);
  if(a.rageOn&&physical||grim)amount=Math.floor(amount/2);
  if(day.publicParty)amount=incomingDamage(day,i,amount,{attack,type:damageType,enemy:day.currentAttacker,near:(day.combatReach??30)<=5,critical});
  if(attack&&amount&&a.react&&a.special.mantle>a.special.ownerTurns){a.react=false;return;}
  if(a.react&&physical&&p.cls==='Rogue'&&p.level>=5){amount=Math.floor(amount/2);a.react=false;}
  if(a.react&&p.cls==='Monk'&&p.level>=3&&(physical||p.level>=13)){
    amount=Math.max(0,amount-d.die(10)-p.level-p.stat[1]);a.react=false;
  }
  for(const g of day.party){
    if(g.hp<=0||!g.react||!amount)continue;
    if(g.p.short==='Psi Warrior'&&g.psi){g.psi--;g.react=false;amount=Math.max(0,amount-d.die(6+2*[5,11,17].filter(k=>g.p.level>=k).length)-g.p.stat[3]);}
    if(g.p.short==='Abjurer'&&g.p.level>=6&&(g.ward||0)>0){const n=Math.min(amount,g.ward);g.ward-=n;amount-=n;g.react=false;}
  }
  if(day.parityActive)amount=parity.beforeInjury(day,i,attacker,dtype,amount,{attack,magic:!!m.magic,silver:!!m.silver},parityHooks(day));
  if(p.publication)amount=mitigate(a,amount,physical,d,{m});
  const old=a.hp,t0=a.temp;
  if(p.cls==='Kindred')parity.kindred.applyDamage(a,d,amount,dtype,{alreadyResisted:a.rageOn&&physical||grim,critical});
  else a.hit(amount,d,a.rageOn&&physical||grim);
  if(a.special.parity?.form)parity.shape.damageReceived(a,t0);
  if(day.parityActive)parity.afterInjury(day,i,attacker,old,Math.max(0,old-a.hp)+Math.max(0,t0-a.temp),parityHooks(day),{attack});
}
function hostileTurn(day,e,ids,round,opt){
  day.currentAttacker=e;
  if(e.fearSpell&&!holds(e.fearFrom,e.fearSpell)){e.fearFrom=null;e.fearSpell='';}
  if(day.publicParty)enemyStart(day,e,{damage:reduceHP});
  if(e.hp<=0||e.stopped>0||e.sealed)return;
  if(day.warlordActive&&wl.terrorState(e)==='paralyze')return;
  const living=day.choices(opt.windowReachable?opt.windowReachable(day,e,ids,round):ids);if(!living.length)return;
  const m=e.m,d=day.r;
  if(day.pets?.length&&intercept(day,e,living,d))return;
  if(m.name!=='Clockwork Observer'&&day.canDunamancy&&(day.combatReach??60)<=120){
    for(const j of ids){
      const a=day.party[j];
      if(a.p.short!=='Chronurgy'||!a.react||a.hp<=0||!a.prepared.has('Temporal Shunt')||a.policy===2)continue;
      const q=a.can('Temporal Shunt',0,{offTurn:true});if(!q)continue;
      a.pay('Temporal Shunt',q);a.react=false;
      if(!monsterSave(day,e,a.p.dc,4,true,-1)){
        if(e.lr){e.lr--;usedLegendary(day,e);}else{e.shifted=true;day.assigned(j,'control');return;}
      }
      break;
    }
  }
  let i=living[Math.floor(d.uniform()*living.length)];
  if(living.includes(1)&&d.uniform()<.38)i=1;
  const a=day.party[i];
  if(m.name==='Clockwork Observer'){day.alarm++;return;}
  if(m.name==='Vecna the Archlich'){
    if(!vileTeleport(day,e,ids)&&e.hp<m.hp&&e.nearParty){e.hp=Math.min(m.hp,e.hp+80);reaction(day,i,d.sum(3,6),m,false);}
    if(a.hp<=0)return;
    const amount=d.sum(8,8)+60;const con=a.p.save[2]+(a.blessedBy?.con==='Bless'?d.die(4):0);const saved=partySave(day,i,d,22,con,2,{enemy:e,spell:true})||a.storyCon&&partySave(day,i,d,22,con,2,{enemy:e,spell:true});
    reaction(day,i,saved?Math.floor(amount/2):amount,m,false);
  }
  if(m.name==='Kas the Betrayer'&&!e.radiant)e.hp=Math.min(m.hp,e.hp+20);
  e.radiant=false;
  if((m.name==='Adult Black Dragon'||m.name==='Young Red Dragon')&&(!e.breath||d.die(6)>=5)){
    e.breath=true;const adult=m.name==='Adult Black Dragon',dc=adult?18:17;
    const n=adult?12:16,damage=d.sum(n,adult?8:6);
    for(const id of living.slice(0,Math.min(2,living.length))){
      const b=day.party[id],save=partySave(day,id,d,dc,b.p.save[1]+localAura(day,id,ids)+(b.blessedBy?.con==='Bless'?d.die(4):0),1,{enemy:e});
      const evasion=(b.p.cls==='Rogue'||b.p.cls==='Monk')&&b.p.level>=7;
      reaction(day,id,save?(evasion?0:Math.floor(damage/2)):(evasion?Math.floor(damage/2):damage),m,false);
    }return;
  }
  if((m.name==='Mage'||m.name==='Archmage'||m.name==='Flameskull'||m.name==='Thayan Apprentice')&&!e.blast){
    e.blast=true;const dc=m.name==='Archmage'?17:m.name==='Mage'?14:13;const total=d.sum(m.name==='Thayan Apprentice'?3:8,6);
    for(const id of living.slice(0,2))reaction(day,id,partySave(day,id,d,dc,day.party[id].p.save[1]+localAura(day,id,ids),1,{enemy:e,spell:true})?Math.floor(total/2):total,m,false);
    return;
  }
  const nonphysical=m.printedType?!['slashing','piercing','bludgeoning'].includes(m.printedType):['Lich','Whistler','Lichen Lich'].includes(m.name);
  for(let j=0;j<m.swings&&a.hp>0;j++){
    if(day.publicParty){day.windowDefender?.(i);day.currentAttacker=e;incomingAttack(day,i,e,(day.combatReach??30)<=5,{attack:attackRoll,damage:reduceHP});if(e.hp<=0)return;}
    const fieldBlind=e.parityHellDark&&e.parityStarts<=e.parityHellDark.until&&
      (e.parityHellDark.x===undefined||Math.abs((e.windowX??e.x??0)-e.parityHellDark.x)<=50);
    const warlordDisadvantage=parity.psi.hasForesight(a,day)||fieldBlind||e.parityPestilence>=(e.parityStarts??0)||
      e.parityGutShot?.until>=(e.parityStarts??0)||day.warlordActive&&(wl.incomingEdge(day,i,e)<0||wl.terrorState(e)==='blind');
    const roll=d.die(20);let face=warlordDisadvantage||e.publicSap||e.blind||e.stingPoison||e.pixiePoison&&e.pixiePoison.special.petTurn<e.pixieUntil||e.fearFrom&&e.fearFrom.special.ownerTurns<=e.fearUntil?Math.min(roll,d.die(20)):roll;
    e.publicSap=false;
    let ac=a.p.ac+(a.shieldRound===day.at?5:0)+(a.storyHaste?2:0)+Number(parity.bh.isHybrid(a))+
      (a.special.parity?.fleshDefenseUntil>parityTurnOwner(a)?2:0)+(parity.ill.frenzied(a)?2:0);
    if(day.parityActive){
      ac+=parity.bh.eyeless(day,e,face,m.hit,ac);
      ac+=parity.psi.distract(day,e,face,m.hit,ac);
    }
    if(day.warlordActive&&face!==20){
      const dist=(x,y)=>x===y?0:(day.combatReach??30)<=30?15:Math.abs(x-y)<=1?25:45;
      const mod=wl.reduceHostileAttack(day,i,face+m.hit,dist,{round});
      if(mod<ac){wl.afterIncomingMiss(day,i,{round});continue;}
    }
    if(!natHit(face,m.hit,ac)){if(day.warlordActive)wl.afterIncomingMiss(day,i,{round});continue;}
    if(day.canBarb){
      const mode=barbsMode(day.w);
      if(mode==='legacy'&&(day.combatReach??60)<=60&&(face===20||a.hp<=a.p.hp*.5))face=barbs(day,d,-1,face,ids);
      if(mode==='on'){
        const shield=face<20&&face+m.hit<ac+5&&a.react&&a.shieldRound!==day.at&&a.can('Shield',0,{offTurn:true});
        const expected=m.dice.reduce((v,[n,s,f])=>v+n*(s+1)/2+f,0);
        if(face===20||a.hp<=a.p.hp*.5||expected>=a.hp*.25)face=sccSuccess(day,{kind:'attack',target:e,board:e.board,
          face,ids,success:true,hostile:true,critical:face===20,urgent:expected>=a.hp*.55,preferShield:shield?i:-1,
          shieldCost:shield?(shield[0]==='slot'?shield[1]:0):undefined,
          test:f=>natHit(f,m.hit,ac)});
      }
      if(!natHit(face,m.hit,ac))continue;
    }
    if(face<20&&face+m.hit<ac+5&&a.react&&a.shieldRound!==day.at){
      const pay=a.can('Shield',0,{offTurn:true});if(pay){a.pay('Shield',pay);a.shieldRound=day.at;a.react=false;continue;}
    }
    let total=0;for(const [n,s,flat] of m.dice)total+=d.sum(n*(face===20?2:1),s)+flat;
    reaction(day,i,total,m,!nonphysical,face===20,true,m.printedType||(m.name==='Lichen Lich'?'necrotic':m.name==='Whistler'?'psychic':''));
  }
}
function localAura(day,i,ids){
  // Card.save already includes its wearer's own aura.
  return Math.max(0,...ids.filter(j=>j!==i&&day.party[j].hp>0).map(j=>{
    const p=day.party[j].p;return p.cls==='Paladin'&&p.level>=6&&day.party[i].p.cls!=='Paladin'?Math.max(1,p.stat[5]):0;
  }));
}
export function setup(actor) {
  if(actor.p.cls==='Wizard'&&actor.slots[0]>0){
    // The shared career card's 13+Dex AC already includes today's Mage Armor.
    actor.slots[0]--;actor.spent++;
    if(actor.p.short==='Abjurer'){actor.ward=2*actor.p.level+actor.p.stat[3];actor.used.add('ward');}
  }
  if(actor.p.short==='Artillerist'&&actor.window>0){actor.cannon=1;actor.used.add('cannon');}
}
const elemental={airgem:[8,2,8,5,'thunder',90],censer:[8,2,8,5,'thunder',90],
  watergem:[7,2,8,4,'bludgeoning',30],firegem:[6,2,6,3,'fire',50],brazier:[6,2,6,3,'fire',50],
  earthgem:[8,2,8,5,'bludgeoning',30]};
export function deployBodies(a,limit=1){
  while(a.gems.length&&limit-->0){a.bodies.push(a.gems.shift());a.chargeUse++;}
}
function bodyTurns(day,i,foes,reach,r){
  const a=day.party[i],d=day.rd[i];
  for(const id of a.bodies){
    const [bonus,k,die,flat,ty,speed]=elemental[id],remote=r===1&&reach>speed;
    if(remote&&id!=='earthgem')continue;
    for(let j=0;j<2;j++){
      const target=foes.find(e=>e.hp>0);if(!target)break;
      const h=attackRoll(d,bonus,target.m.ac);
      if(h)reduceHP(target,d.sum(h*(remote?1:k),remote?6:die)+flat,ty);
    }
  }
}

function classBonus(day,i,e,near,allies){
  const a=day.party[i],p=a.p,l=p.level,s=p.short,d=day.rd[i];
  if(!a.bonus||!e||e.hp<=0)return;
  if(s==='Sorrow Knight'&&l>=7&&a.wind&&e.m.type!=='object'&&(near||(day.combatReach??60)<=40)&&
      !a.special.sorrowFear&&(a.hp<p.hp*.75||a.policy===1)){
    a.bonus=false;a.wind--;a.special.sorrowFear=true;healAmount(a,d.die(10)+l);
    // A clear 30-ft destination within 10 ft of this foe is known.
    const saved=monsterSave(day,e,8+p.pb+p.stat[4],4,false,i);
    const dmg=d.die(l>=15?12:l>=10?10:8);reduceHP(e,saved?Math.floor(dmg/2):dmg,'psychic');
    if(!saved&&!e.m.condition.includes('frightened')){e.fearFrom=a;e.fearUntil=a.special.ownerTurns+1;}
    return;
  }
  if(hasAtonement(a)&&a.channel>0&&e.m.type!=='object'&&(near||(day.combatReach??60)<=60)){
    const positions=(day.battleIds||all).filter(j=>!day.party[j].away&&!day.party[j].dead&&
      (j===i||near||(day.combatReach??60)<=60));
    const wounded=()=>positions.map(j=>day.party[j]).filter(b=>b.hp<b.p.hp).sort((x,y)=>(y.p.hp-y.hp)-(x.p.hp-x.hp))[0];
    if(a.policy!==2||wounded()){
      a.bonus=false;a.channel--;
      let bolts=1;
      if(l>=17&&a.policy===1&&a.slots.some(x=>x>0)){
        const r=a.slots.findLastIndex(x=>x>0);a.slots[r]--;a.spent++;bolts+=r+1;
      }
      for(let j=0;j<bolts&&e.hp>0;j++){const hit=attackRoll(d,p.prime+p.pb,e.m.ac,0,20,a);
        if(hit){reduceHP(e,d.sum(2*hit,10)+p.prime,'radiant');const target=wounded();
          if(target)healAmount(target,d.die(10)+p.prime);}}
      return;
    }
  }
  if(s==='Artillerist'&&a.cannon){
    a.bonus=false;for(let k=0;k<a.cannon;k++){const h=attackRoll(d,p.prime+p.pb,e.m.ac,0,20,a);
      if(h)reduceHP(e,d.sum(h*(l>=9?3:2),8),'force');}return;
  }
  if(s==='Battle Smith'||s==='Beast Master'||s==='Drakewarden'){
    a.bonus=false;const n=s==='Beast Master'&&l>=11?2:1;
    for(let k=0;k<n;k++){
      const h=attackRoll(d,s==='Drakewarden'?3+p.pb:p.prime+p.pb,e.m.ac);if(!h)continue;
      if(s==='Battle Smith'){
        reduceHP(e,d.sum(h,8)+2+p.stat[3],'force');
        if(l>=9&&(a.special.jolt||0)<Math.max(1,p.stat[3])){a.special.jolt=(a.special.jolt||0)+1;reduceHP(e,d.sum(l>=15?4:2,6),'force');}
      }else if(s==='Drakewarden'){
        reduceHP(e,d.sum(h,6)+p.pb,'mundane');if(l>=7)reduceHP(e,d.sum(h*(l>=15?2:1),6),'cold');
      }else reduceHP(e,d.sum(h,8)+2+p.stat[4],l>=7?'force':'mundane');
    }return;
  }
  if(s==='War'&&a.priest){a.bonus=false;a.priest--;const [m,sides]=weapon(p,near);
    const h=attackRoll(d,m+p.pb,e.m.ac,0,20,a);if(h)reduceHP(e,d.sum(h,sides)+m,'mundane');return;}
  if(s==='Soulknife'&&e.m.type!=='object'&&l>=3){
    a.bonus=false;const h=attackRoll(d,p.stat[1]+p.pb,e.m.ac,0,20,a);if(h)reduceHP(e,d.sum(h,4)+p.stat[1],'psychic');
  }
  if(s==='Stars'&&p.mode==='弓'&&(a.special.star||a.wild)){
    if(!a.special.star){a.wild--;a.special.star=true;}a.bonus=false;
    const h=attackRoll(d,p.prime+p.pb,e.m.ac,0,20,a);if(h)reduceHP(e,d.sum(h*(l>=10?2:1),8)+p.stat[4],'radiant');
  }
}
function spiritPulse(day,i,foes){
  const a=day.party[i],p=a.p;
  const turn=a.special.ownerTurns??day.at;
  if(!a.special.guardiansHit||a.special.guardiansTurn!==turn){a.special.guardiansTurn=turn;a.special.guardiansHit=new WeakSet();}
  const targets=foes.filter(f=>f.hp>0&&f.m.type!=='object'&&!a.special.guardiansHit.has(f)).slice(0,3);
  if(!targets.length)return;
  if(day.recordArea&&targets.length>=2)day.areaAttempted=true;
  const damage=day.rd[i].sum(a.spiritRank,8);
  for(const foe of targets){
    a.special.guardiansHit.add(foe);
    const ok=simpleEnemySave(day,foe,p.dc,4,i,true);
    reduceHP(foe,ok?Math.floor(damage/2):damage,'radiant');
  }
}
export function enemy(day,name,override={}){
  const m=day.w.monsters[name];if(!m)throw Error(name);
  return {m,hp:m.hp,lr:m.lr,stopped:0,sealed:false,reactions:0,sight:true,nearParty:true,...override};
}
export function object(day,hp,ac,threshold=0){
  return {m:{name:'Object',type:'object',hp,ac,save:[0,0,0,0,0,0],immune:['poison','psychic'],resist:[],condition:[]},hp,threshold,lr:0};
}
export function offense(day,i,foes,near,options={}){
  const a=day.party[i],p=a.p;if(a.hp<=0||!foes.length)return;
  if(a.con==='Spirit Guardians'&&near){
    spiritPulse(day,i,foes);
    foes=foes.filter(f=>f.hp>0);
    if(!foes.length)return;
  }
  const e=foes[0], opt={round:1,ally:true,...options};
  if((day.parityActive||p.publication?.parity)&&parity.beforeAction(day,i,foes,near,opt,parityHooks(day))){day.assigned(i,'combat');return;}
  if(day.publicParty){
    const used=wl.isWarlord(a)?wl.beforeAction(day,i,foes,near,opt):beforeAction(day,i,foes,near,opt,{attack:attackRoll,damage:reduceHP,estimate:damageEstimate});
    if(used){if(wl.isWarlord(a))wl.endAction(day,i,foes,near,{attack:attackRoll,damage:reduceHP},opt);day.assigned(i,'combat');return;}
  }
  if(p.publication){
    personalAid(a,day.rd[i]);
    if(publishCombatAction(a,foes,near,day.rd[i],{attack:attackRoll,damage:reduceHP,bodyDamage},{...opt,friends:(day.battleIds??[i]).map(j=>day.party[j]).filter(t=>t&&t.hp>0)})){day.assigned(i,'combat');return;}
  }
  if(!opt.rod&&summerReady(a)&&e.m.type!=='object'){
    const reach=near?5:day.combatReach??60,ids=opt.present??day.battleIds??[i];
    const patients=ids.filter(j=>j!==i&&!day.party[j].away&&!day.party[j].dead).map(j=>{
      const front=j<=1,x=front?10:-10,y=(j%2?1:-1)*5;
      const spacing=near||reach<=30?1:Math.abs(j-i)<=1?2:3;
      return {x:x*spacing,y,target:day.party[j],beacon:!!day.party[j].beaconActive};
    });
    const targets=foes.filter(t=>t.hp>0&&t.m.type==='undead').map((t,j)=>({
      x:reach,y:5*j,hostile:true,creatureType:'undead',target:t,estimateFactor:effect(t.m,'radiant')*(.5+.5*clip((p.dc-t.m.save[2]-1)/20)),
      save:dc=>monsterSave(day,t,dc,2,true,i),take:(n,type)=>{const hp=t.hp;reduceHP(t,n,type);return hp-t.hp;}
    }));
    const wind=summerPlan(a,patients,0,true,{enemies:targets,damageWeight:1});
    if(wind){
      const basic=chooseSpell(a,foes,near,opt.urgent,day.combatReach);
      const plain=basic?Math.min(e.hp,basic[1][1]*(basic[1][2]+1)/2)*Math.min(foes.length,basic[1][8]):damageEstimate(p,near,e.m);
      const group=[{x:0,y:0,target:a},...patients],price=pay=>pay[0].startsWith('wish')||pay[0]==='grand'?19:pay[0]==='intervention'?8:pay[1];
      const other=ordinaryHealingPlan(a,group,0,true,a.bonus,['Mass Cure Wounds','Mass Healing Word','Mass Heal']);
      const novaPay=a.can('Holy Nova'),novaWorth=novaPay?novaValue(a,novaPay[1],group.map(x=>({...x,distance:Math.hypot(x.x,x.y)})),
        foes.filter(z=>z.hp>0).map(z=>({target:z,distance:reach,factor:effect(z.m,'radiant')*(.5+.5*clip((p.dc-z.m.save[2]-1)/20))})),novaPay[0]==='slot')-.45*price(novaPay):0;
      if(wind.priority-.45*price(wind.pay)>Math.max(plain-(basic?.[2]?price(basic[2])*.45:0),other?other.value-.45*price(other.pay):0,novaWorth)){
        const result=summerCast(a,wind,day.rd[i]);damagingCast(a,wind.pay,result.damage>0);
        if(day.recordArea&&wind.enemies.length>=2)day.areaAttempted=true;day.assigned(i,'combat');return;
      }
    }
  }
  if(!opt.rod&&e.m.type!=='object'&&day.w.spells['Holy Nova']){
    const charge=a.can('Holy Nova');
    if(charge){
      const reach=near?5:day.combatReach??60;
      const present=opt.present??day.battleIds??[i];
      const patients=present.filter(j=>!day.party[j].away).map(j=>({target:day.party[j],
        distance:i===j?0:near||reach<=30?15:Math.abs(j-i)<=1?25:45,beacon:!!day.party[j].beaconActive}));
      const victims=foes.filter(q=>q.hp>0&&q.m.type!=='object').map(q=>({target:q,distance:reach,
        factor:effect(q.m,'radiant')*(.5+.5*clip((p.dc-q.m.save[2]-1)/20)),
        save:dc=>monsterSave(day,q,dc,2,true,i),
        take:value=>reduceHP(q,value,'radiant')}));
      const missing=patients.filter(t=>t.distance<=30&&!t.target.dead&&t.target.hp<t.target.p.hp);
      const alternative=chooseSpell(a,foes,near,opt.urgent,day.combatReach);
      const forecast=alternative?Math.min(e.hp,alternative[1][1]*(alternative[1][2]+1)/2)
                *Math.min(foes.length,alternative[1][8]):damageEstimate(p,near,e.m);
      let attractive=novaValue(a,charge[1],patients,victims,charge[0]==='slot')>forecast+charge[1];
      if(day.w.novaMode==='reserve'){
        // Only HP that can keep a reachable ally's next turn are urgent.
        // Compare damage against the whole legal cast, including the level
        // of the paid slot, creature defenses and remaining target HP.
        const threatened=foes.filter(z=>z.hp>0&&z.m.dice?.length);
        let guard=0,savedTurns=0;
        const healing=(charge[1]-1)*(p.short==='Life'&&p.level>=17?6:3.5)+(p.short==='Life'&&charge[0]==='slot'?charge[1]+2:0);
        for(const {target} of missing){
          let harm=0;
          for(const foe of threatened){
            const swing=foe.m.dice.reduce((v,[n,s,flat])=>v+n*(s+1)/2+flat,0);
            harm=Math.max(harm,swing*(foe.m.swings||1)*clip((21+(foe.m.hit||0)-target.p.ac)/20,.05,.95));
          }
          guard+=Math.max(0,Math.min(healing,target.p.hp-target.hp,harm-target.hp+1));
          if(target.hp===0&&!target.dead){guard+=damageEstimate(target.p,near,e.m);savedTurns++;}
        }
        let competing=damageEstimate(p,near,e.m);
        if(alternative){
          const [name,rule,payment]=alternative,[min,k,sides,up,flat,stat,type,half,count]=rule;
          const expected=stat==='auto'?(k+up*(payment[1]-min))*((sides+1)/2+flat):(k+up*(payment[1]-min))*(sides+1)/2+flat;
          const other=foes.slice(0,count).reduce((value,foe)=>{
            let fail=stat==='auto'?1:clip((p.dc-foe.m.save[statIndex[stat]]-1)/20);
            if(stat!=='auto'&&foe.m.mr)fail*=fail;
            return value+Math.min(foe.hp,expected*(fail+(half?.5:0)*(1-fail))*effect(foe.m,type));
          },0);
          competing=Math.max(competing,other);
        }
        const damage=victims.reduce((v,q)=>v+(q.distance<=30?Math.min(q.target.hp,(charge[1]+1)*3.5*q.factor):0),0);
        const premium=['wish','wishArcanum','grand'].includes(charge[0]);
        const cost=premium?9:charge[0]==='intervention'?5:charge[1];
        attractive=damage+guard>competing+cost&&(!premium||savedTurns>0||guard>0&&opt.urgent);
      }
      if((missing.length||victims.some(q=>q.distance<=30))&&attractive){
        a.pay('Holy Nova',charge);nova(a,charge,patients,victims,day.rd[i],{immediate:day.condition==='novaFirst'});
        if(a.policy!==2&&missing.length>1)barrier(a);
        classBonus(day,i,foes.find(z=>z.hp>0),near,opt.ally);
        day.assigned(i,'combat');return;
      }
    }
  }
  if(e.m.type!=='object'&&foes.length>=2&&opt.round===1&&a.policy!==2&&near&&a.con!=='Spirit Guardians'){
    const pay=a.can('Spirit Guardians');if(pay){a.pay('Spirit Guardians',pay);a.spiritRank=pay[1];spiritPulse(day,i,foes);return;}
  }
  if(e.m.type!=='object'&&e.sight!==false&&e.hp>=45&&foes.length===1&&opt.urgent&&e.m.name!=='Vecna the Archlich'&&(near||(day.combatReach??60)<=60)){
    const pay=a.can('Power Word Kill');
    if(pay&&(e.hp<=100||effect(e.m,'psychic')*78>Math.max(24,damageEstimate(p,near,e.m)*1.5))){
      a.pay('Power Word Kill',pay);
      if(e.hp<=100){const remaining=e.hp;e.hp=0;if(e.lossLedger)e.lossLedger.self+=remaining;}
      else reduceHP(e,parity.psi.psychicRoll(day,i,12,12,e,'psychic'),'psychic','self',{owner:i,ignoreResistance:parity.psi.sharpened(a)});
      day.assigned(i,'combat');return;
    }
  }
  if(a.gems.length&&!a.bodies.length&&e.m.type!=='object'&&a.policy!==2){
    deployBodies(a);return;
  }
  if(p.short==='Artillerist'&&!a.cannon){
    const slot=a.slots.findIndex(s=>s>0);
    if(!a.used.has('cannon')||slot>=0){
      if(a.used.has('cannon')){a.slots[slot]--;a.slotTurn=true;a.spent++;}
      a.used.add('cannon');a.cannon=1;
      if(p.level>=15){const next=a.slots.findIndex(s=>s>0);if(next>=0){a.slots[next]--;a.cannon++;a.spent++;}}
      classBonus(day,i,e,near,opt.ally);return;
    }
  }
  if(p.short==='Light'&&a.channel&&foes.length>=2&&e.m.type!=='object'&&opt.round<=2){
    const amt=day.rd[i].sum(2,10)+p.level;a.channel--;for(const q of foes.slice(0,4))
      reduceHP(q,simpleEnemySave(day,q,p.dc,2,i)?Math.floor(amt/2):amt,'radiant');return;
  }
  if(p.short==='Twilight'&&a.channel&&!a.twilight&&opt.round===1&&a.policy!==1&&e.m.cr>=p.level/3){
    a.channel--;a.twilight=10;a.temp=Math.max(a.temp,p.level+day.rd[i].die(6));return;
  }
  if(p.cls==='Barbarian'&&!a.rageOn&&a.bonus&&a.rages&&near&&!a.con){a.rages--;a.rageOn=true;a.bonus=false;}
  if(p.cls==='Ranger'&&a.bonus&&a.con==="Hunter's Mark"&&a.mark!==e&&(!a.mark||a.mark.hp<=0)){
    a.mark=e;a.bonus=false;
  }else if(p.cls==='Ranger'&&a.bonus&&a.mark!==e&&!a.con&&(a.marks??a.tab['Favored Enemy'])>0&&e.m.type!=='object'){
    a.marks=(a.marks??a.tab['Favored Enemy'])-1;a.con="Hunter's Mark";a.mark=e;a.bonus=false;
  }
  const spell=!opt.rod&&e.m.type!=='object'&&chooseSpell(a,foes,near,opt.urgent,day.combatReach);
  if(spell&&!(spell[1][0]===0&&p.cls==='Magus'&&p.level>=5&&p.atts===1)){
    spellHit(day,i,spell,foes);
    const later=foes.find(x=>x.hp>0);
    if(later&&parity.ill.spellblade(a,spell[0],near))physical(day,i,later,near,{...opt,extra:'single'});
    if(later&&a.bonus&&(p.cls==='Magus'&&p.level>=5||p.publication?.form==='Order of the Profane Soul'&&p.level>=7&&spell[1][0]===0)){
      a.bonus=false;physical(day,i,later,near,{...opt,extra:'single'});
    }
  }else blastOrWeapon(day,i,e,near,opt);
  if(wl.isWarlord(a))wl.endAction(day,i,foes,near,{attack:attackRoll,damage:reduceHP},opt);
  classBonus(day,i,foes.find(z=>z.hp>0),near,opt.ally);
  if(a.surge&&e.hp>0&&a.surgeStamp!==day.at&&(opt.urgent||a.policy===1||a.policy===0&&opt.round===1)&&!opt.noSurge){
    a.surge--;a.surgesUsed++;a.surgeStamp=day.at;
    if(p.short==='Sorrow Knight'&&p.level>=18)a.special.mantle=(a.special.ownerTurns||0)+10;
    physical(day,i,e,near,{...opt,extra:true});
  }
  if(a.bonus&&a.wind&&a.hp<p.hp*.55){a.wind--;a.bonus=false;a.hp=Math.min(p.hp,a.hp+day.rd[i].die(10)+p.level);}
}
export function control(day,i,foes,opt={}){
  const a=day.party[i],p=a.p;if(!foes.length||a.hp<=0)return false;
  const relevant=foes.filter(e=>!e.stopped&&!e.sealed&&e.hp>0);
  if(!relevant.length)return false;
  if(wl.isWarlord(a)&&(day.combatReach??30)<=30&&relevant.length>=2){
    const live=relevant.filter(e=>!e.m.condition.includes('frightened')),pay=live.length>=2&&a.can('Fear');
    if(pay){a.pay('Fear',pay);a.con='Fear';
      for(const e of live.slice(0,3))if(!monsterSave(day,e,p.dc,4,true,i)){
        if(e.lr){e.lr--;usedLegendary(day,e);continue;}e.fearFrom=a;e.fearSpell='Fear';e.fearUntil=(a.special.ownerTurns??0)+10;
        wl.fearTransition(a,e,wl.turnContext(day,i),{mode:'paralyze'});
      }
      return true;
    }
  }
  for(const [n,mode,cap] of [['Wall of Force','wall',4],['Wall of Stone','wall',3],['Plant Growth','growth',5],['Web','web',4],['Hypnotic Pattern','charm',5],['Hold Monster','hold',1],['Entangle','entangle',3],['Command','command',1]]){
    if(mode==='wall'&&(!opt.choke||relevant[0].m.name==='Vecna the Archlich'))continue;
    if(mode==='growth'&&(!opt.plants||opt.air))continue;
    if((mode==='web'||mode==='entangle')&&opt.air)continue;
    if(mode==='hold'&&relevant.every(e=>e.m.condition.includes('paralyzed')))continue;
    if(mode==='charm'&&relevant.every(e=>e.m.condition.includes('charmed')))continue;
    const pay=a.can(n);if(!pay||a.policy===2&&pay[0]==='slot'&&pay[1]>=5)continue;
    a.pay(n,pay);let any=false;
    for(const e of relevant.slice(0,cap)){
      let success=mode==='wall'||mode==='growth';if(!success){
        const st=mode==='web'?1:mode==='entangle'?0:4;
        success=!monsterSave(day,e,p.dc,st,true,i,n);
        if(success&&e.lr){e.lr--;usedLegendary(day,e);success=false;}
        if(mode==='charm'&&e.m.condition.includes('charmed'))success=false;
      }
      if(!success)continue;
      any=true;e.owner=i;e.spell=n;e.stopped=mode==='command'?1:mode==='growth'?2:mode==='wall'?10:2;
      if(mode==='wall'&&opt.needKill)e.barrier=true;
    }
    if(any)day.assigned(i,'control');return true;
  }
  if(p.flags.stop?.length&&p.short&&!(opt.air&&p.flags.stop.every(s=>s.startsWith('ground')))&&relevant[0].m.type!=='object'){
    const e=relevant[0];const opp=p.flags.stop[0].split('/')[1];
    if(opp.includes('!')&&a.schoolUses>=Math.max(1,p.pb))return false;
    if(opp.includes('!'))a.schoolUses++;
    let ok=opp.includes('safe')||attackRoll(day.rd[i],p.prime+p.pb,e.m.ac,0,20,a)>0;
    if(opp.includes('save')){ok=ok&&!simpleEnemySave(day,e,p.dc,0,i,false,{urgent:true});if(ok&&e.lr){e.lr--;usedLegendary(day,e);ok=false;}}
    if(ok){e.stopped=1;day.assigned(i,'control');}return true;
  }
  return false;
}
export function battle(day,names,options={}){
  const o={rounds:3,ids:all,choke:false,pursuit:false,reach:30,job:'combat',...options};
  const foes=names.map(n=>typeof n==='string'?enemy(day,n):n);
  day.battleIds=o.ids;day.combatReach=o.reach;
  if(parity.bind(day,foes,o.ids,{...o,newEncounter:true})){day.parityRounds=o.rounds;}
  day.canBarb=barbsMode(day.w)==='legacy'?o.ids.some(i=>day.party[i].prepared.has('Silvery Barbs')):
    barbsMode(day.w)==='on'&&o.ids.some(i=>barbsAvailable(day.party[i]));
  if(day.canBarb&&barbsMode(day.w)==='on')day.sccDistances=new Map(o.ids.map(i=>[i,o.reach]));
  day.canDunamancy=o.ids.some(i=>day.party[i].p.short==='Chronurgy');
  if(day.canDunamancy)for(const i of o.ids){
    const caster=day.party[i];
    if(caster.p.short!=='Chronurgy'||!caster.prepared.has('Gift of Alacrity')||!caster.window||
        caster.special.giftOpportunity===day.rests)continue;
    caster.special.giftOpportunity=day.rests;
    const aims=[i,...o.ids.filter(j=>j!==i)];
    const count=caster.window===1||caster.policy===2?1:caster.policy===1?aims.length:2;
    for(const j of aims.filter(j=>(day.party[j].giftExpiry??0)<=day.hours).slice(0,count)){
      caster.slotTurn=false;
      const charge=caster.can('Gift of Alacrity');if(!charge||charge[1]>2)break;
      caster.pay('Gift of Alacrity',charge);day.party[j].giftExpiry=day.hours+8;
    }
  }
  const initial=foes.reduce((n,e)=>n+e.hp,0);
  const dice=day.r;let denied=0,turns=0,first=true,safeRounds=0;
  const initiatives=new Map();
  if(day.warlordActive){
    wl.beginEncounter(day,o.ids);
    for(const i of o.ids){
      const caster=day.party[i];
      if(!wl.isWarlord(caster)||!caster.window||caster.policy===2||caster.special.ktPreparedAt===day.rests)continue;
      const prepared=wl.prepareForBattle(caster,o.ids.map(j=>day.party[j]),day.rd[i],1,wl.turnContext(day,i),{n:1});
      if(prepared.length)caster.special.ktPreparedAt=day.rests;
    }
  }
  const pets=day.publicParty?encounterPets(day,o,dice):[];
  const dancers=o.ids.filter(i=>day.party[i].hp>0&&day.party[i].p.flags.initiative?.includes('3/bard')&&day.party[i].inspire>0);
  const dance=dancers.length?day.rd[dancers[0]].die(day.party[dancers[0]].p.inspire):0;
  if(dancers.length)day.party[dancers[0]].inspire--;
  for(const i of o.ids){
    const p=day.party[i].p,rng=day.rd[i];const roll=barbsFace(day.party[i],rng,p.cls==='Barbarian'&&p.level>=7||p.short==='Assassin'||parity.other.initiativeEdge(day.party[i])?1:0);
    const alert=['Fighter','Artificer'].includes(p.cls)?p.pb:0;
    const special=['War','Chronurgy'].includes(p.short)&&p.cls==='Wizard'?p.stat[3]:p.short==='Gloom Stalker'?p.stat[4]:0;
    const nearby=o.ids.filter(j=>day.party[j].hp>0&&(o.reach<=30||i===j||Math.abs(i-j)<=1));
    const maps=nearby.some(j=>day.party[j].p.flags.initiative?.includes('3/d4'));
    const aura=nearby.some(j=>day.party[j].p.flags.initiative?.includes('3/pb'))?p.pb:0;
    const gift=(day.party[i].giftExpiry??0)>day.hours?rng.die(8):0;
    const graceful=wl.isWarlord(day.party[i])&&p.publication.rules.some(r=>r.name==='Graceful Entrance')?p.stat[5]:0;
    initiatives.set(i,roll+p.stat[1]+alert+special+graceful+aura+gift+(maps?rng.die(4):0)+(dancers.some(j=>nearby.includes(j))?dance:0));
  }
  for(const i of o.ids){const a=day.party[i];a.rageOn=false;a.twilight=0;
    if(paidChoice(a.p)==='Tactical Combatant')resetTactical(a);
    if(a.con==='Bless'||a.con==='Spirit Guardians')a.con='';
    if(a.con==="Hunter's Mark")a.mark=null;}
  for(let r=1;r<=o.rounds;r++){
    if(o.finished?.()||!o.onTurn&&!foes.some(e=>e.hp>(o.until??0))||!day.choices(o.ids).length)break;
    day.tick(true);turns=r;let activeEnemies=0;
    const order=o.ids.map(i=>[i,initiatives.get(i)]);
    for(const pet of pets)if(pet.kind==='wolf'&&pet.hp>0)order.push([8+pet.owner,pet.init]);
    for(let i=0;i<foes.length;i++){
      const e=foes[i];if(first){
        const face=dice.die(20);const init=e.m.initEdge==='adv'?Math.max(face,dice.die(20)):e.m.initEdge==='dis'?Math.min(face,dice.die(20)):face;
        e.order=init+(e.m.init??0)+(e.m.name==='Kas the Betrayer'?dice.die(10):0);
      }
      e.reactions=e.m.name==='Vecna the Archlich'?3:0;order.push([16+i,e.order]);
    }
    order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);
    for(const [index] of order){
      o.phase?.(day,index,r,foes);
      if(day.parityActive){
        parity.finishFoe(day,parityHooks(day));day.parityRound=r;
        parity.beginTurn(day,index,r,foes,{...o,urgent:o.urgent||r===o.rounds});
      }
      if(day.canBarb){
        barbsTurn(day,index);
        const pos=order.findIndex(v=>v[0]===index);
        day.sccNext=[...order.slice(pos+1),...order.slice(0,pos+1)].map(v=>v[0]).filter(v=>o.ids.includes(v));
      }
      if(day.warlordActive){wl.setTurn(day,index,r);if(day.party[index])day.party[index].warlordTurnId=day.warlordTurnId;}
      if(o.finished?.()||!o.onTurn&&!foes.some(e=>e.hp>(o.until??0)))break;
      if(index>=8&&index<16){companionTurn(day,pets.find(p=>p.owner===index-8),foes,{attack:attackRoll,damage:bodyDamage},'own');continue;}
      if(index>=16){
        const e=foes[index-16];if(e.hp<=0)continue;e.shifted=false;
        if(e.owner!==undefined&&e.spell&&day.w.spells[e.spell]?.conc&&!holds(day.party[e.owner],e.spell)){e.stopped=0;e.barrier=false;}
        if(e.sorrowBy&&e.sorrowBy.special.ownerTurns>=e.sorrowUntil){e.stopped=0;e.sorrowBy=null;}
        if(e.stingSleep){denied++;continue;}
        if(e.stopped){denied++;e.stopped--;
          if(e.stunnedBy!==undefined){
            const caster=day.party[e.stunnedBy];
            if(caster.con!=='Hold Monster'||simpleEnemySave(day,e,caster.p.dc,4,index,true,{urgent:true}))delete e.stunnedBy;
            else e.stopped=1;
          }
          if(['Web','Entangle','Plant Growth'].includes(e.spell)&&o.reach<=30)
            hostileTurn(day,e,o.ids.filter(i=>!day.party[i].away),r,o);
          continue;}
        activeEnemies++;
        if(!o.enemyAction?.(day,e,r))hostileTurn(day,e,o.ids.filter(i=>!day.party[i].away),r,o);
        if(day.warlordActive)wl.endEnemyTurn(e,o.reach);
        e.late=false;continue;
      }
      const a=day.party[index],p=a.p;a.deathSave(day.rd[index]);
      if(a.hp<=0){
        if(p.publication?.chassis.pet)finishCommandedTurn(day,index,foes,{attack:attackRoll,damage:bodyDamage});
        if(!a.dead&&p.publication?.parity?.hound){
          parity.hound.ownerTurn(day,index);const target=foes.find(z=>z.hp>0);
          if(target)parity.hound.bite(day,index,target,parityHooks(day));
        }
        continue;
      }
      a.round();
      if(day.parityActive)parity.actorReady(day,index,foes,{...o,urgent:o.urgent||r===o.rounds});
      try{
      for(const e of foes)e.reacted=false;
      for(const j of o.ids)if(day.party[j].twilight>0&&day.party[j].hp>0&&
          (index===j||o.reach<=30))a.temp=Math.max(a.temp,day.party[j].p.level+day.rd[j].die(6));
      if(o.onTurn?.(day,index,r,foes))continue;
      const alive=foes.filter(e=>e.hp>(o.until??0)&&!e.barrier&&!e.shifted);
      if(!alive.length)continue;
      if(o.operate&&o.operate(day,index,r,alive))continue;
      if(r===1&&o.ids.length>=3&&a.policy===2&&!a.con&&!o.pursuit&&alive[0].m.cr>=p.level*.7){
        const pay=a.can('Bless');
        if(pay&&['slot','free','intervention'].includes(pay[0])){
          a.pay('Bless',pay);for(const j of o.ids.slice(0,3))day.party[j].blessedBy=a;continue;
        }
      }
      if(o.pursuit&&(!o.needKill||alive.length>1)&&a.policy!==1&&control(day,index,alive,o))continue;
      const far=o.reach>p.speed&&r===1;
      let near=!far&&(p.cls==='Barbarian'||p.cls==='Monk'||p.cls==='Paladin'||p.cls==='Guard'||p.short==='Bladesinger'||
        (p.cls==='Cleric'||p.short==='Divine Soul')&&o.reach<=30&&a.policy!==2||o.forceClose);
      if(!far&&p.publication?.weapon.length){
        const [remote,melee]=p.publication.weapon;
        const forecast=w=>w.range?(w.dice*(w.die+1)/2+w.flat)*(21+w.hit-alive[0].m.ac):0;
        near=near||p.publication.chassis.fists||['Illrigger','Captain','Champion','Warden'].includes(p.cls)||forecast(melee)>forecast(remote);
        near=!!near;
      }
      if(o.position)near=o.position(day,index,r,alive,near);
      if(alive[0].board)near=index===o.rod?staffReach(day,alive[0],index):
        near&&walkTo(alive[0].board,index,alive[0].board.x,5);
      if(day.sccDistances&&near)day.sccDistances.set(index,Math.max(5,o.reach-r*p.speed));
      if(o.healer&&o.ids.some(j=>day.party[j].hp<=0&&!day.party[j].dead)&&a.prepared.has('Healing Word')&&a.bonus){
        const j=o.ids.find(j=>day.party[j].hp<=0&&!day.party[j].dead);const pay=a.can('Healing Word');
        if(pay&&['slot','free','mastery','arcanum'].includes(pay[0])){a.pay('Healing Word',pay);a.bonus=false;
          singleSpellHealing(a,day.party[j],pay,(p.short==='Life'&&p.level>=17?8*pay[1]:day.rd[index].sum(2*pay[1],4))+p.prime,
            8*pay[1]+p.prime);}
      }
      if(o.healer&&r===1&&a.policy===2&&o.rounds>=3&&o.ids.length>=2&&a.prepared.has('Prayer of Mending')){
        const charge=a.can('Prayer of Mending');const position=()=>o.ids.filter(j=>!day.party[j].away)
          .map((j,k)=>({target:day.party[j],x:o.reach<=30?5*k:20*k}));
        const first=position().filter(z=>!z.target.dead&&Math.abs(z.x-position().find(y=>y.target===a)?.x)<=60)
          .sort((x,y)=>Number(y.target.p.cls==='Guard')-Number(x.target.p.cls==='Guard'))[0];
        if(charge&&first&&placePrayer(a,charge,first.target,position))continue;
      }
      const old=alive[0].hp;
      offense(day,index,alive,near,{round:r,urgent:o.urgent||r===o.rounds,rod:o.rod===index,ally:o.ids.includes(1)&&day.party[1].hp>0});
      if(a.storyHaste&&a.hasteStamp!==day.at&&alive[0].hp>(o.until??0))physical(day,index,alive[0],near,{round:r,extra:'haste',rod:o.rod===index,ally:false});
      if(alive[0].hp<old)day.assigned(index,o.job);
      }finally{
        if(p.publication?.chassis.pet)finishCommandedTurn(day,index,foes,{attack:attackRoll,damage:bodyDamage});
        if(p.publication?.parity?.hound)parity.hound.freeBite(day,index,foes,parityHooks(day));
        endTurn(a);
        for(const e of foes)if(e.blindOwner===a&&a.special.ownerTurns>=e.blindUntil){e.blind=false;e.blindOwner=null;}
      }
    }
    if(day.parityActive)parity.finishFoe(day,parityHooks(day));
    if(!activeEnemies)safeRounds++;first=false;
    for(const i of o.ids)if(day.party[i].bodies.length){o.bodyOwner?.(i);bodyTurns(day,i,foes,o.reach,r);}
  }
  const left=foes.filter(e=>e.hp>(o.until??0));const survivors=day.choices(o.ids);
  day.battleIds=null;day.combatReach=null;day.canBarb=false;day.sccTurn=undefined;day.sccNext=null;day.sccDistances=null;
  return {won:!left.length&&!!survivors.length,blocked:!!survivors.length&&(!left.length||left.every(e=>e.stopped||e.barrier||e.sealed)),
    killed:foes.length-left.length,denied,safeRounds,turns,hp:foes.reduce((s,e)=>s+e.hp,0),initial,foes};
}
import {rawAttack,beforeStrikes,extraDamage,bonusSwings,mitigate,personalAid,publishCombatAction} from '../../published-coverage/typed_actions.mjs';
