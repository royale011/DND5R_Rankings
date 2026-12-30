  // The first stone remains with the guide at the cove. An incoming helper
  // has no report of the exact drop. Check the square only on reaching it.
  const gem='B13-gem';
  const heft=()=>h.load(R)+h.load(S)+160+Number(h.holder(gem)===null);
  const roomForBoth=()=>heft()<=h.strength(R)*15;
  function loose(who) {
    const from=zones.indexOf(at(gem));
    if (from<80 || from>=M || h.holder(gem)!==null || from!==loc(S) ||
        !able(who) || !t(who) || !h.freeHand(who) || !h.availableObject(who))return;
    if(who===S && !prone && !form.active() && h.load(S)+1<=15*h.strength(S)) return {from,who};
    if(who===R && patient.stable && !patient.dead && !patient.hp && known===from &&
      loc(R)===from+1 && roomForBoth() && h.held.get(R).length===0 && visible(loc(R),from) &&
      rule.distance(track[loc(R)],track[from])<=5 && lane(track[loc(R)],track[from],from))
        return {from,who};
  }
  const collect=h.action('recover-gem','project:2D-adjacent-item',o=>
    ([R,S].includes(o.actorId)&&loose(o.actorId))?[{item:gem,channel:'free'}]:[],
    ctx=>{
      const who=ctx.actorId,from=at(gem),to=at(who);
      const effects=who===R?[h.moveEffect([gem],from,to)]:[];
      effects.push({kind:'custody',entityId:gem,at:to,fromHolder:null,toHolder:who});
      return {ok:true,apply:true,effects,payload:{from,to,burden:who===R?heft():h.load(S)+1,capacity:15*h.strength(who)}};
    }, (ctx,{payload})=>{
      h.held.get(ctx.actorId).push(gem);h.refresh();
      bark.push({op:'recover-gem',id:ctx.actionId,who:ctx.actorId,at:clock(),...payload});
    });
