/* Additional printed operations. Every counter belongs to an actor, not the shared profile. */
const ST={str:0,dex:1,con:2,int:3,wis:4,cha:5};
const SKILL_STAT={Athletics:0,Acrobatics:1,Stealth:1,Sleight:1,Tools:1,Investigation:3,Arcana:3,Nature:3,History:3,Religion:3,Survival:4,Insight:4,Perception:4,Medicine:4,Persuasion:5,Intimidation:5,Deception:5,Performance:5};
const OPT=new WeakMap();
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const turn=a=>a.special?.ownerTurns??0;
const alive=a=>a&&a.hp>0&&!a.dead&&!a.away;
const note=(a,n)=>{if(a.special?.collectSourceReceipts){const out=a.special.sourceReceipts??={};out[n]=(out[n]??0)+1;}};
const legal=(day,ids)=>ids.filter(i=>alive(day.party[i]));
function index(p){
  let map=OPT.get(p);if(map)return map;
  map=new Map();
  for(const r of p.publication?.rules??[]){
    if(!map.has(r.name))map.set(r.name,[]);
    map.get(r.name).push(r);
  }
  OPT.set(p,map);return map;
}
function has(a,name){return !!a?.p?.publication&&index(a.p).has(name);}
function matching(a,feature,kind){return index(a.p).get(feature)?.find(r=>!kind||r.kind===kind);}
function bank(a){return a.special.pubUsed??={};}
function spent(a,key){return bank(a)[key]??0;}
function pay(a,key,cap,n=1){
  if(n<=0||!(cap>=n)||spent(a,key)+n>cap)return false;
  bank(a)[key]=spent(a,key)+n;a.spent+=n;return true;
}
function ceiling(a,stat){return Math.max(1,stat==='prime'?a.p.prime:a.p.stat[ST[stat]]);}
function named(a,name,cap=1,refresh='long'){
  return pay(a,(refresh==='short'?'sr/':'lr/')+name,cap);
}
function pool(a,key,maximum,n=1){return pay(a,key,maximum,n);}
function psi(a,n){
  const ch=a.p.publication?.chassis;
  return !!ch?.psi&&n<=ch.psiLimit&&pool(a,'psi',ch.psi,n);
}
function slot(a,minimum){
  return a.slots?.findIndex((n,j)=>n>0&&j+1>=minimum)??-1;
}
function restoreHP(a,n){
  if(!a||a.dead||n<=0)return 0;
  const before=a.hp;a.hp=Math.min(a.p.hp,a.hp+n);
  if(a.hp>before){a.stable=false;a.failures=0;a.successes=0;}
  return a.hp-before;
}
function nextStates(a){return a.special.publishedState??={};}
function covered(p,n){return p.trained?.has(n);}
function nearAlly(day,caster,target){
  if(caster===target)return 0;
  if(day.geometry?.distance)return day.geometry.distance(caster,target);
  const reach=day.combatReach??30;return reach<=30?15:Math.abs(target-caster)<=1?25:45;
}
function sourceBody(a){return a?.p?.publication?.chassis??{};}
function ownSlot(a){return (a.slots??[]).reduce((high,x,i)=>x>0?i+1:high,0);}
function leadFaces(a){
  const l=a.p.level;
  return sourceBody(a).leadDie|| (l>=17?12:l>=11?10:l>=6?8:6);
}
function dieSize(a){return a.p.level>=17?10:a.p.level>=11?8:6;}
function actualWarlordDice(a){
  const n=sourceBody(a).lead;
  if(n>0)return n;
  return 0;
}
function snareClosed(a){return !!a.dead||a.hp<=0;}
function visibleFoe(e){return e&&e.hp>0&&!e.sealed&&e.m?.type!=='object';}
function inRange(ctx,r,defaultRange=60){return (ctx.near?5:ctx.reach??defaultRange)<=r;}
function avgRoll(h,crit=20){return clamp((21+h.mod-h.ac)/20,.05,.95)*(h.k*(h.d+1)/2+h.flat)+(21-crit)/20*h.k*(h.d+1)/2;}
function weaponStat(a,near){
  const p=a.p,w=p.publication?.weapon?.[Number(near)];
  if(w)return {mod:w.hit,k:w.dice,d:w.die,flat:w.flat,crit:w.crit??20,range:w.range||0,type:w.type??'mundane'};
  const str=['Barbarian','Paladin','Guard'].includes(p.cls),mod=near?str?p.stat[0]:Math.max(p.stat[0],p.stat[1]):p.stat[1];
  return {mod:mod+p.pb,k:1,d:p.cls==='Barbarian'&&near?12:['Monk','Rogue','Bard','Cleric','Wizard','Sorcerer','Guide','Ref'].includes(p.cls)?6:8,flat:mod,crit:20,range:near?5:80,type:p.magicWeapons?'bludgeoning':'mundane'};
}
function abovePriority(day,a,e,near,outcome,h){
  if(e.hp<=0)return false;
  const baseline=h.estimate?.(a.p,near,e.m)??(Math.max(1,a.p.atts)*avgRoll({...weaponStat(a,near),ac:e.m.ac}));
  return outcome>baseline+Math.max(1,baseline*.03);
}
function chanceFail(dc,save,adv=false,dis=false){
  const base=clamp((dc-1-save)/20);if(adv===dis)return base;return adv?base*base:1-(1-base)**2;
}
function saved(day,e,dc,j,magical=true,dis=false,worth=0){
  const d=day.r;let face=d.die(20);
  if(magical&&e.m.mr&&!dis)face=Math.max(face,d.die(20));else if(dis&&!(magical&&e.m.mr))face=Math.min(face,d.die(20));
  let result=face+e.m.save[j]>=dc;
  if(!result&&e.lr&&worth>=e.hp*.35){e.lr--;result=true;}
  return result;
}
// Outcome of a single earned attack. These are ally-owned single attacks, never
// an off-turn copy of the ally's full optimized attack/bonus-action rotation.
function extraHit(day,i,e,near,h,{adv=0,add=0,ignore=false}={}){
  const a=day.party[i];if(!alive(a)||!visibleFoe(e)||!h.attack||!h.damage)return 0;
  const w=weaponStat(a,near),distance=near?5:day.combatReach??30;
  if(!w.range||w.range<distance)return 0;
  const d=day.rd[i],hit=h.attack(d,w.mod,e.m.ac,adv,w.crit);
  a.special.lastSourceAttackHit=hit!==0;
  if(!hit)return 0;
  const amount=Math.max(0,d.sum(hit*w.k,w.d)+w.flat+add);
  return ignore?directDamage(e,amount):h.damage(e,amount,w.type);
}
function directDamage(e,x){
  const n=Math.max(0,Math.floor(x));if(n<(e.threshold||0))return 0;
  const before=e.hp;e.hp=Math.max(0,e.hp-n);return before-e.hp;
}
function grantReachable(day,ids,i,e,near){
  return legal(day,ids).filter(j=>j!==i&&nearAlly(day,i,j)<=30).map(j=>{
    const w=weaponStat(day.party[j],near);return [j,w.range>=(near?5:day.combatReach??30)?avgRoll({...w,ac:e.m.ac}):0];
  }).filter(([,n])=>n>0).sort((a,b)=>b[1]-a[1]||a[0]-b[0]);
}

