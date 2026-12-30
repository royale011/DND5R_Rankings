  // An input signature only for planWalk. Search can inspect known bodies,
  // never all unseen positions, or future attacks and failed movements.
  const linked=new Set([r.id,r.rider,r.mount,aid.patient(r)?.id].filter(Boolean));
  const tile=b=>[b.id,b.xy[0],b.xy[1],b.width,b.z??0];
  const visibleBody=b=>!linked.has(b.id)&&known.has(b.id)&&!b.actor.dead&&!b.departed;
  const key=[tile(r),tile(subject),riderReach,riderReach?r.riderOffset:null,prior,budget,desired,
    tile(goal),goal.excavation?tile(pit):null,buildings.filter(b=>b.hp>0).map(tile),
    bodies().filter(visibleBody).map(b=>[tile(b),hostile(r,b),able(b.actor)])];
  way.push(...panelMemo.proposals(key,distanceAt,estimate=>{
    const plan=[];
    planWalk(r,known,streetPlan(r,known,budget),hostile,plan,budget,prior,goal,desired,estimate);
    return plan;
  }));
