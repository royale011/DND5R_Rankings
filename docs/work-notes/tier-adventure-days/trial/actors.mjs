/* Fixed build, prepared list and actual resource ledger for a single adventuring day. */
import {beginTurn,damageAfterBarrier,resolvePrayer} from './healing.mjs';
import {countPayment} from './spell-usage.mjs';
import {barbsMode,barbsProfile,SCC} from './barbs-profiles.mjs';
import {barbsFace,barbsTest} from './barbs.mjs';
export const SK = Object.fromEntries(['Athletics','Stealth','Tools','Investigation','Arcana','Perception','Survival','Insight','Persuasion','Deception','Intimidation','Nature','Medicine'].map((s,i)=>[s,i]));
export const STAT = {str:0,dex:1,con:2,int:3,wis:4,cha:5};
export const clip = (x,lo=0,hi=1)=>Math.max(lo,Math.min(hi,x));
export function mix(x) {
  x=Math.imul(x^(x>>>16),0x85ebca6b); x=Math.imul(x^(x>>>13),0xc2b2ae35);
  return (x^(x>>>16))>>>0;
}
export class Dice {
  constructor(seed) { this.x=mix(seed)||1; }
  uniform() {let x=this.x; x^=x<<13;x^=x>>>17;x^=x<<5;this.x=x>>>0;return this.x/4294967296;}
  die(s) {return 1+Math.floor(this.uniform()*s);}
  sum(n,s) {let out=0;for(let i=0;i<n;i++)out+=this.die(s);return out;}
  test(dc,mod=0) {return this.die(20)+mod>=dc;}
}
const priority = [
  'Pass without Trace|Locate Object|Speak with Animals|Entangle|Healing Word',
  'Speak with Animals|Create or Destroy Water|Detect Magic|Cure Wounds|Entangle',
  'Invisibility|Disguise Self|Pass without Trace|Locate Object|Knock',
  'Sending|Fog Cloud|Web|Healing Word|Misty Step',
  'Web|Pass without Trace|Knock|Stone Shape|Invisibility',
  'Wall of Force|Plant Growth|Spike Growth|Sending|Healing Word',
  'Pass without Trace|Knock|Locate Object|Misty Step|Invisibility',
  'Speak with Dead|Zone of Truth|Detect Thoughts|Lesser Restoration|Comprehend Languages',
  'Knock|Invisibility|Pass without Trace|Create or Destroy Water|Dimension Door',
  'Invisibility|Knock|Web|Dispel Magic|Wall of Force',
  'Wall of Stone|Plant Growth|Pass without Trace|Arcane Eye|Wall of Force',
  'Purify Food and Drink|Speak with Dead|Lesser Restoration|True Seeing|Scrying',
  'Sending|Detect Thoughts|Tongues|Disguise Self|Scrying',
  'Plane Shift|Gate|Banishment|Wall of Force|Dispel Magic',
  'Wall of Force|Synaptic Static|Fireball|Dispel Magic|Hypnotic Pattern',
  'Heal|Mass Heal|Power Word Heal|Cure Wounds|Holy Nova|Prayer of Mending|Counterspell',
  'Sending|Scrying|Teleport|Tongues|Zone of Truth',
  'Gate|Plane Shift|Sending|Wall of Force|Tongues',
  'Dispel Magic|Disintegrate|Arcane Eye|Dimension Door|Wall of Force',
  'Disintegrate|Heal|True Seeing|Counterspell|Dispel Magic',
  'Detect Thoughts|Disguise Self|Healing Word','Dispel Magic|Pass without Trace|Counterspell',
  'Wall of Force|Dispel Magic|Healing Word','Plane Shift|Sending|Tongues'
].map(s=>s.split('|'));
for(const i of [0,3,5,7,10,14,15,19]){
  priority[i].push('Holy Nova','Astral Flood','Searing Orb','Prayer of Mending','Tortoise Shell');
}
for(const i of [1,4,10,16])priority[i].push('Conjure Tools');