export function beforeSkill(day,ids,i,skill,dc,opt={}){
  const a=day.party[i],p=a.p,result={edge:0,mod:0,floor:1};
  if(!alive(a))return result;
  const site={...day.publicSite,...opt};
  const party=legal(day,ids);
  if(has(a,"Warlord's Intuition")&&covered(p,skill)&&p.level+(p.mod[skill]??0)-2*(a.exhaust??0)>=dc&&
     (p.floor[skill]??1)+(p.mod[skill]??0)<dc&&named(a,"Warlord's Intuition")){
    result.floor=Math.max(result.floor,p.level);note(a,'Warlord intuition before roll');
  }
  if((has(a,'Folk-Lore')&&site.folkLore||has(a,'Warded Lands')&&site.territory&&site.setting==='middleEarth')&&
      [3,4].includes(SKILL_STAT[skill])&&covered(p,skill))result.mod+=p.pb;
  if(has(a,'Block Watch')&&site.urban&&['Insight','Perception'].includes(skill)&&!(a.p.flags.expert||[]).includes(skill)){
    result.mod+=p.pb*(p.trained.has(skill)?1:2);
  }
  if(has(a,'Cunning Eye')&&['Insight','Perception'].includes(skill))result.mod+=p.stat[3];
  if(has(a,'Quiet-Footed')&&site.halfSpeed&&['Stealth','Sleight'].includes(skill))result.edge++;
  if(has(a,'Sharp-Eyed')&&site.halfSpeed&&['Perception','Investigation'].includes(skill))result.edge++;
  if(has(a,'A Dangerous Gift')&&['Insight','Riddle'].includes(skill)&&!p.adv[skill])result.edge++;
  if(has(a,'Whistling Wanderer')&&skill==='Deception'&&site.hideVerbalOnly&&!site.observerRecognizesTradition)result.edge++;
  if(has(a,'Lead the Way')&&site.priorAllyExpertCheck===skill)result.mod+=day.rd[i].die(dieSize(a));
  if(has(a,'Wise Leechcraft')&&skill==='Medicine'&&site.usingIntelligence)result.mod+=ceiling(a,'wis');
  if(has(a,'Avatar of Freedom')&&site.freedomAura&&SKILL_STAT[skill]===1)result.edge++;
  const urgency=opt.time!==false;
  if(urgency&&opt.help!==false){
    const helper=party.find(j=>j!==i&&has(day.party[j],'Inspiring Help')&&covered(day.party[j].p,skill));
    if(helper!==undefined){
      const source=day.party[helper];
      // The shared core check already awards a helper advantage. Add only the
      // printed Inspiring Help die for that same (proficient) helper.
      result.mod+=day.rd[helper].sum(source.p.level>=20?2:1,6);
    }
    const scholar=party.find(j=>has(day.party[j],'Rhymes of Lore')&&day.party[j].bonus&&nearAlly(day,i,j)<=30);
    if(scholar!==undefined&&result.floor+(p.mod[skill]??0)+result.mod<dc){
      const source=day.party[scholar],die=source.p.level>=10?10:source.p.level>=5?8:6;
      if(named(source,'Rhymes of Lore',ceiling(source,'int'),source.p.level>=5?'short':'long')){
        source.bonus=false;const st=nextStates(a);st.lore={die,owner:source,timeout:turn(source)+10};
      }
    }
  }
  return result;
}

