/* Encounter effects of the KT-CLL Warlord. Use on the new chassis, including when a
   separately published presence inherits it. All distances and turn IDs can be supplied. */
const lists=new WeakMap();
const living=a=>a&&a.hp>0&&!a.dead&&!a.away;
const ownTurn=a=>a.special.ownerTurns??0;
const max1=x=>Math.max(1,x);
function rules(a){
  if(!a?.p?.publication||a.p.cls!=='Warlord')return null;
  if(!lists.has(a.p)){
    const selected=a.p.publication.rules.filter(q=>q.warlordBook==='KT-CLL');
    lists.set(a.p,selected.length?new Set(selected.map(q=>q.name)):null);
  }
  return lists.get(a.p);
}
export const isWarlord=a=>!!rules(a);
const has=(a,feature)=>rules(a)?.has(feature)??false;
function state(a){return a.special.ktWarlord??={used:0,payTurn:null,turnSpent:0,dread:0,dreadMoment:-Infinity,dreadTurn:null,chosenMarks:new Set()};}
function playerIds(day){return day.battleIds??day.party.map((_,i)=>i);}
function distance(day,i,j,ctx={}){
  if(i===j)return 0;
  if(typeof ctx.distanceBetween==='function')return ctx.distanceBetween(i,j);
  if(typeof day.geometry?.distance==='function')return day.geometry.distance(i,j);
  return (day.combatReach??30)<=30?15:Math.abs(i-j)<=1?25:45;
}
function actualMelee(p,near){
  const w=p.publication?.weapon?.[Number(near)];
  if(w)return w;
  const stat=near?Math.max(p.stat[0],p.stat[1]):p.stat[1];
  return {hit:p.pb+stat,flat:stat,dice:1,die:['Fighter','Ranger','Paladin','Guard'].includes(p.cls)?8:6,range:near?5:80,crit:20};
}
function preview(p,near,e){
  const w=actualMelee(p,near);if(!w||!w.range)return 0;
  const q=Math.max(.05,Math.min(.95,(21+w.hit-e.m.ac)/20));
  return q*(w.flat+w.dice*(w.die+1)/2)+(21-(w.crit??20))/20*w.dice*(w.die+1)/2;
}
function heal(a,n){
  if(!a||a.dead||n<=0)return 0;
  const was=a.hp;a.hp=Math.min(a.p.hp,a.hp+n);
  if(a.hp>was){a.stable=false;a.failures=0;a.successes=0;}
  return a.hp-was;
}
function placeTemp(a,n,owner){
  if(a.dead||n<=(a.temp??0))return false;
  a.temp=n;a.special.ktTempSource=owner;return true;
}
function clock(ctx){return ctx.seconds??0;}
export function turnContext(day,actor,options={}){
  const encounter=day.warlordEncounter??0,round=options.round??day.at??0;
  return {...options,turnId:options.turnId??day.warlordTurnId??(encounter+'/'+round+'/'+actor),
    seconds:options.seconds??((day.hours??0)*3600+(day.at??round)*6)};
}
export function setTurn(day,actor,round){
  day.warlordTurnId=(day.warlordEncounter??0)+'/'+round+'/'+actor;
  return turnContext(day,actor,{round});
}
export function pool(a){
  const l=a.p.level,short=a.p.publication?.form||a.p.short||'';
  const noble=(short==='Noble'||short==="Noble's Presence")&&has(a,'Destined Leader');
  const total=(l<2?0:l)+(noble?[3,9,15].filter(n=>l>=n).length:0);
  return {total,faces:l>=17?12:l>=13?10:l>=9?8:l>=2?6:0,limit:l>=17?4:l>=11?3:l>=6?2:l>=2?1:0};
}
function refresh(a,ctx){
  const s=state(a);
  if(ctx.turnId!==s.payTurn){s.payTurn=ctx.turnId;s.turnSpent=0;}
  if(clock(ctx)-s.dreadMoment>=60)s.dread=0;
  // The shared noncombat Help probe records actual Leadership Dice in pubUsed.
  // Import that debit before any subsequent combat, spell or scene can use it.
  const shared=a.special.pubUsed?.lead??0;
  if(shared>s.used){const delta=shared-s.used;s.used=shared;s.turnSpent+=delta;
    if(has(a,'Demoralization Dice')){s.dread+=delta;s.dreadMoment=clock(ctx);}
  }
  return s;
}
export function available(a,ctx){const b=pool(a),s=refresh(a,ctx);return Math.max(0,Math.min(b.total-s.used,b.limit-s.turnSpent));}
export function spendLeadership(a,n,ctx,{bypassTurn=false,free=false}={}){
  if(!Number.isInteger(n)||n<1)return false;
  const b=pool(a),s=refresh(a,ctx);
  if(free)return true;
  if(s.used+n>b.total||(!bypassTurn&&s.turnSpent+n>b.limit))return false;
  s.used+=n;s.turnSpent+=n;a.spent+=n;(a.special.pubUsed??={}).lead=s.used;
  if(has(a,'Savage Momentum'))s.momentumUntil=ctx.turnId;
  if(has(a,'Demoralization Dice')){s.dread+=n;s.dreadMoment=clock(ctx);}
  return true;
}
function spendDread(a,n,ctx){
  const s=refresh(a,ctx);if(n<1||s.dread<n)return false;
  s.dread-=n;s.dreadMoment=clock(ctx);a.spent+=n;return true;
}
export function restWarlord(a){
  if(!isWarlord(a))return;
  const s=state(a);s.used=0;s.turnSpent=0;s.payTurn=null;s.dread=0;s.dreadMoment=-Infinity;
  if(a.special.pubUsed)delete a.special.pubUsed.lead;
}
function have(a,n){return a.used?.has(n)??false;}
function use(a,n){a.used??=new Set();if(a.used.has(n))return false;a.used.add(n);return true;}
function marks(e){return e.ktWarlord??={};}
function candidates(day,i,ids,restriction=()=>true){
  return ids.filter(j=>j!==i&&living(day.party[j])&&restriction(day.party[j],j));
}
function friendlyNear(day,i,ids,max,ctx){return ids.filter(j=>living(day.party[j])&&distance(day,i,j,ctx)<=max);}
function leadRoll(d,faces,n){return d.sum(n,faces);}

