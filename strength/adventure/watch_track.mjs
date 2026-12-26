import {readFileSync} from "node:fs";
import {grid,modes,occupied} from "./grid_geometry.mjs";
const args=JSON.parse(readFileSync(0,"utf8"));
const ft=([x,y])=>[x*5,y*5,0];
const result={};
for(const m of modes) {
  const g=grid(m);
  result[m]={};
  for(const [name,{cells,units,paths}] of Object.entries(args[m])) {
    const footprint=units.map(([p,w])=>occupied(ft(p),w));
    const floor=new Set(cells.map(p=>ft(p).toString()));
    result[m][name]={
      distances:footprint.map(x=>footprint.map(y=>g.between(x,y))),
      pose:footprint.flat().every(t=>floor.has(t.toString())),
      paths:paths.map(path=>g.walk(path.map(ft),{blocked:p=>!floor.has(p.toString())})?.feet ?? null),
    };
  }
}
process.stdout.write(JSON.stringify(result));
