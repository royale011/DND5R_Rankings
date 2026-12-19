  // One optional jump in this room, after the gem has actually been identified.
  const grant = h.situation.lunar;
  const strength = Math.max(1,actor.p.stat[4]);
  let charges = strength;
  const leg = h.situation.step;
  function landing(o) {
    if(!ableTo(o)||!identified||!form?.moon||!high()||room.attached(pc).length||
       !channelFree(id,'bonus')||actor.p.level!==10||charges!==strength||
       h.member(id).identity!==grant.identity||h.member(id).selection!==grant.selection) return [];
    const inbound=leg==='in';
    if(inbound ? !(depth===1 && direction===1 && !carry) :
                  !(depth===6 && direction===-1 && landed && holder(stone)===id)) return [];
    const n=inbound?6:1;
    const target=[...cells[n].slice(0,2),inbound?0:5];
    const view=witness(pc.point,target,segment);
    if(!view || room.dark(pc.point)||room.dark(target)||!room.breathing(pc)||
       solid(target)||rule.distance(pc.point,target)>30||
       room.foes.some(u=>u.hp&&!u.on&&footprint(u).some(p=>eq(p,target)))) return [];
    return [{channel:'bonus',to:nodes[n]}];
  }
  const leap=h.action('moonlight-step',grant.ref.sourceId,landing,ctx=>{
    const n=nodes.indexOf(ctx.attempt.to);
    const target=[...cells[n].slice(0,2),n===6?0:5];
    return {...ok(),payload:{n,target,from:[...pc.point],corner:witness(pc.point,target,segment),
      distance:rule.distance(pc.point,target),old:charges,carrying:holder(stone)===id,spent:lease().moved,phase:lease().diagonal??0,
      enemies:room.foes.filter(u=>u.hp&&!u.on).map(u=>[u.id,...u.point])},
      effects:[{...h.moveEffect([id],at(id),ctx.attempt.to),mode:'teleport'}]};
  },(ctx,{payload})=>{
    charges--;
    depth=payload.n;
    landed=depth===6;
    pc.point=point();
    pc.sheltered=false;
    assert.ok(eq(payload.target,pc.point)&&payload.corner&&charges>=0);
    now('leap',{token:ctx.actionId,...payload,charges});
  });
