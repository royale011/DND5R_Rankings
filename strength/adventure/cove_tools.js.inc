  // The two B5/B6 mundane locks have separate state. The actor has the
  // published Sleight specialization and must still be holding the tools.
  const pickDoor = method('pick-ordinary',toolTrial.train.tools,{
    propose:o=>o.actorId==='scout' && toolTrial.ready() ? o.visible.barriers
      .filter(b=>b.form==='door' && b.touch && !b.open &&
        b.restraints?.some(l=>l.kind==='mundane'&&l.active))
      .map(b=>({target:b.id})) : [],
    precheck(o,d){
      check(this.propose(o).some(x=>x.target===d.target),'no witnessed lock or tools');
      return {channel:'main',duration:6,payment:null};
    },
    resolve(ctx){
      const door=get(ctx.attempt.target);
      check(ctx.actorId==='scout' && toolTrial.ready() && door.locks.length===1 &&
        door.locks[0].kind==='mundane' && door.locks[0].engaged,'changed lock or tool');
      const roll=[toolTrial.dice.die(20),toolTrial.dice.die(20)];
      const total=Math.max(toolTrial.train.floor,...roll)+toolTrial.train.mod;
      return {ok:true,apply:true,payload:{target:door.id,at:ctx.now,roll,total,passed:total>=20}};
    },
    apply(ctx,d){
      toolTrial.rolls.push(d.payload);
      if(d.payload.passed)get(d.payload.target).locks[0].engaged=false;
    }
  });
