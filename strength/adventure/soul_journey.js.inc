  // The reliquary legend and the written ritual are separate facts.
  // The scroll can be taken only after someone found it at the desk.
  let appeal=false,packing=false,loaded=false,paid=false;
  const funeral='cleric',rescuer='wizard',token='rebel-key';
  const canAsk=id=>id===rescuer&&able(id)&&at(id)==='stone32'&&
    full.view(id).seenCasualties.some(([other,status])=>other===funeral&&status==='lost')&&
    communication.some(x=>x.method==='contact-stone'&&x.received&&x.at===clock()&&x.actor===id);
  ordinary('ask-about-restoration',ref('contact-stones'),o=>canAsk(o.actorId)&&!appeal?[{}]:[],
    ()=>yes(),()=>{appeal=true;notes('soul-question',{answer:'laboratory, no method'});},{kind:'exclusive',duration:6});
  const presentBody=id=>id===rescuer&&able(id)&&body(funeral).dead&&at(funeral)===at(id)&&appeal;
  ordinary('leave-pack',REF,o=>presentBody(o.actorId)&&at(rescuer)==='area32'&&!packing&&
    !held.get(rescuer).size&&onPerson(token,rescuer)?[{}]:[],()=>yes(),()=>{
      packing=true;notes('cache-pack',{point:at(rescuer),amount:proposal.load.pack});
    },{kind:'exclusive',duration:12});
  ordinary('lift-body',REF,o=>presentBody(o.actorId)&&packing&&!loaded&&!held.get(rescuer).size&&
     proposal.load.weight<=2*proposal.load.capacity?[{}]:[],()=>yes(),()=>{
       loaded=true;notes('lifted',{atPoint:at(rescuer),weight:proposal.load.weight});
    });
  ordinary('haul-body',REF,o=>{
    const id=o.actorId;
    if(!loaded||!presentBody(id)||held.get(id).size||!current(id)||!turnLease||turnLease.moved!==0)return [];
    const to=nextStep.get(at(id));
    if(!to)return [];
    const fee=edges.find(e=>e.from===at(id)&&e.to===to).feet;
    return fee<=Math.min(moveBudget(id),5)?[{to,channel:'movement'}]:[];
  },ctx=>{
    const from=at(rescuer),to=ctx.attempt.to;
    return yes([moveEffect([rescuer,funeral],from,to)],{from,to});
  },(ctx,{payload})=>{
     turnLease.moved+=5;
     notes('hauled',{...payload,feet:5,round:current(rescuer).id});
  });
  ordinary('offer-load',ref('gatehouse'),o=>loaded&&presentBody(o.actorId)&&!paid&&at(rescuer)==='g31-rim'&&
    (proposal.load.weight<=proposal.load.capacity||proposal.load.liftCounts)&&
    gates.owned(rescuer).includes(token)&&onPerson(token,rescuer)&&!held.get(rescuer).size?[{key:token}]:[],
     ()=>yes([moveEffect([rescuer,funeral],'g31-rim','gatehouse','teleport')]),
     ctx=>{gates.returnGatehouse(rescuer,token,'g31');paid=true;notes('soul-delivery',{carrier:rescuer,key:token,
       condition:proposal.load.liftCounts?'held-load':'carry',possession:onPerson(token,rescuer)});});
  const ledger=()=>({appeal,packing,loaded,paid,watch:clock(),issue:position('ritual-note'),
    key:position(token),carrier:at(rescuer),remains:at(funeral),dead:body(funeral).dead,health:health(funeral),
    slots:holdings(),pack:packing?'area32':at(rescuer)});
