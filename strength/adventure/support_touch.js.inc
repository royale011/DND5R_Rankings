  // Recompute from actual post-combat positions. Never mutate the older
  // encounter's end snapshot. The next operation consumes this endpoint.
  const supportMode=MODE;
  const h3Origin=i=>journal().post.operation.end.players.find(p=>p.id===i).point;
  const supportRoute=id=>{
    if(!id||!eligibleHere('cleric')||!seesKennel(id) )return null;
    const leader=actor('cleric'), start=watchLight.walk?.end??h3Origin('cleric'),goal=h3Origin(id);
    const players=journal().post.operation.end.players;
    const busy=players.filter(p=>p.id!=='cleric').map(p=>p.point);
    const blocked=journal().post.operation.end.enemies.filter(p=>p.hp>0).map(p=>p.point);
    const line=supportWalk({grid:deal.grid,start,budget:Math.min(30,leader.p.speed),occupied:busy,blocked,
      goal:q=>cellRange(deal.grid,q,goal)<=5,allowed:q=>insideZone(q)!=='kennel'});
    if(line.need==null||line.need>line.paid)return null;
    // No entry into H3, crossing a live enemy, or selling a full
    // movement allowance to an incapacitated or immobile actor.
    return line;
  };
  localTask('approach-handler','H3',id=>task==='position'&&id==='cleric'&&
      !watchLight.walk&&supportRoute(offerTo)?.paid>0,ctx=>{
    return apply([],{...supportRoute(offerTo),at:ctx.now});
  },(_ctx,{payload})=>{watchLight.walk=payload;},6,'movement');
  const feetTo=i=>cellRange(deal.grid,watchLight.walk?.end??h3Origin('cleric'),h3Origin(i));
  function canGuideH3(target){
    return !!target&&eligibleHere('cleric')&&seesKennel(target)&&!actor('cleric').con&&
      (feetTo(target)<=5||supportMode==='same'&&supportRoute(target)!==null);
  }
  action('encourage-handler','captive-Guidance',o=>yes(o.actorId==='cleric'&&task==='guidance'&&
    canGuideH3(offerTo)&&spell(o,'Guidance')),ctx=>{
      const step=supportRoute(offerTo);
      need(ctx.paid&&actor('cleric').con==='Guidance'&&step&&seesKennel(offerTo)&&cellRange(deal.grid,step.end,h3Origin(offerTo))<=5,'missed touch');
      return apply([],{who:'cleric',target:offerTo,skill:'Animal Handling',
        approach:step,distance:cellRange(deal.grid,step.end,h3Origin(offerTo)),at:ctx.now,expires:ctx.now+60});
    },{payment:o=>planSpell(o,'Guidance'),onApply:(ctx,{payload})=>{
      if(payload.approach.paid)watchLight.walk={...payload.approach,at:ctx.now};
      watchLight.guidance=payload;
    }});
