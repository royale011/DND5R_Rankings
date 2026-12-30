// Changing sight lines through a breach, in local 5 ft coordinates.
import {grid,modes,occupied} from './grid_geometry.mjs';
const p=(x,y)=>[x,y,0];
const initial=[p(30,0),p(35,-5),p(35,5),p(50,-10),p(50,10)];
const spread=[p(30,15),p(35,-15),p(35,15),p(55,-5),p(55,5)];
const out={};
for (const mode of modes) {
  const g=grid(mode);
  out[mode]={};
  for(const forward of [0,1,2])for(const width of [5,10]){
    const origin=occupied(p(forward===2?25:10*forward,0),2);
    const visible=t=>forward===2||origin.some(([x,y])=>Math.abs(y+(t[1]-y)*(20-x)/(t[0]-x))<=width/2);
    const centers=[];
    for(let x=25;x<=65;x+=5) for(let y=-25;y<=25;y+=5) {
      const pos=p(x,y);
      const d=g.between(origin,[pos]);
      if(visible(pos)&&d<=60&&d>10)centers.push(pos);
    }
    const rows=[];
    for (let mask=0;mask<32;mask++) {
      const units=initial.map((v,i)=>mask&(1<<i)?spread[i]:v);
      rows.push({range:units.map(t=>g.between(origin,[t])),
        moves:units.map((t,i)=>g.distance(t,initial[i])),
        seen:units.map(visible),area:centers.map(o=>units.reduce((n,t,j)=>n+(g.distance(t,o)<=10?1<<j:0),0))});
    }
    const cost=g.distance(p(0,0),origin[0])+(forward===2&&width===5?5:0);
    out[mode][forward+'-'+width]={origin,centers,rows,cost};
  }
}
process.stdout.write(JSON.stringify(out));
