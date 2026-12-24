  // The published map gives a high vent, a passage, an attic stair and a
  // skylight. No edge connects the display or a cleaning closet to the street.
  const rr=expedition, staging=rr.prep, guide=staging.agent, traveler=staging.runner;
  const instrument=staging.resources.native?'kit-examined':'bought-kit';
  const gear=[{id:'loan-bag',kind:'item',holder:guide},
    {id:'rope',kind:'item',holder:'loan-bag'},{id:'hook',kind:'item',holder:'loan-bag'}];
  if(staging.resources.bought)gear.push({id:instrument,kind:'item',holder:guide});
  if(rr.bird)gear.push({id:'owl',kind:'passenger',zone:'pocket'});
  const topology=[['gallery','V15'],['V15','stair'],['stair','loft'],['loft','pane'],
    ['bay','gallery'],['pocket','bay'],['pocket','gallery'],['gallery','vent'],
    ['vent','east-aisle'],['east-aisle','upper-hall'],['upper-hall','stair'],
    ['pane','roof'],['roof','rim'],['rim','street']];
  for(const room of ['gallery','east-aisle','upper-hall'])topology.push([room,'vanished']);
  for(const line of topology)if(!sceneEdges.some(e=>e[0]===line[0]&&e[1]===line[1]))sceneEdges.push(line);
  let peered=false,briefed=false,clearance=false,rig=0,knot=false,fixed=false,picked=false,lifted=false;
  const bookcase=book+'073';
  const canRead=o=>o.now<reserve&&o.visible.at==='gallery'&&o.actorId===traveler;
  action('survey-vent',60,o=>canRead(o)&&!peered?[{}]:[],{
    sourceRef:book+'068',resolve:apply,apply(){peered=true;}});
  action('compare-exits',180,o=>canRead(o)&&peered&&!briefed&&o.visible.people.includes(guide)?[{}]:[],{
    sourceRef:book+'01b',resolve:apply,apply(){briefed=true;}});
  action('loan-kit',6,o=>briefed&&staging.resources.native&&o.now<reserve&&
    guide!=='examined'&&o.actorId==='examined'&&o.visible.people.includes(guide)&&
    pos(instrument).holder==='examined'?[{}]:[],{
      sourceRef:bookcase,resolve:ctx=>({ok:true,effects:[custody(instrument,'gallery','examined',guide)]})});
  action('stay-upstairs',60,o=>o.actorId===guide&&o.visible.at==='gallery'&&briefed&&o.now<reserve?[{}]:[],{
    sourceRef:book+'02a',resolve:ctx=>({ok:true,effects:[transfer(ctx,guide,'V15')]})});
  action('prepare-exit',()=>staging.actions[rig][0]-clock(),o=>{
    if(o.actorId!==guide||!briefed||rig>=staging.actions.length||o.now!==(rig?staging.actions[rig-1][0]:close))return [];
    return [{step:staging.actions[rig][1]}];
  },{sourceRef:bookcase,resolve(ctx){
    const [t,key,mod,dc,faces]=staging.actions[rig];
    const done=!faces||Math.max(...faces)+mod>=dc;
    const held=k=>pos(k).holder===guide;
    const effects=[];
    need(t===clock()&&ctx.attempt.step===key,'uncosted roof action');
    if(key.startsWith('unpack-')){
      const item=key.slice(7);
      need(held('loan-bag')&&pos(item).holder==='loan-bag','wrong bag');
      effects.push(custody(item,at(guide),'loan-bag',guide));
    }else if(key==='walk-to-stairs'){
      need(at(guide)==='V15','unknown stairs');effects.push(transfer(ctx,guide,'stair'));
    }else if(key==='ascend'){
      need(at(guide)==='stair','no stairs');effects.push(transfer(ctx,guide,'loft'));
    }else if(['inspect-skylight','tie','hook','climb'].includes(key)){
      need(at(guide)==='loft'&&(key==='climb'||held('rope')&&held('hook')),'missing climbing kit');
      if(key==='hook'){
        need(knot&&staging.resources.catch&&staging.resources.rope>=30,'no catch');
        if(done)effects.push(custody('hook','loft',guide,null),
          {kind:'transfer',mode:'movement',edgeId:'loft>pane',from:'loft',to:'pane',ids:['hook'],capacity:1,loads:[{id:'hook',units:1}]},
          custody('rope','loft',guide,null));
      }
      if(key==='climb'){
        need(fixed&&at('hook')==='pane'&&at('rope')==='loft'&&staging.resources.rope>=30,'unsupported climb');
        effects.push(transfer(ctx,guide,'pane'));
      }
    }else{
      need(at(guide)==='pane'&&fixed&&held(instrument),'no hands at the skylight');
      if(key==='lift')need(picked,'still locked');
      if(key==='prop')need(lifted,'still closed');
    }
    return {ok:true,apply:true,payload:{key,done},effects,information:[{sourceRef:bookcase,step:key,done,mod:mod??null,dc:dc??null,faces:faces??null}]};
  },apply(_ctx,d){
    const {key,done}=d.payload;
    if(done){
      if(key==='tie')knot=true;
      if(key==='hook')fixed=true;
      if(key==='pick')picked=true;
      if(key==='lift')lifted=true;
      if(key==='prop')clearance=true;
    }
    rig++;
  }});
  // The independently replayed encounter supplies the actions and path,
  // never an objective value. Transfer the same physical item on each edge.
  const mover=rr.bird?'owl':traveler;
  let progress=0;
  const milestones=[];
  const commit=(ctx,event)=>{
    const [t,key,to]=event,from=at(mover);
    need(t===clock()&&rr.path[progress][1]===key,'route timing');
    const effects=[];
    if(key==='launch'){
      need(briefed&&peered&&at(traveler)==='bay'&&able(traveler)&&actualDoor(traveler),'no route to stand');
      if(rr.bird)need(rr.casting&&rr.casting.pet&&rr.casting.consumed===1&&rr.casting.elapsed===4200&&
          rr.casting.slots[1]===member(traveler).actor.slots[0]&&staging.resources.incense===1000,'not summoned');
      effects.push(transfer(ctx,mover,to));
    }else if(key==='take'){
      need(from==='gallery'&&onPedestal&&at(egg)===from&&pos(egg).holder===null,'missing egg');
      effects.push(custody(egg,'gallery',null,mover));
    }else if(key==='lose'){
      need(rr.bird&&pos(egg).holder===mover,'missing physical drop');
      effects.push(custody(egg,from,mover,null),
        {kind:'transfer',mode:'movement',edgeId:from+'>vanished',from,to:'vanished',ids:[mover],capacity:1,loads:[{id:mover,units:1}]});
    }else if(key==='release'){
      need(from==='rim'&&pos(egg).holder===mover&&clearance,'not over street');
      if(rr.bird)effects.push(transfer(ctx,mover,'street'),custody(egg,'street',mover,null));
      else effects.push(custody(egg,from,mover,null),
        {kind:'transfer',mode:'movement',edgeId:'rim>street',from:'rim',to:'street',ids:[egg],capacity:1,loads:[{id:egg,units:1}]});
    }else{
      need(topology.some(([a,b])=>a===from&&b===to),'nonadjacent rooms');
      if(to==='pane'&&!rr.bird)need(fixed&&at('hook')==='pane'&&at('rope')==='loft','no rig');
      if(to==='roof')need(clearance&&picked&&lifted,'closed exit');
      if(to!=='gallery')need(pos(egg).holder===mover,'empty trip');
      effects.push(transfer(ctx,mover,to));
    }
    return {ok:true,apply:true,effects,payload:{t,key,from,to},information:[{sourceRef:CARD,trace:rr.trace,key}]};
  };
  const actualDoor=id=>info.projectDecision(id).facts.some(routeFact);
  world('roof-step',CARD,ctx=>commit(ctx,rr.path[progress]),(ctx,d)=>{
    const {key}=d.payload;
    milestones.push(d.payload);progress++;
    if(key==='take'){
      onPedestal=false;locked=true;alarm=true;
      // The alarm changes the agreed meeting point. Local guards are
      // already in the paid turn trace, not a second simultaneous patrol.
      later('contact-leave',6,{destination:'quill-room'});
    }
  });
  for(const [t]of rr.path)timed(t,'roof-step',CARD);
