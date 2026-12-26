// Confirm the movement cost, final space, and opportunity attack exposure independently.
import {readFileSync} from 'node:fs';
import {grid,modes} from './grid_geometry.mjs';
const [boards,plans]=JSON.parse(readFileSync(0,'utf8'));
const result={};
for (const m of modes) {
  const g=grid(m);
  result[m]=plans[m].map((row,i)=>row.map(group=>group.map((target,j)=>{
    if(!target) return null;
    const u=boards[m][i].units;
    const enemies=u.slice(4,7);
    const path=target.path;
    const blocked=p=>enemies.flat().some(cell=>!g.distance(p,cell));
    const walk=g.walk(path,{blocked});
    const end=path.at(-1);
    const reach=u.map(unit=>g.between([end],unit));
    const leaves=path.slice(1).some((p,n)=>enemies.some(e=>g.between([path[n]],e)<=10 && g.between([p],e)>10));
    const touch=reach[j+7]===5 && !reach.slice(1).includes(0) && g.distance(path[0],u[0][0])===0;
    return {feet:walk?.feet??null,reach,leaves,touch};
  })));
}
process.stdout.write(JSON.stringify(result));
