// DoSI promises the waking gift on presence. The deferred offer is a separate
// project fixture: Sinensa stays in B5 and offers the same item at a later visit.
export function bindMorel({deferred,ids,at,held,hands,nowAble,moving,freeHands,rest,unoccupied,ref,obs,give,yes,apply,accepted,refused,world,action,gap}){
  let awakeAt=null,giftAt=null,giftStatus='pending';
  const offerRef=ref('deferred-gift');
  const receiptReady=id=>at(id)==='b5'&&at('Sinensa')==='b5'&&nowAble(id)&&!moving(id)&&freeHands(id)>0&&!rest(id).active;
  const handoff=id=>give('supplies','Sinensa',id,'b5');
  function receive(id,now){
    giftAt=now;giftStatus='received';hands.get(id).add('supplies');
  }
  function visible(id){
    if(rest(id).active?.activity==='sleep')return {};
    const offered=deferred&&awakeAt!==null&&giftAt===null&&held('supplies')==='Sinensa';
    return {sinensa:awakeAt===null?'unconscious':'awake',
      ...(offered&&{morelOffer:'available',canReceiveMorel:receiptReady(id)&&unoccupied(id)})};
  }

  function bind(isDawnAfterOpening){
    world('sinensa-wakes','ending',ctx=>{
      if(awakeAt!==null||!isDawnAfterOpening(ctx.now))return accepted();
      const present=ids.filter(id=>at(id)==='b5');
      const receiver=present.find(id=>receiptReady(id)&&unoccupied(id))??null;
      const effects=[obs('Sinensa','consciousness','awake')];
      if(receiver){
        if(held('supplies')!=='Sinensa')return refused('Sinensa no longer holds the morel');
        effects.push(handoff(receiver));
      }
      const status=receiver?'received':deferred?'offer-pending':present.length?'present-receipt-unbound':'absent-at-waking';
      return apply(effects,{receiver,status},[{sourceRef:ref('ending'),item:'ruby morel',present,receiver,status,
        ...(deferred&&!receiver&&{offerSourceRef:offerRef})}]);
    },(ctx,{payload})=>{
      awakeAt=ctx.now;giftStatus=payload.status;
      if(payload.receiver)receive(payload.receiver,ctx.now);
      if(giftStatus==='present-receipt-unbound')gap('Present at waking; receipt involving sleep, an active rest, interference or incapacitation needs adjudication',ref('ending'));
    },['consciousness']);
    if(deferred)action('receive-morel','deferred-gift',o=>yes(o.visible.canReceiveMorel),ctx=>{
      if(!receiptReady(ctx.actorId)||held('supplies')!=='Sinensa'||giftAt!==null||awakeAt===null)
        return refused('no live morel offer or eligible receiver');
      return apply([handoff(ctx.actorId)],null,[{sourceRef:offerRef,item:'ruby morel',awakeAt,receiver:ctx.actorId}]);
    },{channel:'exclusive',onApply:ctx=>receive(ctx.actorId,ctx.now)});
  }
  return {bind,visible,get awakeAt(){return awakeAt;},get giftAt(){return giftAt;},get giftStatus(){return giftStatus;},
    lateArrival(){
      giftStatus='late-receipt-unbound';
      gap('Late receipt of Sinensa’s gift is not adjudicated by the waking event',ref('ending'));
    },
    pendingGaps(){
      if(!deferred||giftStatus!=='offer-pending')return [];
      return ids.some(id=>at(id)==='b5'&&nowAble(id)&&rest(id).active?.activity==='light')
        ?[{reason:'Receiving the morel during active light rest is not bound; the offer remains open',sourceRef:ref('rest')}]:[];
    }};
}