import {taskCantrip} from '../../published-coverage/task_permissions.mjs';
import * as spellSurge from '../../published-coverage/arcane_order_surge.mjs';
export function profile(raw) {
  const p={...raw};
  for (const k of ['known','gear','trained','mastery','free','arcanum','ritual','flex']) p[k]=new Set(raw[k]);
  p.tags=new Set(raw.flags.case||[]);p.magicWeapons=p.gear.has('weapon')||p.gear.has('enhanced');
  p.mod={};p.floor={};p.adv={};
  for(const [n,i] of Object.entries(SK)) {
    p.mod[n]=p.skills[i];p.floor[n]=p.cls==='Rogue'&&p.level>=7&&p.trained.has(n)?10:1;
    if(n==='Tools'&&p.cls==='Rogue'&&p.level>=7)p.floor[n]=10;
    if(n==='Investigation'&&p.gear.has('bangle')&&p.trained.has(n))p.floor[n]=10;
  }
  for(const [k,n,skills,v,limited] of p.skillTraits){
    if(limited||n==='Chronal Shift')continue;
    for(const s of skills){
      if(k==='skillfloor')p.floor[s]=Math.max(p.floor[s]||1,v);
      if(k==='skilladv')p.adv[s]=true;
    }
  }
  p.plans=new Map();
  return p;
}
export function commoner(ref,job) {
  const p={...ref,cls:job,short:'',mod:{...ref.mod},floor:{...ref.floor},adv:{},plans:new Map(),
           known:new Set(),gear:new Set(),tags:new Set()};
  if(job==='Guard'){
    p.stat=[3,2,3,0,1,0];p.hp=13+(p.level-1)*8;p.ac=p.level>=5?18:16;
    p.atts=1+Number(p.level>=5)+Number(p.level>=11);p.mod.Athletics=3+p.pb;
  }else{
    p.stat=[1,3,2,1,2,0];p.hp=10+(p.level-1)*6;p.ac=15;
    p.mod.Tools=2+p.pb;p.mod.Perception=2+p.pb;p.mod.Survival=2+p.pb;p.mod.Stealth=2+p.pb;
  }
  return p;
}
function planned(p,day,window,world) {
  const id=day*4+window;
  if(p.plans.has(id))return p.plans.get(id);
  let list=new Set(p.known);
  const capacity=window===3?(p.fullLongPreparation||['Cleric','Druid','Wizard','Artificer'].includes(p.cls)?p.prepCapacity:1):
    window===2&&p.cls==='Wizard'&&p.level>=5?1:0;
  const wanted=priority[day]||[];
  const allowed=window===3?p.longBook:window===2?p.shortBook:[];
  const swap=wanted.filter(n=>allowed.includes(n)&&!list.has(n)).slice(0,capacity);
  // Always-prepared features and feats do not consume a preparation slot.
  const drop=[...list].filter(n=>p.releasable.has(n)&&!wanted.includes(n)).reverse();
  const unrepresented=p.prepCapacity-p.releasable.size;
  for(let i=0;i<Math.min(swap.length,unrepresented+drop.length);i++){
    if(i>=unrepresented)list.delete(drop[i-unrepresented]);
    list.add(swap[i]);
  }
  p.plans.set(id,list);return list;
}

