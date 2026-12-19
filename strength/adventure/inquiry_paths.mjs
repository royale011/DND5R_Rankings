// Local movement controls only. No inference of walls or distances from map hotspots.
// The paper occupies Kirina's square. On the approach the observer stops adjacent.
// At the gate the destination is the stationary statue's matching emblem.
import {grid, modes} from './grid_geometry.mjs';

const point = (x,y) => [5*x,5*y,0];
const routes = {
  beside: [[0,0],[1,0]],
  near: [[0,0],[1,1],[2,1],[3,1]],
  reach: [[0,0],[1,1],[2,2],[3,2],[4,2],[5,2],[6,2],[7,2]],
  rubble: [[0,0],[1,1],[2,1],[3,1],[4,1],[5,1],[6,1]],
  gate: [[0,0],[1,1],[2,2],[3,3],[4,4],[5,4],[6,4],[7,4],[8,4],[9,4]],
};
const out = {};
for (const mode of modes) {
  const measure=grid(mode);
  out[mode]={};
  for (const [name,points] of Object.entries(routes)) {
    const cells=points.map(([x,y])=>point(x,y));
    const target=cells.pop();
    const rough=name==='rubble' ? [2,4] : [];
    let carry=0;
    const ledger=[];
    for(let n=1; n<cells.length; n++){
      const s=measure.walk(cells.slice(n-1,n+1),{carry});
      carry=s.carry;
      ledger.push(s.feet*(rough.includes(n)?2:1));
    }
    out[mode][name]={
      cells,target,rough,ledger,carry,
      sight:measure.distance(cells[0],target),
      touch:measure.distance(cells.at(-1),target),
      travel:ledger.reduce((a,b)=>a+b,0),
    };
  }
}
process.stdout.write(JSON.stringify(out));