export function afterSkill(day,ids,i,skill,dc,total,opt={}){
  const a=day.party[i],p=a.p,d=day.rd[i],s=nextStates(a);
  if(total>=dc)return total;
  if(s.lore&&turn(s.lore.owner)<=s.lore.timeout){
    const q=s.lore,delta=d.die(q.die);total+=delta;
    if(total>=dc||!has(q.owner,'Unfailing Rhymes'))delete s.lore;
  }
  if(total>=dc)return total;
  const stat=SKILL_STAT[skill],ch=sourceBody(a);
  if(has(a,'Arcane Ability')){
    const delta=p.stat[3]+ownSlot(a);
    if(delta>0&&total+delta>=dc){
      const ix=slot(a,1);
      if(named(a,'Arcane Ability',1,'short'))return total+delta;
      if(ix>=0&&a.policy!==2){a.slots[ix]--;a.spent++;return total+delta;}
    }
  }
  if(has(a,'Swagger Streak')&&ch.moxie>spent(a,'moxie')&&[0,1,2,5].includes(stat)&&
     !spent(a,'sr/swaggerFailed')&&dc-total<=(ch.fists?.[0]||1)*(ch.fists?.[1]||8)){
    const n=d.sum(ch.fists?.[0]||1,ch.fists?.[1]||8);
    if(total+n>=dc){pool(a,'moxie',ch.moxie);return total+n;}
    pay(a,'sr/swaggerFailed',1); // refund the point and lock the feature
  }
  if(has(a,'A Dangerous Gift')&&opt.council&&opt.stage==='interaction'&&named(a,'councilReroll/'+(opt.councilId??day.id))){
    return d.die(20)+(p.mod[skill]??0)-2*(a.exhaust??0);
  }
  const allies=legal(day,ids);
  for(const j of allies){
    const b=day.party[j];
    if(j===i||!b.react||!has(b,'Press the Attack')||!covered(b.p,skill)||opt.help===false||opt.time===false)continue;
    if(dc-total>leadFaces(b)||!pool(b,'lead',actualWarlordDice(b)))continue;
    b.react=false;return total+day.rd[j].die(leadFaces(b));
  }
  return total;
}

