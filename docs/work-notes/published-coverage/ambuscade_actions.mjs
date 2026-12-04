/* September 2015 Ambuscade; the qualifying special turn precedes all normal turns. */
export const applicable=a=>a?.p?.cls==='Ranger (Ambuscade)'&&a.p.level>=1&&a.p.level<=5&&a.hp>0&&!a.dead&&!a.away;
const usable=(a,e)=>applicable(a)&&e&&e.hp>0&&e.sight!==false&&!e.barrier&&!e.sealed;
function surprise(day,i,foes,o){
 if(typeof o.wouldBeSurprised==='function')return !!o.wouldBeSurprised(day,i);
 if(o.wouldBeSurprised!=null)return !!o.wouldBeSurprised;
 if(o.ambuscadeScene!=='triboar-thickets')return false;
 const a=day.party[i],perception=10+(a.p.mod.Perception||0);
 // Independent physical environment stream. An ordinary seat, or a branch
 // which never rolls initiative, cannot perturb the original shared dice.
 const salt=day.envSeed^Math.imul(i+1,0x27d4eb2d)^0x39accfe1;
 let x=salt|0;
 const d20=()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return 1+Math.floor((x>>>0)/4294967296*20);};
 // The number of actual stat blocks comes from the timed cart scenario.
 // The road's printed enemies are hidden. Noticing even one prevents Surprise.
 return foes.every(e=>{
   const hob=e.m.name==='Hobgoblin',first=d20(),face=hob?Math.min(first,d20()):first;
   return face+(hob?1:6)>perception;
 });
}
function record(day,i,name,value=1){globalThis.observeAmbuscade?.(day.lv,day.id,i,name,value);}
export function opening(day,o,foes,order,h){
 if(o.ambuscadeContinuation)return;
 const candidates=order.map(v=>v[0]).filter(i=>o.ids.includes(i)&&applicable(day.party[i]));
 for(const i of candidates){
   const a=day.party[i],enemies=foes.filter(e=>usable(a,e));
   if(!enemies.length)continue;
   if(surprise(day,i,enemies,o)){record(day,i,'surprised: no opening turn');continue;}
   const beforeAt=day.at,priorDay=day.parityTurn,priorActor=day.parityActor,barbs=day.sccTurn;
   day.at=beforeAt-.5;day.parityTurn=day.at+':'+i;day.parityActor=i;day.sccTurn=i;
   try{
     a.round();
     const reach=o.reach??30,w=a.p.publication.weapon,dc=15;
     const melee=w[1],ranged=w[0];
     const canMelee=melee.range>0&&reach<=a.p.speed+melee.range;
     const canAim=ranged.range>0&&reach<=(ranged.longRange??ranged.range)+a.p.speed;
     const hide=!!(o.ambuscadeCover||o.ambuscadeScene==='triboar-thickets')&&(!canMelee&&!canAim||a.policy===3&&a.hp<a.p.hp*.35);
     if(hide){
       const seen=day.rd[i].die(20)+(a.p.mod.Stealth||0);
       if(seen>=dc)a.special.ambuscadeHidden=true;
       record(day,i,seen>=dc?'Hide succeeded':'Hide failed');continue;
     }
     if(!canMelee&&!canAim){record(day,i,'no legal target');continue;}
     const target=enemies[0],near=canMelee&&(!canAim||reach<=5||melee.hit>ranged.hit+2);
     const oldReach=day.combatReach;
     const end=near?5:Math.min(reach,ranged.range);
     day.combatReach=end;
     const prior=target.hp;h.attack(day,i,target,near,{extra:'ambuscadeOpening',round:1,ally:o.ids.some(j=>j!==i&&day.party[j].hp>0)});
     day.combatReach=oldReach;
     record(day,i,'Attack');record(day,i,'opening HP actually removed',Math.max(0,prior-target.hp));
   }finally{
     h.end(a);day.at=beforeAt;day.parityTurn=priorDay;day.parityActor=priorActor;day.sccTurn=barbs;
   }
 }
}
export function hiddenEdge(a){
 if(!a?.special?.ambuscadeHidden)return 0;
 delete a.special.ambuscadeHidden;return 1;
}
export function fieldAttack(d,q,dist,roll){
 const a=d.party[0];if(!applicable(a))return {hits:0,loss:0};
 const w=a.p.publication.weapon[0];if(!w.range||dist>(w.longRange??w.range)+a.p.speed)return {hits:0,loss:0};
 const far=dist>w.range+a.p.speed;let hits=0,loss=0;const shots=[];
 for(let n=0;n<a.p.atts;n++){
   const face=roll(a,d.r,far?-1:0);if(face===1||face!==20&&face+w.hit<q.ac)continue;
   hits++;const amount=d.r.sum(w.dice*(face===20?2:1),w.die)+w.flat;loss+=amount;shots.push(amount);
 }
 record(d,0,'field Attack');return {hits,loss,shots};
}
