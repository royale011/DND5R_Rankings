  // The party has left H2, but the route cannot be treated as cleared until
  // every member reaches the western exit. Log both halves separately.
  let linkPlan=null;
  const linkLog=trip.crossingCare=[];
  action('wrap-gear','turn',o=>yes(linkPlan?.gear?.by===o.actorId&&o.own.state.inventory.freeHand&&
      here(o.actorId,'threshold')),ctx=>{
        const g=linkPlan.gear;
        need(g.by===ctx.actorId&&link.near(g.end,g.to)&&npc.looseAt(g.patient,g.to).includes(g.item),'distant gear');
        return apply([custody(g.item,null,g.patient,'threshold')],{...g,at:ctx.now});
      },{channel:'exclusive',duration:()=>6,onApply:(ctx,{payload})=>{
        linkPlan.equipment.push({...payload});linkPlan.gear=null;
      }});
  action('draw-gear','turn',o=>yes(linkPlan?.draw?.patient===o.actorId&&here(o.actorId,'trail-camp')&&
      held(linkPlan.draw.item)===o.actorId),ctx=>apply([],{when:ctx.now}),
      {channel:'exclusive',duration:()=>6,onApply:(ctx,{payload})=>{
        linkPlan.draw.ready=payload.when;linkPlan.draw=null;
      }});
  action('shuttle-out','movement',o=>yes(linkPlan?.shuttle?.by===o.actorId&&here(o.actorId,'threshold')&&
      actor(linkPlan.shuttle.patient).stable),ctx=>{
       const leg=linkPlan.shuttle;
       need(linkPlan.grips.at(-1).patient===leg.patient&&leg.people.every(k=>at(k)==='threshold')&&
            ctx.now-ctx.startedAt===leg.seconds,'not ready for handoff');
       return apply([transfer('threshold','trail-camp',leg.people,ctx.positions)],{at:ctx.now});
      },{channel:'exclusive',duration:()=>linkPlan.shuttle.seconds,onApply:ctx=>{
         const leg=linkPlan.shuttle;
         npc.relocated('trail-camp',leg.people);npc.prone.add(leg.patient);leg.arrival=ctx.now;
      }});
  action('shuttle-back','movement',o=>yes(linkPlan?.shuttle?.by===o.actorId&&here(o.actorId,'trail-camp')&&
      linkPlan.shuttle.back>0),ctx=>{
        const leg=linkPlan.shuttle;
        need(ctx.now-ctx.startedAt===leg.back&&at('bearer1')==='trail-camp'&&at('bearer2')==='threshold','missing watchers');
        return apply([transfer('trail-camp','threshold',[leg.by],ctx.positions)],{});
      },{channel:'exclusive',duration:()=>linkPlan.shuttle.back,onApply:ctx=>{
        const leg=linkPlan.shuttle;leg.again=ctx.now;npc.relocated('threshold',[leg.by]);
      }});
  const aliveIn=z=>mobile().every(id=>at(id)===z);
  action('reach-companion','movement',o=>yes(linkPlan?.moving&&
       o.actorId===linkPlan.moving.by&&here(o.actorId,'threshold')&&o.own.state.inventory.freeHand),
    ctx=>{
      const step=linkPlan.moving;
      need(step.by===ctx.actorId&&actor(step.patient).stable&&!actor(step.patient).hp&&
           at(step.patient)==='threshold'&&ctx.now-ctx.startedAt===step.reach+6,'no live contact');
      return apply([],{...step,id:ctx.actorId,at:ctx.now,fromTime:ctx.startedAt});
    },{channel:'exclusive',duration:()=>linkPlan.moving.reach+6,onApply:(ctx,{payload})=>{
      linkPlan.grips.push(payload);npc.prone.delete(ctx.actorId);linkPlan.moving=null;
    }});
  action('escort-to-cover','movement',o=>yes(linkPlan?.ready&&linkPlan.by===o.actorId&&aliveIn('threshold')),
     ctx=>{
       const m=linkPlan;
       need(m.grips.length===m.pairs.length&&m.travel===ctx.now-ctx.startedAt&&
         m.grips.every(c=>actor(c.patient).stable&&able(actor(c.by)))&&m.crew.every(id=>at(id)==='threshold'),'broken carry');
       return apply([transfer('threshold','trail-camp',m.crew,ctx.positions)],{});
     },{channel:'exclusive',duration:()=>linkPlan.travel,onApply:ctx=>{
       const m=linkPlan;m.ready=false;m.clearAt=ctx.now;
       npc.relocated('trail-camp',m.crew);
       for(const w of m.grips)npc.prone.add(w.patient);
     }});
  action('escort-back','movement',o=>yes(linkPlan?.awake&&linkPlan.by===o.actorId&&aliveIn('trail-camp')&&foot()),
    ctx=>{
      need(ctx.now-ctx.startedAt===linkPlan.backCost&&linkPlan.crew.every(k=>at(k)==='trail-camp'),'incomplete path');
      return apply([transfer('trail-camp','threshold',linkPlan.crew,ctx.positions)],{});
    },{channel:'exclusive',duration:()=>linkPlan.backCost,onApply:ctx=>{
      npc.relocated('threshold',linkPlan.crew);linkPlan.rejoined=ctx.now;
    }});
  function departWest(){
    const w=trip.west;
    if(!w||w.done||driver||!mobile().length||!foot()||!aliveIn('threshold')||!linkPlan?.rejoined)return false;
    atFoot=true;return true;
  }
  function linkWest(){
    if(!deal.extend)return 'pending';
    const w=trip.west;
    if(!w||w.done||!mobile().length||!mobile().some(id=>able(actor(id)))||!aliveIn('threshold')||
       w.remainingSnake||w.pending||(w.remainingGuard&&!w.earlier&&!w.surge)||w.edgeHolder)return 'pending';
    if(!w.debris&&w.passed.length)return 'pending';
    const members=mobile().map(id=>{
      const i=ids.indexOf(id),a=actor(id);
      return {id,up:!!able(a),stable:!!a.stable&&!a.dead&&!a.hp,hand:able(a)&&view(id).observation.own.state.inventory.freeHand,
        point:w.positions[i].slice(0,2),pace:a.p.speed,rank:Math.max(0,w.passed.indexOf(id)),rise:npc.prone.has(id)?a.p.speed/2:0};
    });
    const watchers=porters().filter(a=>at(a.id)==='threshold'&&able(a)).map(a=>a.id);
    const plan=link.coverPlan(members,deal.grid)??link.shuttle(members,deal.grid,watchers);
    if(!plan)return 'pending';
    if(light<=s.now+plan.travel+180){
      if(!tryLamp())return 'pending';
    }
    const crew=mobile().concat(porters().filter(a=>at(a.id)==='threshold'&&able(a)).map(a=>a.id));
    const by=members.find(m=>m.up).id;
    const m=linkPlan={...plan,members,by,crew,at:s.now,before:body(),stock:structuredClone(stock),
      last:trip.rests.length,grips:[],equipment:[],leave:members.length<4,backCost:6*Math.ceil(120/Math.min(...members.map(a=>a.pace)))+3};
    linkLog.push(m);
    function perform(who,id){
      const opt=view(who).attempts.find(d=>d.adapterId===id);
      need(opt,'no transfer '+id);
      const span=start(who,opt);wait(s.now+span);
      need(lastAction(who)?.status==='completion','unpaid transfer '+id+' '+(lastAction(who)?.reason??''));
    }
    for(const [i,t]of plan.pairs.entries()){
      m.moving=t;perform(t.by,'reach-companion');
      for(const item of npc.looseAt(t.patient,t.to)){
        m.gear={item,by:t.by,patient:t.patient,end:t.end,to:t.to};
        perform(t.by,'wrap-gear');
      }
      if(plan.legs){
        const leg=m.shuttle=plan.legs[i];perform(t.by,'shuttle-out');
        if(leg.back)perform(t.by,'shuttle-back');
        m.shuttle=null;
      }
    }
    if(plan.legs){
      need(crew.every(k=>at(k)==='trail-camp'),'incomplete handoff');
      m.clearAt=s.now;
    }else{m.ready=true;perform(by,'escort-to-cover');}
    while(!foot()&&s.now<m.clearAt+4*H+60)wait(Math.min(s.now+60,m.clearAt+4*H+60));
    if(!foot())return 'pending';
    need(equal(m.stock,stock)&&m.last===trip.rests.length,'shelter refreshed resources');
    m.awake=s.now;m.after=body();
    for(const gear of m.equipment){m.draw=gear;perform(gear.patient,'draw-gear');}
    perform(by,'escort-back');
    if(m.leave)return 'withdraw';
    return 'retry';
  }
  function tryLamp(){
    for(const key of ['light','ignite']){
      for(const who of mobile()){
        if(!here(who,'threshold'))continue;
        const d=view(who).attempts.find(v=>v.adapterId===key);if(!d)continue;
        const dt=start(who,d);wait(s.now+dt);
        if(lastAction(who)?.status==='completion'&&light>s.now+180)return true;
      }
    }
    return false;
  }
  function retire(){
    if(!departWest())return false;
    const travelTo=to=>{
      for(const who of mobile()){
        if(!here(who,to==='junction'?'threshold':'junction'))continue;
        const d=view(who).attempts.find(v=>v.adapterId==='travel-party'&&v.to===to);
        if(d){const dt=start(who,d);wait(s.now+dt);return lastAction(who)?.status==='completion';}
      }
      return false;
    };
    if(!travelTo('junction'))return false;
    const last=linkPlan;
    last.junction=s.now;
    if(marchTime+4*H>8*H&&camp(s.now,lastDawn)+14*H+180>END)return false;
    if(marchTime+4*H<=8*H&&s.now+4*H+180>END)return false;
    prepareLastLeg();
    if(!travelTo('village'))return false;
    last.village=s.now;
    if(!metShop&&shop(s.now+6)+LOAD>END)return false;
    acceptGoods(false);last.signed=trip.received;
    return true;
  }
