  // This scene tests the already-equipped amulet. A pouch is not a holy symbol.
  const sparkRef='5etools-src/data/class/class-cleric.json#/classFeature/29';
  const resource='cleric-amulet';
  if(proposal.amulet)initialItems.push({id:resource,kind:'item',holder:'cleric'});
  ordinary('divine-spark',sparkRef,o=>{
    const who=o.actorId;
    if(who!=='cleric'||!proposal.amulet||body(who).p.cls!=='Cleric'||!onPerson(resource,who)||
       !channel(who,'main')||body(who).channel<1||!handFree(who)||at(who)!=='g33-rim')return [];
    // Targets in this corridor segment are beside the healer. No free
    // same-room healing across an intervening wall.
    return pcIds.filter(id=>id!==who&&at(id)===at(who)&&full.visible(who,id))
     .map(target=>({target,mode:'heal'}));
  },ctx=>{
    const a=body(ctx.actorId),faces=[1,2].map(()=>lane('spark',ctx.actorId,ctx.attempt.target).die(8));
    need([9,10].includes(level)&&a.channel>0,'missing channel');
    return yes([],{faces,level,wis:a.p.stat[4],target:ctx.attempt.target,balance:a.channel,
       slot:a.slots.slice(),actor:ctx.actorId,from:at(ctx.actorId),to:at(ctx.attempt.target)});
  },(ctx,{payload:p})=>{
    const a=body(p.actor),b=body(p.target),before=health(p.target);
    a.channel--;
    const points=p.faces[0]+p.faces[1]+p.wis;
    const healed=healAmount(b,points);
    if(b.hp>0){
      lifeRecovery.delete(p.target);deathDue.delete(p.target);awaiting.delete(p.target);collapse.delete(p.target);
    }
    notes('spark-receipt',{...p,before,points,healed,after:health(p.target),
      left:a.channel,prone:prone.has(p.target),held:[...held.get(p.target)]});
  });
