  // A witnessed fall into the printed 10 ft pit. Resolve actual post-combat
  // saves and start a fresh movement budget on the rescuer's own turn.
  const patient=()=>journal().fall?.id;
  const byKit=id=>held("Healer's Kit")===id&&stock.kit>0&&at(id)==='pit'&&able(actor(id));
  const needsAid=()=>patient()&&!actor(patient()).dead&&!actor(patient()).hp&&!actor(patient()).stable;
  localTask('pit-down','movement',id=>byKit(id)&&!!trip.pitCare&&!trip.pitCare.below,
    ()=>apply(),ctx=>{
      const v=trip.pitCare;
      const speed=actor(ctx.actorId).p.speed;
      need(speed>=25&&s.currentTurn(ctx.actorId),'no descent budget');
      v.below=ctx.now;v.movement={approach:5,climb:20,speed};
    },deal.separate?6:0,'movement');
  action('pit-kit',"Healer's Kit",o=>yes(byKit(o.actorId)&&!!trip.pitCare?.below&&needsAid()),
    ctx=>needsAid()?apply():no('patient recovered'),{onApply:ctx=>{
      const a=actor(patient());
      a.stable=true;a.failures=0;a.successes=0;stock.kit--;
      trip.pitCare.applied=ctx.now;npc.trackLife(ctx.now);
    }});
  localTask('pit-up','movement',id=>id===trip.pitCare?.rescuer&&at(id)==='pit'&&trip.pitCare.below&&
    !trip.pitCare.back&&!needsAid(),()=>apply(),ctx=>{trip.pitCare.back=ctx.now;});
  function pitHelp(){
    const who=patient();
    if(!who||actor(who).hp*2>actor(who).p.hp)return true;
    const a=actor(who);
    const v=trip.pitCare={at:s.now,who,hp:a.hp,initial:body(),kit:stock.kit};
    function step(id,key){
      const d=view(id).attempts.find(e=>e.adapterId===key);
      if(!d)return false;
      const spent=start(id,d);wait(s.now+spent);
      const ticket=lastAction(id);need(ticket&&!ticket.modelError,'pit action error');
      return ticket.status==='completion';
    }
    if(needsAid()){
      const id=ids.find(byKit);
      if(!id)return false;
      v.rescuer=id;
      // Both movement and aid have their own time. The target can change
      // during either action. Never expend a kit after a natural recovery.
      need(step(id,'pit-down'),'did not reach patient');
      if(needsAid()&&v.below)step(id,'pit-kit');
      if(needsAid()||a.dead)return false;
      if(v.below)need(step(id,'pit-up'),'rescuer still below');
    }
    if(!a.hp&&!a.stable)return false;
    for(let n=0;!a.hp&&n<241;n++)wait(s.now+60);
    v.awake=s.now;v.kitLeft=stock.kit;v.recovered=a.hp;
    return able(a);
  }
  function recheck(){
    const v=trip.pitCare;
    if(!v)return;
    const who=actor(v.who);
    if(!able(who)||who.hp*2>who.p.hp||!who.hd)return;
    need(ids.every(i=>at(i)==='pit'&&able(actor(i))),'no safe regroup');
    wait(Math.max(s.now,...ids.map(i=>s.nextOwnTurnAt(i))));
    v.from=s.now;v.before=body();
    for(const id of ids)h.party.rests.begin(id,'short');
    wait(s.now+H);
    for(const id of ids){
      const r=h.party.rests.finish(id);
      need(r.status==='finished'&&h.party.rests.apply(r.recovery).status==='applied','missed recovery');
    }
    v.to=s.now;v.after=body();
  }
