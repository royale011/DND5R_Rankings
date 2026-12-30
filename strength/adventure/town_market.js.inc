  // This opportunity exists with or without a receipt for the wagon.
  fieldTask('seek-news','village',()=>!!trip.roadLoss&&!trip.news,60,()=>[],p=>{
    trip.news={at:p.at,missing:'Gundren',trail:'inspect-junction',source:'PaBTSO p16'};
  });
  action('shop-again','wagon-shop',o=>yes(trip.again?.buyer===o.actorId&&
      trip.again?.order&&here(o.actorId,'village')),ctx=>{
    const v=trip.again,t=v.order;
    need(t.items.length&&v.wallet>=t.price&&at(t.seller)==='village'&&
        t.items.every(a=>held(a.code)===t.seller&&!owns(a.id)&&here(a.owner,'village')),'invalid restock');
    need(shop(ctx.startedAt)===ctx.startedAt&&ctx.now===ctx.startedAt+600,'shop hours');
    return apply(t.items.map(a=>custody(a.code,t.seller,a.owner,'village')),
      {from:ctx.startedAt,to:ctx.now,seller:t.seller,price:t.price,before:v.wallet,after:v.wallet-t.price,items:t.items});
  },{channel:'exclusive',duration:()=>600,onApply:(_,{payload})=>{
    const v=trip.again;
    v.wallet=payload.after;v.orders.push(payload);v.order=null;
    for(const a of payload.items){
      need(!replaces.has(a.id),'duplicate purchase');
      replaces.set(a.id,a.code);
      if(a.id==='Arrows (20)')stock.arrows=20;
      if(a.id==='ref-ammo')stock.reserve=20;
      if(a.id==="Healer's Kit")stock.kit=10;

    }
  }});
  function refit(){
    const l=trip.roadLoss;
    need(l&&here('rogue','village')&&!trip.received&&trip.news==null,'town start');
    paidRoad('seek-news');
    const funds=inTown.limit;
    const goods=basket(merchandise,owns,funds);
    const v=trip.again={at:s.now,orders:[],wallet:funds,buyer:'rogue',source:inTown.source,
        debtCp:0,before:body(),beforeStock:{...stock}};
    // Both shops are in town. Extra time for talking and walking between
    // counters is a declared condition, not a special ability of a PC.
    for(const seller of ['barthen','linene']){
      const items=goods.cart.filter(t=>t.shop===seller);
      if(!items.length)continue;
      wait(shop(Math.max(s.nextOwnTurnAt(v.buyer),s.now+300)));
      v.order={items,seller,price:items.reduce((n,t)=>n+t.cp,0)};
      const d=view(v.buyer).attempts.find(o=>o.adapterId==='shop-again');
      need(d,'no local purchase');
      const duration=start(v.buyer,d);wait(s.now+duration);
      need(lastAction(v.buyer)?.status==='completion'&&!v.order,'unpaid purchase '+inTown.arm+' '+seller+' '+JSON.stringify(lastAction(v.buyer)));
    }
    for(const a of goods.cart)need(held(a.id)===a.owner&&at(a.id)==='village','missing stock '+a.id);
    for(const id of ids)defense(id);
    need(v.wallet===goods.unspent,'unbalanced purse');
    if(inTown.source==='credit')v.debtCp=goods.cp;
    if(v.orders.length)wait(s.now+300);
    v.cost=goods.cp;v.done=s.now;
    mark('shopping');
    overnight('village');
    v.awake=s.now;
    v.gear=ids.map((id,i)=>({id,items:entities.filter(e=>s.position(e.id).holder===id).map(e=>e.id),
       ac:actor(id).p.ac,dex:actor(id).p.stat[1],stock:{...stock},hp:actor(id).hp,prepared:[...actor(id).prepared]}));
    v.light=ids.some(id=>held(id+'-torch')===id&&held(id+'-tinderbox')===id)||
          !!view('cleric').attempts.find(d=>d.adapterId==='light');
    v.cut=held('sickle')==='rogue';
    mark('rested-town');
    return true;
  }

  // The robbers have more than enough time to walk back before the party.
  // Sealed goods cannot be reclaimed by passing through the same map zone.
  world('band-away','road',ctx=>{
    const l=trip.roadLoss;
    need(ctx.now===l.hit+600&&ids.every(i=>npc.knockout(i))&&l.robbers.every(i=>at(i)==='junction'),'missing raiders');
    return apply([transfer('junction','trail',l.robbers,ctx.positions)],{at:ctx.now});
  },ctx=>{
    const l=trip.roadLoss;
    l.left=ctx.now; l.company=npc.raiders(l.robbers);
    schedule('band-post',ctx.now+6000);
  });
  world('band-post','trail',ctx=>{
    const l=trip.roadLoss;
    need(l.robbers.every(k=>at(k)==='trail')&&l.left+6000===ctx.now,'lost march');
    return apply([transfer('trail','outer-post',l.robbers,ctx.positions)],{});
  },ctx=>{
    const l=trip.roadLoss;l.outpost=ctx.now;
    for(const id of l.robbers)npc.postRunner(id,'outer-post');
    if(!journal().alarm){
      const [id,hp]=l.company[0];
      journal().alarm={id,hp,post:ctx.now,kind:'chief'};
      schedule('brief-chief',ctx.now+60,{id});
    }
  });
