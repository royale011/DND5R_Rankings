  // Keep the first prisoner in the occupied square, out of both the threat
  // set and the runner queue. Losing here does not give the party custody.
  const cp=settings(deal.captive);
  let prisoner=null;
  const observed={turns:[],flight:[],capture:null,clear:null};
  function finishHit(t,amount,who,weapon){
    if(current!=='road'||prisoner||!mercy(cp.rule,weapon,t.e.hp,amount))return damage(t,amount);
    const hpBefore=t.e.hp;
    prisoner=t;t.out=true;t.reaction=false;t.e.sceneDeparted=true;t.e.hp=1;
    observed.capture={target:t.id,by:ids[who],weapon,hpBefore,hpAfter:1,amount,at:frame.now,
      square:[...t.xy],wake:frame.now+cp.wake};
    return {...observed.capture,knocked:true,sourceRef:ref('captive-road')};
  }
  function retreat(r,round){
    const living=road.filter(v=>v.e.hp>0&&!v.escaped).length;
    const ready=active().length;
    const run=(cp.flight==='living'?living:ready)===1;
    if(ready===1)observed.flight.push({at:frame.now,id:r.id,living,ready,round,run});
    return run;
  }
  function approachCaptive(i,goal,round){
    const id=ids[i],a=day.party[i],from=pc[i],standing=prone.has(id)?a.p.speed/2:0;
    const units=frontPeople(id),limit=a.p.speed-standing,desired=5,disengage=false;
    const route=plan('road',deal.grid,from,goal,units,limit,desired,disengage,deal.seed,round,id);
    return {room:'road',actor:id,goal,units,round,limit,desired,disengage,kind:'move',...route};
  }
  const custody={
    observed,
    available:()=>road.find(v=>!v.escaped&&v.e.hp===0&&v.zone==='junction')?.id,
    relocate(to,group){if(prisoner&&group.includes(prisoner.id))prisoner.zone=to;},
    position:id=>[...(road.find(v=>v.id===id)?.xy??pc[ids.indexOf(id)])],
    within:(a,b)=>near(custody.position(a),custody.position(b)),
    quote:(id,target,n)=>approachCaptive(ids.indexOf(id),custody.position(target),n),
    move(step){
      need(current==='road'&&encounters.road.finished&&!encounters.road.lost,'not at road');
      pc[ids.indexOf(step.actor)]=step.point;prone.delete(step.actor);frontLog.push(step);
    }
  };