function marks(e){return e.publishedMarks??={};}
function activeMark(e,key){const m=marks(e)[key];return !!(m&&alive(m.owner)&&turn(m.owner)<m.expires);}
function mark(e,key,a,turns=1,params={}){marks(e)[key]={owner:a,expires:turn(a)+turns,...params};}
function markSelf(a,key,turns,extra={}){nextStates(a)[key]={expires:turn(a)+turns,...extra};}
function activeSelf(a,key){const s=nextStates(a)[key];return s&&s.expires>turn(a);}
function arms(a,form){return (a.p.mode||a.p.publication?.loadout||'').includes(form);}
function isForm(a,name){return a.p.publication?.form===name;}
function abilityDC(a,stat){return 8+a.p.pb+a.p.stat[ST[stat]];}
function expiringNextOwnTurn(a,name){
  const s=nextStates(a)[name];
  return s&&s.owner&&s.expires>turn(s.owner);
}
function healBolster(day,i,ids){
  const a=day.party[i],r=matching(a,'Bolstering Presence','heal');
  if(!r||!alive(a))return false;
  const cap=ceiling(a,'cha'),refresh=a.p.level>=15?'short':'long',patients=ids.filter(j=>!day.party[j].away&&!day.party[j].dead&&nearAlly(day,i,j)<=30&&day.party[j].hp<day.party[j].p.hp);
  const mean=7+Math.floor(a.p.level/2);
  if(!patients.length||patients.length===1&&patients[0]===i&&a.hp>a.p.hp*.75)return false;
  if(!patients.some(j=>day.party[j].hp===0||day.party[j].p.hp-day.party[j].hp>=Math.min(5,mean)))return false;
  if(!named(a,'Bolstering Presence',cap,refresh))return false;
  const n=day.rd[i].sum(2,6)+Math.floor(a.p.level/2);
  for(const j of ids){
    const patient=day.party[j];if(patient.away||patient.dead||nearAlly(day,i,j)>30)continue;
    restoreHP(patient,n);
    if(has(a,'Inspiring Presence'))nextStates(patient).inspiringPresence={owner:a,expires:turn(a)+2,bonus:ceiling(a,'cha')};
  }
  note(a,'Bolstering Presence');return true;
}
function bonusTeamSetup(day,i,foes,near,opt,helpers){
  const a=day.party[i],p=a.p,e=foes[0],ids=day.battleIds??day.party.map((_,j)=>j),state=nextStates(a);
  const live=legal(day,ids),d=day.rd[i],dist=near?5:day.combatReach??30;
  if(!opt.extra&&state.lastFreeTurn!==turn(a)){
    state.lastFreeTurn=turn(a);
    if(has(a,'Bolstering Presence'))healBolster(day,i,ids);
    if(has(a,'Martial Sorcery')&&a.temp===0&&a.hp<=p.hp*.7&&(a.quicken??0)>0){a.quicken--;a.spent++;a.temp=Math.max(a.temp,d.die(6)+p.level);}
  }
  if(!a.bonus||a.rageOn&&p.cls!=='Barbarian')return;
  if(has(a,'Rite Focus')&&p.publication.patron==='The Celestial'&&a.special.rite!=null){
    const patients=ids.filter(j=>j!==i&&!day.party[j].away&&!day.party[j].dead&&nearAlly(day,i,j)<=60&&day.party[j].hp<day.party[j].p.hp*.6)
      .sort((j,k)=>day.party[j].hp/day.party[j].p.hp-day.party[k].hp/day.party[k].p.hp);
    if(patients.length&&pool(a,'maledict',sourceBody(a).maledict||0)){
      restoreHP(day.party[patients[0]],d.die(sourceBody(a).hemo)+ceiling(a,'prime'));a.bonus=false;return;
    }
  }
  if(has(a,'Doom Song')&&dist<=120&&!activeMark(e,'doom')&&e.hp>=25&&live.length>=2&&a.channel>0){
    a.channel--;a.spent++;a.bonus=false;mark(e,'doom',a,100);return;
  }
  if(has(a,'Visions of Annihilation')&&dist<=120&&!activeMark(e,'visions')&&live.length>=2&&named(a,'Visions of Annihilation',ceiling(a,'prime'))){
    a.bonus=false;mark(e,'visions',a,1);return;
  }
  if(has(a,"Seeker's Eye")&&!activeMark(e,'seeker')&&named(a,'spiritInvoked',1,'short')){
    a.bonus=false;mark(e,'seeker',a,2);return;
  }
  if(has(a,"Stalker's Fangs")&&named(a,'spiritInvoked',1,'short')){
    const j=grantReachable(day,ids,i,e,near)[0]?.[0]??i;
    nextStates(day.party[j]).fangs={owner:a,amount:d.sum(2,6)+p.stat[4]};
    a.bonus=false;return;
  }
  if(has(a,"Guardian's Shroud")&&named(a,'spiritInvoked',1,'short')){
    const j=[...live].sort((x,y)=>(day.party[x].hp+day.party[x].temp)/day.party[x].p.hp-(day.party[y].hp+day.party[y].temp)/day.party[y].p.hp)[0];
    if(j!==undefined){const t=day.party[j];t.temp=Math.max(t.temp,d.sum(2,6)+p.stat[4]);a.bonus=false;return;}
  }
  if(isForm(a,'Wild Card')&&(arms(a,'Dragonchess')||!p.mode)&&live.length>=2){
    const j=grantReachable(day,ids,i,e,near)[0]?.[0]??i;
    if(j!==undefined&&named(a,'Dragonchess',ceiling(a,'cha'))){
      nextStates(day.party[j]).dragonchess={owner:a,expires:turn(a)+1,amount:p.level};
      a.bonus=false;return;
    }
  }
  if(has(a,'Challenge')&&dist<=10&&!activeMark(e,'challenge')&&named(a,'Challenge',1,'short')){
    a.bonus=false;mark(e,'challenge',a,10);return;
  }
  if(has(a,'Bright Blade')&&near&&!activeSelf(a,'brightBlade')&&named(a,'Bright Blade',1,'short')){
    a.bonus=false;markSelf(a,'brightBlade',10);return;
  }
  if(has(a,'Malediction')&&dist<=60&&live.length>=2&&e.hp>20&&!activeMark(e,'rot')&&named(a,'Malediction',ceiling(a,'cha'))){
    a.bonus=false;mark(e,'rot',a,2);return;
  }
  if(has(a,'The Beast')&&!activeSelf(a,'beast')&&a.hp>0&&p.level>=5&&sourceBody(a).blood>spent(a,'blood')&&
     named(a,'The Beast',p.pb,'short')){
    a.bonus=false;markSelf(a,'beast',1);return;
  }
  if(has(a,'Leadership Dice')&&dist<=60&&live.length>1&&!activeMark(e,'rally')&&
     (p.level===20||pool(a,'lead',actualWarlordDice(a)))){
    a.bonus=false;mark(e,'rally',a,1,{die:p.level===20?4:leadFaces(a)});return;
  }
  if(has(a,'Crown of Horns')&&dist<=20&&p.level>=10&&!activeSelf(a,'crown')&&named(a,'Crown of Horns')){
    a.bonus=false;markSelf(a,'crown',10);return;
  }
  if(has(a,'Helpful')&&live.length>1){
    const max=has(a,'Coordinated Strike')?30:5;
    if(dist<=max){
      const opts=grantReachable(day,ids,i,e,near),j=opts[0]?.[0];
      if(j!==undefined){a.bonus=false;mark(e,'helped',a,1,{recipient:day.party[j]});markSelf(a,'helpStrike',1,{enemy:e});}
    }
  }
}
function renegade(day,i,foes,near,opt,h){
  const a=day.party[i],p=a.p,e=foes[0],d=day.rd[i],dist=near?5:day.combatReach??30;
  if(!isForm(a,'Renegade')||p.level<3||dist>120||!h.attack||!h.damage)return false;
  const pistol=arms(a,'Pistoleer'),range=pistol?30:120;
  if(dist>range)return false;
  const k=pistol?1:p.level>=20?6:p.level>=11?4:p.level>=5?2:1;
  const count=pistol?1+[5,11,20].filter(n=>p.level>=n).length:p.level>=5?2:1;
  const die=pistol?6:10,mod=p.stat[1],ignore=has(a,'Cunning Shot');
  // Fixed small upgrades: Caliber Net (or Blade/Black Powder on Pistoleer),
  // then Double-Barrel on Sniper / Crosshairs on Pistoleer. Major 1 is
  // Trial by Fire, major 2 Barrage. Only one shot action and one bonus.
  if(!abovePriority(day,a,e,near,count*avgRoll({mod:mod+p.pb,k,d:die,flat:mod,ac:e.m.ac}),h)&&!ignore)return false;
  const allies=day.battleIds??[];
  if(a.bonus&&has(a,"Light 'Em Up")&&dist>=20&&dist<=30&&foes.length>=2&&!allies.some(j=>day.positions?.[j]?.distanceToTarget<15)&&named(a,"Light 'Em Up",1,'short')){
    a.bonus=false;const n=d.sum(12,6);
    for(const target of foes.slice(0,3))h.damage(target,saved(day,target,abilityDC(a,'dex'),1,false,false,n)?Math.floor(n/2):n,'force');
  }
  let enhanced=false;
  if(a.bonus&&named(a,'Trial by Fire',ceiling(a,'cha'),'short')){a.bonus=false;enhanced=true;}
  for(let j=0;j<count;j++){
    const t=foes.find(visibleFoe);if(!t)break;
    const edge=near&&!pistol?-1:0,hit=h.attack(d,mod+p.pb,t.m.ac,edge,20);if(!hit)continue;
    const damage=d.sum(hit*k,die)+mod;
    if(ignore)directDamage(t,damage);else h.damage(t,damage,'piercing');
    if(enhanced){const add=Math.ceil(p.level/2);if(ignore)directDamage(t,add);else h.damage(t,add,'fire');}
  }
  if(pistol&&near&&a.bonus&&visibleFoe(e)){
    a.bonus=false;const hit=h.attack(d,mod+p.pb,e.m.ac);if(hit)h.damage(e,d.sum(hit,6)+mod,'slashing');
  }
  note(a,'Gunfighter Form');return true;
}
function groupSpellLike(day,i,foes,near,opt,h){
  const a=day.party[i],p=a.p,e=foes[0],d=day.rd[i];
  const dist=near?5:day.combatReach??30;
  if(has(a,'Ride the Rails')&&dist<=120&&foes.length>=2&&h.damage){
    const amount=3*((p.inspire||6)+1)/2;
    const group=foes.slice(0,Math.min(2,foes.length));
    const mean=group.reduce((v,target)=>v+Math.min(amount,target.hp)*chanceFail(p.dc,target.m.save[4],target.m.mr),0);
    if(abovePriority(day,a,e,near,mean,h)){
      let can=named(a,'Ride the Rails');
      if(!can&&a.policy!==2){const ix=slot(a,3);if(ix>=0){a.slots[ix]--;a.spent++;can=true;}}
      if(can){
        const n=d.sum(3,p.inspire||6);for(const target of group){if(!saved(day,target,p.dc,4,true,false,n))h.damage(target,n,'psychic');}
        note(a,'Ride the Rails');return true;
      }
    }
  }
  if(has(a,'Technovirus')&&dist<=5&&e.m.type==='humanoid'&&h.attack&&h.damage&&
     abovePriority(day,a,e,near,44*clamp((21+p.pb+p.prime-e.m.ac)/20,.05,.95)*(.5+.5*chanceFail(p.dc,e.m.save[2],e.m.mr)),h)&&named(a,'Technovirus')){
    if(h.attack(d,p.prime+p.pb,e.m.ac)){const n=d.sum(8,10);const save=saved(day,e,p.dc,2,true,false,n);h.damage(e,save?Math.floor(n/2):n,'psychic');if(!save)mark(e,'technovirus',a,14400);}
    return true;
  }
  return false;
}

