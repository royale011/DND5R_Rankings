  // The player can ask for a hearing or simply comply. Patrol duration is
  // a scenario condition; no duration or future result appears in the menu.
  const rule=rr.oversight;
  need(rule && [0,30,60,'close'].includes(rule.look) &&
    ['accept','exclude'].includes(rule.gear),'unregistered supervision');
  let released=null, watched=null, surrenderedSuit=false;
  const sawPlate=()=>armorHeld()===traveler && at(traveler)==='gallery';
  function looking(){
    return !!contact&&released!==null&&clock()<watched&&at(witness)==='gallery';
  }
  function comply(id){
    return id===traveler && galaChallenge && !spoken && at(witness)==='gallery' &&
      at(id)==='gallery' && available(id)&&able(id)&&!wearing()&&clock()<close;
  }
  action('accept-escort',6,o=>comply(o.actorId)&&!sawPlate()&&o.now+6<close?[{}]:[],{
    sourceRef:book+'022',
    resolve:ctx=>{
      need(comply(ctx.actorId)&&!sawPlate(),'unresolved visible gear');
      return apply();
    },apply:ctx=>{
      released=clock();watched=rule.look==='close'?close:clock()+rule.look;
      galaChallenge=null;
      guestLog('at-gala',{actor:ctx.actorId,officer:witness,place:at(traveler),returned:released});
    }
  });
  action('turn-over-suit',6,o=>comply(o.actorId)&&sawPlate()&&o.now+6<close?[{}]:[],{
    sourceRef:book+'022',
    resolve:ctx=>{
      need(comply(ctx.actorId)&&sawPlate(),'missing property');
      // Only this explicit control accepts voluntary safekeeping.
      const accepted=rule.gear==='accept';
      return {ok:true,apply:true,payload:{accepted},
        effects:accepted?[custody(suit,'gallery',traveler,witness)]:[]};
    },apply(ctx,d){
      surrenderedSuit=d.payload.accepted;
      guestLog('suit-visible',{actor:ctx.actorId,guard:witness,accepted:surrenderedSuit});
      if(!surrenderedSuit)encounter={at:clock(),status:'asked-to-leave',actors:[traveler],
        reason:'Visible armor; no consent to safekeeping. Departure or resistance is unresolved.',sourceRef:book+'022'};
    }
  });
