    // The bow takes one hand while carried. The other must be free to
    // draw an arrow and attack. Only the class starting bundle is present.
    const bowReady=id=>id==='rogue'&&ready(id)&&held.get(id).has('shortbow')&&held.get(id).size===1&&
      session().position('quiver').holder===id&&session().position('arrows').holder===id&&ammo>0;
    ordinary('aim-bow',ref('Steady Aim'),o=>bowReady(o.actorId)&&ready(o.actorId,'bonus')&&
      w.unmoved(o.actorId)&&visibleTargets(o.actorId).some(g=>dist(o.actorId,g)<=80)?[{channel:'bonus'}]:[],
      ()=>yes(),ctx=>{aimed=current(ctx.actorId).id;w.stopMovement(ctx.actorId);note('aimed',{actor:ctx.actorId,turn:aimed});});
    ordinary('fire-shortbow',ref('Shortbow'),o=>bowReady(o.actorId)?visibleTargets(o.actorId)
      .filter(g=>dist(o.actorId,g)<=80).map(target=>({target})):[],ctx=>{
      const id=ctx.actorId,{target}=ctx.attempt,a=body(id),t=current(id).id;
      if(fired===t||ammo<=0)throw Error('duplicate arrow');
      const threat=visibleTargets(id).some(g=>able(g)&&dist(id,g)<=5);
      const advantage=aimed===t;
      const roll=rollAttack(id,target,a.p.stat[1]+a.p.pb-2*a.exhaust,dist(id,target),threat,advantage);
      const assist=pcIds.some(g=>g!==id&&able(g)&&dist(g,target)<=5);
      const ambush=roll.hit&&(roll.edge>0||roll.edge===0&&assist);
      const damage=roll.hit?dice.sum((roll.critical?2:1)*(ambush?6:1),6)+a.p.stat[1]:0;
      const hits=damage?[hit(target,damage,'piercing','Shortbow',{by:id,critical:roll.critical})]:[];
      return yes(stageHits(hits),{hits,t,roll,target,assist,threat,advantage,ambush,damage},[roll]);
    },(ctx,{payload:p})=>{
      fired=p.t;ammo--;applyHits(p.hits);note('shoot',{actor:ctx.actorId,ammo,...p});
    });