export function beforeAction(day,i,foes,near,opt={},helpers={}){
  const a=day.party[i],e=foes[0];
  if(!alive(a)||!a.p.publication||!visibleFoe(e)||opt.rod||opt.extra)return false;
  const state=nextStates(a),p=a.p;
  bonusTeamSetup(day,i,foes,near,opt,helpers);
  if(renegade(day,i,foes,near,opt,helpers)||groupSpellLike(day,i,foes,near,opt,helpers))return true;
  if(has(a,'Battlefield Presence')){
    const choices=grantReachable(day,day.battleIds??day.party.map((_,j)=>j),i,e,near)
      .filter(([j])=>!expiringNextOwnTurn(day.party[j],'warlordAttack'));
    const self=avgRoll({...weaponStat(a,near),ac:e.m.ac});
    const pick=choices.filter(([j,v])=>v>self&&day.party[j].p.atts>=1).slice(0,Math.max(1,p.atts));
    // A grant consumes one normal attack and can be used only when the recipient
    // really takes the Attack action before this Warlord's next turn.
    if(pick.length===p.atts&&pick.length){
      for(const [j] of pick)nextStates(day.party[j]).warlordAttack={owner:a,expires:turn(a)+1};
      return true;
    }
  }
  if(has(a,'Leadership')&&!(state.lastLeadership===day.id)&&a.policy!==2){
    const ids=legal(day,day.battleIds??[]).filter(j=>nearAlly(day,i,j)<=30);
    const cap=Math.max(0,p.level+p.stat[5]);
    const targets=ids.filter(j=>day.party[j].temp<cap).sort((x,y)=>day.party[x].temp-day.party[y].temp).slice(0,2*p.pb);
    if(targets.length>=2&&targets.reduce((v,j)=>v+cap-day.party[j].temp,0)>=(p.atts||1)*8&&named(a,'Leadership',1,'short')){
      for(const j of targets)day.party[j].temp=cap;
      state.lastLeadership=day.id;return true;
    }
  }
  return false;
}

