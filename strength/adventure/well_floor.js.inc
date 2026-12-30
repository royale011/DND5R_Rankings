  const frontLog=[];
  const distance=(a,b)=>reach(deal.grid,a,b);
  const near=(a,b,d=5)=>a.length===3&&b.length===3?distance(a,b)<=d:dist(a,b)<=d+1e-8;
  const roomPath=(a,b)=>{
    if(a[2]===b[2])return distance(a,b);
    const bottom=a[2]===0?a:b,top=a[2]===0?b:a;
    const ramp=top[2]===5?10:20+(deal.grid==='alternating'?5:0);
    return distance(bottom,stairsBottom)+ramp;
  };
  function frontPeople(actor){
    const player=ids.includes(actor);
    const men=ids.flatMap((id,i)=>{
      if(id===actor||day.party[i].dead)return [];
      const active=able(day.party[i]);
      return [{id,xy:pc[i],block:!player&&active,rough:!player&&!active}];
    });
    const soldiers=active().filter(t=>t.id!==actor).map(t=>({id:t.id,xy:t.xy,block:player}));
    if(current==='h6'&&!guide.dead)men.push({id:'guide',xy:guide.xy,hostage:true});
    return [...men,...soldiers];
  }
  function frontMove(actor,from,goal,limit,desired=5,disengage=false){
    const units=frontPeople(actor),round=frame.boundary.round;
    const moved=plan(current,deal.grid,from,goal,units,limit,desired,disengage,deal.seed,round,actor);
    frontLog.push({kind:'move',room:current,actor,round,goal,units,limit,desired,disengage,...moved});
    return moved;
  }
  function checkLine(room){
    const start=ids[0];
    const units=frontPeople(start);
    validatePosition(room,pc[0],units);
    frontLog.push({kind:'start',room,point:pc[0],units,actor:start});
  }
