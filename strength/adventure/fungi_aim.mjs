// B6 uses continuous distances. Preserve tiny numerical tolerance at the
// boundary without snapping the cavern to a new grid.
import assert from 'node:assert/strict';
import {chooseTarget} from './target_draw.mjs';
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);

export function selection(seed,actor,round,part,point,options,prior,mode,record){
  assert.ok(options.length&&['order','draw','compare'].includes(mode));
  const far=options.map(o=>dist(point,o.xy));
  const closest=Math.min(...far);
  const short=options.filter((o,j)=>far[j]<=closest+1e-8);
  const pool=part==='cone'?options:short;
  const ranks=pool.map(o=>({id:o.id,rank:part==='cone'?[-o.count,Number(o.id!==prior)]:[0]}));
  const result=mode==='order'?{target:prior,candidates:short.map(o=>o.id),die:null}:
    chooseTarget(seed,['1B','B6',actor,round,part],ranks);
  const picked=options.find(o=>o.id===result.target);
  assert.ok(picked);
  record({actor,round,part,point:[...point],prior,
    options:options.map(o=>[o.id,...o.xy,o.count??null]),...result});
  return picked;
}
