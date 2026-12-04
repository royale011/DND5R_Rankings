/* Second independent rematch. All new behavior requires the printed subject's own source token. */
import * as earlier from './source_actions_delta.mjs';
export * from './source_actions_delta.mjs';
const index=new WeakMap();
function has(a,n) {
  if(!a?.p?.publication)return false;let keys=index.get(a.p);
  if(!keys){keys=new Set(a.p.publication.rules.filter(x=>x.deltaTwo).map(x=>x.name));index.set(a.p,keys);}
  return keys.has(n);
}
const now=a=>a.special.ownerTurns??0;
const alive=a=>a&&a.hp>0&&!a.dead&&!a.away;
const once=(a,key)=>a.used.has(key)?false:(a.used.add(key),true);
const bank=a=>a.special.pubUsed??={};
function spend(a,key,limit,n=1) {
  const used=bank(a)[key]??0;
  if(used+n>limit||n<=0)return false;
  bank(a)[key]=used+n;a.spent+=n;return true;
}
function state(a){return a.special.deltaTwo??={};}
function targets(day){return day.battleIds??day.party.map((v,j)=>j);}
function active(e){const m=e?.oathCurse;return m&&e.hp>0&&(m.rounds??0)<10;}
export function damageTaken(e,amount,type){
  // The core has already applied immunity/resistance, including rounding.
  // The caller supplies effective damage before decrementing the target's HP.
  if(amount>0&&active(e)&&has(e.oathCurse.owner,'Death Hex')&&!e.m.vulnerable?.includes(type))return 2*amount;
  return amount;
}
export function enemyStart(day,e,h={}){
  if(!active(e)||!h.damage)return;
  const c=e.oathCurse;c.rounds++;
  const raw=c.owner.p.level;
  // A direct re-entry is prevented: income goes through damageTaken exactly once
  // in the shared damage function, for spell/weapon/summon/curse alike.
  const before=e.hp;h.damage(e,raw,'necrotic');
  if(e.hp>0&&e.hp<before){
    let face=day.r.die(20);
    if(e.m.mr)face=Math.max(face,day.r.die(20));
    let passed=face+e.m.save[4]>=c.owner.p.dc;
    if(!passed&&e.lr&&has(c.owner,'Death Hex')&&e.hp>60){e.lr--;passed=true;}
    if(passed)e.oathCurse=null;
  }
  if(c.rounds>=10)e.oathCurse=null;
}
function setup(day,i,foes,near,opt){
  const a=day.party[i],p=a.p,e=foes.find(t=>t.hp>0&&t.m.type!=='object');if(!e)return;
  const st=state(a),d=day.rd[i],l=p.level;
  if(has(a,'Nature Armor')&&st.natureTurn!==now(a)){st.natureTurn=now(a);a.temp=Math.max(a.temp,Math.floor(l/2));}
  if(!a.bonus)return;
  if(has(a,'Wild Recovery')&&a.wild>0&&a.hp<p.hp*.55){
    a.bonus=false;a.wild--;a.spent++;a.hp=Math.min(p.hp,a.hp+l+d.sum(l>=14?4:l>=10?3:2,6));return;
  }
  if(has(a,'Channel Divinity')&&a.p.publication.form==='Oath of Hexes'&&a.channel>0&&(near||(day.combatReach??30)<=30)&&!active(e)){
    a.bonus=false;a.channel--;a.spent++;e.oathCurse={owner:a,rounds:0};return;
  }
  if(has(a,'Poison Strike')&&a.channel>0&&!e.m.immune?.includes('poison')&&!st.poison&&p.level>=3){
    a.bonus=false;a.channel--;a.spent++;st.poison={near,expires:now(a)+10};return;
  }
  if(has(a,'Improved Shillelagh')&&near&&!st.shillelagh&&a.prepared?.has('Shillelagh')){
    a.bonus=false;st.shillelagh=now(a)+10;return;
  }
  if(has(a,'Air Dash')&&near&&a.focus>0&&opt.airborne){a.focus--;a.spent++;st.airTurn=now(a);}
}
export function beforeAction(day,i,foes,near,opt={},helpers={}){
  const a=day.party[i];
  if(alive(a)&&a.p.publication&&!opt.extra&&!opt.rod)setup(day,i,foes,near,opt);
  return earlier.beforeAction(day,i,foes,near,opt,helpers);
}
export function weaponAdjust(day,i,e,near,opt={}){
  const r=earlier.weaponAdjust(day,i,e,near,opt),a=day.party[i],st=state(a);
  if(!alive(a))return r;
  if(has(a,'Shillelagh Mastery')&&near&&st.shillelagh>now(a)&&!opt.extra){
    r.extraAttacks+=Math.max(0,2-a.p.atts);
    const enchanted=opt.weaponEnhancement??(a.p.gear?.has('weapon')?1:0),b=a.p.level>=14?3:a.p.level>=10?2:1;
    r.hit+=Math.max(0,b-enchanted);r.flat+=Math.max(0,b-enchanted);
  }
  if(has(a,'Aura of Treachery')&&near&&e.adjacentToOwnAlly)r.edge++;
  return r;
}
export function afterStrike(day,i,e,near,result,h={}){
  const a=day.party[i],s=state(a);
  if(alive(a)&&e?.m?.type!=='object'&&e.hp>0&&result.previousHP>e.hp){
    const d=day.rd[i];
    if(has(a,'Poison Strike')&&s.poison?.near===near&&s.poison.expires>now(a)){
      const points=result.effectiveAdvantage?20:d.sum(2,10);
      h.damage(e,a.p.level+points,'poison');delete s.poison;
    }
    if(has(a,'K.O.')&&near&&result.unarmed&&e.hp>0){
      const ready=once(a,'short-'+a.shortCount+'/streetKO')||(a.focus>=5&&(a.focus-=5,true));
      if(ready){
        // The condition threshold is on HP after the unarmed strike.
        const afterWeapon=e.hp;h.damage(e,d.sum(3,a.p.level>=17?12:10),'force');
        if(afterWeapon<=100&&e.hp>0&&!e.m.condition?.includes('unconscious')){e.unconscious=true;e.stopped=100;e.spell='';}
      }
    }
  }
  earlier.afterStrike(day,i,e,near,result,h);
}
export function teleportStopped(day,ids,enemy,distance){
  if(!enemy||distance>60)return false;
  for(const i of ids){const a=day.party[i];
    if(alive(a)&&has(a,'Warden of Harmony')&&a.react&&a.focus>0){a.react=false;a.focus--;a.spent++;return true;}
  }
  return false;
}
export function rescueCondition(a,patient,conditionOrSpell,dist){
  if(!alive(a)||!has(a,'Cosmic Restoration')||!a.bonus||dist>5||!patient?.willing)return false;
  const conditions=new Set(['blinded','charmed','deafened','exhaustion','frightened','paralyzed','petrified','poisoned','stunned']);
  if(conditionOrSpell!=='dispellableOngoingSpells'&&!conditions.has(conditionOrSpell))return false;
  if(!once(a,'cosmicRestore')){if(a.focus<4)return false;a.focus-=4;a.spent+=4;}
  a.bonus=false;return true;
}
export function offerSourceCast(a,n,min=0,opt={}){
  if(has(a,'Seeker')&&alive(a)&&['Detect Magic','Comprehend Languages'].includes(n)&&min<=1&&(!a.used.has('cosmicSeeker')||a.focus>0))return ['deltaSeeker',1,n];
  if(has(a,'Trusty Mount')&&n==='Find Steed'&&alive(a)&&min<=2&&!a.used.has('trustySteed'))return ['deltaSteed',2,n];
  return earlier.offerSourceCast(a,n,min,opt);
}
export function paySourceCast(a,n,pay){
  if(pay?.[0]==='deltaSeeker'){if(!once(a,'cosmicSeeker')){a.focus--;a.spent++;}if(a.w.spells[n]?.conc)a.con=n;return true;}
  if(pay?.[0]==='deltaSteed'){once(a,'trustySteed');return true;}
  return earlier.paySourceCast(a,n,pay);
}