export function preparedFormulas(p,day,window,known,wanted=priority[day]||[]){
  if(!p.formulaBook)return [p.arcanum,known];
  const chosen=new Set(Object.keys(p.formulaBook.chosen));
  if(window!==3)return [chosen,known];
  for(const spell of wanted){
    const rank=p.formulaBook.shelf[spell];
    if(!rank||chosen.has(spell))continue;
    const drop=[...chosen].find(n=>p.formulaBook.chosen[n]===rank&&!wanted.includes(n));
    if(!drop)continue;
    const updated=new Set(known);
    chosen.delete(drop);chosen.add(spell);updated.delete(drop);updated.add(spell);
    return [chosen,updated];
  }
  return [chosen,known];
}
export class Actor {
  constructor(p,world,day,window,policy) {
    this.p=p;this.w=world;this.day=day;this.window=window;this.policy=policy;
    [this.arcanum,this.prepared]=preparedFormulas(p,day,window,planned(p,day,window,world));this.tab=world.tables[p.cls]?.[p.level-1]||{};
    this.hp=p.hp;this.slots=p.slots.slice();this.used=new Set();this.hd=p.hitDieCount??p.level;
    this.wind=this.tab['Second Wind']||0;this.focus=this.tab['Focus Points']||0;
    this.channel=this.tab['Channel Divinity']||0;this.wild=this.tab['Wild Shape']||0;
    this.rages=this.tab.Rages||0;this.surge=p.cls==='Fighter'&&p.level>=2?1+Number(p.level>=17):0;
    this.inspire=p.inspire?Math.max(1,p.stat[5]):0;
    this.genius=p.cls==='Artificer'&&p.level>=7?Math.max(1,p.prime):0;
    this.psi=p.short==='Soulknife'?p.pb*2:p.short==='Psi Warrior'?4+2*[5,9,13,17].filter(x=>p.level>=x).length:0;
    this.maneuver=p.short==='Battle Master'?4+Number(p.level>=7)+Number(p.level>=15):0;
    this.lay=p.lay?5*p.level:0;this.healPool=p.short==='Celestial'?p.level+1:p.short==='Dreams'?p.level:0;
    this.storage=p.stored?2*Math.max(1,p.prime):0;this.web=7;this.helm=3;this.cube=36;
    if(p.gear.has('sccEnspelledStaff')){this.sccStaff=6;this.sccStaffDawn=0;}
    this.quicken=p.cls==='Sorcerer'&&p.level>=3?p.level:0;this.di=p.readyDI;this.greater=p.greater;
    this.con='';this.temp=0;this.bonus=true;this.react=true;this.shortCount=0;this.dawn=false;
    this.spent=0;this.hits=0;this.cover=0;this.chargeUse=0;this.surgesUsed=0;
    this.rageOn=false;this.aura=false;this.hasGem=p.gear.has('airgem');this.summon=0;
    this.exhaust=0;this.portent=null;this.schoolUses=0;this.phase=0;
    this.failures=0;this.successes=0;this.dead=false;this.stable=false;
    this.priest=p.short==='War'?Math.max(1,p.stat[4]):0;
    this.cannon=0;this.twilight=0;this.special={};
    if(p.publication)initPublished(this);
    this.sorrow=p.short==='Sorrow Knight'?3+Number(p.level>=10)+Number(p.level>=15):0;
    this.bodies=[];this.gems=['airgem','watergem','firegem','earthgem','brazier','censer'].filter(n=>p.gear.has(n));
  }
  rest(long,dice) {
    if(this.dead)return;
    if(this.special.parity?.form){this.con='';parityShape.restore(this);}
    if(long&&this.p.cls==='Blood Hunter')parityBlood.stripBeforeLongRest(this);
    const keptBlood=this.p.cls==='Kindred'?parityKindred.blood(this):0;
    if(long&&this.p.cls==='Kindred'&&!parityKindred.canLongRest(this,dice))return this.rest(false,dice);
    if(long){
      const {p,w,day,policy}=this;
      const staff=this.sccStaff,broken=this.sccStaffBroken,lastDawn=this.sccStaffDawn;
      const carry=[this.spent,this.hits,this.chargeUse,this.surgesUsed,this.shortCount,this.hasGem,this.exhaust,this.magicPrimary];
      const oldWolf=this.special.beastCompanion,oldCompanion=this.special;
      const recovered=new Actor(p,w,day,3,policy);Object.assign(this,recovered);
      if(p.cls==='Kindred')parityKindred.keepBlood(this,keptBlood);
      if(oldWolf){this.special.beastCompanion=oldWolf;if(oldWolf.hp>0)oldWolf.hp=oldWolf.maxHP??oldWolf.hp;}
      if(p.publication?.chassis.pet)restCompanion(this,true,oldCompanion);
      [this.spent,this.hits,this.chargeUse,this.surgesUsed,this.shortCount,this.hasGem,this.exhaust,this.magicPrimary]=carry;
      if(staff!==undefined){
        const dawn=this.sccDay?.sccDawns??lastDawn;
        this.sccStaff=broken?0:Math.min(6,staff+(dawn>lastDawn&&staff<6?dice.die(6):0));
        this.sccStaffDawn=dawn;this.sccStaffBroken=broken;
      }
      this.exhaust=Math.max(0,this.exhaust-1);this.dawn=true;
      return;
    }
    this.shortCount++;this.rageOn=false;this.summon=0;this.con='';this.aura=false;
    if((this.p.officialPaidFeat??this.p.paidFeat)==='Tactical Combatant'){this.special.tacticalCheck=false;this.special.bufferingStrike=false;}
    if(this.p.publication){restPublished(this);if(this.p.publication.chassis.pet)restCompanion(this,false);sourceRest(this);stopShortEffects(this);if(isWarlord(this))restWarlord(this);}
    this.special.atoned?.clear();this.special.ownerTurns=(this.special.ownerTurns||0)+600;
    delete this.prayer;this.special.sorrowFear=false;this.special.mantle=0;
    if(this.p.short==='Sorrow Knight')this.sorrow=3+Number(this.p.level>=10)+Number(this.p.level>=15);
    this.cannon=0;this.twilight=0;this.bodies.length=0;this.special.star=false;if(this.p.short==='War')this.priest=Math.max(1,this.p.stat[4]);
    if(this.p.cls==='Wizard'&&this.p.level>=5&&this.window<2){
      this.window=2;this.prepared=planned(this.p,this.day,2,this.w);
    }
    this.surge=this.p.cls==='Fighter'&&this.p.level>=2?1+Number(this.p.level>=17):0;
    this.wind=Math.min(this.tab['Second Wind']||0,this.wind+1);
    this.focus=this.tab['Focus Points']||0;
    this.channel=Math.min(this.tab['Channel Divinity']||0,this.channel+1);
    this.wild=Math.min(this.tab['Wild Shape']||0,this.wild+1);this.rages=Math.min(this.tab.Rages||0,this.rages+1);
    if(this.p.cls==='Bard'&&this.p.level>=5)this.inspire=Math.max(1,this.p.stat[5]);
    if(this.p.cls==='Warlock')this.slots=this.p.slots.slice();
    if(this.p.cls==='Wizard'&&!this.used.has('recovery')){
      let value=Math.ceil(this.p.level/2),recovered=0;
      for(let i=Math.min(value,5)-1;i>=0;i--)while(i+1<=value&&this.slots[i]<this.p.slots[i]){
        this.slots[i]++;value-=i+1;recovered++;
      }
      if(recovered)this.used.add('recovery');
    }
    if(this.p.short==='Battle Master')this.maneuver=4+Number(this.p.level>=7)+Number(this.p.level>=15);
    if(this.p.short==='Soulknife'||this.p.short==='Psi Warrior')this.psi=Math.min(this.p.pb*2,this.psi+1);
    while(this.hp>0&&this.hd>0&&this.hp<this.p.hp-2){this.hd--; const faces=this.p.hitDieFaces||({Barbarian:12,Fighter:10,Guard:10,Ranger:10,Paladin:10,Wizard:6,Sorcerer:6})[this.p.cls]||8;this.hp=Math.min(this.p.hp,this.hp+Math.max(1,dice.die(faces)+this.p.stat[2]));}
    this.bonus=true;this.react=true;
  }
  round() {beginTurn(this);this.bonus=true;this.react=true;this.slotTurn=false;}
  deathSave(d){
    if(this.p.publication&&this.hp===0&&bodyRecover(this,0))return;
    if(this.hp>0){this.failures=0;this.successes=0;this.stable=false;return;}
    if(this.dead||this.stable)return;
    if(this.p.cls==='Kindred'){this.successes++;if(this.successes>=3)this.stable=true;return;}
    const n=barbsFace(this,d);
    if(n===20){this.hp=1;this.failures=0;this.successes=0;return;}
    if(n>=10)this.successes++;else this.failures+=n===1?2:1;
    this.dead=this.failures>=3;this.stable=this.successes>=3;
  }
  can(n,min=0,options={}) {
    if(n===SCC&&barbsMode(this.w)==='off')return null;
    if(this.p.publication?.conditionalSlot.includes(n)&&this.used.has('onceSlot/'+n))return null;
    const {p,w}=this;const def=permittedSpell(this,n);if(!def||this.hp<=0)return null;
    const rank=Math.max(def.level,min);
    const material=def.material;
    const costly=!!material&&typeof material==='object'&&(material.cost>0||material.consume===true);
    const materialOk=!costly||options.material;
    if(this.rageOn||this.dead)return null;
    const missingCompanion=p.publication?.chassis.petSpells&&borrowedSpellUnavailable(this,n,options);
    if(options.surgeOnly)return spellSurge.payment(this,n,min,options);
    if(isWarlord(this)){const gift=offerWarlord(this,n,min,{turnId:this.warlordTurnId});if(gift)return gift;}
    if(options.ritual&&def.ritual&&materialOk&&(p.ritual.has(n)||!missingCompanion&&this.prepared.has(n)))return ['ritual',def.level];
    if(p.publication){
      const printed=p.publication.chassis.originalSpells?.find(x=>x.name===n&&rank===def.level&&(!x.selfOnly||options.self)&&
        (x.uses===-1||(this.special.pubUsed['template/'+x.pool]||0)<x.uses));
      if(printed)return ['template',def.level,printed.pool,printed.uses];
    }
    if(!def.level&&(this.prepared.has(n)||taskCantrip(p,n,this.window))&&!missingCompanion)return ['cantrip',0];
    if(p.mastery.has(n)&&min<=def.level)return ['mastery',def.level];
    if(p.cls==='Kindred'&&min<=def.level){const innate=parityKindred.innate(this,n);if(innate)return innate;}
    if(p.free.has(n)&&!this.used.has(n)&&rank===def.level)return ['free',rank];
    if(n===SCC&&rank===1&&this.sccStaff>0&&p.gear.has('sccEnspelledStaff')&&!this.sccStaffBroken&&!this.sccStaffStowed)return ['sccStaff',1];
    if(this.arcanum.has(n)&&!this.used.has(n)&&rank===def.level&&materialOk)return ['arcanum',rank];
    const bookItem=p.publication?.equipment;
    if(bookItem?.spell.includes(n)&&rank===def.level&&(this.special.itemChargesUsed||0)<bookItem.charges)return ['bookItem',rank];
    if(n==='Web'&&p.stored===n&&this.storage>0)return ['storage',2];
    if(n==='Web'&&p.gear.has('web')&&this.web>0)return ['web',2];
    if(n==='Dimension Door'&&p.gear.has('cape')&&!this.used.has('cape'))return ['cape',4];
    if(n==='Teleport'&&p.gear.has('helm')&&this.helm>0)return ['helm',7];
    if(n==='Scrying'&&p.gear.has('crystal'))return ['crystal',5];
    if(p.publication){
      const grant=offerSourceCast(this,n,min,options);if(grant&&materialOk)return grant;
    }
    if(p.publication?.magusSurge){const gift=spellSurge.select(this,n,min,options);if(gift)return gift;}
    if(!missingCompanion&&this.prepared.has(n)&&!this.arcanum.has(n)&&materialOk&&(!this.slotTurn||options.offTurn)&&rank>0){
      for(let i=rank-1;i<this.slots.length;i++)if(this.slots[i]>0)return ['slot',i+1];
    }
    if(this.di&&def.level<=5&&(w.clericSet.has(n)||def.cleric||p.publication?.clericDomain?.includes(n))&&def.time.unit!=='reaction'&&min<=def.level)
      return ['intervention',def.level];
    if(def.level<=8&&min<=def.level&&def.time.unit!=='reaction'){
      if(p.arcanum.has('Wish')&&!this.used.has('Wish'))return ['wishArcanum',def.level];
      if(this.prepared.has('Wish')&&this.slots[8]>0&&!this.slotTurn)return ['wish',def.level];
      if(this.greater&&this.di)return ['grand',def.level];
    }
    return null;
  }
  pay(n,payment) {
    if(!payment)return false;
    if(payment[0]===spellSurge.token&&!spellSurge.pay(this,n,payment))return false;
    if(globalThis.trackHolyNova)countPayment(this,n);
    if(this.p.publication&&paySourceCast(this,n,payment))return true;
    if(isWarlord(this)&&payWarlord(this,n,payment))return true;
    if(payment[0]==='template'&&payment[3]>0){const k='template/'+payment[2];this.special.pubUsed[k]=(this.special.pubUsed[k]||0)+1;}
    if(payment[0]==='bookItem')this.special.itemChargesUsed=(this.special.itemChargesUsed||0)+1;
    if(this.p.publication?.conditionalSlot.includes(n))this.used.add('onceSlot/'+n);
    const [type,r]=payment;
    if(type==='slot'){this.slots[r-1]--;this.slotTurn=true;}
    if(type==='sccStaff'){this.sccStaff--;this.chargeUse++;if(this.sccStaff===0&&this.sccDay?.r?.die(20)===1)this.sccStaffBroken=true;}
    if(type==='free'||type==='arcanum')this.used.add(n);
    if(type==='kindredFeat')this.used.add(n);
    if(type==='wishArcanum')this.used.add('Wish');
    if(type==='intervention'||type==='grand')this.di=false;
    if(type==='wish'){this.slots[8]--;this.slotTurn=true;}
    if(type==='helm')this.helm--;if(type==='web')this.web--;if(type==='storage')this.storage--;
    if(type==='cape')this.used.add('cape');
    if(!['ritual','cantrip','mastery','crystal','magusMark'].includes(type))this.spent++;
    const paidRule=this.w.spells[n]?.permissionBooks?permittedSpell(this,n):this.w.spells[n];
    if(paidRule?.conc){if(this.p.publication)setConcentration(this,n);else this.con=n;this.rageOn=false;}
    if(this.p.publication?.parity)parityAfterSpell(this,n,payment);
    return true;
  }
  hit(amount,dice,alreadyResisted=false) {
    if(!amount||this.hp<=0)return;
    amount=damageAfterBarrier(this,amount,alreadyResisted);
    if(!amount)return;
    if(this.p.cls==='Kindred'||this.p.cls==='Spellcaster Sidekick'&&this.p.level>=20){/* Damage does not interrupt these maintained spells. */}
    else if(this.p.publication)concentrateAfterDamage(this,amount,dice);
    else if(this.con&&!barbsTest(this,dice,Math.min(30,Math.max(10,Math.floor(amount/2))),this.p.save[2]))this.con='';
    const taken=Math.min(this.temp,amount);this.temp-=taken;
    if(amount-taken>=this.hp+this.p.hp)this.dead=true;
    this.hp=Math.max(0,this.hp-amount+taken);
    if(!this.hp){this.con='';this.rageOn=false;if(this.special.secondCon?.kind==='moon')delete this.special.secondCon;}
    if(this.prayer)resolvePrayer(this,amount,dice);
  }
}
export function uniformProfile(p, d, gear, seed) {
  const rows=d[gear];let acc=0;
  for(const [ids,pct] of rows){acc+=pct;if(seed<acc)return ids;}
  return rows.at(-1)[0];
}
export function prepareProfiles(raw, world){
  world.sccBarbsMode??=barbsMode(world);
  const result=raw.map(input=>{
    const v=barbsProfile(input,barbsMode(world));
    const p=profile(v);p.releasable=new Set(v.releasable||v.known.filter(n=>!p.free.has(n)&&!p.arcanum.has(n)));
    return p;
  });
  return result;
}
import {initPublished,restPublished} from '../../published-coverage/typed_actions.mjs';
import {afterSpell as parityAfterSpell,kindred as parityKindred,shape as parityShape,bh as parityBlood} from '../../published-coverage/parity_actions.mjs';
import {restCompanion} from '../../published-coverage/commanded_turn.mjs';
import {borrowedSpellUnavailable} from '../../published-coverage/tamer_commands.mjs';
import {permittedSpell} from '../../published-coverage/spell_permissions.mjs';
import {isWarlord,restWarlord,offerCast as offerWarlord,payCast as payWarlord} from '../../published-coverage/warlord_runtime.mjs';
import {setConcentration,concentrateAfterDamage,stopShortEffects} from '../../published-coverage/concentration.mjs';
import {offerSourceCast,paySourceCast,shortRestDelta as sourceRest,bodyRecover} from '../../published-coverage/source_actions_delta3.mjs';
