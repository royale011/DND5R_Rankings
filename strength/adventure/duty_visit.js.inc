  // Patrol orders are independent of the party and its travel/rest decisions.
  const dispatchLog=trip.duties=[];
  const received=[];
  const dutyMode=deal.duty;
  const roster=changes(11*H,24*H,END);
  const dueByGuard=new Map();
  let reportedAt=null,contactOpen=null;
  function rosterAt(i){
    if(i>=roster.length)return;
    const order=dutyOrder(roster[i],'handover','watch-'+i,'guard-b','h2');
    schedule('consider-duty',order.due,{order,i,from:'h8'});
  }
  function assignBuddy({who,at,observer,room}){
    if(!['quarter','late'].includes(dutyMode))return;
    if(!observer||dueByGuard.size)return;
    const order=dutyOrder(at+(dutyMode==='quarter'?900:21600),'missing',
      'pair-'+who,observer,'h3',who,0,at);
    dueByGuard.set(who,order);
    schedule('consider-duty',order.due,{order,i:null,from:room});
  }
  function reportBuddy(id,at,room){
    const a=dueByGuard.get(id);
    if(a&&position(a.observer)?.at===room)received.push({from:id,to:a.observer,at,id:a.id,post:a.post});
  }
  const legsToCheck=source=>source==='h8'?[
    ['h8','h7',12],['h7','threshold',60],['threshold','threshold',60],['threshold','h7',60],['h7','h8',12],['h8','h8',6]
  ]:[
    ['h7','threshold',60],['threshold','threshold',60],['threshold','h7',60],['h7','h8',12],['h8','h8',6],['h8','h7',12]
  ];
  world('consider-duty','h8',(ctx,payload)=>apply([],payload),(ctx,{payload})=>{
    const {order,i,from}=payload,now=ctx.now,observer=order.observer;
    const reason=basis({observer,now,assignment:order,receipts:received});
    const facts=npc.dutyStatus(observer);
    const allowed=canGo(reason,{...facts,from,now,route:true,here:at(observer)});
    const z={order,i,reason,from,allowed,actions:[]};
    dispatchLog.push(z);
    if(!allowed){z.status='unavailable';return;}
    schedule('do-duty',now+legsToCheck(from)[0][2],{task:dispatchLog.length-1,index:0});
  });
  world('do-duty','h8',(ctx,{task,index})=>{
    const z=dispatchLog[task],who=z.order.observer;
    const list=legsToCheck(z.from),[from,to,duration]=list[index];
    need(at(who)===from&&ctx.now===z.reason.at+list.slice(0,index+1).reduce((n,t)=>n+t[2],0),
         'guard changed or skipped a turn');
    const act={task,index,from,to,duration};
    // This is the first possible new contact. Do not claim the party has
    // left, have it wait safely, or assume the scout can report unopposed.
    if(to==='threshold'&&from!==to&&ids.some(i=>at(i)==='threshold')&&!travel)
      return apply([],{...act,blocked:true});
    return apply(from===to?[]:[transfer(from,to,[who],ctx.positions)],act);
  },(ctx,{payload:e})=>{
    const z=dispatchLog[e.task],who=z.order.observer;
    const route=legsToCheck(z.from);
    z.actions.push({...e,at:ctx.now});
    if(e.blocked){
      z.status='contact-open';contactOpen=ctx.now;
      return;
    }
    npc.dutyMove(who,e.from,e.to);
    if(e.from==='threshold'&&e.to===e.from){
      z.checked=ctx.now;
      z.vacant=npc.seeEmptyWatch(who);
    }
    if(e.from==='h8'&&e.to===e.from){
      need(at(who)==='h8','reporter absent');
      const prior=npc.interior().warned;
      const result=accept({visible:!!z.checked,confirmed:z.vacant,reported:true,
                            firstAt:reportedAt,at:ctx.now});
      need(prior===(reportedAt!==null),'warning ledger');
      z.status=result.status;
      z.reported=ctx.now;z.first=result.firstAt;
      if(z.status==='new-warning'){npc.heardNews();reportedAt=ctx.now;}
    }
    const next=e.index+1;
    if(next<route.length)schedule('do-duty',ctx.now+route[next][2],{task:e.task,index:next});
    else if(z.status==='unconfirmed'&&z.i!==null)rosterAt(z.i+1);
  });
