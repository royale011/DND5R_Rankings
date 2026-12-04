import {plan,body,alive,spent,left,spend,recover,ledger,feature,ownerTurns,turn,rollDamage,
        note,size,resist,caster,gap,perish} from './parity_pool.mjs';
const pug=a=>plan(a)?.family==='pugilist';
const faces=a=>body(a).fists?.[1]||8;
const mox=a=>body(a).moxie||0;
const school=(a,n)=>pug(a)&&a.p.level>=3&&a.p.publication.form===n;
const up=(a,label)=>Number(feature(a)[label]??-1)>ownerTurns(a);
export function onInitiative(a){
 if(!pug(a)||a.p.level<15||a.used.has('parity/pugnacious')||!a.exhaust&&!a.used.has('parity/digDeep')&&!a.used.has('parity/downButNotOut')&&!a.used.has('parity/shakeItOff'))return;
 a.exhaust=Math.max(0,(a.exhaust||0)-1);a.used.add('parity/pugnacious');
 for(const k of ['digDeep','downButNotOut','shakeItOff'])a.used.delete('parity/'+k);
 note(a,'Pugnacious');
}
export function effectiveExhaust(a){return pug(a)&&a.exhaust<6&&(up(a,'deepUntil')||up(a,'deeperUntil'))?0:a.exhaust||0;}
export function onRest(a,long){
 if(!pug(a))return;
 if(!long){delete feature(a).bloodiedReaction;a.used.delete('parity/bloodiedReaction');a.used.delete('parity/swaggerFailed');
   if(a.p.level>=20&&a.hp>0)a.hp=Math.min(a.p.hp,a.hp+2*a.p.level);}
}
export function prepare(a,foes,ctx={}){
 if(!pug(a)||!alive(a)||!a.bonus||a.p.level<4)return false;
 const st=feature(a),n=a.p.level,m=foes.find(z=>z.hp>0)?.m;
 if(!m||up(a,'deepUntil')||up(a,'deeperUntil'))return false;
 const exposed=ctx.rounds>1||a.hp<a.p.hp*.65||ctx.urgent&&m.cr>=n*.65;
 if(!exposed)return false;
 if(n>=13&&left(a,'lr/digDeeper',n>=20?2:1)&&
      (ctx.urgent||a.hp<a.p.hp*.6||a.policy===1)&&spend(a,'lr/digDeeper',n>=20?2:1)){
   a.bonus=false;st.deeperUntil=ownerTurns(a)+10;note(a,'Dig Deeper');return true;
 }
 if(a.used.has('parity/digDeep'))return false;
 a.used.add('parity/digDeep');a.bonus=false;st.deepUntil=ownerTurns(a)+100;note(a,'Dig Deep');return true;
}
export function incoming(a,type,amount){
 if(!pug(a)||amount<=0)return amount;
 if(up(a,'spiritUntil')&&type!=='force'||(up(a,'deepUntil')||up(a,'deeperUntil'))&&['mundane','slashing','bludgeoning','piercing'].includes(type))
    return Math.floor(amount/2);
 return amount;
}
export function injured(a,oldHP,amount){
 if(!pug(a)||amount<=0||a.dead||oldHP<=0)return;
 const st=feature(a),lv=a.p.level;
 if(a.hp<=0&&lv>=18&&!a.used.has('parity/fightingSpirit')){
   a.used.add('parity/fightingSpirit');a.hp=1;a.temp=Math.max(a.temp,Math.floor(a.p.hp/2));
   recover(a,'moxie');st.spiritUntil=ownerTurns(a)+10;note(a,'Fighting Spirit');return;
 }
 if(lv<2||!alive(a)||!a.react||a.used.has('parity/bloodiedReaction'))return;
 const bloodied=a.hp<=a.p.hp/2;
 if(!bloodied&&spent(a,'moxie')<Math.max(2,Math.ceil(mox(a)/2)))return;
 a.react=false;a.used.add('parity/bloodiedReaction');recover(a,'moxie');
 if(school(a,'Street Saint')&&lv>=6&&spent(a,'lr/saintHands')&&!a.used.has('parity/ravaged')){
   a.used.add('parity/ravaged');recover(a,'lr/saintHands');note(a,'Ravaged But Resolute');
 }
 if(bloodied){
   a.temp=Math.max(a.temp,4*lv);
   if(lv>=7&&!a.used.has('parity/downButNotOut')){a.used.add('parity/downButNotOut');st.downUntil=ownerTurns(a)+10;}
 }
 note(a,'Bloodied But Unbowed');
}
export function shake(a,conditions){
 if(!pug(a)||a.p.level<10)return null;
 const type=['paralyzed','stunned','restrained','blinded','frightened','charmed','poisoned','deafened','exhaustion'].find(n=>conditions.includes(n));
 if(!type)return null;
 if(a.used.has('parity/shakeItOff')){
   if(!['paralyzed','stunned'].includes(type)||a.exhaust>=4)return null;
   a.exhaust=(a.exhaust||0)+1;
 }
 a.used.add('parity/shakeItOff');
 if(type==='exhaustion')a.exhaust=Math.max(0,a.exhaust-1);
 note(a,'Shake It Off');return type;
}
export function attackStart(a,w,options={}){
 if(!pug(a)||!w||!(w.unarmed||w.pugilistWeapon)||a.p.level<5||!left(a,'moxie',mox(a)))return false;
 // Commit before rolling. Reserve the last point on a low-accuracy nonurgent
 // attack when the same turn still needs it for One-Two Punch.
 const chance=Math.max(.05,Math.min(.95,(21+(options.hit??w.hit)-(options.ac??15))/20));
 if(a.policy===2&&left(a,'moxie',mox(a))===1&&a.bonus&&chance<.65&&!options.urgent)return false;
 ledger(a).moxie=spent(a,'moxie')+1;note(a,'Haymaker declared');return true;
}
export function attackOutcome(a,held,hit){
 if(!held)return false;
 if(hit){recover(a,'moxie',1);note(a,'Haymaker hit');return true;}
 a.spent=(a.spent||0)+1;note(a,'Haymaker miss');return false;
}
export function unarmed(a){
 const strength=a.p.stat[0];
 return {name:'Unarmed Strike',hit:a.p.pb+strength,flat:strength,die:faces(a),dice:body(a).fists?.[0]||1,crit:20,edge:0,unarmed:true,range:5,type:'bludgeoning'};
}
export function damageOptions(day,i,e,w,crit,max,d,options={}){
 const a=day.party[i];if(!pug(a)||!w||!(w.unarmed||w.pugilistWeapon))return [];
 const st=feature(a),stamp=turn(day,i),victim=e.m,ty=w.unarmed&&a.p.level>=6&&resist(victim,'force')>=resist(victim,'bludgeoning')?'force':w.type;
 const out=[];
 if(a.p.level>=7&&up(a,'downUntil'))out.push([a.p.stat[2]+(a.exhaust||0),ty]);
 if(w.unarmed&&up(a,'faithUntil'))out.push([rollDamage(d,crit*(['fiend','undead'].includes(victim.type)?2:1),4,max),'radiant']);
 if(up(a,'growthUntil'))out.push([rollDamage(d,crit,4,max),ty]);
 if(school(a,'Street Saint')&&a.p.level>=17&&day.parityActor===i&&st.hallowed!==stamp&&e.hp>=8){
   const rest=left(a,'lr/saintHands',3*a.p.level);
   const n=Math.max(0,Math.min(a.p.level,rest-(a.policy===2?5:0)));
   if(n&&spend(a,'lr/saintHands',3*a.p.level,n)){st.hallowed=stamp;out.push([n*(['fiend','undead'].includes(victim.type)?2:1),'radiant']);}
 }
 if(a.p.level>=9){
   if(st.knockTurn!==stamp){st.knockTurn=stamp;st.knocks=0;}
   if(st.knocks<(up(a,'deeperUntil')?2:1)){
      st.knocks++;
      if(options.endanger){e.parityEndangered=true;note(a,'Endanger');}
      else if(options.provoke){e.parityProvoke={a,until:ownerTurns(a)+1};note(a,'Provoke');}
      else out.push([rollDamage(d,crit,12,max),ty]);
   }
 }
 if(w.itemTrigger==='fiendUndeadRadiant'&&['undead','fiend'].includes(victim.type))out.push([rollDamage(d,crit,12,max),'radiant']);
 if(w.itemTrigger==='casterForce'&&caster(e))out.push([rollDamage(d,crit,6,max),'force']);
 if(w.itemTrigger==='lightningCrit'&&crit>=2)out.push([rollDamage(d,2,6,max),'lightning']);
 if(w.itemTrigger==='necroticCrit'&&crit>=2)out.push([rollDamage(d,2,4,max),'necrotic']);
 if(w.itemTrigger==='hitDieDrain'&&a.hd>0&&a.hp<a.p.hp*.8){
   a.hd--;const pts=rollDamage(d,1,8,max);out.push([pts,'piercing']);a.hp=Math.min(a.p.hp,a.hp+pts);
 }
 return out;
}
export function beforeAttackAction(day,i,near,extra){
 const a=day.party[i];if(extra||!pug(a)||!near||day.parityActor!==i)return;
 const st=feature(a);
 if(school(a,'Hand of Dread')&&!up(a,'dreadUntil')&&spend(a,'sr/dreadHand',1)){
   st.dreadUntil=ownerTurns(a)+10;
   if(a.p.level>=11&&!a.used.has('parity/grotesque')){a.used.add('parity/grotesque');st.growthUntil=st.dreadUntil;}
   note(a,'Dread Hand');
 }
}
export function weaponEdge(a,e,w){
 return school(a,'Sweet Science')&&w?.unarmed&&feature(a).combo===e&&up(a,'comboUntil')?1:0;
}
export function criticalFloor(a,w){return school(a,'Sweet Science')&&w?.unarmed?19:20;}
export function retryMiss(day,i,w){
 const a=day.party[i];if(!pug(a)||!w?.unarmed)return false;
 const st=feature(a),stamp=turn(day,i);
 if(!w?.unarmed||!up(a,'dreadUntil')||st.dreadReroll===stamp)return false;
 st.dreadReroll=stamp;note(a,'Whirlwind of Violence');return true;
}
export function criticalCount(day,i,e,w,hit){
 const a=day.party[i],st=feature(a),stamp=turn(day,i);
 if(!pug(a)||!hit||!w||!(w.unarmed||w.pugilistWeapon))return hit;
 if(school(a,'Piss and Vinegar')&&a.p.level>=17&&e.hp>=8&&st.dirtyStamp!==stamp&&spend(a,'sr/suckerPunch',1)){
   st.dirtyStamp=stamp;note(a,'Sucker Punch');return 3;
 }
 if(hit!==2&&school(a,'Sweet Science')&&a.p.level>=17&&w.unarmed&&a.react&&!spent(a,'sr/uppercut')&&
    (day.parityUrgent||e.hp>25)&&spend(a,'moxie',mox(a))){
   a.react=false;spend(a,'sr/uppercut',1);note(a,'Uppercut');return 2;
 }
 return hit;
}
export function rolledWeapon(a,w,d,n,faces,max){
 if(max)return n*faces;
 const first=d.sum(n,faces);
 return w?.unarmed&&up(a,'dreadUntil')?Math.max(first,d.sum(n,faces)):first;
}
export function afterHit(day,i,e,w,multiple,h){
 const a=day.party[i],st=feature(a),stamp=turn(day,i);
 if(!pug(a)||!w||!(w.unarmed||w.pugilistWeapon)||perish(e))return;
 if(school(a,'Sweet Science')&&w.unarmed){
   if(a.p.level>=6){st.combo=e;st.comboUntil=ownerTurns(a)+1;}
   if(a.p.level>=17&&multiple>=2&&!e.m.condition?.includes('unconscious')&&!h.save(e,8+a.p.pb+a.p.stat[0],2,false,i,{hard:true})){
     e.stingSleep=true;e.paritySleepUntil=(e.parityStarts||0)+10;note(a,'Coldcock');
   }
 }
 if(school(a,'Piss and Vinegar')&&a.p.level>=6&&st.dirtyStamp!==stamp){
   if(day.parityUrgent&&a.p.level>=17&&!spent(a,'sr/rabbitPunch')){
     spend(a,'sr/rabbitPunch',1);st.dirtyStamp=stamp;e.parityRabbit={by:a,until:ownerTurns(a)+1};note(a,'Rabbit Punch');
   }else if(!spent(a,'sr/lowBlow')&&e.hp>8){
     spend(a,'sr/lowBlow',1);st.dirtyStamp=stamp;
     if(!h.save(e,8+a.p.stat[2]+a.p.pb,0,false,i))e.parityLow={by:a,until:ownerTurns(a)+1};
   }
 }
}
export function subclassAction(day,i,foes,near,h,opt){
 const a=day.party[i];if(!pug(a)||!alive(a))return false;
 const st=feature(a),e=foes.find(q=>!perish(q));if(!e)return false;
 if(school(a,'Hand of Dread')&&a.p.level>=17&&gap(day,i,e,near)<=(up(a,'growthUntil')?10:5)&&
    !a.used.has('parity/fountain')&&e.m.type!=='object'&&opt.urgent&&resist(e.m,'piercing')>0&&e.hp>40&&spend(a,'moxie',mox(a),6)){
   a.used.add('parity/fountain');const dc=8+a.p.pb+a.p.stat[0];h.damage(e,h.save(e,dc,1,true,i,{expected:75})?50:100,'piercing');
   if(e.hp<=0)for(const f of foes)if(f.hp>0&&gap(day,i,f,near)<=30&&!f.m.condition?.includes('frightened')&&!h.save(f,dc,4,true,i)){
      f.parityFountainFear={by:a,until:(f.parityStarts||0)+10,dc};
   }
   note(a,'Fountain of Viscera');return true;
 }
 if(school(a,'Street Saint')&&a.bonus&&near&&!spent(a,'sr/saintChannel')&&
    (day.parityRounds>1||e.hp>40)&&spend(a,'sr/saintChannel',1)){
   a.bonus=false;st.faithUntil=ownerTurns(a)+10;note(a,'Fists of Faith');
 }
 if(school(a,'Piss and Vinegar')&&a.bonus&&!near&&gap(day,i,e,false)<=60&&e.sight!==false){
   a.bonus=false;const dc=8+a.p.stat[2]+a.p.pb;
   if(!h.save(e,dc,4,false,i)){h.damage(e,day.rd[i].sum(body(a).fists[0],faces(a))+a.p.stat[2],'psychic');e.parityProvoke={a,until:ownerTurns(a)+1};}
   note(a,'Salty Salute');
 }
 return false;
}
export function counter(day,i,e,amount,h){
 const a=day.party[i];if(!school(a,'Sweet Science')||!a.react||!alive(a)||!e||gap(day,i,e,false)>5||amount<=0||!spend(a,'moxie',mox(a)))return amount;
 a.react=false;const remain=Math.max(0,amount-day.rd[i].die(10)-a.p.stat[0]-a.p.level);
 if(remain===0){
   if(a.p.level>=11)recover(a,'moxie',1);
   if(h?.strike&&e.hp>0)h.strike(day,i,e,true);
 }note(a,'Cross Counter');return remain;
}
export function healChoice(a,range,missing,bonus,current){
 if(!school(a,'Street Saint')||!alive(a)||!bonus||!a.bonus||range>5)return null;
 const n=Math.min(left(a,'lr/saintHands',3*a.p.level),current===0&&a.policy===2?1:missing);
 if(n<=0)return null;
 return {value:n,run(){if(!spend(a,'lr/saintHands',3*a.p.level,n))return 0;a.bonus=false;return n;}};
}
export function heavyHitter(day,i,e,w,d,options={}){
 const a=day.party[i];if(!pug(a)||a.p.level<3||!w?.unarmed||!['T','S','M','L'].includes(size(e))||e.m.type==='object'||e.hp<=0)return false;
 const dc=8+a.p.pb+a.p.stat[0],save=Math.max(e.m.save[0],e.m.save[1]);
 const result=options.save?options.save(dc,save):d.die(20)+save>=dc;
 if(result)return false;
 if(!e.prone&&!e.m.condition?.includes('prone')){e.prone=true;e.parityProne=true;note(a,'Heavy Hitter shove');return true;}
 if(options.freeHand!==false&&!e.m.condition?.includes('grappled')&&!feature(a).heldFoe){
   e.parityGrappler=a;feature(a).heldFoe=e;note(a,'Heavy Hitter grapple');return true;
 }
 return false;
}
