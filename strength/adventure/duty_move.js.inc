  let evacuation=null;
  function waitingCare(k){
    return !actor(k).dead&&!actor(k).hp&&actor(k).stable&&at(k)==='threshold';
  }
  action('take-companion','movement',o=>yes(evacuation?.next?.by===o.actorId&&
       o.own.state.inventory.freeHand&&here(o.actorId,'threshold')&&waitingCare(evacuation.next.target)),
     ctx=>{
       const step=evacuation.next;
       need(step.by===ctx.actorId&&waitingCare(step.target)&&step.grip&&step.move.paid+step.rise<=step.speed,
            'unavailable hold');
       return apply([],{...step,at:ctx.now,start:ctx.startedAt});
     },{channel:'exclusive',duration:()=>6,onApply:(ctx,{payload})=>{
       npc.prone.delete(ctx.actorId);
       evacuation.pairs.push(payload);evacuation.next=null;
     }});
  function canLeaveTogether(){
    return evacuation?.ready&&evacuation.pairs.every(t=>here(t.by,'threshold')&&waitingCare(t.target))&&
      evacuation.group.every(id=>at(id)==='threshold');
  }
  action('screened-trail','movement',o=>yes(canLeaveTogether()&&o.actorId===evacuation.pairs[0].by),
     ctx=>{
       need(canLeaveTogether()&&ctx.now-ctx.startedAt===evacuation.cost,'movement not paid');
       return apply([transfer('threshold','trail-camp',evacuation.group,ctx.positions)],{at:ctx.now,from:ctx.startedAt});
     },{channel:'exclusive',duration:()=>evacuation.cost,onApply:(ctx,{payload})=>{
       Object.assign(evacuation,payload);
       npc.relocated('trail-camp',evacuation.group);
       for(const t of evacuation.pairs)npc.prone.add(t.target);
       evacuation.ready=false;
     }});
  function movePatients(){
    if(evacuation||!trip.exit||trip.west||!['controlled','tend'].includes(trip.exit.stop)||
        !atWork().every(id=>at(id)==='threshold'&&(able(actor(id))||waitingCare(id))))return false;
    const positions=journal().post.operation.end.players;
    const crew=atWork().map(id=>({id,able:able(actor(id)),stable:actor(id).stable,
      point:positions.find(p=>p.id===id).point,prone:npc.prone.has(id),speed:actor(id).p.speed,
      free:!!view(id).observation.own.state.inventory.freeHand}));
    const plan=partners({crew,grid:deal.grid});
    evacuation=trip.retiring={crew,ordered:s.now,pairs:[],ready:false};
    if(!plan)return false;
    function act(id,action){
      const option=view(id).attempts.find(v=>v.adapterId===action);
      need(option,'care declaration '+id+' '+action);
      const span=start(id,option);wait(s.now+span);
      need(lastAction(id)?.status==='completion','unpaid '+action);
    }
    for(const p of plan){
      evacuation.next=p;act(p.by,'take-companion');
    }
    const crewIds=atWork();
    const port=porters().filter(a=>at(a.id)==='threshold'&&able(a));
    evacuation.group=crewIds.concat(port.map(a=>a.id));
    const speed=Math.min(...plan.map(t=>t.speed/2),...crew.filter(t=>t.able).map(t=>t.speed),...port.map(t=>t.m.speed));
    evacuation.cost=6*Math.ceil(120/speed);
    evacuation.ready=true;
    act(plan[0].by,'screened-trail');
    return true;
  }
