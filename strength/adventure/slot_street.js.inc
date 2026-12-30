  if(name==='Magic Missile'){
    // Only substitute a cantrip at the same legal position and against the
    // same declared target. Retain the movement plan and target priority.
    const observable=view(i), mark=observable.foes.find(f=>f.id===id);
    need(mark&&mark.distance===distance,'unseen target');
    const substitute=observable.spells.includes('Ray of Frost')&&distance<=60&&structureSight(pc,r)==='clear';
    const reach=r.kind==='Fire Giant'?10:5;
    const people=observable.allies.flatMap(t=>{
      if(!t.visible||t.dead)return [];
      const k=byId.get(t.id);
      if(!near(k,r,reach))return [];
      return [{down:t.down,bloodied:2*k.actor.hp<=k.actor.p.hp}];
    });
    name=allocation.attempt(a,{actor:pc.id,target:id,kind:r.kind,at:frame.now,
         round:frame.boundary.round,range:distance,stage:mark.holdingFragment?'carrying':'street'},
         substitute,{bloodied:2*r.actor.hp<=r.m.hp},people,mark.holdingFragment);
    if(name==='Dodge'){
      // The original movement intent is still checked step by step after this action.
      own(i,pc.id,'Dodge',ref('Dodge'),()=>{pc.dodging=currentSpeed(pc)>0;return {until:'next actual owner turn'};});
      return true;
    }
  }
