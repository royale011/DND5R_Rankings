/* The Crooked Moon (2024), p.133. A single prepared spell, one slot and one
   actual cone. Returned healing plans are compatible with the existing groupCast. */
import {groupCast} from '../tier-adventure-days/trial/healing.mjs';
export const SPELL='Summer Winds',SOURCE='CrookedMoon24';
const DISTRIBUTIONS=new Map(),MEANS=new Map();
const A=Math.atan(.5),TAU=Math.PI*2,EPS=1e-8;
const copies=new Set(['intervention','wish','wishArcanum','grand']);
const fixedCosts={intervention:6,wish:10,wishArcanum:10,grand:10,free:0,mastery:0,arcanum:6};
function distribution(n){
 if(DISTRIBUTIONS.has(n))return DISTRIBUTIONS.get(n);
 let dp=[1];
 for(let i=0;i<n;i++){const next=new Float64Array(dp.length+6);for(let v=0;v<dp.length;v++)if(dp[v])for(let face=1;face<=6;face++)next[v+face]+=dp[v]/6;dp=next;}
 DISTRIBUTIONS.set(n,dp);return dp;
}
function capped(n,missing,maximized=false,flat=0){
 if(missing<=0)return 0;if(maximized)return Math.min(missing,n*6+flat);
 const k=n+'/'+missing+'/'+flat;if(MEANS.has(k))return MEANS.get(k);
 const db=distribution(n);let sum=0;for(let i=0;i<db.length;i++)sum+=db[i]*Math.min(missing,i+flat);
 MEANS.set(k,sum);return sum;
}
function point(v){return typeof v==='number'?{x:v,y:0}:{x:Number(v.x),y:Number(v.y??0)};}
function unitPos(v,o){
 const p=point(v),x=p.x-o.x,y=p.y-o.y;return {x,y,r:Math.hypot(x,y),a:Math.atan2(y,x)};
}
function wrap(x){return ((x%TAU)+TAU)%TAU;}
function angles(points){
 const edges=[...new Set(points.filter(p=>p.r>EPS&&p.r<=15+EPS).flatMap(p=>[wrap(p.a-A),wrap(p.a+A)]))].sort((a,b)=>a-b);
 if(!edges.length)return [0];
 return edges.flatMap((x,i)=>[x,wrap(x+((i+1<edges.length?edges[i+1]:edges[0]+TAU)-x)/2)]);
}
function contains(p,h){if(p.r>15+EPS)return false;if(p.r<=EPS)return true;const dot=Math.cos(h)*p.x+Math.sin(h)*p.y;return dot>0&&Math.abs(Math.cos(h)*p.y-Math.sin(h)*p.x)<=.5*dot+EPS;}
function actualTarget(u){return u.target??u;}
function harmed(u){return !u.dead&&(u.hp??1)>0;}
function rights(a){
 const p=a?.p?.publication;
 if(!p||a.dead||a.hp<=0||a.rageOn||!a.w?.spells?.[SPELL])return null;
 const listed=(seq,n)=>seq?.has?.(n)??seq?.includes?.(n)??false;
 const whole=p.books===undefined?p.source===SOURCE:listed(p.books,SOURCE);
 const named=listed(p.namedGrants,SPELL)||listed(p.clericDomain,SPELL);
 const prepared=!!a.prepared?.has(SPELL);
 return whole||named&&prepared?{whole,named,prepared}:null;
}
function payment(a,scope,minimum){
 const pay=a.can(SPELL,minimum);
 if(!pay||!scope)return null;
 const [type,rank]=pay;
 if(type==='slot')return scope.prepared&&rank>=minimum?pay:null;
 if(copies.has(type))return scope.whole&&minimum===2&&rank===2?pay:null;
 if(['free','mastery','arcanum'].includes(type))return scope.prepared&&minimum===2&&rank===2?pay:null;
 return null;
}
export function summerReady(a){
 const scope=rights(a);return !!(scope&&payment(a,scope,2));
}
export function summerPlan(a,allies,origin,main=true,options={}){
 const scope=rights(a);if(!main||!scope||!payment(a,scope,2))return null;
 const o=point(origin),friends=allies.filter(v=>{
   const t=actualTarget(v);return t!==a&&!t.dead&&t.hp<t.p.hp&&v.ally!==false&&v.neutral!==true;
 }).map(v=>({unit:v.target?v:{...v,target:v},p:unitPos(v,o)}));
 const opponents=(options.enemies??[]).filter(v=>v.hostile===true&&String(v.creatureType??v.target?.m?.type??'').toLowerCase()==='undead'&&harmed(actualTarget(v))).map(v=>({unit:v,p:unitPos(v,o)}));
 if(!friends.length&&!opponents.length)return null;
 const directions=angles([...friends,...opponents].map(v=>v.p)),seen=new Set();
 let best=null;
 for(let min=2;min<=9;min++){
   const pay=payment(a,scope,min);if(!pay)continue;
   const rank=pay[1],paymentKey=pay[0]+'/'+rank,price=fixedCosts[pay[0]]??rank;
   if(seen.has(paymentKey))continue;seen.add(paymentKey);
   const n=2*(rank-1);
   for(const angle of directions){
     const patients=friends.filter(v=>contains(v.p,angle)).map(v=>v.unit),enemies=opponents.filter(v=>contains(v.p,angle)).map(v=>v.unit);
     if(!patients.length&&!enemies.length)continue;
     let value=0;
     for(const v of patients){const t=actualTarget(v);value+=capped(n,t.p.hp-t.hp,!!v.beacon);}
     const rawMean=3.5*n,enemyValue=enemies.reduce((sum,v)=>sum+Math.min(actualTarget(v).hp,(v.estimateFactor??.75)*rawMean),0);
     const priority=value+(options.damageWeight??0)*enemyValue;
     if(!best||priority>best.priority+EPS||Math.abs(priority-best.priority)<=EPS&&(price<best.price||price===best.price&&enemyValue>best.enemyValue)){
       best={name:SPELL,rank,pay,patients,enemies,ba:false,dice:n,sides:6,flat:0,value,price,priority,enemyValue,origin:o,angle};
     }
   }
 }
 return best;
}
export function betterArea(baseline,wind){
 if(!wind)return baseline;if(!baseline)return wind;
 if(wind.value>baseline.value+EPS||Math.abs(wind.value-baseline.value)<=EPS&&wind.price<baseline.price)return wind;
 return baseline;
}
export function summerCast(a,plan,rng){
 if(!plan||plan.name!==SPELL)return null;
 // groupCast owns the slot and all real HP caps and healing-event hooks. Hostile
 // Undead use one independent damage roll and each makes its own Constitution save.
 const hp=groupCast(a,plan,rng);
 if(!plan.enemies.length)return {healed:hp,damage:0};
 const raw=rng.sum(plan.dice,6);let damage=0;
 for(const e of plan.enemies){if(typeof e.save!=='function'||typeof e.take!=='function')throw Error('Summer Winds needs an individual Constitution save and effective damage callback');
   damage+=e.take(e.save(a.p.dc)?Math.floor(raw/2):raw,'radiant');}
 return {healed:hp,damage};
}
export function geometrySignature(allies,origin){
 const o=point(origin),v=allies.map(e=>unitPos(e,o));return [...new Set(angles(v).map(h=>v.map(p=>contains(p,h)?1:0).join('')))].sort();
}