export function beginEncounter(day,ids=playerIds(day),ctx={}){
  day.warlordEncounter=(day.warlordEncounter??0)+1;day.warlordTurnId=null;
  for(const i of ids){
    const a=day.party[i];if(!isWarlord(a)||!living(a))continue;
    const s=state(a);s.entrance=true;s.firstEnemySwing=true;s.battleStart=day.warlordEncounter;s.defiant=false;
    if(has(a,'Graceful Entrance')&&!ctx.surprised){
      const end=ctx.graceEndpointDistances;
      placeTemp(a,a.p.stat[5],a);
      if(end)for(const j of ids)if(j!==i&&end[j]<=5)placeTemp(day.party[j],a.p.stat[5],a);
      for(const info of ctx.graceOtherCreatures??[]){
        if(info.distance<=5&&info.creature&&!info.creature.dead)info.creature.ktGraceTemp=Math.max(info.creature.ktGraceTemp??0,a.p.stat[5]);
      }
      s.entranceFeet=Math.floor(a.p.speed/2);
    }
    if(has(a,'Lead the Charge'))placeTemp(a,a.p.stat[5]+a.p.pb,a);
    if(has(a,'Call to Arms')){
      const list=candidates(day,i,ids,(_,j)=>distance(day,i,j,ctx)<=60);
      for(const j of list.slice(0,max1(a.p.stat[5])))day.party[j].special.ktCall={owner:a,battle:day.warlordEncounter};
    }
  }
}
export function prepareForBattle(a,patients,d,minutes,ctx,{n=1,useSubstitute=false}={}){
  if(!has(a,'Prepare for Battle')||minutes<1||!living(a)||n>pool(a).limit||n<1)return [];
  const picked=patients.filter(v=>v&&!v.dead&&(!v.away)).slice(0,5);
  if(!picked.length)return [];
  const free=useSubstitute&&has(a,'Tireless Leader');
  if(!spendLeadership(a,n,ctx,{free}))return [];
  const value=leadRoll(d,free?4:pool(a).faces,n);
  for(const who of picked){
    placeTemp(who,value,a);
    // If the body has remaining hit dice and injuries, it may independently
    // spend up to the purchased number. Initial THP does not heal real HP.
    const hdFaces=who.p.publication?.chassis.hd||({Barbarian:12,Fighter:10,Ranger:10,Paladin:10,Wizard:6,Sorcerer:6}[who.p.cls]??8);
    for(let k=0;k<n&&who.hd>0&&who.hp<who.p.hp;k++){who.hd--;heal(who,Math.max(0,d.die(hdFaces)+who.p.stat[2]));}
  }
  return picked.map(w=>({actor:w,temp:w.temp,hp:w.hp}));
}

