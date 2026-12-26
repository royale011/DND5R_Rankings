// Bounded sensitivity, not a map ruling. At an existing rest decision
// the fixture guarantees 600 uninterrupted seconds, not an hour. The present
// four remain within 30 feet for the entire interval. No other supplies appear.
import {PRAYER,PRAYER_SECONDS,TURN,prayerBenefit,incapacitated} from './preparation_services.mjs';

export function shortWindow(day,option,permitted,{Dice,healAmount}) {
  if(!['ten','noCast','wait','cost','hurt'].includes(permitted))throw Error('unknown break');
  if(permitted==='noCast' || day.battleIds || day.condition==='rush' && option!=='safe')return false;
  const here=day.party.filter(a=>!a.dead&&!a.away);
  if(here.length!==4 || here.some(a=>!['Guard','Guide','Ref','Bard'].includes(a.p.cls)))return false;
  const one=here.find(a=>a.p.trackBard && !incapacitated(a) && !a.con &&
    a.prepared.has(PRAYER) && !a.special.silenced && a.slots[1]>0);
  if(!one)return false;
  const targets=here.filter(a=>!a.special.prayerReceived);
  const need=targets.some(a=>a.hp<a.p.hp*.75 ||
      (a.p.cls==='Bard' && a.p.level>=5 && a.inspire<Math.max(1,a.p.stat[5])));
  if(!need || (permitted==='hurt'&&!targets.some(a=>a.hp<a.p.hp*.75)))return false;
  // The interval begins outside battle. A prior combat turn's slot flag
  // cannot grant or preclude payment on the last turn of a ten-minute cast.
  one.round();
  const pay=one.can(PRAYER);
  if(!pay || pay[0]!=='slot'||pay[1]!==2)return false;
  one.con=PRAYER;
  const count=(k,n=1)=>day.w.sceneCount?.('respite/'+k,n);
  if(option!=='safe' && day.w.costlyWait)day.alarm++;
  for(let i=0;i<PRAYER_SECONDS/TURN;i++) {
    if(i)one.round();
    if(incapacitated(one)||one.con!==PRAYER)throw Error('broken safe-window contract');
    day.tick(true);
  }
  day.hours+=PRAYER_SECONDS/3600;
  // 'wait' and 'cost' are accounting controls, never candidate actions.
  // Consume the same observation opportunity to prevent an extra attempt.
  if(permitted==='wait'){
    one.con='';
    targets.forEach(a=>{a.special.prayerReceived=true;});
    count('waits');
    return false;
  }
  if(one.con!==PRAYER||!one.pay(PRAYER,pay))throw Error('unpaid recovery');
  one.con='';
  count('casts');count('magicActions',PRAYER_SECONDS/TURN);
  if(permitted==='cost'){
    targets.forEach(a=>{a.special.prayerReceived=true;});
    return false;
  }
  for(const a of targets){
    if(a.dead||a.away||a.special.prayerReceived)throw Error('changed recipient');
    const i=day.party.indexOf(a);
    // Extra rolls never advance the monster's or a teammate's stream.
    const rng=new Dice(day.envSeed ^ Math.imul(i+1,357113) ^ Math.imul(day.sccDawns??0,982337));
    const hp=a.hp, hd=a.hd, inspiration=a.inspire;
    if(a.p.cls==='Bard'){
      prayerBenefit(a,pay[1],rng,healAmount);
    }else{
      healAmount(a,rng.die(8)+rng.die(8));
      if(a.hp<a.p.hp&&a.hd>0){
        a.hd--;
        healAmount(a,Math.max(1,rng.die(a.p.hitDieFaces||(a.p.cls==='Guard'?10:8))+a.p.stat[2]));
      }
    }
    // 'special' is freshly initialized only by the actor's completed long rest.
    a.special.prayerReceived=true;
    count('recipients');count('regained',a.hp-hp);count('spentDice',hd-a.hd);
    count('inspiration',a.inspire-inspiration);
  }
  // This is not the completion of an ordinary Short Rest. No free
  // re-preparation, loot transfer, slot reset or rest event for other triggers.
  return false;
}
