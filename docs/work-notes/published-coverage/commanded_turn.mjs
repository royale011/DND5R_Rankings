/* A commanded Tamer/Lorehold body acts immediately after its owner. Beast Conclave keeps its own initiative. */
const defaultRange={'Vine Lash':10,'Needle Sword':5,'Faerie Dust':60,'Spirit Strike':5,'Bite':5};
// Fastest ordinary movement on the four selected XMM bodies. A flying speed is not always 60 feet.
const speeds={Dryad:30,Sprite:40,Pixie:30,Pseudodragon:60,'Ancient Companion':30};
import {companionSurge,dragonPlacement,recoverReserve,reserveSwings,sting} from './tamer_commands.mjs';
export function finishCommandedTurn(day,i,foes,handlers){
  const a=day.party[i],ch=a.p.publication?.chassis,m=ch?.pet;
  if(!m||a.dead||a.away)return 0;
  const s=a.special,main=s.petMain;s.petMain=false;
  const second=dragonPlacement(a,day,i);
  if(!s.summoned&&!second)return 0;
  if(s.summoned&&s.petHP<=0&&!ch.ancient&&!s.petDead){
    const position=day.pets?.find(p=>p.kind==='tamer'&&p.owner===i);
    if(a.hp>0&&a.bonus&&Math.abs((day.combatReach??30)-(position?.gap??30))<=30){
      a.bonus=false;s.summoned=false;s.petStable=true;
    }else if(!s.petStable){
      const face=day.rd[i].die(20);
      if(face===20){s.petHP=1;s.petFailures=0;s.petSaves=0;}
      else if(face>=10)s.petStable=(s.petSaves=(s.petSaves??0)+1)>=3;
      else s.petDead=(s.petFailures=(s.petFailures??0)+(face===1?2:1))>=3;
    }
  }
  const primary=s.summoned&&s.petHP>0;
  if(!primary&&!second)return 0;
  a.special.petTurn=(a.special.petTurn??0)+1;
  const target=foes.find(e=>e.hp>0&&!e.barrier&&!e.sealed&&e.m.type!=='object');if(!target)return 0;
  const posture=day.pets?.find(p=>p.kind==='tamer'&&p.owner===i);
  const speed=speeds[m.name]??30;
  if(posture){posture.dodge=true;posture.reaction=true;}
  const previous=posture?.gap??day.combatReach??30;
  const gap=Math.max(5,previous-speed-(a.special.placedPet?30:0));if(posture)posture.gap=gap;
  s.petDistance=Math.abs((day.combatReach??30)-gap);
  a.special.placedPet=false;
  let n=m.dice,die=m.die,flat=m.flat,type=m.type||'piercing',range=defaultRange[m.action]||5,edge=0;
  if(m.name==='Dryad'){type='slashing';if(gap>10){n=1;die=6;flat=4;range=60;type='piercing';}}
  const useBow=m.name==='Sprite'&&gap>5;
  if(useBow){n=0;die=1;flat=1;range=160;edge=gap>40?-1:0;}
  if(m.name==='Pixie')type='radiant';
  const independent=a.hp<=0; // Both printed bodies may choose an action when their owner is incapacitated.
  const canReach=primary&&gap<=range,secondReaches=second&&second.gap<=5;
  const command=!!(canReach||secondReaches)&&(independent||main||a.bonus);
  if(command&&!independent&&!main)a.bonus=false;
  if(posture&&canReach&&command)posture.dodge=false;
  let attacks=canReach&&command?(m.name==='Pseudodragon'&&a.p.level>=5&&m.action==='Bite'?2:m.attacks):0;
  const marked=second&&primary?target:null,urgent=handlers.urgent??a.special.petUrgent??false;
  // With Combo, choose one of the two real bodies. Once the dragon has expended
  // its own surge the dryad can claim its remaining use on a later command.
  const reserveUsed=s.pubUsed?.['sr/companionSurge/Pseudodragon']??0;
  const primaryUsed=s.pubUsed?.['sr/companionSurge/'+m.name]??0;
  if(attacks&&(!secondReaches||reserveUsed>primaryUsed)&&companionSurge(a,m.name,command&&!independent,urgent,foes))attacks*=2;
  let done=0;const d=day.rd[i];
  if(attacks&&m.name==='Pseudodragon'){
    const disabled=sting(a,day,foes,handlers,d,gap);
    if(disabled!==null){done+=disabled;attacks=0;}
  }
  for(let j=0;j<attacks;j++){
    const victim=foes.find(e=>e.hp>0&&!e.barrier&&!e.sealed&&e.m.type!=='object');if(!victim)break;
    const h=handlers.attack(d,m.hit,victim.m.ac,edge+Number(victim===marked));if(!h)continue;
    const before=victim.hp;handlers.damage(victim,d.sum(h*n,die)+flat,type);done+=before-victim.hp;
    if(m.name==='Pixie'&&!victim.m.condition?.includes('poisoned')){
      victim.pixiePoison=a;victim.pixieUntil=a.special.petTurn+1;
    }else if(useBow&&!victim.m.condition?.includes('charmed')){
      victim.spriteCharm=a;victim.spriteUntil=a.special.petTurn+1;
    }
  }
  if(second){
    done+=reserveSwings(a,second,foes,marked,handlers,d,command,day);
    if(secondReaches&&companionSurge(a,second.name,command&&!independent,urgent,foes))done+=reserveSwings(a,second,foes,marked,handlers,d,command,day);
    if(--second.remaining<=0)second.active=false;
  }
  if(done)day.assigned(i,'combat');
  return done;
}

export function restCompanion(a,long,old=a.special){
  const ch=a.p.publication?.chassis,m=ch?.pet;if(!m)return;
  const s=a.special;
  if(ch.ancient){
    if(ch.transportStatue||a.publicSite?.statue){s.petHP=m.hp;s.summoned=true;}
    else {s.petHP=old.petHP;s.summoned=!!old.summoned&&old.petHP>0;}
    return;
  }
  s.petDead=!!old.petDead;s.petStable=!!old.petStable;s.petSaves=old.petSaves??0;s.petFailures=old.petFailures??0;
  s.summoned=!!old.summoned;s.petHP=old.petHP;
  if(!s.petDead&&long){
    if(s.petHP>0)s.petHP=m.hp;
    else if(s.petStable)s.petHP=Math.floor(m.hp/2);
    s.soulSpent=0;
  }else if(!s.petDead){
    const use=Math.max(0,Math.min(m.hp-s.petHP,5*a.p.level-(s.soulSpent??0)));
    s.petHP+=use;s.soulSpent=(s.soulSpent??0)+use;
  }
  if(s.petHP>0){s.petStable=false;s.petSaves=0;s.petFailures=0;}
  recoverReserve(a,long,old);
}
