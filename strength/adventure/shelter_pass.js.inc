  // Each site is pre-briefed. In the straight passage, the coordinates
  // refer to centres of distinct adjacent lanes, never to hidden enemies.
  const shiftGroup=side=>side==='north'?roster:south;
  const shift=(id,side)=>({kind:'transfer',mode:'teleport',from:zone(id),to:'border-'+side,
      ids:[id],capacity:1,loads:[{id,units:1}]});
  const borderCast=cast('border-flight','Etherealness',o=>{
    if(phase!=='segment'||o.actorId!=='wizard'||!able('wizard'))return [];
    return ['south','north'].filter(side=>exit.flight(side));
  },ctx=>{
    const side=ctx.attempt.target,group=shiftGroup(side);
    need(ctx.attempt.rank===(side==='north'?9:8) && group.length<=3*(ctx.attempt.rank-7),
      'wrong plane fare');
    return {ok:true,apply:true,effects:group.map(id=>shift(id,side)),payload:exit.flight(side)};
  },(ctx,d)=>exit.recordFlight(ctx.actionId,d.payload));