export function weaponAdjust(day,i,enemy,near,opt={}){
  const a=day.party[i],r={edge:0,hit:0,flat:0,critical:20,extraAttacks:0};
  if(!alive(a)||!visibleFoe(enemy)||opt.rod)return r;
  const p=a.p,s=nextStates(a),m=marks(enemy),eligible=day.battleIds??[];
  if(activeMark(enemy,'doom'))r.critical=Math.min(r.critical,19);
  if(activeMark(enemy,'visions')||activeMark(enemy,'seeker'))r.edge++;
  if(near&&activeMark(enemy,'challenge')&&m.challenge.owner===a)r.edge++;
  if(activeSelf(a,'brightBlade')&&near)r.hit+=ceiling(a,'cha');
  if(expiringNextOwnTurn(a,'inspiringPresence')){
    r.hit+=s.inspiringPresence.bonus;r.flat+=s.inspiringPresence.bonus;
  }
  // One extra weapon attack on the ally's next Attack action. Attacks from a
  // reaction, pre-combat volley or the restricted extra action of Haste differ.
  if(!opt.extra&&expiringNextOwnTurn(a,'warlordAttack')){r.extraAttacks++;delete s.warlordAttack;}
  if(near){
    const strong=eligible.filter(j=>has(day.party[j],'Aura of Valour')&&alive(day.party[j])&&nearAlly(day,i,j)<=10);
    if(strong.length)r.flat+=Math.max(...strong.map(j=>day.party[j].p.stat[5]));
  }
  // Start-owned active benefits will expire via the existing owner's turn clock.
  if(activeSelf(a,'beast')){r.edge++;if(!opt.extra&&p.level>=5)r.extraAttacks=Math.max(r.extraAttacks,2-p.atts);}
  if(activeSelf(a,'battleFury')&&near){r.edge++;r.flat+=Math.floor(p.pb/2);}
  if(has(a,'Brand of the Voracious')&&s.brand===enemy&&s.hybrid)r.edge++;
  if(has(a,'Rite Focus')&&p.publication.patron==='The Archfey'&&activeMark(enemy,'feyReveal')&&enemy.invisible)r.edge++;
  return r;
}

// One-roll advantages (Help and the first allied attack following Bright Blade)
// are deliberately offered separately from an all-turn attack modifier.
export function nextAttackEdge(day,i,enemy){
  if(!visibleFoe(enemy))return 0;
  const a=day.party[i],m=marks(enemy);
  if(activeMark(enemy,'helped')&&m.helped.recipient===a){delete m.helped;return 1;}
  if(activeMark(enemy,'brightHelp')&&m.brightHelp.owner!==a){delete m.brightHelp;return 1;}
  return 0;
}

export function afterStrike(day,i,enemy,near,result,helpers={}){
  const a=day.party[i],p=a.p,d=day.rd[i],h=helpers;
  if(!alive(a)||!enemy||enemy.m?.type==='object'||result.rod||!h.damage)return;
  const m=marks(enemy),s=nextStates(a),actual=Math.max(0,result.previousHP-enemy.hp),critical=result.critical===true||result.critical===2;
  const multiplier=critical?2:1;
  if(!actual)return;
  if(s.fangs&&enemy.hp>0){h.damage(enemy,s.fangs.amount,'slashing');delete s.fangs;}
  if(expiringNextOwnTurn(a,'dragonchess')&&enemy.hp>0){h.damage(enemy,s.dragonchess.amount,result.damageType||'mundane');delete s.dragonchess;}
  if(activeMark(enemy,'rally')&&m.rally.owner!==a){
    const spell=m.rally;delete m.rally;
    const bonus=day.rd[day.party.indexOf(spell.owner)].die(spell.die);
    if(enemy.hp>0)h.damage(enemy,bonus,result.damageType||'mundane');
    restoreHP(a,bonus);
  }
  if(activeMark(enemy,'rot')){
    if(enemy.hp>0)h.damage(enemy,d.die(10),'necrotic');
    const source=m.rot.owner;delete m.rot;mark(enemy,'noHealing',source,2);
  }
  if(activeSelf(a,'brightBlade')&&near&&enemy.hp>0)mark(enemy,'brightHelp',a,1);
  if(activeSelf(a,'helpStrike')&&s.helpStrike.enemy===enemy&&!s.helpStrike.hit&&enemy.hp>0&&has(a,'Coordinated Strike')){
    s.helpStrike.hit=true;h.damage(enemy,d.sum(2*multiplier,6),result.damageType||'mundane');
  }
  if(s.publishedCrownTurn!==turn(a)&&activeSelf(a,'crown')&&enemy.hp>0){
    s.publishedCrownTurn=turn(a);h.damage(enemy,d.sum(multiplier,8),'necrotic');
  }
  const level=p.level,ch=sourceBody(a),patron=p.publication?.patron;
  if(p.cls==='Blood Hunter'&&a.special.rite===near){
    if(has(a,'Brand of Castigation')&&!s.brand&&enemy.hp>0&&(enemy.m.hp>=20||level<9)&&named(a,'Brand of Castigation',1,'short')){s.brand=enemy;note(a,'Brand of Castigation');}
    if(patron==='The Archfey'&&enemy.hp>0)mark(enemy,'feyReveal',a,2);
    if(patron==='The Fathomless'&&s.tentacleTurn!==turn(a)&&enemy.hp>0){
      s.tentacleTurn=turn(a);mark(enemy,'fathomlessSlow',a,1,{feet:10});
    }
    if(patron==='The Great Old One'&&critical&&!enemy.m.condition?.includes('frightened')&&enemy.hp>0){
      enemy.fearFrom=a;enemy.fearUntil=turn(a)+1;
    }
    if(patron==='The Hexblade'&&s.bloodCursed===enemy&&enemy.hp>0){h.damage(enemy,p.pb,result.damageType||'mundane');s.bloodCursed=null;}
    if(patron==='The Undying'&&enemy.hp===0&&enemy.m.hp>=Math.max(3,p.level/2)&&actual>0){
      restoreHP(a,d.die(ch.hemo||4));note(a,'The Undying significant hostile');
    }
  }
  if(enemy.hp>0&&has(a,'Grave Strike')&&critical&&monsterGrimoireMatch(a,enemy)&&named(a,'Grave Strike',ceiling(a,'int'))){
    if(!saved(day,enemy,Math.min(30,actual),2,false,false,enemy.hp))enemy.hp=0;
  }
  if(day.battleIds)for(const j of day.battleIds){
    if(j===i||!alive(day.party[j])||enemy.hp<=0)continue;
    const b=day.party[j];if(!b.react)continue;
    if(has(b,'Coordinated Tactics')&&nearAlly(day,i,j)<=60){
      b.react=false;h.damage(enemy,day.rd[j].die(dieSize(b)),result.damageType||'mundane');
    }
  }
}

