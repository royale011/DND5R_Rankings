// Explicit local positions, not claimed transcriptions of Map 4.2.
// d is the distance from the guard to the closest cell of the siege demon.
import {grid,line,modes,occupied} from './grid_geometry.mjs';
const p=(x,y=0)=>[x,y,0];
const out={};
for (const mode of modes){
  const g=grid(mode);
  const table={};
  for (const d of [55,60,65,95]) {
    const x=d===95?65:35;
    const team=[p(-5),p(0),p(-5,5),p(0,5)];
    const guards=[p(x+10,-5),p(x+10,0),p(x+10,10)];
    const initial=[p(x),p(x,-10),p(x,10)];
    const front=[p(5),p(5,-10),p(5,10)];
    const advance=initial.map((v,i)=>line(v,front[i]));
    const exits=guards.map((v,i)=>line(v,p(v[0]+(i===1?5:0),v[1]+(i===0?-30:30))));
    // A 15 ft stand-off allows the siege demon to throw the hammer
    // without catching itself in a burst centred on the door.
    const enemy=occupied(p(d),2);
    const door=p(d+20);
    function seen(t,width) {
      return enemy.some(e=>Math.abs(e[1]+(t[1]-e[1])*(door[0]-e[0])/(t[0]-e[0]))<=width/2);
    }
    const tight=[p(d+30),p(d+35,-5),p(d+35,5),p(d+50,-10),p(d+50,10)];
    const wide=[p(d+30),p(d+35,-15),p(d+35,15),p(d+55,-5),p(d+55,5)];
    const hall={};
    for(const [k,targets] of Object.entries({tight,wide})){
      const points=[];
      for(let dx=25;dx<=65;dx+=5) for(let y=-25;y<=25;y+=5) points.push(p(d+dx,y));
      const sight=[5,10].map(width=>({
        visible:targets.map(t=>seen(t,width)),clear:points.map(t=>seen(t,width))
      }));
      hall[k]={targets,points,sight,range:targets.map(t=>g.between(enemy,[t])),
        bursts:points.map(o=>({range:g.between(enemy,[o]),distance:targets.map(t=>g.distance(o,t))})),
        ally:targets.map(t=>targets.map(u=>g.distance(t,u)))};
    }
    const views=[];
    for(let mask=0;mask<16;mask++){
      const players=mask&8?[p(0,-5),...team.slice(1)]:team;
      const units=[...players.map(t=>[t]),...initial.map((v,i)=>occupied(mask&(1<<i)?
         (i===0||x<=45?front[i]:advance[i][8]):v,2))];
      const reach=units.map(a=>units.map(b=>g.between(a,b)));
      const cover=units.map((a,i)=>units.map((b,j)=>{
        const other=units.filter((_,k)=>k!==i&&k!==j).flat();
        return i!==j&&!a.some(s=>b.some(e=>g.distance(s,e)===reach[i][j]&&
           !line(s,e).slice(1,-1).some(c=>other.some(v=>!g.distance(v,c)))));
      }));
      const leaves=(mask & 8)?[4,5,6].filter(k=> {
        const r=k===4?5:10;
        return views[mask-8].reach[0][k]<=r && reach[0][k]>r;
      }):[];
      views.push({units,reach,cover,leaves,range:players.map(t=>g.between(enemy,[t]))});
    }
    const walk=advance.map((path,i)=>g.walk(path,{blocked:cell=>
      occupied(cell,2).some(c=>[...team,...guards,...enemy,...initial.filter((_,j)=>i!==j).flatMap(v=>occupied(v,2))].some(v=>!g.distance(c,v)))}));
    table[d]={team,guards,initial,front,advance,exits,walk,enemy,door,hall,views,
       fromParty:team.map(t=>g.between(enemy,[t])),toDoor:g.between(enemy,[door])};
  }
  out[mode]=table;
}
process.stdout.write(JSON.stringify(out));
