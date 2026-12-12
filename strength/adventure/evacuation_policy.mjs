// Decision code. No resolver, packet, RNG, live quote, inventory service or Actor.
// A recipe is a payment possibility, NOT a ticket for a future turn. Rows
// sharing a balance (notably Wish and an upcast slot) compete for that balance.
export function forecast(observation) {
  const {own:{state:s},visible:v,briefing:b,facts:f}=observation;
  const need=Math.min(b.demand-f.departed, f.notice?.free??b.demand);
  const memo=new Map();
  function solve(at,balances,left,seconds,staged=false){
    const key=JSON.stringify([at,balances,left,seconds,staged]);
    if(memo.has(key))return memo.get(key);
    let best={predictedPassengers:0,casts:0,first:null};
    const outward=at===b.home, to=outward?b.away:b.home;
    if(left>0)for(const r of s.recipes[to]){
      if(!(balances[r.pool]>0))continue;
      const load=outward?Math.min(b.squad,left):0;
      const duration=outward?(staged?12:18):6; // assembly, one real cast and intake walk
      if(duration>=seconds)continue; // exclusive task deadline
      const tail=solve(to,{...balances,[r.pool]:balances[r.pool]-1},left-load,seconds-duration);
      const n=load+tail.predictedPassengers, casts=1+tail.casts;
      // The empty plan wins a zero-benefit tie. In particular, no compulsory
      // empty return, even when there are unused resources at the landing.
      if(n>best.predictedPassengers || n===best.predictedPassengers && casts<best.casts)
        best={predictedPassengers:n,casts,first:r};
    }
    memo.set(key,best);return best;
  }
  return {kind:'forecast-only',...solve(v.at,s.balances,need,b.deadlineAt-observation.now,!!v.staged.length)};
}

export function decide(view){
  const find=id=>view.attempts.find(d=>d.adapterId===id);
  // The receiver decides how many to accept, not the transport planner.
  const intake=find('intake');if(intake)return {declaration:view.observation.now+6<view.observation.briefing.deadlineAt?intake:null};
  const prediction=forecast(view.observation),r=prediction.first;
  if(!r)return {declaration:null,prediction};
  const declaration=find('assemble')??view.attempts.find(d=>d.adapterId==='spell:Plane Shift' && d.grantId===r.grantId && d.rank===r.rank && d.route===r.route);
  if(!declaration)throw new Error('public transport plan has no corresponding proposal');
  return {declaration,prediction};
}
