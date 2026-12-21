// Observe committed positions without changing the old continuous path.
  const collisions=[];
  function survey(site,reason,actor,point,exclude=null){
    const people=ids.flatMap((id,i)=>day.party[i].dead?[]:[{id,xy:pc[i],status:able(day.party[i])?'awake':'down'}]);
    const units=active().map(e=>({id:e.id,xy:e.xy,status:'foe'}));
    if(site==='h6'&&!guide.dead)people.push({id:'guide',xy:guide.xy,status:'bound'});
    for(const u of [...people,...units]){
      if(u.id===actor||u.id===exclude)continue;
      const gap=dist(point,u.xy);
      if(gap>=5-1e-8)continue;
      collisions.push([site,reason,actor,u.id,[...point],[...u.xy],u.status,gap]);
    }
  }
