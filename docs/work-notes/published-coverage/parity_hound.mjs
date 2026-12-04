import {plan,body,alive,spend,feature,turn,ownerTurns,gap,note,perish,size,resist} from './parity_pool.mjs';
const source=a=>plan(a)?.hound;
export function start(day,i,reach){
 const a=day.party[i],m=source(a);if(!m)return null;
 const st=feature(a);
 const h=st.hound??={kind:'hound',owner:i,hp:m.hp,maxHP:m.hp,ac:m.ac,temp:0,dead:false,react:true,speed:40,
   get present(){return !this.dead&&this.hp>0;}};
 h.gap=reach;h.owner=i;h.dodge=true;h.actStamp=null;h.moveStamp=null;return h;
}
export function ownerTurn(day,i){
 const a=day.party[i],h=source(a)&&feature(a).hound;if(!h?.present)return;
 const stamp=turn(day,i);if(h.moveStamp===stamp)return;
 h.moveStamp=stamp;h.react=true;h.dodge=true;
 h.gap=Math.max(5,h.gap-(h.speed+(h.offUntil>ownerTurns(a)?15:0)));
}
export function near(a){const h=source(a)&&feature(a).hound;return !!(h?.present&&h.gap<=5);}
export function assist(a,e){
 const h=source(a)&&feature(a).hound;
 if(!h?.react||a.p.level<6||!near(a)||perish(e))return false;
 h.react=false;note(a,'Coordinated Attack');return true;
}
export function coordinated(d,hit,maximized){return maximized?hit*12:d.sum(hit*3,4);}
export function shareTemp(a){
 const h=source(a)&&feature(a).hound;
 if(h?.present)h.temp=Math.max(h.temp,a.temp);
}
export function bite(day,i,e,helpers,{useAction=true}={}){
 const a=day.party[i],m=source(a),h=m&&feature(a).hound;
 if(!h||!near(a)||perish(e)||e.m.type==='object'||useAction&&h.actStamp===turn(day,i))return null;
 if(useAction){h.actStamp=turn(day,i);h.dodge=false;}
 const d=day.rd[i],roll=helpers.attack(d,m.hit,e.m.ac,Number(!!e.prone||!!e.stingSleep),20);
 let loss=0;
 if(roll){
   const critical=e.stingSleep?2:roll;
   const ty=a.p.level>=6&&resist(e.m,'force')>=resist(e.m,'piercing')?'force':'piercing';
   const before=e.hp;helpers.damage(e,d.sum(m.dice*critical,m.die)+m.flat,ty,'body',{owner:i,attackOrSpell:true});loss=before-e.hp;
   if(e.hp>0&&['T','S','M','L'].includes(size(e))&&!(helpers.save?helpers.save(e,m.dc,0,false,i):d.die(20)+e.m.save[0]>=m.dc)&&!e.m.condition?.includes('prone')){
     e.prone=true;e.parityProne=true;
   }
 }
 note(a,'Hound Bite');return loss;
}
export function freeBite(day,i,foes,h){
 const a=day.party[i],dog=source(a)&&feature(a).hound;
 if(!dog?.present||!dog.offUntil||dog.offUntil<=ownerTurns(a)||!near(a))return false;
 const e=foes.find(z=>!perish(z));return !!e&&bite(day,i,e,h)!==null;
}
export function injured(day,pet,e,amount,h){
 const a=day.party[pet.owner],i=pet.owner;if(!source(a)||amount<=0)return;
 if(pet.hp<=0){pet.downAt=day.hours??0;return;}
 if(a.p.level>=17&&pet.hp<=pet.maxHP/2&&alive(a)&&a.react&&(pet.offUntil??0)<=ownerTurns(a)&&
    (!a.used.has('parity/offChain')||spend(a,'moxie',body(a).moxie,3))){
   a.react=false;a.used.add('parity/offChain');pet.temp=Math.max(pet.temp,5*a.p.level);pet.offUntil=ownerTurns(a)+10;note(a,'Off the Chain');return;
 }
 if(a.p.level>=11&&alive(a)&&a.react&&e.hp>0&&gap(day,i,e,false)<=Math.floor(a.p.speed/2)+5&&h?.strike){
   a.react=false;h.strike(day,i,e,true);note(a,"Hound's Best Friend");
 }
}
export function restore(a,{minutes=0,hoursSinceDeath=Infinity,touch=false}={}){
 const dog=source(a)&&feature(a).hound;if(!dog||!dog.dead||!alive(a)||!touch||minutes<1||hoursSinceDeath>1||!spend(a,'moxie',body(a).moxie,2))return false;
 dog.hp=dog.maxHP;dog.dead=false;dog.temp=0;note(a,'Restoring the Hound');return true;
}
