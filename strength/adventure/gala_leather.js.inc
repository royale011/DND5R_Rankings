  // Explicit comparison. Only the guide enters the bay to stage the
  // runner's kit. It is not carried in public or used at the same time
  // as Mage Armor. A successful unnoticed visit is a scenario condition.
  const suit='studded', dressing=[];
  need(!rr.ward && rr.stash===true && pc.p.cls==='Ranger' && pc.p.stat[1]===3,'wrong armor');
  gear.push({kind:'item',id:suit,holder:'loan-bag'});
  const signed=(ctx,d)=>dressing.push([clock(),ctx.actorId,ctx.attempt.adapterId,d.payload??null]);
  action('unpack-suit',6,o=>o.actorId===guide&&o.visible.at==='bay'&&o.now+6<reserve&&
      actualDoor(guide)&&pos(suit).holder==='loan-bag'?[{}]:[],{
    sourceRef:CARD,resolve(ctx){
      need(at('loan-bag')==='bay'&&pos('loan-bag').holder===guide&&dressing.length===0,'no bag');
      return {ok:true,apply:true,effects:[custody(suit,'bay','loan-bag',guide)]};
    },apply:signed});
  action('leave-suit',6,o=>o.actorId===guide&&o.visible.at==='bay'&&o.now+6<reserve&&
     pos(suit).holder===guide?[{}]:[],{sourceRef:CARD,
     resolve:ctx=>({ok:true,apply:true,effects:[custody(suit,'bay',guide,null)]}),apply:signed});
  action('return-from-bay',6,o=>o.actorId===guide&&o.visible.at==='bay'&&o.now+6<reserve&&
     actualDoor(guide)&&dressing.length===2&&pos(suit).holder===null&&at(suit)==='bay'?[{}]:[],{
     sourceRef:CARD,resolve:ctx=>move(ctx,'gallery'),apply(ctx,d){onMove(ctx,d);signed(ctx,d);}});
  action('describe-stash',6,o=>o.actorId===guide&&o.visible.at==='gallery'&&o.now+6<reserve&&
     actualDoor(traveler)&&at(traveler)==='gallery'&&dressing.length===3?[{}]:[],{
     sourceRef:CARD,resolve:apply,apply:signed});
  action('retrieve-suit',6,o=>o.actorId===traveler&&o.visible.at==='bay'&&o.now>=close&&
     at(suit)==='bay'&&pos(suit).holder===null&&dressing.length===4?[{}]:[],{
     sourceRef:CARD,resolve:()=>({ok:true,apply:true,effects:[custody(suit,'bay',null,traveler)]}),apply:signed});
  action('don-suit',60,o=>o.actorId===traveler&&o.visible.at==='bay'&&o.now>=close+6&&
     pos(suit).holder===traveler&&dressing.length===5?[{}]:[],{
     sourceRef:CARD,resolve:apply,apply(ctx,d){
       need(at(traveler)==='bay'&&at(suit)==='bay'&&clock()>=dressing[4][0]+60,'no fitting time');
       signed(ctx,d);
     }});
