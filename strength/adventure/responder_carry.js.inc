  // Explicit upper condition only: the path back toward H1 and a sheltered
  // stop beyond it remain free of pursuit. No short/long rest is granted here.
  let journeyAid=null;
  const availableRescuer=i=>journeyAid&&here(i,'threshold')&&journeyAid.carrier===i&&
      actor(journeyAid.target).stable&&!actor(journeyAid.target).hp&&!actor(journeyAid.target).dead;
  action('carry-clear','movement',o=>yes(availableRescuer(o.actorId)),ctx=>{
    need(availableRescuer(ctx.actorId)&&ctx.now-ctx.startedAt===journeyAid.outbound,'incomplete retreat');
    return apply([transfer('threshold','trail-camp',ids,ctx.positions)],{at:ctx.now});
  },{duration:()=>journeyAid.outbound,channel:'exclusive',onApply:ctx=>{
    journeyAid.sheltered=ctx.now;npc.relocated('trail-camp',ids);
  }});
  action('return-after-care','movement',o=>yes(journeyAid&&journeyAid.carrier===o.actorId&&
    ids.every(id=>here(id,'trail-camp'))),ctx=>apply([transfer('trail-camp','threshold',ids,ctx.positions)]),
    {duration:()=>journeyAid.inbound,channel:'exclusive',onApply:ctx=>{
      journeyAid.back=ctx.now;npc.relocated('threshold',ids);
    }});
  function takeCover(){
    const w=trip.west,patient=ids.filter(id=>!able(actor(id)));
    if(patient.length!==1||w.passed.length||w.pending||w.remainingSnake||(!w.surge&&w.remainingGuard))return false;
    const target=patient[0],a=actor(target);
    if(!a.stable||a.dead||a.hp>0)return false;
    const tile=id=>w.positions[ids.indexOf(id)];
    const adjacent=id=>tile(id).every((v,j)=>Math.abs(v-tile(target)[j])<=1);
    const candidates=ids.filter(id=>able(actor(id))&&adjacent(id)).sort((a,b)=>actor(b).p.stat[0]-actor(a).p.stat[0]);
    if(!candidates.length)return false;
    const carrier=candidates[0];
    // 120 ft including the approach and the covered stopping place. One turn
    // to stow gear and take hold, then half normal speed, walking on return.
    const pace=Math.min(...ids.map(id=>actor(id).p.speed));
    const run={carrier,target,from:tile(carrier),patient:tile(target),pace,at:s.now,
      outbound:6+6*Math.ceil(120/(pace/2)),inbound:6*Math.ceil(120/pace),
      before:body(),stock:{...stock},last:trip.rests.length};
    trip.cover=journeyAid=run;
    paidRoad('carry-clear');
    while(!able(a)&&!a.dead&&s.now<run.sheltered+4*H+60)wait(s.now+60);
    if(!able(a))return false;
    run.awake=s.now;run.recovered=body();
    need(run.last===trip.rests.length&&equal(stock,run.stock),'unearned refresh');
    paidRoad('return-after-care');
    return true;
  }
