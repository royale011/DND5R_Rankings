  // The rendezvous was agreed at the fork. A message is not required for
  // the driver's return, and the expedition does not know the shop's state.
  let returning=false;
  action('look-outside','trail',o=>yes(!!driver&&together('threshold')&&!trip.look&&atWork().includes(o.actorId)),
    ctx=>apply([],{who:ctx.actorId,at:ctx.now,start:ctx.startedAt}),{duration:()=>60,channel:'exclusive',onApply:(ctx,{payload:p})=>{
      const sight=perimeter({post:false,quietLook:true});
      trip.look={...p,crew:atWork(),sight,body:body(),light,stock:{...stock}};
    }});
  action('join-at-fork','wagon-travel',o=>yes(returning&&o.actorId===driver&&here(driver,'village')),ctx=>{
    need(driver===ctx.actorId&&metShop&&at(driver)==='village'&&able(actor(driver))&&
      ctx.now===ctx.startedAt+4*H&&!h.party.rests.state(driver).active,'driver cannot return');
    return apply([transfer('village','junction',[driver],ctx.positions)],
      {start:ctx.startedAt,at:ctx.now,member:driver,from:'village',to:'junction',seconds:4*H});
  },{channel:'exclusive',duration:()=>4*H,onApply:(ctx,{payload})=>{
    trip.meeting={...payload,body:body(),stock:{...stock}};
    npc.relocated('junction',[driver]);
  }});
  function checkMouth(){
    need(driver&&trip.split&&together('threshold')&&light<=s.now,'blind approach');
    paidRoad('look-outside');
    const look=trip.look;
    // Earliest possible return after an eight-hour shift, the walk from
    // town to the fork, then five miles. No oracle for accidents en route.
    const withTeam=camp(look.at,lastDawn)+8*H+4*H+6000;
    const firstAction=look.at;
    const conditions={now:look.at,firstAction,withTeam,withdraw:look.sight.canLeave,
      safeMeeting:true,canHelp:atWork().some(id=>able(actor(id))),
      deadline:deal.window??null};
    const decision=atEntrance(conditions);
    need(['meet','intervene'].includes(decision),'unresolved entrance');
    trip.verdict={conditions,decision};
    return decision;
  }
  function meet(){
    const who=driver,crew=atWork(),campAt=camp(s.now,lastDawn);
    need(who&&trip.verdict.decision==='meet'&&crew.every(i=>here(i,'junction'))&&
         marchTime<=8*H&&s.now<=campAt,'missed road');
    // Start the town rest only after actual acceptance. During this wait
    // the three PCs stay with the two porters at the protected fork.
    wait(campAt);
    need(wholeAtShop()&&trip.received<=campAt&&here(who,'village'),'missing receipt at rest');
    h.party.rests.begin(who,'long',{site:'village'});
    const before=body();
    overnight('junction');
    const finish=h.party.rests.finish(who);
    need(finish.status==='finished'&&h.party.rests.apply(finish.recovery).status==='applied','driver did not rest');
    trip.lodging={from:campAt,to:s.now,who,before,after:body()};
    returning=true;
    const d=view(who).attempts.find(a=>a.adapterId==='join-at-fork');
    need(d,'return not available');const span=start(who,d);wait(s.now+span);
    need(lastAction(who)?.status==='completion'&&trip.meeting?.at===s.now&&ids.every(i=>here(i,'junction')),
      'no reunion');
    returning=false;driver=null;
    // The three others just rested in place. Use the most-travelled living
    // member for the shared limit, not this driver's four hours for everyone.
    marchTime=4*H;
  }
  function wholeAtShop(){
    return metShop&&at('barthen')==='village'&&wagonCrew.every(i=>at(i)==='village'&&held(i)==='barthen')&&
      at('provisions')==='village'&&held('provisions')==='supply-wagon';
  }
