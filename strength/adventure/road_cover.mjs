// Cover rays only. Revalidate every value queried by creatureCover and
// rayBox at the start of an observation. Never cache a creature's visibility.
export function coverReader(compute) {
  let layout = [], pairs = new Map();
  function unchanged(r, old) {
    return old && r === old.actor && r.xy[0]===old.x && r.xy[1]===old.y && r.xy[2]===old.z
      && r.width===old.width && r.bodyWidth===old.bodyWidth && r.size===old.size
      && r.height===old.height && r.surface===old.surface && r.actor?.prone===old.prone;
  }
  return bodies => {
    if(bodies.length!==layout.length || bodies.some((r,i)=>!unchanged(r,layout[i]))){
      pairs = new Map();
      layout=bodies.map(r=>({actor:r, x:r.xy[0], y:r.xy[1], z:r.xy[2],
        width:r.width,bodyWidth:r.bodyWidth,height:r.height,surface:r.surface,
        size:r.size,prone:r.actor?.prone}));
    }
    return (a,b) => {
      // Absent actors and virtual probe points have no entry in the key.
      if (!bodies.includes(a) || !bodies.includes(b)) return compute(a,b,bodies).total;
      if(!pairs.has(a)) pairs.set(a,new Map());
      const row=pairs.get(a);
      if(!row.has(b))row.set(b,compute(a,b,bodies).total);
      return row.get(b);
    };
  };
}
// Scope these answers to a single, synchronous observation. Knowledge,
// conditions, time and payment are still evaluated by their original owners.
export function byTarget(fn){
  const cache=new Map();
  return value=>{
    if(!cache.has(value))cache.set(value,fn(value));
    return cache.get(value);
  };
}