function monsterGrimoireMatch(a,e){
  const set=sourceBody(a).grimoireTypes;
  return Array.isArray(set)&&set.includes(e.m.type);
}

// Call before resolving a specific enemy's attack. It spends the reaction
// only when the shot is legal. The initial attack can stop the opposing one
// when that creature actually reaches 0; a miss returns the hunter's reaction.
export function incomingAttack(day,i,enemy,near,h={}){
  if(!visibleFoe(enemy)||!h.attack||!h.damage)return;
  const ids=day.battleIds??[];
  for(const j of ids){
    const b=day.party[j];
    if(!alive(b)||!b.react||!has(b,'Studied Response')||!visibleFoe(enemy))continue;
    const dist=near?5:day.combatReach??30;
    if(dist>60||weaponStat(b,near).range<dist)continue;
    const prev=enemy.hp;b.react=false;const hit=extraHit(day,j,enemy,near,h);
    // A hit absorbed by immunity or a threshold is still a hit. extraHit
    // supplies hit-result via the callback instead of inferring it from HP.
    if(!hit&&prev===enemy.hp&&b.special.lastSourceAttackHit===false)b.react=true;
    if(!has(b,"Slayer's Aid")||nextStates(b).lastAid===turn(b)||enemy.hp<=0)continue;
    const ally=grantReachable(day,ids,j,enemy,near)[0]?.[0];if(ally===undefined)continue;
    nextStates(b).lastAid=turn(b);day.party[ally].react=false;extraHit(day,ally,enemy,near,h);
  }
}

// Apply reaction-based reductions only to the real incoming event. The AoE
// simulator can call this with attack=false; catch-all physical resistance is
// handled by its existing damage pipeline.
export function incomingDamage(day,i,amount,{attack=false,type='',enemy=null,near=false,critical=false,attackerCanBeSeen=true}={}){
  const a=day.party[i],p=a.p,s=nextStates(a);
  if(!alive(a)||amount<=0)return amount;
  if(a.react&&p.publication?.patron==='The Undead'&&a.special.rite!=null&&type==='necrotic'){
    a.react=false;amount=Math.floor(amount/2);
  }
  if(a.react&&attack&&attackerCanBeSeen&&has(a,'Shadowed Succor')&&named(a,'Shadowed Succor')){
    a.react=false;return 0;
  }
  if(attack&&a.react&&has(a,'Uncanny Dodge')&&attackerCanBeSeen){
    a.react=false;amount=Math.floor(amount/2);
  }
  if(attack&&a.react&&has(a,'Surge of Health')&&named(a,'Surge of Health',1,'short')){
    a.react=false;amount=Math.floor(amount/2);s.focusLocked=true;
  }
  return Math.max(0,Math.floor(amount));
}

export function fieldAid(a,dist,missing,main,bonus,d){
  if(!alive(a)||missing<=0)return null;
  const options=[],p=a.p;
  function add(name,mean,valid,run){if(valid&&mean>0)options.push({name,value:Math.min(mean,missing),run});}
  if(has(a,'Bolstering Presence')){
    const limit=ceiling(a,'cha'),key=(p.level>=15?'sr/':'lr/')+'Bolstering Presence';
    add('Bolstering Presence',7+Math.floor(p.level/2),dist<=30&&spent(a,key)<limit,()=>{
      if(!pay(a,key,limit))return 0;return d.sum(2,6)+Math.floor(p.level/2);
    });
  }
  if(has(a,'Rite Focus')&&p.publication?.patron==='The Celestial'){
    const ch=sourceBody(a),cap=ch.maledict||0;
    add('Celestial Rite Focus',(ch.hemo+1)/2+ceiling(a,'prime'),bonus&&a.bonus&&dist<=60&&a.special.rite!=null&&spent(a,'maledict')<cap,()=>{
      if(!pool(a,'maledict',cap))return 0;a.bonus=false;return d.die(ch.hemo)+ceiling(a,'prime');
    });
  }
  if(has(a,'Quickening Brew')||has(a,'Witherbloom Brew')){
    // A single per-rest mix retains at least one other preparation. Each drink
    // still needs the main action whether used by its maker or administered.
    const n=Math.floor(p.pb/2);
    add('Witherbloom Brew',7,main&&dist<=5&&spent(a,'lr/quickeningBrew')<n,()=>{
      if(!pay(a,'lr/quickeningBrew',n))return 0;return d.sum(2,6);
    });
  }
  return options.sort((a,b)=>b.value-a.value)[0]??null;
}

