  let offerTo=null;
  const feetTo=i=>{
    const players=journal().post.operation.end.players;
    const pos=k=>players.find(q=>q.id===k).point;
    return cellRange(deal.grid,pos('cleric'),pos(i));
  };
  function canGuideH3(target){
    return !!target&&eligibleHere('cleric')&&seesKennel(target)&&feetTo(target)<=5&&
       !actor('cleric').con;
  }
  action('encourage-handler','captive-Guidance',o=>yes(o.actorId==='cleric'&&task==='guidance'&&
    canGuideH3(offerTo)&&spell(o,'Guidance')),ctx=>{
      need(ctx.paid&&offerTo&&seesKennel(offerTo)&&feetTo(offerTo)<=5,'missed touch');
      return apply([],{who:'cleric',target:offerTo,skill:'Animal Handling',distance:feetTo(offerTo),
        at:ctx.now,expires:ctx.now+60});
    },{payment:o=>planSpell(o,'Guidance'),onApply:(ctx,{payload})=>{
      watchLight.guidance=payload;
    }});
