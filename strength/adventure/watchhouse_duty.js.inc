  // The world receives actions and transfers, never a score or the runner's fate.
  const northern='V11-1', keyholder='V1-1', orders=rr.orders, dutyLog=[];
  gear.push({kind:'passenger',id:northern,zone:'cafe'},{kind:'passenger',id:keyholder,zone:'foyer'});
  for(const [from,to] of [['cafe','north-passage'],['north-passage','east-aisle'],
      ['east-aisle','upper-hall'],['upper-hall','stair'],['east-aisle','grand-stair'],
      ['grand-stair','foyer'],['foyer','street']]){
    for(const [a,b] of [[from,to],[to,from]])if(!sceneEdges.some(x=>x[0]===a&&x[1]===b))sceneEdges.push([a,b]);
  }
  const adjacent=(u,v)=>Math.max(...u.map((x,i)=>Math.abs(x-v[i])))===1;
  const atHand=(a,b)=>a===b||a==='upper-hall'&&b==='stair'||a==='east-aisle'&&b==='upper-hall';
  const pc=member(traveler).actor;
  let detainedAt=null, lastSpell=-1, net=true, unlockedGate=false;
  world('watch-duty',CARD,ctx=>{
    const [t,k,id,arg]=orders[dutyLog.length], effects=[];
    need(t===clock(),'duty clock');
    const there=at(traveler), item=pos(egg);
    if(k==='walk'){
      need(!detained.has(traveler)||![guard,traveler].includes(id),'escort split');
      effects.push(transfer(ctx,id,arg));
    }else if(k==='strike'){
      const [ac,face,damage,out,after]=arg;
      need(able(traveler)&&atHand(at(id),there)&&adjacent(arg[5],arg[6])&&damage>=0&&
        (face+3>=ac)===(damage>0)&&out===(damage>=pc.hp)&&after===(out?1:pc.hp-damage),
        'unverified strike');
      if(out){
        need(item.holder===traveler&&item.at===there,'no egg to drop');
        effects.push(custody(egg,there,traveler,null));
      }
    }else if(k==='heal'){
      const [before,after,rolls]=arg;
      need(able(traveler)&&pc.hp===before&&t>lastSpell&&pc.p.stat[4]===3&&
        item.holder===traveler&&rolls.length===2&&rolls.every(d=>Number.isInteger(d)&&d>0&&d<=8)&&
        after===Math.min(12,before+rolls[0]+rolls[1]+3),'invalid cure');
    }else if(k==='secure'){
      need(!detained.has(traveler)&&atHand(at(guard),there)&&
         (arg==='yielded'?able(traveler):arg==='knocked-out'&&unconsciousRunner&&!able(traveler)),
         'a grapple is not custody');
      effects.push(reading(traveler,'detention','detained'));
    }else if(k==='reach'){
      need(id===guard&&detained.has(traveler)&&atHand(at(guard),there)&&at(guard)===arg&&item.at===there,'remote retrieval');
      if(item.holder===traveler){
        need(surrendered.has(traveler),'no handover');
        effects.push(custody(egg,there,traveler,null));
      }
      effects.push({kind:'transfer',mode:'movement',edgeId:there+'>'+arg,from:there,to:arg,
        ids:[egg],capacity:1,loads:[{id:egg,units:1}]});
    }else if(k==='pick'||k==='accept'){
      const owner=k==='pick'?null:traveler;
      need(detained.has(traveler)&&item.at===at(id)&&atHand(at(id),there)&&item.holder===owner&&
        (k==='accept'?surrendered.has(traveler):unconsciousRunner||surrendered.has(traveler)),'no physical custody');
      effects.push(custody(egg,item.at,owner,id));
    }else if(k==='toggle'||k==='unlock'){
      need(id===keyholder&&at(id)==='foyer'&&(k==='toggle'?net:!net&&!unlockedGate),'wrong key');
    }else if(k==='drag'||k==='road'){
      need(detainedAt!==null&&t>detainedAt&&item.holder!==traveler&&item.holder!==null&&
        (arg!=='foyer'||!net)&&(arg!=='street'||unlockedGate),'unpaid escort');
      effects.push(transfer(ctx,id,arg));
      if(k==='road'){
        need(at(guard)===there,'separated escort');
        effects.push(transfer(ctx,traveler,arg));
      }
    }else{
      need(k==='intake'&&there==='watch'&&at(guard)==='watch'&&detained.has(traveler)&&
        item.holder===id&&at(id)===item.at,'missing handoff');
      if(id===guard)effects.push(custody(egg,there,guard,'watch-desk'));
    }
    return {ok:true,apply:true,effects,payload:{t,k,id,arg}};
  },(ctx,d)=>{
    const {t,k,id,arg}=d.payload;
    if(k==='strike'){
      pc.hp=arg[4];
      if(arg[3]){prone.add(traveler);unconsciousRunner=true;}
    }
    if(k==='heal'){
      const old=pc.slots[0],name='Cure Wounds';
      pc.slotTurn=false;
      const cost=pc.can(name,1);
      need(cost&&cost[0]==='slot'&&cost[1]===1&&pc.pay(name,cost)&&pc.slots[0]===old-1,'unpaid cure');
      pc.hp=arg[1];lastSpell=t;
    }
    if(k==='secure'){
      detained.add(traveler);detainedAt=t;
      if(arg==='yielded')surrendered.add(traveler);
    }
    if(k==='toggle')net=false;
    if(k==='unlock')unlockedGate=true;
    dutyLog.push([t,k,id,arg,pc.hp,pc.slots[0],unconsciousRunner]);
  },['detention']);
  for(const [t] of orders)timed(t,'watch-duty',CARD);
