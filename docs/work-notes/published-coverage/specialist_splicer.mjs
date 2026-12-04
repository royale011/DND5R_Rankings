/* One long-rest choice on one actual body. The controller's Bonus Action, the
   companion's movement and action, and each body's rest-bound uses stay separate. */
import {left,spend} from './parity_pool.mjs';
import {printed} from './specialist_facts.mjs';
const upgrades={'作战':['Sirenshriek',15,3,8,'psychic',3],'侦察':['Phosphoburst',10,2,10,'radiant',2],
  '支援':['Poison Web',20,2,4,'poison',1]};
export const enrolled=a=>a?.p?.cls==='Tamer'&&a.p.publication?.form==='Splicer'&&a.p.level>=7;
const live=e=>e?.hp>0&&!e.sealed&&!e.barrier&&e.m.type!=='object';
const cap=a=>1+Number(a.p.level>=18);
const charge=(a,m)=>'sr/Splicer/'+m.name;
const part=(day,i,name,n=1)=>globalThis.specialistEvent?.(day,'Splicer',i,name,n);
const fail=(mod,dc)=>Math.min(1,Math.max(0,(dc-1-mod)/20));
const ground=(day,e)=>!day.specialistSite?.air&&!e.airborne&&!e.m.airborne&&!printed(e).flightOnly;
function xy(e,foes,day){
  if(Number.isFinite(e.windowX))return [e.windowX,e.windowY??0];
  if(Number.isFinite(e.x))return [e.x,e.y||0];
  if(e.board&&Number.isFinite(e.board.x))return [e.board.x,0];
  const ix=foes.indexOf(e),site=day.specialistSite;
  if(ix===0||Number.isFinite(site?.spacing))return [site?.reach??day.combatReach??30,ix*(site?.spacing||0)];
  return null;
}
function member(day,i,foes){
  const f=foes[0],site=day.specialistSite;
  const x=day.specialistPositions?.[i]??f?.board?.pos?.[i]??site?.allyX?.[i];
  if(Number.isFinite(x))return [x,0];
  return null;
}
function hitArea(xy,center,range,web){
  if(!xy||!center)return false;
  const [dx,dy]=[xy[0]-center[0],xy[1]-center[1]];
  return web?dx>=0&&dx<=range&&Math.abs(dy)<=10:Math.hypot(dx,dy)<=range;
}
export function choose(day,i,foes,m,depth,attack){
  const a=day.party[i];if(!enrolled(a)||!a.special.summoned||a.special.petHP<=0||!left(a,charge(a,m),cap(a)))return null;
  const card=upgrades[a.p.mode],target=foes.find(live);
  if(!card||!target||depth>card[1])return null;
  const [name,range,n,die,type,attr]=card,web=name==='Poison Web';
  const origin=xy(target,foes,day);
  const center=origin&&[origin[0]-depth,origin[1]];
  const group=foes.filter(e=>live(e)&&(!web||ground(day,e))&&(e===target||hitArea(xy(e,foes,day),center,range,web)));
  if(!group.length)return null;
  const friends=(day.battleIds??[i]).filter(j=>day.party[j]?.hp>0&&!day.party[j].away&&hitArea(member(day,j,foes),center,range,web));
  // A caster can refrain from setting a damaging ground effect across allies'
  // routes. The two spherical bursts still pay every actual friendly save.
  if(web&&friends.length)return null;
  if(day.pets?.some(p=>p.owner!==i&&p.hp>0&&p.present!==false&&Math.abs((p.gap??Infinity)-depth)<=range))return null;
  const mean=n*(die+1)/2;
  const damage=group.reduce((total,e)=>{
    const chance=fail(e.m.save[attr],a.p.dc),mult=e.m.immune.includes(type)?0:e.m.resist.includes(type)?.5:1;
    const condition=web&&!e.m.condition?.includes('restrained')&&!e.specialistWeb?Math.min(4,e.m.swings||1):0;
    return total+Math.min(e.hp,mean*(web?chance:.5+.5*chance)*mult)+condition;
  },0);
  const hazard=friends.reduce((total,j)=>total+Math.min(day.party[j].hp,mean*(.5+.5*fail(day.party[j].p.save[attr],a.p.dc))),0);
  const ordinary=attack.range>=depth?Math.min(target.hp,(attack.n*(attack.die+1)/2+attack.flat)*m.attacks*
     Math.max(.05,Math.min(.95,(21+m.hit-target.m.ac)/20))):0;
  if(damage-hazard<=ordinary+(a.policy===2?2.5:.5))return null;
  return {card,group,friends,center};
}
export function use(day,i,m,proposal,h){
  const a=day.party[i];if(!proposal||!spend(a,charge(a,m),cap(a)))return null;
  const {card,group,friends,center}=proposal,[name,range,n,die,type,attr]=card,dc=a.p.dc;
  part(day,i,name);if(day.recordArea&&group.length>=2)day.areaAttempted=true;
  if(name==='Poison Web'){
    for(const e of group)e.specialistZone={a,i,center,range,remaining:10};
    return 0;
  }
  const packet=day.rd[i].sum(n,die);let actual=0;
  for(const e of group){
    const save=h.save(e,dc,attr,false,i,{hard:name==='Sirenshriek'&&!!e.concentrating,expected:packet});
    const before=e.hp;h.damage(e,save?Math.floor(packet/2):packet,type);actual+=before-e.hp;
    if(!save&&name==='Phosphoburst'&&!e.m.condition?.includes('blinded'))e.specialistBlind=true;
    if(!save&&name==='Sirenshriek'&&e.concentrating){e.concentrating=false;e.specialistConcentrationBroken=true;}
  }
  for(const j of friends){
    const patient=day.party[j],ok=h.partySave(j,dc,attr);
    patient.hit(ok?Math.floor(packet/2):packet,day.rd[j]);
    if(!ok&&name==='Sirenshriek'){patient.con='';delete patient.special.secondCon;}
    if(!ok&&name==='Phosphoburst')patient.special.splicerBlindUntil=(patient.special.ownerTurns??0)+1;
    part(day,i,'friendly sphere save');
  }
  return actual;
}
export function webStart(day,e,h){
  const z=e.specialistZone;if(!z||!live(e))return false;
  if(z.remaining--<=0){delete e.specialistZone;delete e.specialistWeb;return false;}
  const at=xy(e,day.specialistSite?.foes??[e],day);
  if(!e.specialistWeb&&(!ground(day,e)||!hitArea(at,z.center,z.range,true)||e.m.condition?.includes('restrained')))return false;
  if(!e.specialistWeb){
    if(h.save(e,z.a.p.dc,1,false,z.i,{hard:!!day.specialistSite?.pursuit}))return false;
    e.specialistWeb=true;part(day,z.i,'web restrained');
  }
  const deal=()=>h.bodyDamage(e,day.rd[z.i].sum(2,4),'poison');
  if(day.withSpecialistCredit)day.withSpecialistCredit(z.i,true,deal);else deal();
  if(e.hp<=0||e.stopped||e.stingSleep||e.sealed)return false;
  // Only the creature's own real main action can attempt this Strength check.
  if(!day.specialistSite?.pursuit&&!e.m.meleeOnly&&(day.specialistSite?.reach??30)<=30)return false;
  const bonus=e.m.strMod??printed(e).strMod??(Number.isFinite(e.m.str)?Math.floor((e.m.str-10)/2):null);
  if(bonus===null)return false;
  if(h.check(e,bonus,z.a.p.dc)){delete e.specialistWeb;delete e.specialistZone;}
  part(day,z.i,'enemy action spent on web');return true;
}
export const badAttack=e=>Boolean(e?.specialistWeb||e?.specialistBlind);
export function endBlind(e){if(e?.specialistBlind)delete e.specialistBlind;}
export function fieldDisrupt(day,q,dist,c,save){
  const a=day.party[0],m=a.p.publication?.chassis.pet;
  if(!enrolled(a)||!m||!a.bonus||a.special.petHP<=0||a.p.mode!=='作战')return null;
  // This field branch targets the actual concentrating operator. The courier,
  // electrical machine and Imprisonment passphrase are different objectives.
  if(!c||!a.special.summoned&&a.policy===2)return null;
  const speed={Dryad:30,Pseudodragon:60}[m.name]??30;
  const main=!a.special.summoned;
  const gap=Math.max(5,dist-speed-(main?30+a.p.speed:0));
  if(gap>15||!left(a,charge(a,m),cap(a)))return null;
  if(!a.special.summoned){a.special.summoned=true;a.special.placedPet=true;}
  a.bonus=false;spend(a,charge(a,m),cap(a));part(day,0,'field: Sirenshriek');
  if(!save(day,q.int??[0,1,2,4][day.t-1],a.p.dc,{urgent:true}))return {success:true,main};
  const rolled=Math.floor(day.rd[0].sum(3,8)/2);
  return {success:!save(day,q.con??[2,4,6,8][day.t-1],Math.max(10,Math.floor(rolled/2)),{urgent:true}),main};
}
export function fieldGround(day,q,dist,c,save){
  const a=day.party[0],m=a.p.publication?.chassis.pet;
  if(!enrolled(a)||c||!m||!a.bonus||a.special.petHP<=0||a.p.mode!=='支援'||q.airborne||q.condition?.includes('restrained'))return null;
  if(!a.special.summoned&&a.policy===2)return null;
  const main=!a.special.summoned,speed=30,prior=a.special.splicerFieldDepth??dist;
  const depth=Math.max(5,prior-speed-(main?30+a.p.speed:0));a.special.splicerFieldDepth=depth;
  if(!left(a,charge(a,m),cap(a)))return null;
  if(main)a.special.summoned=true;
  if(depth>20)return main?{main:true,success:false}:null;
  a.bonus=false;spend(a,charge(a,m),cap(a));part(day,0,'field: Poison Web');
  // The runner touches the ground of the exit on its own turn. Even a
  // successful escape costs its main action for that timed exit duty.
  return {main,success:!save(day,q.dex??[1,3,5,7][day.t-1],a.p.dc,{urgent:true})};
}
