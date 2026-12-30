  function defense(id){
    const p=actor(id).p;
    if(p.cls==='Wizard')return;
    const kit=kits.get(id);
    if(!kit.armor||held(kit.armor)!==id||replaces.has(kit.armor)){
      const textile=merchandise.some(g=>g.id===id+'-armor'&&replaces.has(g.id));
      p.ac=10+p.stat[1]+Number(textile)+2*Number(held('Shield')===id);
    }
  }
  world('lost-access','road',ctx=>{
    const loss=trip.roadLoss;
    need(loss&&ctx.now===loss.hit+1&&ids.every(id=>npc.knockout(id)),'interrupted robbery');
    return apply(loss.sealed.filter(g=>g.holder!==null).map(g=>custody(g.id,g.holder,null,'junction')),{});
  },ctx=>{
    const loss=trip.roadLoss;
    loss.removed=ctx.now;
    npc.unclaimed();
  });
  function afterTheft(){
    if(!owns("Healer's Kit"))stock.kit=0;
    if(!owns("Arrows (20)"))stock.arrows=0;
    if('reserve'in stock&&!owns("ref-ammo"))stock.reserve=0;
    for(const id of ids)defense(id);
  }
  function toTown(){
    const b=npc.status();
    need(b.road.finished&&b.road.lost&&b.active.length&&!s.nativeActive&&
      ids.every(id=>npc.knockout(id)&&!actor(id).dead&&actor(id).hp===1)&&whole('junction'),'not the robbery ending');
    const gear=[...loans.map(g=>g.entityId),striker,...entities.filter(e=>e.id==='spellbook').map(e=>e.id)]
        .map(id=>({id,holder:held(id)}));
    const loss=trip.roadLoss={hit:s.now,falls:npc.collapseTimes(),robbers:b.active,crew:body(),
       sealed:gear.filter(g=>!retain(g,inTown.theft)),kept:gear.filter(g=>retain(g,inTown.theft)),
       loanCp:loans.reduce((n,g)=>n+g.replacementCp,0)};
    schedule('lost-access',s.now+1);schedule('band-away',s.now+600);
    const recoveries=loss.recoveries=[];
    const order=loss.falls.map((at,i)=>({id:ids[i],at,i})).sort((a,b)=>a.at-b.at);
    for(const {id,at}of order){
      need(npc.knockout(id)&&actor(id).hd>0,'no hit die for knockout');
      h.party.rests.admitKnockout(id,at);
    }
    wait(loss.hit+1);
    afterTheft();
    for(const {id,i,at:from} of order){
      wait(from+H);
      const before=body()[i];
      need(npc.knockout(id)&&at(id)==='junction'&&before[0]===1&&npc.collapseTimes()[i]===from,'lost rest');
      const done=h.party.rests.finish(id);
      need(done.status==='finished','interrupted');
      const result=h.party.rests.apply(done.recovery);
      const after=body()[i];
      need(result.status==='applied'&&after[2]<before[2]&&after[0]>before[0]&&!actor(id).dead,'no actual recovery '+id+' '+result.status+' '+JSON.stringify(before)+' to '+JSON.stringify(after));
      need(npc.endKnockout(id,s.now,'regained-hit-points')&&able(actor(id)),'still down');
      recoveries.push({id,from,to:s.now,before,after,receipt:result.event.id});
    }
    // Depart on the same six-second observation boundary as the original.
    const turn=loss.hit+Math.ceil((s.now-loss.hit)/6)*6;
    wait(turn);
    need(foot()&&loss.left<=s.now&&ids.every(id=>!npc.knockout(id))&&
        loss.sealed.every(g=>!held(g.id)),'unpaid recovery');
    loss.ready=s.now;
    mark('recovered');
    const id=mobile()[0],go=view(id).attempts.find(a=>a.adapterId==='travel-party'&&a.to==='village');
    need(go,'no unladen walk');
    const elapsed=start(id,go);wait(s.now+elapsed);
    need(lastAction(id)?.status==='completion'&&whole('junction')&&ids.every(k=>here(k,'village'))&&
        loss.sealed.every(g=>at(g.id)==='junction')&&!trip.received,'freight');
    loss.arrival=s.now;
    mark('town');
  }
