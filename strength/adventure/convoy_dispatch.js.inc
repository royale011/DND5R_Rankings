  // The driver accepts the whole safe-road itinerary in person. All its events
  // run on the same clock. No remote reports, reactions or spare adventurer.
  let driver=null;
  const atWork=()=>ids.filter(k=>k!==driver);
  const ride=()=>[driver,...wagonCrew];
  const onCart=(road,place)=>wagonCrew.every(k=>at(k)===place)
    &&held('provisions')==='supply-wagon'&&at(road)===place&&able(actor(road))&&freight.legal;
  const wagonLoad=k=>k==='provisions'?freight.lb:k==='supply-wagon'?freight.wagon:0;
  const started=id=>deal.driver===id&&!driver&&here(id,'junction')&&!tethered&&roadClear()&&
    rested&&onCart(id,'junction')&&marchTime===4*H;
  // Get under way together for the first minute. The rescue team leave on
  // their own as soon as they see the wagon safely away.
  action('drive-alone','wagon-drive',o=>yes(started(o.actorId)),ctx=>{
    const i=ctx.actorId,stand=npc.standingDelay([i]);
    need(started(i)&&ctx.now===ctx.startedAt+60+stand,'driver changed');
    return apply([transfer('junction','cart-road',[i,...wagonCrew],ctx.positions,wagonLoad,freight.draft)],
      {driver:i,start:ctx.startedAt,stand,leave:ctx.now,from:body()});
  },{channel:'exclusive',duration:o=>60+npc.standingDelay([o.actorId]),onApply:(ctx,{payload:p})=>{
    driver=p.driver;
    npc.prone.delete(driver);
    trip.split={...p,arrive:p.leave+4*H-60,spent:marchTime+4*H};
    schedule('cart-arrives',trip.split.arrive);
  }});
  world('cart-arrives','wagon-travel',ctx=>{
    need(driver&&onCart(driver,'cart-road')&&ctx.now===trip.split.arrive&&!trip.received,'bad cart clock');
    return apply([transfer('cart-road','village',ride(),ctx.positions,wagonLoad,freight.draft)],
      {at:ctx.now,from:trip.split.leave});
  },ctx=>{
    trip.split.counter=shop(ctx.now);
    schedule('cart-intake',trip.split.counter);
  });
  world('cart-intake','wagon-shop',ctx=>{
    need(ctx.now===trip.split.counter&&shop(ctx.now)===ctx.now&&onCart(driver,'village')
      &&at('barthen')==='village'&&!trip.received,'counter closed');
    return apply([],{by:driver,at:ctx.now});
  },ctx=>schedule('cart-signs',ctx.now+LOAD));
  world('cart-signs','wagon-hand-over',ctx=>{
    need(ctx.now===trip.split.counter+LOAD&&onCart(driver,'village')&&whole('village')
      &&at('barthen')==='village'&&!trip.received,'missing goods');
    return apply(wagonCrew.map(id=>({kind:'custody',entityId:id,fromHolder:null,toHolder:'barthen',at:'village'})),
      {id:'hand-over',start:trip.split.counter,at:ctx.now,who:driver});
  },(ctx,{payload})=>{
    metShop=true;trip.received=ctx.now;trip.receipts.push(payload);
  });
  function depart(){
    if(!deal.driver)return;
    need(ids.includes(deal.driver)&&!driver&&rested,'driver assignment');
    paidRoad('retrieve-oxen');
    paidRoad('drive-alone');
    need(driver===deal.driver&&atWork().length===3,'unpaid departure');
  }