const KNOWN_CORE_SPELLBOOKS = new Set(['XPHB','PHB','XGE','TCE','SCAG','FTD','FToD','SCC','BGG','EFA','FRHoF','AU','RHW','WoW','EGW','AAG','AI','FTD','SATO','DnDBeyondDrops']);
function safeSpellForAnyList(a,n,sp){
  if(!sp)return false;
  if(sp.source)return KNOWN_CORE_SPELLBOOKS.has(sp.source)||sp.source===a.p.publication?.source;
  // The original world supplies only project-approved spells. Newly scanned
  // books carry source metadata when added, so no partner-wide bleed occurs.
  return a.w.spells[n]===sp;
}
function canPaidCast(a,rank,opt){
  if(!rank||a.rageOn||a.hp<=0||a.slotTurn&&!opt.offTurn)return -1;
  return slot(a,rank);
}
export function offerSourceCast(a,n,minimum=0,opt={}){
  if(!alive(a)||!a.p.publication||a.rageOn)return null;
  const sp=a.w.spells[n];if(!sp||minimum>sp.level)return null;
  const p=a.p,charged=(name,cap=1,key='lr/')=>spent(a,key+name)<cap;
  if(n==='Comprehend Languages'&&has(a,'Runes of Understanding'))return ['sourceAtWill',1,'Runes of Understanding'];
  if(n==='Detect Thoughts'&&has(a,"Fool's Insight")&&charged("Fool's Insight",ceiling(a,'cha')))return ['sourceLimited',2,"Fool's Insight",ceiling(a,'cha')];
  if(n==='Augury'&&has(a,'Omens and Portents')&&charged('Omens and Portents'))return ['sourceLimited',2,'Omens and Portents',1];
  if(n==='Foresight'&&has(a,'Visions of the Future')&&opt.minutes<=1&&charged('Visions of the Future'))return ['sourceLimited',9,'Visions of the Future',1];
  if(['Bane','Bless'].includes(n)&&has(a,'Fateful Naming')&&(opt.targetSelf||opt.speaksKnownName)&&charged('Fateful Naming',ceiling(a,'int')))return ['sourceLimited',1,'Fateful Naming',ceiling(a,'int')];
  if(n==='True Seeing'&&isForm(a,'Path of the Depths')&&arms(a,'Eyes of the Deep')&&p.level>=10&&charged('Eyes of the Deep',1,'sr/'))return ['sourceShort',6,'Eyes of the Deep',1];
  if(n==='Dimension Door'&&has(a,'Shadow Gate')&&a.bonus&&nextStates(a).reflection&&spent(a,'shadowMotes')+4<=p.level)return ['sourceMotes',4,'Shadow Gate',4];
  if(['Meld into Stone','Passwall','Stone Shape'].includes(n)&&has(a,'City Shape')&&a.wild>0)return ['sourceWild',sp.level,'City Shape'];
  if(n==='Magic Missile'&&has(a,'Magic Missile Savant')){
    const cap=ceiling(a,'int'),used=spent(a,'lr/freeMissile');
    if(used<cap)return ['sourceMissile',1,'Magic Missile Savant',cap];
  }
  if(n==='Guidance'&&has(a,'Tricks Up the Sleeve'))return ['sourceAtWill',0,'Tricks Up the Sleeve'];
  if(n==='Darkness'&&has(a,'Inky Shroud')&&charged('Inky Shroud'))return ['sourceLimited',2,'Inky Shroud',1];
  // The name, slot, bonus action and printed casting time are all checked;
  // spoken components, material and concentration remain the caster's costs.
  const slotRank=canPaidCast(a,sp.level,opt);
  const allowedTime=sp.time?.unit==='action'&&(!sp.time.number||sp.time.number===1);
  const material=sp.material;
  const funded=(!material||typeof material!=='object'||!material.cost||opt.material);
  if(has(a,'Master of Magic')&&a.bonus&&slotRank>=0&&allowedTime&&funded&&!a.prepared.has(n)&&
     safeSpellForAnyList(a,n,sp)&&charged('Master of Magic'))return ['sourceMasterMagic',slotRank+1,'Master of Magic',1];
  // The fixed spellbook retains the spell and the old preparation is actually
  // displaced, so an adventuring day cannot simply accumulate free preparations.
  const inBook=p.publication?.spellbook?.includes(n)||p.ritual?.has(n)||p.longBook?.includes(n)&&p.cls==='Wizard';
  const droppable=(Array.isArray(p.releasable)?p.releasable:[...p.releasable||[]]).find(q=>q!==n&&a.prepared.has(q));
  if(has(a,'Prodigious Memory')&&a.bonus&&slotRank>=0&&allowedTime&&funded&&inBook&&droppable&&
     !a.prepared.has(n)&&charged('Prodigious Memory',1,'sr/'))return ['sourceSwap',slotRank+1,'Prodigious Memory',droppable];
  return null;
}
export function paySourceCast(a,n,pay){
  const [type,rank,feature,limit]=pay||[];
  if(!type?.startsWith('source'))return false;
  if(type==='sourceLimited'||type==='sourceShort')named(a,feature,limit,type==='sourceShort'?'short':'long');
  if(type==='sourceMotes'){pool(a,'shadowMotes',a.p.level,limit);a.bonus=false;}
  if(type==='sourceWild'){a.wild--;a.spent++;}
  if(type==='sourceMissile')pool(a,'lr/freeMissile',limit);
  if(type==='sourceMasterMagic'||type==='sourceSwap'){
    a.slots[rank-1]--;a.spent++;a.slotTurn=true;a.bonus=false;
    if(type==='sourceSwap'){a.prepared=new Set(a.prepared);a.prepared.delete(limit);a.prepared.add(n);named(a,feature,1,'short');}
    else named(a,feature,1,'long');
  }
  if(a.w.spells[n]?.conc){a.con=n;a.rageOn=false;}
  note(a,feature);
  return true;
}
export function sourceRest(a){
  // Recovery limited to one already-used free dart casting per short rest.
  const u=bank(a);if(has(a,'Magic Missile Savant')&&(u['lr/freeMissile']??0)>0)u['lr/freeMissile']--;
  const state=nextStates(a);delete state.focusLocked;delete state.rally;delete state.beast;
}