function markRally(day,i,e,ctx,{n=1,free=false,faces=pool(day.party[i]).faces}={}){
  const a=day.party[i];if(!e||e.hp<=0||!spendLeadership(a,n,ctx,{free}))return false;
  marks(e).rally={a,i,n,faces,until:ownTurn(a)+1};return true;
}
function grant(day,i,e,near,ids,count,ctx,requireFull=false){
  const a=day.party[i],opts=candidates(day,i,ids,(b,j)=>!b.special.ktGrant||b.special.ktGrant.expires<=ownTurn(b.special.ktGrant.owner))
      .filter(j=>day.party[j].special.ktLastGrantRound!==ctx.roundId)
      .map(j=>[j,preview(day.party[j].p,near,e)]).filter(([,v])=>v>0).sort((x,y)=>y[1]-x[1]||x[0]-y[0]);
  if(requireFull&&opts.length<count)return 0;
  let accepted=0;
  for(const [j] of opts){
    if(accepted>=count)break;
    const b=day.party[j];if(b.special.ktLastGrantRound===ctx.roundId)continue;
    b.special.ktGrant={owner:a,expires:ownTurn(a)+1};b.special.ktLastGrantRound=ctx.roundId;accepted++;
  }
  return accepted;
}
export function markTarget(a,e,dist){
  if(!has(a,'Punish the Weak')||dist>60||!e||e.hp<=0)return false;
  const s=state(a);if(s.mark&&s.mark!==e)delete marks(s.mark).punisher;
  s.mark=e;marks(e).punisher=a;return true;
}
export function endEnemyTurn(e,distanceFromOwner){
  const a=e?.ktWarlord?.punisher;
  if(a&&(distanceFromOwner>60||e.hp<=0)){if(state(a).mark===e)state(a).mark=null;delete marks(e).punisher;}
}
export function beforeAction(day,i,foes,near,opt={}){
  const a=day.party[i],e=foes.find(v=>v.hp>0&&v.m?.type!=='object');
  if(!isWarlord(a)||!living(a)||!e||opt.rod||opt.extra)return false;
  const s=state(a),p=a.p,ids=playerIds(day),d=day.rd[i];
  const c=turnContext(day,i,opt);c.roundId=(day.warlordEncounter??0)+'/'+(opt.round??day.at??0);
  const reach=near?5:day.combatReach??30;
  s.dodging=false;s.mainSpentToDodge=false;s.seenTarget=e;
  // Choose a legal bonus/main action before rolling. The protected-area
  // hypothesis affects choosing Dodge; the incoming attack hook embodies it.
  const inReach=reach<=60,needsDodge=has(a,"Dancer's Dodge")&&p.publication.warlordUnarmored===true&&
       candidates(day,i,ids).length>0&&(a.hp<=p.hp*.65||a.policy===2);
  if(needsDodge){
    s.mainSpentToDodge=true;s.dodging=true;
    const keepLightAttack=has(a,'Whirling Thorns')&&p.publication.warlordLightWeapon&&near&&foes.filter(t=>t.hp>0).length>1;
    if(a.bonus&&inReach&&!keepLightAttack){a.bonus=false;markRally(day,i,e,c,{free:true});markTarget(a,e,reach);}
    const n=Math.min(available(a,c),candidates(day,i,ids).length);
    if(n>0){
      const granted=grant(day,i,e,near,ids,n,c);if(granted)spendLeadership(a,granted,c);
    }
    return true;
  }
  if(has(a,'On Your Feet!')&&a.bonus){
    const maxRange=has(a,'No One Left Behind!')?p.speed+5:5;
    const j=ids.find(j=>j!==i&&!day.party[j].dead&&day.party[j].hp===0&&distance(day,i,j,c)<=maxRange);
    if(j!==undefined&&spendLeadership(a,1,c)){a.bonus=false;heal(day.party[j],d.die(pool(a).faces)+p.stat[4]);}
  }
  const strongest=candidates(day,i,ids).map(j=>preview(day.party[j].p,near,e));
  const wishToGrant=strongest.length&&Math.max(...strongest)>preview(p,near,e)+1;
  // Tactician wins this explicit contested check, rather than treating
  // Tactical Insight as an unconditional debuff or assigning an arbitrary rate.
  if(has(a,'Tactical Insight')&&a.bonus&&inReach&&a.policy!==2){
    a.bonus=false;
    const test=d.die(20)+(p.mod?.Investigation??p.stat[3]),opposed=day.r.die(20)+(e.m.deception??e.m.save[5]);
    if(test>opposed){marks(e).tactical={owner:a,expires:ownTurn(a)+1,damage:has(a,'Tactical Strike'),first:true};markTarget(a,e,reach);}
  }else if(a.bonus&&inReach&&candidates(day,i,ids).length&&!(has(a,'Whirling Thorns')&&near&&p.publication.warlordLightWeapon&&a.policy===1)){
    const free=has(a,'Tireless Leader')&&(a.policy===2||available(a,c)===0||pool(a).total-s.used<=2);
    if(free||available(a,c)>0){
      const n=free?1:Math.min(available(a,c),a.policy===2?1:2);
      if(markRally(day,i,e,c,{n,free,faces:free?4:pool(a).faces})){
        a.bonus=false;markTarget(a,e,reach);
      }
    }
  }
  if(wishToGrant){
    const capacity=Math.min(p.atts||1,candidates(day,i,ids).length);
    // Only return the whole action when all attacks are replaced. Retaining one
    // attack is left to a caller that can represent partial replacement.
    if(capacity===(p.atts||1)&&grant(day,i,e,near,ids,capacity,c,true)===capacity)return true;
  }
  return false;
}
export function weaponAdjust(day,i,e,near,ctx={}){
  const a=day.party[i];const r={edge:0,hit:0,flat:0,critical:20,extraAttacks:0};
  if(!living(a)||!e)return r;
  const g=a.special.ktGrant;
  if(g&&!ctx.extra&&g.expires>ownTurn(g.owner)){
    r.extraAttacks++;a.special.ktActiveGrant={...g,index:(a.p.atts||1),round:day.at};delete a.special.ktGrant;
  }
  if(isWarlord(a)){
    markTarget(a,e,near?5:day.combatReach??30);
    if(has(a,'Furious Tempo'))r.flat+=a.p.stat[5];
  }
  return r;
}
export function nextWeaponEdge(day,i,e,ctx={}){
  const a=day.party[i],g=a.special.ktCall;
  if(g&&g.battle===day.warlordEncounter){delete a.special.ktCall;return 1;}
  if(has(a,'Savage Momentum')&&state(a).momentumUntil===turnContext(day,i,ctx).turnId){state(a).momentumUntil=null;return 1;}
  return 0;
}
function bestHealPatient(day,i,ids,range,ctx){
  return ids.filter(j=>j!==i&&!day.party[j].dead&&!day.party[j].away&&day.party[j].hp<day.party[j].p.hp&&distance(day,i,j,ctx)<=range)
      .sort((j,k)=>(day.party[k].p.hp-day.party[k].hp)-(day.party[j].p.hp-day.party[j].hp))[0];
}
// Call once for each actual damage event, including spell and deployment damage.
// This function itself never recursively calls the trigger. The helper must be
// the raw HP subtraction. A caster's target is not automatically their ally.
export function afterDamage(day,i,e,ctx,h){
  if(!e||e.m?.type==='object'||(ctx.actual??0)<=0)return;
  const ids=playerIds(day),actor=day.party[i],d=day.rd[i]??day.r;
  const c=turnContext(day,i,ctx),m=marks(e);const damaging=typeof h?.damage==='function';
  if(!damaging)return;
  if(actor&&ids.includes(i)&&m.rally&&m.rally.i!==i&&m.rally.until>ownTurn(m.rally.a)&&ctx.damageRolled!==false){
    const r=m.rally;delete m.rally;
    const basic=leadRoll(day.rd[r.i],r.faces,r.n);
    if(e.hp>0)h.damage(e,basic+(has(r.a,'Charismatic Leadership')?r.a.p.stat[5]:0),ctx.type??'mundane');
    const actual=heal(actor,basic);
    if(actual>0&&r.a.react&&has(r.a,'Press the Attack')){
      const j=bestHealPatient(day,i,ids,60,c);
      if(j!==undefined&&spendLeadership(r.a,1,c)){r.a.react=false;heal(day.party[j],actual);}
    }
  }
  if(actor&&ids.includes(i)&&m.tactical&&m.tactical.expires>ownTurn(m.tactical.owner)&&m.tactical.damage&&e.hp>0&&ctx.damageRolled!==false){
    h.damage(e,d.sum(2,6),ctx.type??'mundane');m.tactical.damage=false;
  }
  const punisher=m.punisher;
  if(punisher&&living(punisher)&&state(punisher).mark===e&&e.hp>0&&m.lastPunish!==c.turnId){
    m.lastPunish=c.turnId;
    const fears=e.fearFrom===punisher&&(e.fearUntil??Infinity)>=ownTurn(punisher);
    h.damage(e,d.die(fears?12:8),ctx.type??'mundane');
  }
  if(actor&&ctx.attackRoll&&!ctx.weapon&&e.hp>0&&has(actor,'Furious Tempo'))h.damage(e,actor.p.stat[5],ctx.type??'mundane');
  if(actor&&ctx.weapon){
    const noble=ids.find(j=>living(day.party[j])&&has(day.party[j],'Inspired Zeal')&&distance(day,i,j,c)<=30);
    const critical=ctx.critical===true||ctx.critical===2;
    if(noble!==undefined&&e.hp>0)h.damage(e,d.sum(critical?2:1,4),'radiant');
    const granted=actor?.special?.ktActiveGrant;
    if(granted&&granted.round===day.at&&ctx.attackIndex===granted.index&&has(granted.owner,'Furious Tempo')&&e.hp>0)h.damage(e,granted.owner.p.stat[5],ctx.type??'mundane');
    const commander=actor&&has(actor,'Martial Advantage')&&ctx.adjacentAbleAlly&&state(actor).martialTurn!==c.turnId;
    if(commander&&e.hp>0){state(actor).martialTurn=c.turnId;h.damage(e,d.sum(critical?4:2,6),ctx.type??'mundane');}
    for(const j of ids){
      const b=day.party[j];if(!living(b)||j===i||!b.react||!has(b,'Demoralization Dice')||e.hp<=0)continue;
      const range=has(b,'Expanded Dominion')?60:30;
      if((c.enemyDistanceFrom?.(j,e)??(c.near?5:day.combatReach??30))>range)continue;
      const n=Math.min(pool(b).limit,refresh(b,c).dread);if(!n||!spendDread(b,n,c))continue;
      b.react=false;h.damage(e,day.rd[j].sum(n,pool(b).faces),ctx.type??'mundane');
    }
  }
}
export function incomingEdge(day,targetIndex,enemy,ctx={}){
  const a=day.party[targetIndex];
  if(!a||!living(a))return 0;
  if(isWarlord(a)&&state(a).dodging&&ctx.attackerVisible!==false)return -1;
  for(const i of playerIds(day)){
    const w=day.party[i];if(!living(w)||i===targetIndex||!has(w,'Unapproachable')||distance(day,i,targetIndex,ctx)>30)continue;
    const s=state(w);if(s.firstEnemySwing){s.firstEnemySwing=false;return -1;}
  }
  const mark=enemy?.ktWarlord?.tactical;
  if(mark?.first&&mark.expires>ownTurn(mark.owner)){mark.first=false;return -1;}
  return 0;
}
export function afterIncomingMiss(day,targetIndex,ctx={}){
  const a=day.party[targetIndex];if(!has(a,'Battlefield Grace'))return false;
  const s=state(a);if(s.graceTurn===ownTurn(a))return false;
  s.graceTurn=ownTurn(a);s.used=Math.max(0,s.used-1);(a.special.pubUsed??={}).lead=s.used;return true;
}
export function offerCast(a,spell,min=0,ctx={}){
  if(!isWarlord(a)||!living(a)||a.rageOn)return null;
  const q={turnId:ctx.turnId??'caster/'+ownTurn(a),seconds:ctx.seconds??0},n=available(a,q);
  if(spell==='Fear'&&has(a,'Supernatural Dread')&&!have(a,'kt/fear')&&pool(a).total-state(a).used>=3&&min<=3)return ['ktWarlordFear',3,3,q];
  if(spell==='Command'&&has(a,'Grand Decree')&&!have(a,'kt/grand')&&min<=1)return ['ktWarlordGrand',1,0,q];
  let rank=0;
  if(has(a,'Divine Right')&&spell==='Command'||has(a,'Words of Conviction')&&['Bless','Heroism'].includes(spell))rank=Math.max(1,min);
  if(has(a,'Supernatural Dread')&&spell==='Cause Fear')rank=Math.max(1,min);
  if(has(a,"Nature's Gift")&&['Fog Cloud','Snare',a.p.publication.warlordDruidFirst??'Entangle'].includes(spell)&&min<=1)rank=1;
  if(has(a,'Trackless Trails')&&spell==='Pass without Trace'&&min<=2)rank=2;
  if(has(a,'Warlord of the Wilds')&&(a.p.publication.warlordDruidFourth??[]).includes(spell))rank=Math.max(1,min,a.w.spells[spell]?.level??0);
  return rank&&rank<=n?['ktWarlordLeadershipSpell',rank,rank,q]:null;
}
export function payCast(a,spell,payment){
  const [type,,n,c]=payment??[];
  if(!type?.startsWith('ktWarlord'))return false;
  if(type==='ktWarlordFear'){if(have(a,'kt/fear')||!spendLeadership(a,n,c,{bypassTurn:true}))return false;use(a,'kt/fear');}
  else if(type==='ktWarlordGrand'){if(!use(a,'kt/grand'))return false;}
  else if(!spendLeadership(a,n,c))return false;
  if(a.w.spells[spell]?.conc)a.con=spell;return true;
}
export function fieldAid(a,dist,missing,main,bonus,d,ctx={}){
  if(!has(a,'On Your Feet!')||!living(a)||!bonus||!a.bonus||missing<=0)return null;
  const q={turnId:ctx.turnId??'field/'+ownTurn(a),seconds:ctx.seconds??0};
  if(available(a,q)<1||dist>(has(a,'No One Left Behind!')?a.p.speed+5:5))return null;
  const down=!!ctx.targetAtZero;
  const extra=down?a.p.stat[4]:0;
  return {name:'On Your Feet!',value:Math.min(missing,(pool(a).faces+1)/2+extra),run(){
    if(!a.bonus||!spendLeadership(a,1,q))return 0;a.bonus=false;return Math.max(0,d.die(pool(a).faces)+extra);
  }};
}

