import {readFileSync} from "node:fs";
import {grid, modes, occupied} from "./grid_geometry.mjs";

const src = JSON.parse(readFileSync(0,"utf8"));
const feet = ([x,y]) => [5*x,5*y,0];
const units = [...src.foes,src.siege].map(p => occupied(feet(p),2));
const open = ([x,y],[u,v]) => [-1.25,1.25].every(z => {
  const intercept=x+(u-x)*(z-y)/(v-y);
  return intercept>=-2.5 && intercept<=7.5;
});
const out = {};
for(const mode of modes){
  const g = grid(mode);
  out[mode]=src.origins.map(group => group.map(cell => {
    const p=feet(cell);
    const path=Array.from({length:Math.max(1,-cell[1]-5)},(_,i)=>[p[0],p[1]+5*i,0]);
    return [units.map(u=>g.between([p],u)), units.at(-1).map(q=>[q[0]/5,q[1]/5,open(p,q)]), g.walk(path).feet];
  }));
}
process.stdout.write(JSON.stringify(out));
