// Only geometric answers are eligible. Actor awareness and movement/permission
// checks are evaluated by the original policy inside the current opening.
import assert from 'node:assert/strict';
import {pool,check,count} from './pool.mjs';

const routes = pool('link',4096);
export function topology(graph,variant) {
  // Graph construction is closed for the sealed chapter. Preserve node
  // order, all lengths and parallel-link indices. Never export an edge.
  const route = (from,to,search)=>{
    const key=JSON.stringify([variant,from,to]);
    const directions=routes(key,()=>{
      const path=search(from,to);
      if(!path)return null;
      return path.map(e=>[e.from,graph.get(e.from).findIndex(q=>q.edge===e.edge&&q.to===e.to&&q.reverse===e.reverse)]);
    });
    const answer=directions?.map(([at,i])=>({from:at,...graph.get(at)[i]}))??null;
    if(check)assert.deepEqual(answer,search(from,to));
    return answer;
  };
  return route;
}

// Cache a single, directed body's total occlusion for the four eye samples.
// The attacking and defending silhouettes are not interchangeable. No map,
// ID, spell, posture duration or holder is obtained from another actor.
const occludes=pool('solid',16384);
export function optical(rayBox){
  const local=new WeakMap();
  function read(r) {
    const x=r.xy[0],y=r.xy[1],z=r.xy[2]+(r.surface??0);
    const w=r.width,h=r.actor?.prone?1:r.height;
    const width=r.bodyWidth??(r.size==='H'?6:r.size==='L'?4.5:2.5);
    const prev=local.get(r);
    if(prev&&prev.x===x&&prev.y===y&&prev.z===z&&prev.h===h&&prev.width===width&&prev.w===w)return prev;
    const s={x,y,z,w,h,width,key:[x,y,z,w,h,width].join('/')};
    s.ends=[];
    s.starts=[];
    for(const i of [-1,1])for(const j of [-1,1]){
      s.starts.push([x+i*w/2,y+j*w/2,z+h*.9]);
      for(const dz of [.01,h-.01])s.ends.push([x+i*width/2,y+j*width/2,z+dz]);
    }
    local.set(r,s);
    return s;
  }
  return (a,b,bodies,slow)=>{
    const half=a.width/2;
    const left=Math.min(a.xy[0],b.xy[0])-half,right=Math.max(a.xy[0],b.xy[0])+half;
    const low=Math.min(a.xy[1],b.xy[1])-half,high=Math.max(a.xy[1],b.xy[1])+half;
    let mask=0,first,second,axes;
    for(const r of bodies){
      if(r===a||r===b||r.xy[0]+8<left||r.xy[0]-8>right||r.xy[1]+8<low||r.xy[1]-8>high)continue;
      if(!axes){first=read(a);second=read(b);axes=first.key+'|'+second.key+'|';}
      const form=read(r);
      const block=occludes(axes+form.key,()=>{
        let m=0;
        for(let j=0;j<4;j++){
          let whole=true;
          for(const end of second.ends)if(!rayBox(first.starts[j],end,r)){whole=false;break;}
          if(whole)m|=1<<j;
        }
        return m;
      });
      mask|=block;
      if(mask===15)break;
    }
    const result=mask===15;
    if(check){count('occlusionTest');assert.equal(result,slow(a,b,bodies).total);}
    return result;
  };
}
