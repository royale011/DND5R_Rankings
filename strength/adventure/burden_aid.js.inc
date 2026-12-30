  const load=(id,target)=>shopLoad(c,id,target);
  function viable(id,t) {
    const l=load(id,t);
    return l.method!=='blocked' && !carrying.has(t) && !progress.get(t) && !progress.get(id) &&
      at(id)!==stop && (tried(id,t) || plan==='carry' || plan==='mass'&&!l.drag);
  }
  const lift=aid('aid-lift',viable,(id,target,action)=>{
    const info=load(id,target);
    assert.ok(viable(id,target)&&inReach(id,target)&&!actor(target).hp&&!actor(target).dead);
    carrying.set(id,target);
    logAt('aid-lift',{id,target,action,room:at(target),...info});
  });
  function pace(id, normal) {
    const t=subject(id);
    if(!t)return normal;
    const info=load(id,t);
    assert.ok(info.method!=='blocked');
    return Math.min(normal,info.pace);
  }
