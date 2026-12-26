  // Same action authority, one paid non-Magic extra action. Use Help
  // before lifting only while both hands are free and the casualty is here.
  const lastSurge = new Map();
  const surgeHelp = {
    ...baseAdapter('surge-help','Action Surge'),
    propose(o) {
      const id=o.actorId,a=actor(id);
      if(a.p.cls!=='Fighter'||a.p.level!==17||!a.surge||lastSurge.get(id)===c.clock()||at(id)===stop)
        return [];
      return lift.propose(o).filter(({target})=>!actor(target).stable);
    },
    precheck(o,d) {
      assert.ok(this.propose(o).some(x=>x.target===d.target));
      // The extra action does not reserve the original main slot.
      return {channel:'free',duration:0,occupancy:0,payment:null};
    },
    resolve:()=>({ok:true,apply:true}),
    apply(ctx) {
      const id=ctx.actorId, a=actor(id), target=ctx.attempt.target;
      assert.ok(a.surge>0&&lastSurge.get(id)!==c.clock()&&openMain(id)&&inReach(id,target));
      a.surge--; lastSurge.set(id,c.clock());
      const die=state.extra('surge-check/'+id+'/'+target,20), mod=a.p.mod.Medicine, success=die+mod>=10;
      if(success)Object.assign(actor(target),{stable:true,successes:0,failures:0});
      logAt('surge-help',{id,target,action:ctx.actionId,die,mod,success,left:a.surge,room:at(id)});
    },
  };
