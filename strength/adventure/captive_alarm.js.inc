  // Isolate a warning from the extra combatant. The scout is assigned to
  // a perimeter post off the guarded path, never simultaneously in H6.
  const alarmLog=()=>journal().alarm;
  world('runner-arrives','trail',(ctx,{id})=>{
    const r=npc.runners().find(r=>r.id===id);
    need(r&&r.arrivalAt===ctx.now&&r.e.hp>0,'missing scout');
    return apply([transfer('trail','outer-post',[id],ctx.positions)],{id,hp:r.e.hp});
  },(ctx,{payload})=>{
    const {id,hp}=payload;
    npc.postRunner(id,'outer-post');
    journal().alarm={id,hp,post:ctx.now,kind:opt.signal};
    if(opt.signal==='chief')schedule('brief-chief',ctx.now+60,{id});
  });
  world('brief-chief','h8',(ctx,{id})=>{
    need(id===alarmLog().id&&at(id)==='outer-post','unavailable scout');
    return apply([transfer('outer-post','h8',[id],ctx.positions)],{id});
  },(ctx,{payload})=>{
    npc.postRunner(payload.id,'h8');
    alarmLog().reached=ctx.now;
    schedule('heard-news',ctx.now+6,payload);
  });
  world('heard-news','h8',(ctx,{id})=>{
    need(id===alarmLog().id&&at(id)==='h8','remote warning');
    return apply([],{id});
  },(ctx,{payload})=>{
    npc.heardNews();
    alarmLog().heard=ctx.now;
    schedule('return-watch',ctx.now+60,payload);
  });
  world('return-watch','h8',(ctx,{id})=>{
    need(id===alarmLog().id&&at(id)==='h8','no returning scout');
    return apply([transfer('h8','outer-post',[id],ctx.positions)],{id});
  },(ctx,{payload})=>{
    npc.postRunner(payload.id,'outer-post');
    alarmLog().departed=ctx.now;
  });
