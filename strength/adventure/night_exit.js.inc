  // The entrance, casting, actual hold, roof and hand-off are still
  // processed by the same party. Only the new physical steps are added.
  const night=rr.night, cord=['outer-1','outer-2','outer-3'];
  need(night && night.cost===300 && staging.resources.cash>=staging.resources.spent+night.cost,
    'unfunded descent');
  for(const id of cord) gear.push({kind:'item',id,holder:'loan-bag'});
  let stepIndex=0,downline=false,layout=false,knotCount=0,areaMeasured=false;
  const guard='predators-guard';
  const log=[];
  for(const [a,b] of [['gallery','stall'],['stall','stair'],['rim','line'],['line','street'],['street','side']])
    if(!sceneEdges.some(e=>e[0]===a&&e[1]===b))sceneEdges.push([a,b]);
  action('survey-stall',180,o=>rr.bird&&o.actorId===traveler&&o.visible.at==='gallery'&&
    briefed&&peered&&!areaMeasured&&o.now+180<=reserve?[{}]:[],{
    sourceRef:book+'02a',resolve(ctx){
      return {ok:true,apply:true,effects:[transfer(ctx,traveler,'stall')],
        information:[{sourceRef:CARD,elapsed:180,endpoint:'V15',feet:night.feet}]};
    },apply(){areaMeasured=true;}
  });
  // The old V12 source reserved both posts for flight only.
  // Stop duplicating a crossing guard in routine patrol events.
  if(!rr.bird){
    sceneEdges.push([guard+'-post','east-aisle']);
    world('runner-post',CARD,ctx=>{
      need(at(guard)===guard+'-post'&&stages.get(guard).phase==='routine','another duty');
      return {ok:true,apply:true,effects:[transfer(ctx,guard,'east-aisle')]};
    },()=>stages.set(guard,{phase:'ready'}));
    timed(7500,'runner-post',CARD);
  }
  world('night-step',CARD,ctx=>{
    const e=night.steps[stepIndex], [t,id,key,val,roll,bonus]=e;
    const zone=at(id);
    need(t===clock(),'different turn');
    const effects=[];
    if(key==='unpack'){
      const thing=cord[val];
      need(id===guide&&zone==='roof'&&pos(thing).holder==='loan-bag'&&pos('loan-bag').holder===guide,'wrong bag');
      effects.push(custody(thing,zone,'loan-bag',id));
    }else if(key==='knot'){
      need(id===guide&&zone==='roof'&&val===knotCount&&pos(cord[val]).holder===id&&
        Number.isInteger(roll)&&roll>=1&&roll<=20&&bonus===talents[id].sleight,'invalid knot');
      if(roll+bonus>=10)effects.push(custody(cord[val],zone,id,null));
    }else if(key==='lower'){
      need(layout&&zone==='rim'&&id===guide&&night.line>=130&&knotCount===3,'short line');
    }else if(key==='give-up'){
      need(id===traveler&&at(guard)===zone&&night.response==='submitted'&&
        !detained.has(id)&&pos(egg).holder!==id,'no surrender or no guard');
      effects.push(reading(id,'detention','detained'));
    }else{
      need(key==='move'&&[traveler,guide,guard].includes(id),'not a moving participant');
      if(id===traveler&&rr.bird&&zone==='stall')need(progress>=1&&areaMeasured,'prior Magic action');
      if(id===traveler&&!rr.bird)need(pos(egg).holder!==traveler,'egg goes first');
      if(val==='roof')need(clearance&&fixed,'not open');
      if(val==='line')need(downline,'not rigged');
      effects.push(transfer(ctx,id,val));
    }
    return {ok:true,apply:true,payload:e,effects,information:[{sourceRef:CARD,key,person:id,trace:night.trace}]};
  },(_ctx,d)=>{
    log.push(d.payload);stepIndex++;
    const [,id,verb,val,roll,bonus]=d.payload;
    if(verb==='knot'&&roll+bonus>=10)knotCount++;
    if(id===guide&&val==='rim')layout=true;
    if(verb==='lower')downline=true;
    if(verb==='give-up'){surrendered.add(id);detained.add(id);}
  },['detention']);
  for(const [t] of night.steps)timed(t,'night-step',CARD);
  const departure=()=>({steps:log,downline,knotCount,areaMeasured,guard:pos(guard),
    terminal:clock()===end,held:ids.filter(id=>detained.has(id)),party:ids.map(pos)});
