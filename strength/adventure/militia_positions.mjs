// Local contact windows. All dimensions in feet. Units start on centres.
// A legal endpoint must be attainable without crossing any occupied corner.
import {grid, line, modes, occupied} from './grid_geometry.mjs';
const p=(x,y)=>[x,y,0];
const origin=p(45,0);
const groups={
  packed:[p(-5,0),p(0,0),p(-5,5),p(0,5)],
  exposed:[p(0,5),p(0,0),p(-5,5),p(-5,0)],
  spread:[p(-10,15),p(0,0),p(-15,-10),p(-15,15)],
};
const fiends={
  distant:[p(45,-15),p(45,10)],
  left:[p(25,-20),p(45,10)],
  both:[p(20,-15),p(20,10)],
  closed:[p(5,-10),p(5,5)],
};
const militia=[occupied(p(50,0)),occupied(p(55,0)),occupied(p(60,5),2)];
const data={};
for (const m of modes) {
  const g=grid(m);
  const scenarios={};
  for (const [layout,team] of Object.entries(groups)) for (const [company,allies] of Object.entries(fiends)) {
    if(company==="closed" && layout!=="packed")continue;
    const friends=allies.map(x=>occupied(x,2));
    const blocks=[...team,...friends.flat(),...militia.flat()];
    const blocked=t=>blocks.some(b=>g.distance(b,t)===0);
    const positions=[];
    // The charge starts 45 ft from the front. On this unobstructed flank
    // the minimum possible final x is 5 ft. Consider every melee endpoint.
    for(let x=5;x<=10;x+=5) for(let y=-20;y<=25;y+=5){
      const to=p(x,y),path=line(origin,to);
      const quote=g.walk(path,{blocked});
      if (!quote || quote.feet>40)continue;
      const reach=team.map(c=>g.distance(to,c));
      if (Math.min(...reach)>10)continue;
      const other=[...friends,...militia].map(c=>g.between([to],c));
      const cover=team.map(c=>line(to,c).slice(1,-1).some(blocked));
      positions.push({to,path,feet:quote.feet,carry:quote.carry,reach,other,cover});
    }
    const hold=friends.map(b=>({reach:team.map(t=>g.between([t],b))}));
    const moves=[];
    for(const a of positions){
      moves.push(positions.map(b=>{
        const steps=line(a.to,b.to);
        const q=g.walk(steps,{carry:a.carry,blocked});
        if (!q || a.feet+q.feet>40)return null;
        return q.feet;
      }));
    }
    // In 'closed' both pincers move first. The dancer hasn't arrived yet.
    // Measure every occupied cell of each Large creature's straight approach.
    const follow=allies.map((from,i)=>{
      const stop=p(5,i===0?-10:5);
      const path=line(from,stop);
      const others=[...team,...militia.flat(),...(company==='closed'?[origin]:[p(5,0)]),
        ...(i===1?occupied(p(5,-10),2):friends[1])];
      const rule=g.walk(path,{blocked:c=>occupied(c,2).some(q=>others.some(v=>g.distance(q,v)===0))});
      const end=occupied(stop,2);
      const reach=team.map(t=>g.between(end,[t]));
      const cover=team.map((t,j)=>!end.some(e=>g.distance(t,e)===reach[j]&&
           !line(e,t).slice(1,-1).some(x=>others.some(v=>g.distance(v,x)===0))));
      return {path,feet:rule?.feet??null,reach,cover};
    });
    scenarios[layout+'-'+company]={origin,team,friends,militia,positions,moves,follow,hold,
      links:team.map(a=>team.map(b=>g.distance(a,b)))};
  }
  data[m]=scenarios;
}
process.stdout.write(JSON.stringify(data));
