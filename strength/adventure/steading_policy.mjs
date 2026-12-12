// Pure choices from one frozen actual observation; private HP and future rolls
// never enter this interface. Learned action feedback can alter later choices.
export function chooseSteading(v){
 if(!v.own.able)return {kind:'wait'};
 if(v.order.main==='wait')return {kind:'wait'};
 if(!v.environment.illuminated&&v.spells.includes('Light'))return {kind:'light'};
 const allies=v.allies.filter(a=>a.visible&&(a.down||a.needsHealing)&&!a.dead).sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id));
 const bonus=allies.length&&v.spells.includes('Healing Word')&&allies[0].distance<=60?{name:'Healing Word',target:allies[0].id}:null;
 const foes=v.foes.filter(f=>f.visible&&f.aliveObserved).sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id));
 if(!foes.length)return {kind:'travel',bonus,goal:v.order.goal};
 if(v.order.main==='pattern'&&v.spells.includes('Hypnotic Pattern'))return v.own.concentration==='Hypnotic Pattern'?{kind:'wait'}:{kind:'pattern',centre:foes[0].point,bonus};
 const active=foes.filter(f=>!f.stuporObserved),target=active[0]??foes[0];
 if(v.order.main==='dodge')return {kind:'dodge',bonus};
 if(v.spells.includes('Hypnotic Pattern')&&!v.own.concentration&&v.allies.every(a=>a.visible)){
  const near=active.filter(f=>f.distance<=120),points=near.map(f=>f.point);
  for(let i=0;i<near.length;i++)for(let j=i+1;j<near.length;j++)points.push(near[i].point.map((n,k)=>(n+near[j].point[k])/2));
  const candidates=points.filter(p=>Math.hypot(...p.map((n,k)=>n-v.own.point[k]))<=120&&!v.allies.some(a=>a.point.every((n,k)=>Math.abs(n-p[k])<=15+(k===2?0:2.5)))).map(point=>({point,count:near.filter(f=>f.point.every((n,k)=>Math.abs(n-point[k])<=15+(k===2?0:(f.space??5)/2))).length}));
  candidates.sort((a,b)=>b.count-a.count||a.point[0]-b.point[0]||a.point[1]-b.point[1]);
  if(candidates[0]?.count>=2)return {kind:'pattern',centre:candidates[0].point,bonus};
 }
 let name=v.weapons.includes('Rapier')&&target.distance<=5?'Rapier':v.weapons.includes('Shortbow')&&target.distance<=80?'Shortbow':v.spells.includes('Eldritch Blast')&&target.distance<=120?'Eldritch Blast':v.spells.includes('Ray of Frost')&&target.distance<=60?'Ray of Frost':v.spells.includes('Sacred Flame')&&target.distance<=60?'Sacred Flame':null;
 if(!bonus&&name==='Eldritch Blast'&&target.distance<=90&&v.own.bonus){
  if(v.own.hexRetarget)return {kind:'attack',name,target:target.id,bonus:{name:'retarget Hex',target:target.id}};
  if(!v.own.concentration&&v.spells.includes('Hex'))return {kind:'attack',name,target:target.id,bonus:{name:'Hex',target:target.id}};
 }
 if(name)return {kind:'attack',name,target:target.id,bonus,aim:['Shortbow','Rapier'].includes(name)&&v.own.canAim};
 return {kind:'approach',target:target.id,desired:v.weapons.includes('Rapier')?5:50,bonus};
}
