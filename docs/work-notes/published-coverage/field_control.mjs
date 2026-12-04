/* The opponent must use its action at the far side of the exit. A loss of
   at least five feet therefore matters; a stationary operator needs denial
   of its action. Selection uses the visible state before any dice are rolled. */
import {sourceData} from './parity_pool.mjs';

function weapons(p){
  const printed=p.publication?.weapon;
  if(printed?.length)return printed;
  const str=p.stat[0],dex=p.stat[1],pb=p.pb;
  // The original fixed sheets name the archer's longbow, the paladin's
  // warhammer and the barbarian's javelin. Ordinary use of a weapon with
  // no selected mastery does not confer its printed mastery property.
  if(p.cls==='Fighter'||p.cls==='Ranger'){
    return [{name:'Longbow',range:150,mastery:'Slow',hit:dex+pb+2*Number(p.cls==='Fighter'||p.level>=2)}];
  }
  if(p.cls==='Paladin')return [{name:'Warhammer',range:5,hit:str+pb,mastery:'Push'}];
  if(p.cls==='Barbarian')return [{name:'Javelin',range:30,longRange:120,hit:str+pb,mastery:'Slow'}];
  return [];
}

function reachSize(q){
  const actual=q.size??sourceData({m:q}).size??'M';
  return Array.isArray(actual)?actual[0]:actual;
}

