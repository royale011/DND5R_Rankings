// Side view, local five-foot controls. Shaft base is z=0, centreline y=0.
// Head floor is modelled 15 ft below the 100 ft upper end. Repeat with a 100 ft descent.
// L28 openings run north. L16 is west from the foot of the shaft. Avoid blocked L9.
import {grid,modes} from "./grid_geometry.mjs";

const result={};
for (const mode of modes) {
  const g=grid(mode);
  result[mode]={};
  for (const top of [85,100]) {
    const exit=[];
    for(let i=0;i<4;i++){
      const left=i%2===0;
      const x=left?0:5;
      const a=[x,5,top];
      const b=[left?-5:10,10,top];
      const start=i<2?a:b;
      const guard=[left?-5:10,i<2?5:15,top];
      const up=i<2?[a]:[b,a];
      const shaft=[x,0,top];
      const cells=[...up,shaft];
      const steps=Array(up.length).fill("floor");
      for(let z=top-5;z>=0;z-=5){
        cells.push([x,0,z]);steps.push("shaft");
      }
      for(let j=x-5;j>=-30;j-=5){
        cells.push([j,0,0]);steps.push(j>=-25?"rubble":"outside");
      }
      let carry=0;
      const costs=steps.map((kind,n)=>{
        const r=g.walk(cells.slice(n,n+2),{carry});
        carry=r.carry;
        return r.feet;
      });
      exit.push({start,guard,cells,steps,costs,reach:g.distance(start,guard)});
    }
    result[mode][String(top)]=exit;
  }
}
process.stdout.write(JSON.stringify(result));
