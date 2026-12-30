  world('road-expiry','captive-Guidance',(ctx,o)=>apply([],o),(ctx,{payload})=>{
    need(ctx.now===journal().guidance.until,'incorrect duration');
    const caster=actor(payload.by);
    if(caster.con==='Guidance')caster.con='';
    trip.expiry=ctx.now;
  });
  function here(id,place){
    return ids.includes(id)&&able(actor(id))&&at(id)===place&&!travel;
  }
  const whole=z=>wagonCrew.every(id=>at(id)===z)&&held('supply-wagon')===null&&held('provisions')==='supply-wagon';
  const wagonStage=(from,to)=>itinerary(plan.order,from,to,trip.received!==null,npc.guide.rescuedAt!==null);
  function fieldTask(id,where,eligible,seconds,commit,applyStep){
    const legal=who=>here(who,where)&&eligible(who);
    action(id,'wagon-'+id,o=>yes(legal(o.actorId)),ctx=>{
      need(legal(ctx.actorId),'lost '+id);
      return apply(commit(ctx),{at:ctx.now,who:ctx.actorId,start:ctx.startedAt});
    },{channel:'exclusive',duration:()=>seconds,onApply:(ctx,{payload})=>{
      trip.receipts.push({...payload,id});applyStep(payload);
    }});
  }
  fieldTask('tether','junction',()=>roadClear()&&!tethered&&whole('junction'),120,
    ()=>[],()=>{tethered=true;});
  fieldTask('retrieve-oxen','junction',()=>tethered&&whole('junction'),120,
    ()=>[],()=>{tethered=false;});
  fieldTask('hand-over','village',()=>whole('village')&&at('barthen')==='village'&&!metShop,
    LOAD,ctx=>{
      need(shop(ctx.startedAt)===ctx.startedAt&&ctx.now===ctx.startedAt+LOAD,'closed trading post');
      return wagonCrew.map(id=>({kind:'custody',entityId:id,fromHolder:null,toHolder:'barthen',at:'village'}));
    },p=>{metShop=true;trip.received=p.at;});
  fieldTask('ask-barthen','village',()=>metShop&&trip.received!==null&&!trip.news,60,
    ()=>[],p=>{trip.news={at:p.at,missing:'Gundren',source:ref('wagon-tip')};});
  function paidRoad(key){
    const id=ids.find(who=>view(who).attempts.some(v=>v.adapterId===key));
    need(id,'missing '+key);
    const d=view(id).attempts.find(v=>v.adapterId===key);
    const span=start(id,d);wait(s.now+span);
    need(lastAction(id)?.status==='completion','incomplete '+key);
  }
  function overnight(place){
    need(!travel&&!s.nativeActive,'rest during movement');
    const crew=ids.filter(k=>!actor(k).dead);
    need(crew.length&&crew.every(k=>here(k,place)),'absent survivor');
    const before=body(),stockBefore=structuredClone(stock),last=lastDawn;
    const from=camp(Math.max(s.now,...crew.map(k=>s.nextOwnTurnAt(k))),last);
    wait(from);
    const duty=[...crew,...porters().filter(a=>at(a.id)===place&&able(a)).map(a=>a.id)].slice(0,4);
    // Four two-hour watches, or a staggered ten-hour camp for three:
    // a bearer takes the first four hours and the other the last four.
    // Each has six hours to sleep plus two of watch in their rest.
    need(place==='village'||duty.length>=3,'no protected stop');
    const rotations=place==='village'?[]:duty.length===4?duty:['bearer1','bearer1',crew[0],'bearer2','bearer2'];
    for(const id of crew)h.party.rests.begin(id,'long');
    for(let i=0;i<4;i++){
      const watcher=rotations[i];
      if(watcher)need(at(watcher)===place,'remote watch');
      if(crew.includes(watcher))h.party.rests.activity(watcher,'light');
      wait(s.now+2*H);
      if(crew.includes(watcher))h.party.rests.activity(watcher,'sleep');
    }
    for(const id of crew){
      const z=h.party.rests.finish(id);
      need(z.status==='finished'&&h.party.rests.apply(z.recovery).status==='applied','recovery denied');
    }
    if(rotations.length===5)wait(s.now+2*H);
    need(equal(stockBefore,stock),'inventory refresh');
    lastDawn=from+8*H;marchTime=0;
    trip.rests.push({place,crew,rotations,last,from,to:s.now,before,after:body(),stock:stockBefore});
  }
  function prepareLastLeg(){
    need(mobile().every(i=>here(i,'junction')),'not back yet');
    if(marchTime+4*H>8*H)overnight('junction');
    if(plan.order==='pursue')paidRoad('retrieve-oxen');
  }
  function acceptGoods(returning){
    if(trip.received!==null)return;
    need(whole('village'),'arrival without the wagon');
    const atGate=s.now;
    const next=shop(Math.max(s.now,...mobile().map(id=>s.nextOwnTurnAt(id))));
    // Wait with the cargo. No spell slot or second paid receipt for waiting.
    wait(next);paidRoad('hand-over');
    trip.waited=next-atGate;
    if(returning){
      paidRoad('ask-barthen');
      overnight('village');
    }
  }
  function recordLeg(leg,now){
    const {from,to,roster,seconds}=leg;
    const delta=['village','snare','pit'].includes(to)||from==='village'||to==='threshold'&&from==='pit'||from==='threshold'&&to==='junction'
      ?seconds-seconds%60:0;
    marchTime+=delta;
    need(marchTime<=8*H,'unresolved extended travel');
    trip.legs.push({from,to,seconds,delta,at:now,spent:marchTime,roster:[...roster],driver:leg.driver??null});
    if(to==='village'&&roster.includes('guide'))trip.safe=now;
  }
  function beforeDen(){
    const signal=!!journal().alarm?.heard;
    trip.threat=shift(s.now,['overdue','alarm'].includes(plan.watch),signal);
    if(trip.threat==='overdue'&&plan.watch==='alarm'){
      npc.heardNews();trip.threat='on-guard';
    }
    trip.h6=s.now;
    trip.ready=body();
    trip.resources=structuredClone(stock);
  }
