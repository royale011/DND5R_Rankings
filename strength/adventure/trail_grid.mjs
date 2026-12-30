// Same local cells as the previous assault. Positions change only at a paid approach.
import {readFileSync} from 'node:fs';
import {grid, modes, line} from './grid_geometry.mjs';
const bases = JSON.parse(readFileSync(0, 'utf8'));
const out = {};
for(const mode of modes) {
  const base=bases[mode]['packed-distant'];
  const close=bases[mode]['packed-closed'];
  const g=grid(mode);
  out[mode]=[];
  for(let flags=0;flags<8;flags++) {
    const units=[...base.team.map(t=>[t]), [flags&1 ? [5,0,0] : base.origin],
        (flags&2?close:base).friends[0], (flags&4?close:base).friends[1], ...base.militia];
    const distances=units.map(a=>units.map(b=>g.between(a,b)));
    const cover=units.map((a,i)=>units.map((b,j)=>{
      if (i===j) return false;
      const blocks=units.filter((_,k)=>k!==i && k!==j).flat();
      return !a.some(start=>b.some(end=>g.distance(start,end)===distances[i][j] &&
           !line(start,end).slice(1,-1).some(c=>blocks.some(v=>g.distance(v,c)===0))));
    }));
    // The dancer must stay within 10 feet of at least one veteran to attack.
    // Include every nearby cell, even before excluding blocked approaches.
    const clear=[];
    for(let x=35;x<=70;x+=5) for(let y=-15;y<=15;y+=5){
      const p=[x,y,0];
      if(g.distance(p,base.origin)>40 || g.between([p],[...units[7],...units[8]])>10)continue;
      if(g.between([p],[...units[5],...units[6]])>20)clear.push(p);
    }
    out[mode].push({units,distances,cover,clear});
  }
}
process.stdout.write(JSON.stringify(out));
