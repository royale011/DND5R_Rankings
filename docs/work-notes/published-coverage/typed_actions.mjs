/* Published, source-qualified permissions. Counters belong to this actor until the printed rest. */
import {alphaCommand,startCombo,useMainCommand} from './tamer_commands.mjs';
const ST={str:0,dex:1,con:2,int:3,wis:4,cha:5};
const cap=(x,a,b)=>Math.max(a,Math.min(b,x));
function rules(a,kind){return a.p.publication?.rules.filter(r=>r.kind===kind)||[];}
function open(a){return a.p.publication?.chassis||{};}
function remaining(a,key){return (a.special.pubUsed??={})[key]||0;}
function spend(a,key,limit,quantity=1){
  if(!(limit>=quantity)||remaining(a,key)+quantity>limit)return false;
  a.special.pubUsed[key]=remaining(a,key)+quantity;a.spent++;return true;
}
export function restPublished(a){
  const u=a.special.pubUsed;if(!u)return;
  for(const key of Object.keys(u))if(key.startsWith('sr/')||key==='risk'||key==='moxie'||key==='seals'||key==='lead'||key==='maledict')delete u[key];
  if(a.p.publication?.pact)a.slots=a.p.slots.slice();
  if(a.p.publication?.feat==='Metabolistic Magic'&&!a.used.has('vitalFuel')&&a.hd>0){
    const i=a.slots.findLastIndex((v,j)=>j<a.p.pb&&a.p.slots[j]>v&&a.hd>=j+1);
    if(i>=0){a.hd-=i+1;a.slots[i]++;a.used.add('vitalFuel');}
  }
  if(a.p.publication?.rules.some(e=>e.kind==='resource'&&e.pool==='channel'&&e.refresh==='short'))a.channel=a.p.publishedChannel||0;
  a.special.rite=null;
  onParityRest(a);
}
export function initPublished(a){
  const pub=a.p.publication;if(!pub)return;
  const ch=open(a);a.special.pubUsed={};
  if(pub.parity?.family==='bloodHunter')parityBlood.init(a);
  if(pub.rules.some(r=>r.kind==='resource'&&r.pool==='channel'&&r.refresh==='short')){
    a.channel=1+Number(a.p.level>=6)+Number(a.p.level>=18);a.p.publishedChannel=a.channel;
  }
  a.special.summoned=!!(ch.pet&&(ch.ancient?a.window===3&&ch.transportStatue:a.window>0));
  if(ch.pet)a.special.petHP=ch.pet.hp;
  if(ch.masteries&&a.window>0&&spend(a,'lr/psionicMastery',ch.masteries))a.special.masteryPoints=ch.specialPsi;
}
function psiBudget(a,ch){
  const ordinary=ch.psi-remaining(a,'psi'),special=a.special.masteryPoints||0;
  return special>=ordinary?{available:special,spend(n){if(n>special)return false;a.special.masteryPoints-=n;a.spent++;return true;}}:
    {available:ordinary,spend(n){return spend(a,'psi',ch.psi,n);}};
}
function term(a,v,dice,critical=1){
  if(typeof v==='number')return v;
  const p=a.p,ch=open(a);
  const token=s=>{
    if(/^\d+$/.test(s))return Number(s);
    const m=/^(\d+)d(\d+)$/i.exec(s);
    if(m)return dice?dice.sum(Number(m[1])*critical,Number(m[2])):Number(m[1])*critical*(Number(m[2])+1)/2;
    if(s==='hemocraftDie'&&ch.hemo)return dice?dice.sum(critical,ch.hemo):critical*(ch.hemo+1)/2;
    if(s==='prime'||s==='spellcastingAbilityModifier')return p.prime;
    if(s==='max1Prime')return Math.max(1,p.prime);
    if(s==='doubleMax1Prime')return 2*Math.max(1,p.prime);
    if(s==='level')return p.level;if(s==='halfLevel')return Math.floor(p.level/2);if(s==='pb')return p.pb;
    if(s in ST)return p.stat[ST[s]];
    return 0;
  };
  return String(v??0).replaceAll(' ','').split('+').reduce((x,y)=>x+token(y),0);
}
function confirm(a,r,ctx={}){
  const c=r.condition||'';
  if(!c)return true;
  if(c==='rage')return a.rageOn;
  if(c==='attackAction'||c==='proficientWeapon'||c==='weapon')return !!ctx.weapon;
  if(c==='humanoid')return ctx.enemy?.m?.type==='humanoid';
  if(c==='sameActiveRiteWeapon'||c==='sameActiveRiteWeaponHit'||c==='flameRite')return a.special.rite===ctx.near;
  if(c==='activeRite'||c==='activeRiteAndSight')return a.special.rite!=null;
  if(c==='usingHelp'||c==='sameTargetAsHelpfulThisTurn')return ctx.help===true;
  if(c==='urban'||c==='insideCity')return !!ctx.urban;
  if(c==='fullProficiency')return a.p.trained.has(ctx.skill);
  if(c==='chosenSchool')return ctx.school===a.p.publication.selectedSchool;
  if(c==='inWardedLandAndTrack')return ctx.setting==='middleEarth'&&ctx.skill==='Survival'&&ctx.territory;
  if(c==='healerAncientCompanion')return a.special.summoned&&a.p.mode.includes('healer');
  if(c==='activeAncientCompanion')return a.special.summoned;
  if(c==='seeAttacker'||c==='canPlacePanelBetween')return !!ctx.enemy;
  if(c==='electronicTarget')return ctx.device===true;
  if(c==='correspondingTransitStops')return ctx.stops===true;
  if(c==='presentCityUtility')return ctx.utility===true;
  if(c==='linkedDevicesAndTargetCanBeLocated')return ctx.link===true;
  if(c==='mobileDeviceHeldByOriginalCaster'||c==='heldPoweredTablet'||c==='hasSuitableStorage')return ctx.kit===true;
  if(c==='trackFeyFiendOrUndead'||c==='intRecallFeyFiendOrUndead')return ['fey','fiend','undead'].includes(ctx.enemy?.m?.type);
  if(c==='source')return !!(ctx.gates&&ctx.gates.includes(r.gateId));
  return false;
}
function cost(a,r,pay=false){
  const res=r.resource||'';
  if(!res||res==='none'||res==='atWill')return true;
  const ch=open(a);let key=res,limit=term(a,r.uses||1);
  if(res==='channel'||res==='wild'||res==='inspire'){
    if(!a[res])return false;if(pay){a[res]--;a.spent++;}return true;
  }
  if(res==='short'||res==='long'){key=(res==='short'?'sr/':'lr/')+r.name;}
  else if(res==='pb'||res in ST||res==='prime'){
    limit=Math.max(1,term(a,res));key='lr/'+r.name;
  }else if(res==='bloodMaledict'){key='maledict';limit=ch.maledict||0;}
  else if(res==='oneSorceryPoint'||res==='twoSorceryPoints'){
    const n=res==='oneSorceryPoint'?1:2;if(a.quicken<n)return false;if(pay){a.quicken-=n;a.spent++;}return true;
  }else if(res==='riskDie'){key='risk';limit=ch.risk?.[0]||0;}
  else if(res!=='short'&&res!=='long')return false;
  return pay?spend(a,key,limit):remaining(a,key)<limit;
}
export function onRoll(a,s,dc,total,d,ctx={}){
  if(!a.p.publication)return total;
  for(const r of a.p.publication.rules){
    if(total>=dc||!['skillAdv','skillDie','teamDie','reroll'].includes(r.kind)||!confirm(a,r,{...ctx,skill:s})||!cost(a,r))continue;
    if(!r.skills?.includes(s)||!r.condition)continue; // unconditional skill traits use the normal solver
    if(r.action==='reaction'&&!a.react||r.action==='bonus'&&!a.bonus)continue;
    if(r.kind==='skillAdv'&&!r.on)continue; // pre-roll advantage cannot be bought retrospectively
    if(r.kind==='skillDie'){cost(a,r,true);total+=term(a,r.amount||r.value,d);break;}
  }
  if(total<dc&&a.p.publication.feat==='Metabolistic Magic'&&!a.slotTurn){
    const i=a.slots.findIndex((n,i)=>n>0&&i+3>=dc-total);
    if(i>=0){a.slots[i]--;a.slotTurn=true;a.spent++;total+=i+3;}
  }
  return total;
}
export function checkEdge(a,s,ctx={}){
  const r=rules(a,'skillAdv').find(r=>r.condition&&r.skills?.includes(s)&&confirm(a,r,{...ctx,skill:s})&&cost(a,r));
  if(!r)return null;cost(a,r,true);return {edge:1,training:r.grantTrainingOnThatCheck&&!a.p.trained.has(s)?a.p.pb:0};
}
export function rawAttack(p,near){return p.publication?.weapon?.[Number(near)]||null;}
export function beforeStrikes(a,d,near){
  const ch=open(a);
  if(ch.hemo&&a.p.level>=2&&a.bonus&&a.special.rite!==near&&a.hp>ch.hemo+1){
    a.hp-=d.die(ch.hemo);a.bonus=false;a.special.rite=near;
  }
}
export function extraDamage(a,e,near,crit,first,d,context){
  const ch=open(a),pub=a.p.publication;if(!pub)return [];
  const out=[];
  if(ch.hemo&&!pub.parity&&a.special.rite===near){
    let amt=0;for(let j=0;j<crit;j++){let h=d.die(ch.hemo);if(pub.patron==='The Fiend'&&h<=2)h=Math.max(h,d.die(ch.hemo));amt+=h;}
    out.push([amt,'fire']);
  }
  if(ch.seals&&!pub.parity&&first&&e.m.type!=='object'&&context.distance<=30&&spend(a,'seals',ch.seals))out.push([d.sum(ch.sealDice[0],ch.sealDice[1]),'necrotic']);
  const w=rawAttack(a.p,near);
  if(!near&&w?.overkill)out.push([d.sum(crit,8),w.type||'piercing']);
  if(ch.sneak?.[0]&&first&&context.ally&&context.edge>=0&&e.m.type!=='object')out.push([d.sum(crit*ch.sneak[0],ch.sneak[1]),w?.type||'piercing']);
  for(const r of rules(a,'rider')){
    if(pub.parity&&['Terrorizing Force','Infernal Majesty','Down But Not Out','School of Hard Knocks','Brand of Sundering','Rite of the Dawn'].includes(r.name))continue;
    if(r.name==='Crimson Rite'||!['weaponHit','weaponOrUnarmedHit','hit','attack'].includes(r.on)||r.once&&!first||!confirm(a,r,{...context,near,enemy:e,weapon:true})||!cost(a,r))continue;
    if(r.action==='bonus'&&!a.bonus||r.action==='reaction'&&!a.react||r.action==='main')continue;
    if(r.action==='bonus')a.bonus=false;if(r.action==='reaction')a.react=false;
    const amount=term(a,r.amount,d,crit);if(amount&&cost(a,r,true))out.push([amount,r.damageType||'force']);
  }
  return out;
}
export function bonusSwings(a,near){
  const ch=open(a),p=a.p;if(!a.bonus)return [0,0];
  if(ch.fists&&near){a.bonus=false;return [p.level>=2&&a.policy!==2&&spend(a,'moxie',ch.moxie)?2:1,0];}
  if(p.publication?.form==='Pistolero'&&(!near||p.level>=3)&&spend(a,'risk',ch.risk?.[0]||0)){
    a.bonus=false;return [2,-1]; // the 5.5e Fan the Hammer always has disadvantage
  }
  return [0,0];
}
export function mitigate(a,amount,physical,d,enemy){
  if(!a.p.publication)return amount;
  if(physical&&a.special.bones)amount=Math.floor(amount/2);
  else if(physical&&rules(a,'resist').some(r=>(!a.p.publication.parity||!['Dig Deep','Dig Deeper','Hybrid Transformation','Fighting Spirit'].includes(r.name))&&r.types?.includes('bludgeoning')&&r.types.includes('slashing')&&r.types.includes('piercing')&&confirm(a,r,{enemy})))amount=Math.floor(amount/2);
  if(a.react){
    const r=rules(a,'reduce').filter(q=>q.action==='reaction'&&confirm(a,q,{enemy})&&cost(a,q)).sort((u,v)=>term(a,v.amount)-term(a,u.amount))[0];
    if(r&&term(a,r.amount)>0&&amount>3){cost(a,r,true);a.react=false;amount-=term(a,r.amount,d);}
  }
  return Math.max(0,amount);
}
export function healChoice(a,dist,missing,main,bonus,d,maximum=undefined,current=undefined){
  const p=a.p,pub=p.publication;if(!pub||missing<1)return null;
  const opts=[];
  const infernal=parityIll.healChoice(a,dist,missing,main,bonus,d,current);
  if(infernal)opts.push(infernal);
  const saint=parityPug.healChoice(a,dist,missing,bonus,current);
  if(saint)opts.push(saint);
  for(const r of rules(a,'heal')){
    if(r.target==='self'||r.on||!confirm(a,r)||!cost(a,r)||r.range!==undefined&&Number(r.range)<dist)continue;
    if((r.action==='main'&&!main)||(r.action==='bonus'&&!(bonus&&a.bonus))||!['main','bonus'].includes(r.action))continue;
    if(term(a,r.amount)>0)opts.push({value:term(a,r.amount),run(){cost(a,r,true);if(r.action==='bonus')a.bonus=false;return term(a,r.amount,d);}});
  }
  const ch=open(a);
  if(ch.disciplines?.includes('Psionic Restoration')&&dist<=5&&main){
    const budget=psiBudget(a,ch),spendable=Math.min(budget.available,ch.psiLimit,Math.ceil(missing/4.5));
    if(spendable>0)opts.push({value:spendable*4.5,run(){budget.spend(spendable);return d.sum(spendable,8);}});
  }
  if(main&&dist<=5&&a.can('Flawed Reconstruction')){
    const pay=a.can('Flawed Reconstruction'),rank=pay[1],n=3+2*(rank-1);
    const priority=current===0?Math.max(1,Math.min(3.5*n,missing-3.5*rank)):Math.min(3.5*n,missing-3.5*rank);
    opts.push({value:priority,run(target){
      a.pay('Flawed Reconstruction',pay);a.lastHealSpell=rank;
      const loss=d.sum(rank,6);a.lastMaxLoss=loss;
      const cap=target?.p?.hp??maximum;const before=target?.hp??current;
      if(cap!==undefined&&before!==undefined){
        const limit=Math.max(1,cap-loss),net=Math.min(limit,before+d.sum(n,6))-before;
        if(target?.p)target.p={...target.p,hp:limit};
        return net;
      }
      return Math.min(Math.max(0,missing-loss),d.sum(n,6));}});
  }
  return opts.filter(r=>r.value>0).sort((a,b)=>b.value-a.value)[0]||null;
}
export function personalAid(a,d){
  const ch=open(a),p=a.p;
  if(!a.bonus||a.hp>=p.hp*.55)return;
  if(ch.blood&&spend(a,'blood',Math.max(0,Math.floor(ch.blood*.5)))){ // career starts with supply from a previous willing feed
    a.bonus=false;a.hp=Math.min(p.hp,a.hp+d.die(10)+p.level);return;
  }
  const r=rules(a,'heal').find(r=>r.target==='self'&&r.action==='bonus'&&!r.on&&confirm(a,r)&&cost(a,r)&&term(a,r.amount)>0);
  if(r){a.bonus=false;cost(a,r,true);a.hp=Math.min(p.hp,a.hp+term(a,r.amount,d));}
}
export function afterRestParty(day){
  const a=day.party.find(z=>z.hp>0&&open(z).restFive&&!z.used.has('recoveryKit'));
  if(!a)return;
  // A scheduled full short rest supplies five minutes. Do not introduce a
  // second dawn, a free spell transcription, or a second use in the same 24h.
  const targets=day.party.filter(z=>!z.dead&&!z.used.has('miraclePatient')).slice(0,Math.max(0,a.p.prime));
  for(const t of targets){t.hp=t.p.hp;t.slots=t.p.slots.slice();t.focus=t.tab['Focus Points']||0;t.wind=t.tab['Second Wind']||0;
    t.surge=t.p.cls==='Fighter'&&t.p.level>=2?1+Number(t.p.level>=17):0;t.di=t.p.readyDI;t.channel=t.tab['Channel Divinity']||t.p.publishedChannel||0;t.wild=t.tab['Wild Shape']||0;
    t.hd=t.p.level;t.used.add('miraclePatient');}
  a.used.add('recoveryKit');
}
export function publishCombatAction(a,foes,near,d,helpers,ctx){
  const ch=open(a),p=a.p,first=foes[0];
  if(!p.publication||!first||first.m.type==='object'||ctx.rod)return false;
  if(ch.originalSpells?.some(r=>r.name==='Bless'&&r.action==='bonus')&&a.bonus&&!a.con&&ctx.round===1&&ctx.friends?.length>=2){
    const use=a.can('Bless');if(use?.[0]==='template'){
      a.pay('Bless',use);a.bonus=false;for(const target of ctx.friends.slice(0,3))target.blessedBy=a;
    }
  }
  if(ch.pet&&!ch.ancient){
    a.special.petUrgent=!!ctx.urgent;
    if(a.special.petHP>0&&!a.special.summoned&&a.policy!==2){a.special.summoned=true;a.special.placedPet=true;alphaCommand(a);return true;}
    if(startCombo(a,ctx)){alphaCommand(a);return true;}
    if(useMainCommand(a,first,near,ctx))return true;
  }
  if(ch.disciplines?.includes('Psychic Assault')){
    const budget=psiBudget(a,ch),n=Math.min(budget.available,ch.psiLimit,a.policy===2?2:ch.psiLimit);
    if(n<2&&ch.masteries&&spend(a,'lr/psionicMastery',ch.masteries)){a.special.masteryPoints=ch.specialPsi;return true;}
    if(n>0){
      const area=n>=6&&foes.length>1;
      const cost=area?Math.min(n,7):n;
      budget.spend(cost);
      if(area){const amt=d.sum(cost===7?10:8,8);for(const f of foes.slice(0,3)){const pass=d.test(p.dc,f.m.save[3]);helpers.damage(f,pass?Math.floor(amt/2):amt,'psychic');}}
      else helpers.damage(first,d.sum(n,8),'psychic'); // Psionic Blast has no attack roll or save
      return true;
    }
  }
  return false;
}
import {onRest as onParityRest,ill as parityIll,pug as parityPug,bh as parityBlood} from './parity_actions.mjs';