export function mobileControl(day,opponent,gap,rollFace,saveEnemy){
  const a=day.party[0],p=a.p,plans=[];
  const size=reachSize(opponent);
  const canHold=['T','S','M','L'].includes(size);
  const addAttack=(w,extraSave=false)=>{
    const long=gap>w.range;
    if((w.longRange??w.range)<gap)return;
    const hit=Math.min(.95,Math.max(.05,(21+w.hit-opponent.ac)/20));
    const chance=long?hit*hit:hit;
    plans.push({chance:chance*(extraSave?opponent.dexFail:1),count:w.count??p.atts,run(){
      const d=rollFace(a,day.r,long?-1:0);
      return (d===20||d!==1&&d+w.hit>=opponent.ac)&&(!extraSave||!saveEnemy(day,opponent.dex,opponent.dc,{urgent:true,distance:gap,turnOwner:0}));
    }});
  };
  for(const w of weapons(p)){
    if(w.mastery==='Slow'||w.mastery==='Push'&&canHold)addAttack(w);
  }
  if(gap<=5&&canHold){
    const dc=8+p.pb+(p.cls==='Monk'?Math.max(p.stat[0],p.stat[1]):p.stat[0]);
    const resist=Math.max(opponent.str,opponent.dex);
    plans.push({chance:Math.min(1,Math.max(0,(dc-resist-1)/20)),
      run:()=>!saveEnemy(day,resist,dc,{urgent:true,distance:gap,turnOwner:0})});
  }
  if(p.cls==='Rogue'&&p.level>=5&&canHold&&gap<=80){
    // No adjacent ally on this solo duty. Steady Aim grants the required
    // advantage only on a turn in which the rogue stayed in place.
    if(a.bonus&&!a.fieldControlMoved){
      const chance=Math.min(.95,Math.max(.05,(21+p.pb+p.stat[1]-opponent.ac)/20));
      plans.push({chance:(1-(1-chance)**2)*opponent.dexFail,count:1,run(){
        a.bonus=false;
        const r=rollFace(a,day.r,1);
        return (r===20||r!==1&&r+p.pb+p.stat[1]>=opponent.ac)&&!saveEnemy(day,opponent.dex,opponent.dc,{urgent:true,distance:gap,turnOwner:0});
      }});
    }
  }
  if(p.cls==='Warlock'&&p.level>=2&&gap<=120&&canHold){
    // This is the fixed Repelling Blast build also used in the independent
    // control panel. Each natural hit moves the same target ten feet.
    addAttack({range:120,hit:p.pb+p.prime,count:1+[5,11,17].filter(l=>l<=p.level).length});
  }
  const flags=p.flags.stop??[];
  const effect=(name)=>flags.some(s=>s.startsWith('ground/'+name));
  const save=(stat,dc)=>!saveEnemy(day,stat,dc,{urgent:true,distance:gap,turnOwner:0});
  const rollHit=(bonus)=>{const face=rollFace(a,day.r);return face===20||face!==1&&face+bonus>=opponent.ac;};
  const hitMod=p.pb+Math.max(p.stat[0],p.stat[1]),hitChance=Math.min(.95,Math.max(.05,(21+hitMod-opponent.ac)/20));
  const fails=(stat,dc)=>Math.min(1,Math.max(0,(dc-stat-1)/20));
  if(p.short==='Graviturgy'&&effect('safe')&&gap<=30&&!a.used.has('fieldHorizon')&&!a.con){
    plans.push({chance:1,count:1,run(){a.used.add('fieldHorizon');a.con='Event Horizon';return true;}});
  }
  if(p.short==='Swarmkeeper'&&effect('hit-save')&&gap<=150){
    plans.push({chance:hitChance*fails(opponent.str,p.dc),count:1,run:()=>rollHit(hitMod)&&save(opponent.str,p.dc)});
  }
  if(p.short==='Ancients'&&effect('save')&&gap<=15&&a.channel){
    plans.push({chance:fails(opponent.str,p.dc),count:1,run(){a.channel--;return save(opponent.str,p.dc);}});
  }
  if(p.short==='Cavalier'&&effect('push')&&gap<=5&&a.react){
    plans.push({chance:hitChance,count:1,run(){a.react=false;return rollHit(hitMod);}});
  }
  if(p.short==='World Tree'&&effect('slow')&&gap<=15&&canHold){
    addAttack({range:15,hit:p.pb+p.stat[0],count:p.atts});
  }
  if(p.short==='Spiritual Guardian'&&effect('slow')&&gap<=30&&(a.rageOn||a.bonus&&a.rages)){
    plans.push({chance:hitChance,count:p.atts,run(){
      if(!a.rageOn){a.bonus=false;a.rages--;a.rageOn=true;}
      return rollHit(hitMod);
    }});
  }
  if(p.short==='Fathomless'&&effect('slow')&&gap<=60&&a.bonus){
    plans.push({chance:Math.min(.95,Math.max(.05,(21+p.pb+p.prime-opponent.ac)/20)),count:1,
      run(){a.bonus=false;a.special.fieldTentacle=true;return rollHit(p.pb+p.prime);}});
  }
  if(p.short==='Psi Warrior'&&effect('hit-save')&&gap<=30&&a.psi>0){
    const dc=8+p.pb+p.stat[3];
    plans.push({chance:hitChance*fails(opponent.str,dc),count:1,run(){
      if(!rollHit(hitMod))return false;
      a.psi--;return save(opponent.str,dc);
    }});
  }
  if(p.short==='Battle Master'&&effect('hit-save')&&a.maneuver>0&&canHold&&gap<=150){
    plans.push({chance:hitChance*fails(opponent.str,opponent.dc),count:1,run(){
      if(!rollHit(hitMod))return false;
      a.maneuver--;return save(opponent.str,opponent.dc);
    }});
  }
  if(p.short==='Elements'&&effect('hit-save')&&gap<=15&&a.focus){
    plans.push({chance:hitChance*fails(opponent.str,p.dc),count:1,run(){
      if(!a.special.fieldElements){a.focus--;a.special.fieldElements=true;}
      return rollHit(hitMod)&&save(opponent.str,p.dc);
    }});
  }
  if(p.short==='Open Hand'&&effect('hit-save')&&gap<=5&&a.focus&&a.bonus){
    plans.push({chance:hitChance*fails(opponent.dex,p.dc),count:1,run(){
      a.focus--;a.bonus=false;return rollHit(hitMod)&&save(opponent.dex,p.dc);
    }});
  }
  if(p.short==='Giant'&&effect('save')&&gap<=10&&(['T','S','M'].includes(size)||p.level>=14&&size==='L')&&a.bonus&&a.rageOn){
    plans.push({chance:fails(opponent.str,opponent.dc),count:1,run(){a.bonus=false;return save(opponent.str,opponent.dc);}});
  }
  if(p.short==='World Tree'&&effect('save')&&gap<=30&&a.react&&(a.rageOn||a.bonus&&a.rages)){
    plans.push({chance:fails(opponent.str,opponent.dc),count:1,run(){
      if(!a.rageOn){a.rages--;a.bonus=false;a.rageOn=true;}
      a.react=false;return save(opponent.str,opponent.dc);
    }});
  }
  if(p.short==='Noble Genies'&&effect('push')&&gap<=5&&a.channel&&a.bonus&&a.can('Divine Smite')){
    plans.push({chance:hitChance,count:1,run(){
      if(!rollHit(hitMod))return false;
      const toll=a.can('Divine Smite');if(!toll)return false;
      a.pay('Divine Smite',toll);a.channel--;a.bonus=false;return true;
    }});
  }
  if(p.short==='Sea'&&effect('save')&&gap<=(p.level>=6?10:5)&&a.bonus&&(a.special.fieldSpray||a.wild)&&canHold){
    const con=opponent.con??opponent.str;
    plans.push({chance:fails(con,p.dc),count:1,run(){a.bonus=false;if(!a.special.fieldSpray){a.wild--;a.special.fieldSpray=true;}return save(con,p.dc);}});
  }
  if(!plans.length)return false;
  const success=plan=>1-(1-plan.chance)**Math.max(1,plan.count??p.atts);
  const best=plans.reduce((x,y)=>success(y)>success(x)?y:x);
  for(let i=0;i<Math.max(1,best.count??p.atts);i++)if(best.run())return true;
  return false;
}