export function endAction(day,i,foes,near,h,ctx={}){
  const a=day.party[i],p=a.p,light=p.publication?.warlordLightWeapon;
  if(!living(a)||!has(a,'Whirling Thorns')||!a.bonus||!light||!h?.attack||!h.damage)return 0;
  const valid=foes.filter(e=>e.hp>0&&e.m?.type!=='object'&&(ctx.distanceToEnemy?.(i,e)??(near?5:day.combatReach??60))<=5);
  if(!valid.length)return 0;
  const d=day.rd[i],stamp=turnContext(day,i,ctx),s=state(a),freeExtra=!!s.mainSpentToDodge;
  a.bonus=false;let made=0;
  for(const e of valid){
    if(made>0&&!(made===1&&freeExtra)&&!spendLeadership(a,1,stamp))break;
    made++;
    const hit=h.attack(d,light.hit,e.m.ac,0,light.crit??20);if(!hit)continue;
    const value=d.sum(hit*(light.dice||1),light.die)+light.flat+(has(a,'Furious Tempo')?p.stat[5]:0);
    const before=e.hp;h.damage(e,value,light.type??'mundane');
    afterDamage(day,i,e,{...stamp,weapon:true,damageRolled:true,type:light.type??'mundane',critical:hit===2,actual:before-e.hp,near:true},h);
  }
  return made;
}
export function applyEvasion(a,hp,passed,{dexForHalf=false}={}){
  if(!dexForHalf||!has(a,'Evasion'))return passed?Math.floor(hp/2):hp;
  return passed?0:Math.floor(hp/2);
}
// Called only after the target actually acquires Frightened of this owner.
// Existing fear, immunity, and a successful save never open this window.
export function fearTransition(a,e,ctx,{mode='paralyze',fresh=true}={}){
  if(!has(a,'Dreadful Terror')||!fresh||e.m.condition?.includes('frightened')||e.fearFrom!==a)return false;
  const n=mode==='paralyze'?3:mode==='blind'?2:0;
  if(n===0||e.m.condition?.includes(mode==='paralyze'?'paralyzed':'blinded')||!spendDread(a,n,ctx))return false;
  const mark=marks(e);mark.terror={owner:a,until:ownTurn(a)+1,effect:mode};
  return true;
}
export function terrorState(e){
  const t=e?.ktWarlord?.terror;
  if(!t||ownTurn(t.owner)>=t.until||!living(t.owner))return null;
  return t.effect;
}
export function failedFearFollowup(a,e,{passed,wis,requiresFear,fearImmune}){
  if(!has(a,'Instinctive Flinch')||!passed||!wis||!requiresFear||fearImmune)return false;
  marks(e).flinch={a,expires:ownTurn(a)+1};return true;
}
export function endFearOrFlinchEdge(e){
  const m=e?.ktWarlord?.flinch;if(!m||!living(m.a)||ownTurn(m.a)>=m.expires)return 0;
  delete e.ktWarlord.flinch;return -1;
}
export function reduceHostileAttack(day,recipient,originalTotal,distanceToTarget,ctx={}){
  // The die is called before the result is known. A caller should supply
  // the raw total at that point. It never retroactively changes a natural 20.
  let out=originalTotal;
  for(const i of playerIds(day)){
    const a=day.party[i];if(i===recipient||!living(a)||!a.react||!has(a,'Demoralization Dice'))continue;
    const range=has(a,'Expanded Dominion')?60:30;
    if(distanceToTarget(i,recipient)>range||!spendDread(a,1,turnContext(day,i,ctx)))continue;
    a.react=false;out-=day.rd[i].die(pool(a).faces);break;
  }
  return out;
}
export function receiveRedirect(day,targetIndex,rawCtx={}){
  if(!rawCtx.singleTarget||!rawCtx.willing||rawCtx.area)return targetIndex;
  const i=playerIds(day).find(i=>i!==targetIndex&&living(day.party[i])&&has(day.party[i],'Elegant Exchange')&&day.party[i].react&&distance(day,i,targetIndex,rawCtx)<=15);
  if(i===undefined)return targetIndex;
  day.party[i].react=false;return i;
}
export function afterFailedSave(day,index,total,dc,ctx={}){
  const a=day.party[index],d=day.rd[index],q=turnContext(day,index,ctx);
  if(total>=dc||!living(a))return total;
  if(has(a,'Inscrutable Mind')&&['wis','int','cha'].includes(ctx.ability)&&a.react&&dc-total<=pool(a).faces&&spendLeadership(a,1,q)){
    a.react=false;total+=d.die(pool(a).faces);
  }
  if(total<dc&&has(a,'Dauntless Resolve')&&use(a,'kt/dauntless'))return dc;
  return total;
}
export const nextAttackEdge=nextWeaponEdge;
export function absorbGraceTemp(enemy,damage){
  const old=enemy.ktGraceTemp??0,paid=Math.min(old,Math.max(0,damage));
  if(paid)enemy.ktGraceTemp=old-paid;
  return Math.max(0,damage-paid);
}


