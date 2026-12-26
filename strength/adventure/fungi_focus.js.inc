  const policyMode='@MODE@', eventsByEnemy=[], marks=new Set();
  const choose=(r,round,part,list,prior)=>selection(seed,r.id,round,part,r.xy,list,prior,policyMode,
    record=>eventsByEnemy.push(record));
  function incoming(r,round,kind,key,n){
    const id=JSON.stringify([r.id,round,kind,key]);
    need(!marks.has(id),'repeated enemy die');
    marks.add(id);
    return face(seed,n,'B6-hostile',r.id,round,kind,key);
  }
  function direction(r,round,t){
    const activeTargets=day.party.flatMap((a,i)=>able(a)?[fromPC(i)]:[]);
    // In this room both printed enemy types are immune to fire. Still
    // resolve everyone actually in the area, including fallen characters.
    need(active().every(x=>x.e.m.immune.includes('fire')),'recheck allies in cone');
    const legal=activeTargets.filter(u=>cone(r.xy,u.xy,u.xy));
    if(!legal.length)return t;
    const options=legal.map(u=>({...u,count:activeTargets.filter(v=>cone(r.xy,u.xy,v.xy)).length}));
    return choose(r,round,'cone',options,t.id);
  }
  function secondAttack(r,round,previous){
    if(able(day.party[previous.i]))return previous;
    const threats=day.party.flatMap((a,i)=>able(a)&&near(r.xy,pc[i])?[fromPC(i)]:[]);
    if(threats.length)return choose(r,round,'tail',threats,previous.id);
    // Continuing against a fallen figure is only the fuel control. A
    // conscious opponent out of reach is still a threat.
    const keep=predator()&&concern()&&!day.party.some(able)&&!day.party[previous.i].dead;
    eventsByEnemy.push({part:'down',actor:r.id,round,keep,prior:previous.id});
    return keep?previous:null;
  }
