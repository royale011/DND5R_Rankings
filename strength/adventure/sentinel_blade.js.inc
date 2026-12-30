    // Existing free object interaction to draw; sheathe with the attack.
    // The bow is carried in one hand and does not attack on this turn.
    const knife='shortsword',swordRef='5etools-src/data/items-base.json#/baseitem/179';
    const adjacent=id=>id==='rogue'&&ready(id)&&held.get(id).has(knife)&&session().position(knife).holder===id?
      visibleTargets(id).filter(g=>incoming.includes(g)&&able(g)&&dist(id,g)<=5):[];
    ordinary('blade-aim',ref('Steady Aim'),o=>adjacent(o.actorId).length&&
      ready(o.actorId,'bonus')&&w.unmoved(o.actorId)?[{channel:'bonus'}]:[],
      ()=>yes(),ctx=>{aimed=current(ctx.actorId).id;w.stopMovement(ctx.actorId);note('blade-aim',{actor:ctx.actorId,turn:aimed});});
    ordinary('blade-strike',swordRef,o=>adjacent(o.actorId).map(target=>({target})),ctx=>{
      const id=ctx.actorId,a=body(id),target=ctx.attempt.target,t=current(id).id;
      if(fired===t||!held.get(id).has(knife))throw Error('no weapon');
      const advantage=aimed===t;
      const q=rollAttack(id,target,a.p.stat[1]+a.p.pb-2*a.exhaust,dist(id,target),false,advantage);
      const assist=pcIds.some(g=>g!==id&&able(g)&&dist(g,target)<=5);
      const sneak=q.hit&&(q.edge>0||q.edge===0&&assist);
      const n=(sneak?6:1)*(q.critical?2:1);
      const raw=q.hit?lane('blade',id,target).sum(n,6)+a.p.stat[1]:0;
      const amount=undead(target)?Math.floor(raw/2):raw;
      const hits=amount?[{id:target,amount,by:id,critical:q.critical,type:'piercing',sourceRef:swordRef}]:[];
      return yes(stageHits(hits),{actor:id,t,target,ammo,advantage,assist,sneak,roll:q,n,raw,amount,hits,from:coords(id),to:coords(target)},[q]);
    },(ctx,{payload:z})=>{
      fired=z.t;bell(ctx.actorId,'strike');applyHits(z.hits);w.sheath(ctx.actorId);
      note('blade',{...z,sheathed:!held.get(ctx.actorId).has(knife)});
    });
