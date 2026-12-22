  // A teammate may stow only the owner's adjacent dropped weapon, never
  // an item left in another room. Readying it again is a distinct action.
  const usableWeapon=(p,name)=>npc.looseAt(p.target,p.patient).includes(name);
  action('secure-nearby','turn',o=>yes(evacuation?.packing?.by===o.actorId&&o.own.state.inventory.freeHand&&
    here(o.actorId,'threshold')&&waitingCare(evacuation.packing.target)&&
    usableWeapon(evacuation.packing,evacuation.packing.name)),ctx=>{
    const p=evacuation.packing;
    need(p.by===ctx.actorId&&usableWeapon(p,p.name)&&Math.abs(p.move.end[0]-p.patient[0])+
         Math.abs(p.move.end[1]-p.patient[1])===1,'out of reach');
    need(p.move.paid+p.rise<=p.speed,'approach budget');
    return apply([custody(p.name,null,p.target,'threshold')],
      {by:p.by,owner:p.target,name:p.name,start:ctx.startedAt,at:ctx.now,point:p.patient,from:p.move.end,approach:p.move.paid});
  },{channel:'exclusive',duration:()=>6,onApply:(ctx,{payload})=>{
    evacuation.equipment.push({...payload});evacuation.packing=null;
  }});
  action('ready-saved','turn',o=>yes(evacuation?.drawing?.owner===o.actorId&&
    held(evacuation.drawing.name)===o.actorId&&here(o.actorId,'trail-camp')),
    ctx=>apply([],{when:ctx.now}),{channel:'exclusive',duration:()=>6,
    onApply:(ctx,{payload})=>{evacuation.drawing.readied=payload.when;evacuation.drawing=null;}});
  function payMove(id,action){
    const option=view(id).attempts.find(v=>v.adapterId===action);
    need(option,'absent '+action);
    const dt=start(id,option);wait(s.now+dt);
    need(lastAction(id)?.status==='completion','not paid '+action+' '+lastAction(id)?.reason);
  }
  function preparePatient(p){
    for(const name of npc.looseAt(p.target,p.patient)){
      evacuation.packing={...p,name};
      payMove(p.by,'secure-nearby');
    }
  }
  function finishCarry(){
    if(!evacuation?.at||evacuation.complete)return;
    need(evacuation.crew.every(t=>here(t.id,'trail-camp')),'not ready');
    for(const item of evacuation.equipment){
      evacuation.drawing=item;payMove(item.owner,'ready-saved');
    }
    evacuation.complete=s.now;
  }
  action('carry-one','movement',o=>yes(evacuation?.transfer?.by===o.actorId&&here(o.actorId,'threshold')&&
      waitingCare(evacuation.transfer.patient)),ctx=>{
      const item=evacuation.transfer;
      need(item.people.every(k=>at(k)==='threshold')&&ctx.now===ctx.startedAt+item.sec,'lost passenger');
      return apply([transfer('threshold','trail-camp',item.people,ctx.positions)],{...item,at:ctx.now,start:ctx.startedAt});
    },{channel:'exclusive',duration:()=>evacuation.transfer.sec,onApply:(ctx,{payload:e})=>{
      npc.relocated('trail-camp',e.people);npc.prone.add(e.patient);
      evacuation.moves.push(e);evacuation.transfer=null;
    }});
  action('fetch-next','movement',o=>yes(evacuation?.back?.by===o.actorId&&here(o.actorId,'trail-camp')),
    ctx=>apply([transfer('trail-camp','threshold',[ctx.actorId],ctx.positions)],
      {...evacuation.back,start:ctx.startedAt,at:ctx.now}),
    {channel:'exclusive',duration:()=>evacuation.back.sec,onApply:(ctx,{payload:e})=>{
      npc.relocated('threshold',[e.by]);evacuation.moves.push(e);evacuation.back=null;
    }});
  function relayCarry(crew){
    const free=crew.filter(x=>x.able&&x.free);
    const watch=porters().filter(v=>at(v.id)==='threshold'&&able(v));
    if(free.length!==1||watch.length!==2)return false;
    const [carrier]=free;
    const live=crew.filter(x=>x.able);
    if(live.length!==1)return false;
    const legs=[];
    // The porters watch casualties at the two ends. They do not grapple,
    // enter combat, heal or promise to carry an unknown load.
    let patients=crew.filter(x=>!x.able);
    while(patients.length){
      const possible=[];
      for(const t of patients){
        const blocked=new Set(patients.filter(k=>k!==t).map(p=>p.point.join(',')));
        const attempt=partners({crew:[{...carrier,prone:!legs.length&&carrier.prone},t],
          grid:deal.grid,extra:[...blocked].map(v=>v.split(',').map(Number))});
        if(attempt)possible.push(attempt[0]);
      }
      if(!possible.length)return false;
      possible.sort((a,b)=>a.move.paid-b.move.paid);
      legs.push(possible[0]);patients=patients.filter(t=>t.id!==possible[0].target);
    }
    evacuation.moves=[];
    evacuation.watch=watch.map(t=>t.id);
    const id=carrier.id;
    for(const [j,p]of legs.entries()){
      preparePatient(p);
      evacuation.next=p;payMove(id,'take-companion');
      const final=j===legs.length-1;
      const people=[id,p.target,...(j===0?[watch[0].id]:final?[watch[1].id]:[])];
      const pace=Math.min(carrier.speed/2,...watch.map(t=>t.m.speed));
      evacuation.transfer={by:id,people,patient:p.target,sec:6*Math.ceil(120/pace)};
      payMove(id,'carry-one');
      if(!final){
        need(at(watch[0].id)==='trail-camp'&&at(watch[1].id)==='threshold','no watch');
        evacuation.back={by:id,sec:6*Math.ceil(120/carrier.speed)};
        payMove(id,'fetch-next');
      }
    }
    evacuation.at=s.now;
    evacuation.cost=evacuation.moves.reduce((sum,x)=>sum+x.sec,0);
    return true;
  }
