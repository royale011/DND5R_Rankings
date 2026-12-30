  // Conditional midnight inspection. No response to the players' plan.
  const shiftPlan=[
    ['h8','h7',12], ['h7','threshold',60], ['threshold','threshold',60],
    ['threshold','h7',60], ['h7','h8',12], ['h8','h8',6],
  ];
  const watcher='guard-b';
  world('midnight','h8',(ctx,{index})=>{
    const [from,to,duration]=shiftPlan[index];
    need(at(watcher)===from&&ctx.now===trip.inspection.start+shiftPlan.slice(0,index+1).reduce((n,a)=>n+a[2],0),
         'absent watcher');
    need(ids.every(i=>at(i)!=='threshold'),'scout interrupted');
    return apply(from===to?[]:[transfer(from,to,[watcher],ctx.positions)],{index,from,to,duration});
  },(ctx,{payload:e})=>{
    const z=trip.inspection;
    npc.walkWatch(e.from,e.to);
    if(e.index===2)z.missing=npc.vacantPost();
    z.actions.push({...e,at:ctx.now});
    if(e.index===5){
      need(at(watcher)==='h8'&&z.missing,'no witness');
      z.prior=npc.interior().warned;
      npc.heardNews();
      z.told=ctx.now;
    }else schedule('midnight',ctx.now+shiftPlan[e.index+1][2],{index:e.index+1});
  });
  function planWatch(){
    const start=(deal.route==='split'?11:35)*H;
    need(!trip.inspection&&s.now<start&&ids.every(i=>at(i)!=='threshold'),'overlap');
    trip.inspection={start,watcher,actions:[]};
    schedule('midnight',start+shiftPlan[0][2],{index:0});
  }
