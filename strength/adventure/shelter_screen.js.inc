  const enclose=()=>{
    const offsets=[-1.25,1.25];
    const centres=offsets.flatMap(x=>offsets.flatMap(y=>offsets.map(z=>[x,y,z])));
    centres.pop();
    return {radius:5,height:12.5,roomHeight:20,feet:40,centres};
  };
  const seal=cast('seal-skulls','Wall of Force',o=>
    phase==='prior' && o.actorId==='wizard' && able(o.actorId)?['south-air']:[],
    ctx=>({ok:true,apply:true}),ctx=>{need(ctx.attempt.rank===5,'wall fare');});
  const mend=cast('mend-party','Mass Heal',o=>
    phase==='prior' && o.actorId==='cleric' && able(o.actorId)?['packed']:[],
    ctx=>({ok:true,apply:true}),ctx=>{
      need(ctx.attempt.rank===9,'not Mass Heal');
      for(const id of roster)healAmount(member(id).actor,175);
    });
  const copyHeal=unusual('mend-ally','Heal','wish','wizard',
    ()=>phase==='prior'&&!member('cleric').actor.dead&&member('cleric').actor.hp===0,'cleric');
  copyHeal.apply=ctx=>{
    need(ctx.paid&&ctx.actorId==='wizard','missing Wish');
    healAmount(member('cleric').actor,70);
  };
