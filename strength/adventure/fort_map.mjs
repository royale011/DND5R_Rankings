import {readFileSync} from "node:fs";
import {grid,modes} from "./grid_geometry.mjs";
const data=JSON.parse(readFileSync(0,"utf8"));
const asFeet=([x,y])=>[x*5,y*5,0];
const seen=([x,y],[u,v])=>[Math.max(y,-.25),.25].every(z=>{
  const cross=x+(u-x)*(z-y)/(v-y);
  return cross>=-.5 && cross<=1.5;
});
const out={};
for(const mode of modes){
  const g=grid(mode);
  out[mode]=data.origins.map(p=>[p,data.targets.map(q=>g.distance(asFeet(p),asFeet(q))),
    data.targets.map(q=>seen(p,q))]);
}
process.stdout.write(JSON.stringify(out));
