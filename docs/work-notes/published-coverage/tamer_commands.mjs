/* The combat growth card keeps its first bonded pseudodragon when it bonds a dryad at level 5. */
const has=(a,name)=>a.p.publication?.rules.some(r=>r.name===name);
const livingTarget=e=>e.hp>0&&!e.barrier&&!e.sealed&&e.m.type!=='object';
export function borrowedSpellUnavailable(a,name,options={}){
  const pub=a.p.publication;
  if(!pub?.chassis.petSpells?.includes(name)||pub.innateKnown?.includes(name))return false;
  const s=a.special;
  return !s.summoned||s.petDead||s.vesselHeld===false||options.handsOccupied===true||(s.petDistance??0)>100;
}
// A flanking target in an actual group fight may be controlled without waking the enemy on which the party is concentrating fire.
export function sting(a,day,foes,handlers,d,gap){
  if(gap>5||a.policy===1||(day.battleIds?.length??0)<2||foes.length<2)return null;
  const foe=foes.slice(1).find(e=>livingTarget(e)&&e.sight!==false&&!e.stingPoison&&!e.m.condition?.includes('poisoned'));
  if(!foe)return null;
  const dc=12+(a.p.pb-2);
  if(d.die(20)+(foe.m.save?.[2]??0)>=dc)return 0;
  if(foe.lr>0){foe.lr--;return 0;}
  const before=foe.hp;handlers.damage(foe,d.sum(2,4),'poison');
  foe.stingPoison=true;foe.stingSleep=!foe.m.condition?.includes('unconscious');
  return before-foe.hp;
}
export function reserveDragon(a){
  if(!has(a,'Combo')||a.p.publication.chassis.pet?.name!=='Dryad')return null;
  if(!a.special.reserveDragon){
    const extraHD=a.p.level>=19?5:a.p.level>=16?4:3;
    const maxHP=10+4*extraHD;
    a.special.reserveDragon={name:'Pseudodragon',hp:maxHP,maxHP,ac:14,active:false,reaction:true,remaining:0};
  }
  return a.special.reserveDragon;
}
export function startCombo(a,ctx){
  if(!a.special.summoned||a.special.petHP<=0||ctx.round!==1||a.policy===2||a.used.has('companionCombo'))return false;
  const q=reserveDragon(a);
  if(!q||q.hp<=0||q.dead||q.active||(!ctx.urgent&&a.policy!==1))return false;
  a.used.add('companionCombo');a.spent++;
  q.active=true;q.remaining=10;q.placed=true;q.encounter=a.special.petEncounter;
  return true;
}
export function alphaCommand(a){
  if(a.bonus||!has(a,'Alpha Strike'))return;
  const bank=a.special.pubUsed??={},key='lr/Alpha Strike';
  if((bank[key]??0)>=Math.max(1,a.p.prime))return;
  bank[key]=(bank[key]??0)+1;a.spent++;a.special.petMain=true;
}
export function useMainCommand(a,target,near,ctx){
  const m=a.p.publication.chassis.pet;
  if(!m||!a.special.summoned||a.special.petHP<=0||a.bonus||a.p.publication.chassis.ancient)return false;
  const coneOrRay=(a.p.publication.rays??[]).some(r=>r.name&&a.can?.(r.name));
  if(coneOrRay)return false;
  if(!near&&m.name==='Pseudodragon'&&(ctx.distance??30)>65)return false;
  const w=a.p.publication.weapon?.[Number(near)];
  const expected=(hit,die,flat,n)=>n*(Math.max(.05,Math.min(.95,(21+hit-target.m.ac)/20))*((die+1)/2+flat)+.05*(die+1)/2);
  const owner=w?.range?expected(w.hit,w.die,w.flat,a.p.atts):0;
  const pool=a.special.reserveDragon;
  const az=m.dice?expected(m.hit,m.die,m.flat,(m.name==='Pseudodragon'&&a.p.level>=5)?2:m.attacks):.65;
  const other=pool?.active&&pool.hp>0?expected(a.p.pb+2,4,2,2):0;
  if(owner>=az+other||m.name==='Pixie'&&owner>0)return false;
  a.special.petMain=true;return true;
}
export function companionSurge(a,name,command,urgent,foes){
  if(!command||!has(a,'Companion Surge I')||!foes.some(livingTarget)||a.policy===2&&!urgent)return false;
  const bank=a.special.pubUsed??={},key='sr/companionSurge/'+name,lv=a.p.level;
  if(a.special.surgeTurn===a.special.petTurn)return false;
  const used=bank[key]??0,total=bank['sr/companionSurgeAll']??0;
  if(used>=(lv>=18?2:1)||lv>=18&&total>=2)return false;
  bank[key]=used+1;bank['sr/companionSurgeAll']=total+1;
  a.special.surgeTurn=a.special.petTurn;a.spent++;return true;
}
export function splitCompanionHarm(a,pet,amount,visible){
  if(!visible||amount<=1||!a.react||!pet.reaction||!has(a,"Leader's Fortitude"))return amount;
  a.react=false;pet.reaction=false;
  return Math.floor(amount/2);
}
export function startPetEncounter(a,reach){
  a.special.petEncounter=(a.special.petEncounter??0)+1;
  a.special.petDistance=0;
  const q=a.special.reserveDragon;
  if(q){if(q.active&&!q.hp&&!q.dead)q.stable=true;q.active=false;q.remaining=0;q.gap=reach;}
}
export function dragonPlacement(a,day,i){
  const q=a.special.reserveDragon;
  if(!q?.active)return null;
  const distance=day.combatReach??30;
  if(q.hp<=0){
    if(q.dead){q.active=false;return null;}
    if(a.hp>0&&a.bonus&&Math.abs(distance-(q.gap??distance))<=30){
      a.bonus=false;q.active=false;q.stable=true;return null;
    }
    if(!q.stable){
      const face=day.rd[i].die(20);
      if(face===20){q.hp=1;q.saves=0;q.failures=0;}
      else if(face>=10)q.stable=(q.saves=(q.saves??0)+1)>=3;
      else q.dead=(q.failures=(q.failures??0)+(face===1?2:1))>=3;
    }
    if(!q.hp){if(--q.remaining<=0){q.active=false;if(!q.dead)q.stable=true;}return null;}
  }
  if(q.placed){q.gap=Math.max(5,distance-30);q.placed=false;}
  q.gap=Math.max(5,(q.gap??distance)-60);
  if(Math.abs(distance-q.gap)>100){q.active=false;return null;}
  q.reaction=true;q.dodge=true;
  if(day.pets&&!day.pets.some(p=>p.kind==='retained'&&p.owner===i)){
    q.owner=i;q.kind='retained';q.present=true;day.pets.push(q);
  }
  return q;
}
export function reserveSwings(a,q,foes,marked,handlers,d,command,day){
  if(!q?.active)return 0;
  let lost=0;
  if(command&&q.gap<=5){
    q.dodge=false;
    const disabled=sting(a,day,foes,handlers,d,q.gap);if(disabled!==null)return disabled;
    for(let j=0;j<2;j++){
      const e=foes.find(livingTarget);if(!e)break;
      const hit=handlers.attack(d,a.p.pb+2,e.m.ac,Number(e===marked));
      if(hit){const hp=e.hp;handlers.damage(e,d.sum(hit,4)+2,'piercing');lost+=hp-e.hp;}
    }
  }
  return lost;
}
export function recoverReserve(a,long,previous){
  const q=previous.reserveDragon;if(!q)return;
  a.special.reserveDragon=q;q.active=false;q.remaining=0;
  if(q.dead)return;
  if(long){
    if(q.hp>0)q.hp=q.maxHP;
    else if(q.stable)q.hp=Math.floor(q.maxHP/2);
  }else{
    const left=Math.max(0,5*a.p.level-(a.special.soulSpent??0));
    const used=Math.min(q.maxHP-q.hp,left);
    a.special.soulSpent=(a.special.soulSpent??0)+used;q.hp+=used;
  }
  if(q.hp>0){q.stable=false;q.saves=0;q.failures=0;}
}