// Explicit ally-owned bodies: a caller must provide real combat position and
// surviving actor data. A borrowed/hypothetical stat block does not attack.
export function wolfTurn(day,owner,pet,foes,h={},phase='own'){
  const a=day.party[owner];
  if(!a||!has(a,"Companion's Bond")||!alive(pet)||!h.attack||!h.damage)return 0;
  if(phase==='coordinated'&&(!alive(a)||!has(a,'Coordinated Attack')||!pet.react||!pet.canSeeOwner||!pet.ownerTookAttack))return 0;
  const inMelee=foes.filter(e=>e.hp>0&&pet.distanceTo(e)<=5);if(!inMelee.length)return 0;
  if(phase==='coordinated')pet.react=false;
  const sweep=phase==='own'&&has(a,'Storm of Claw and Fangs')&&inMelee.length>=2;
  // Independent body uses the printed XMM Wolf bite, the companion's own ASIs,
  // and the Ranger's proficiency bonus on its attack and damage rolls.
  const d=day.rd[owner],pb=a.p.pb,mod=pet.biteMod??2;let delivered=0;
  for(const e of sweep?inMelee:inMelee.slice(0,1)){
    const hval=h.attack(d,pb+mod,e.m.ac,pet.packAllyAt(e)?1:0);
    if(hval){const oldHP=e.hp;h.damage(e,d.sum(hval,6)+mod+pb,'piercing');delivered+=oldHP-e.hp;}
  }
  return delivered;
}

