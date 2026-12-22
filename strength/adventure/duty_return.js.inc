  function standDown(){
    const before=journal().post.operation;
    const order=before.log.find(e=>e.type==='attack'&&e.id==='watch-chief');
    need(order&&before.stop==='out-of-sight','a witness, not an empty doorway');
    trip.recall={at:s.now,witness:order.at,rule:deal.report,actions:[]};
    schedule('reform',s.now+120);
  }
  world('reform','post',ctx=>apply([]),ctx=>{
    const watch=trip.recall;
    const roster=npc.repost();
    watch.roster=roster;watch.assembled=ctx.now;
    const aide=roster.find(r=>r.hp>0&&r.id!=='watch-chief');
    watch.by=deal.report==='stay'?null:aide?.id??(deal.report==='relay'?null:'watch-chief');
    if(!watch.by)return;
    const a=dutyOrder(null,'order','alert-chief',watch.by,'h8',null,0,watch.at);
    watch.reason=basis({observer:watch.by,now:ctx.now,assignment:a,
        signals:[{at:ctx.now,to:watch.by,post:'h8',kind:'order',actionable:true}]});
    need(canGo(watch.reason,{actor:watch.by,alive:roster.some(t=>t.id===watch.by&&t.hp>0),
      here:at(watch.by),from:'threshold',free:!!aide||deal.report==='urgent',route:true,now:ctx.now}),'invalid messenger');
    schedule('alert-run',ctx.now+60,{leg:0});
  });
  const course=[['threshold','h7',60],['h7','h8',12],['h8','h8',6],['h8','h7',12],['h7','threshold',60]];
  world('alert-run','H7',(ctx,{leg})=>{
    const r=trip.recall,[from,to,seconds]=course[leg];
    need(at(r.by)===from&&ctx.now===(r.actions.at(-1)?.at??r.assembled)+seconds,'no report');
    return apply(from===to?[]:[transfer(from,to,[r.by],ctx.positions)],{leg,from,to});
  },(ctx,{payload:e})=>{
    const r=trip.recall;
    r.actions.push({...e,at:ctx.now});
    npc.sentryLeg(r.by,e.from,e.to);
    if(e.leg===2){
      r.duplicate=npc.interior().warned;
      npc.heardNews();r.told=ctx.now;
    }
    if(e.leg<4)schedule('alert-run',ctx.now+course[e.leg+1][2],{leg:e.leg+1});
  });
  function returnVisit(){
    need(!driver&&trip.meeting&&atWork().every(who=>here(who,'junction')),'missing party');
    need(trip.recall&&(!trip.recall.by||trip.recall.actions.length===5),'lost guard');
    trip.first={look:structuredClone(trip.look),contact:structuredClone(journal().post),exit:trip.exit,
      legs:structuredClone(trip.legs),meeting:structuredClone(trip.meeting)};
    trip.withdrawal=null;trip.look=null;preparations.length=0;
    trip.revisit=s.now;
    mark('restart');
  }
