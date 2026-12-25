  // Only the uncontested, previously traversed 32 -> 31 crossing. The five
  // intermediate cells are not exits or teleportation targets for other walks.
  const mover='wizard',patient='cleric',dragLine=['area32','haul1','haul2','haul3','haul4','haul5','area31'];
  const pathRef='XPHB:variantrules.json#/variantrule/117';
  let grasp=null;
  for(let j=1;j<=5;j++)loc(dragLine[j],j<=3?'32':'31',B,[5*j,0,0]);
  for(let j=0;j<6;j++){
    const from=dragLine[j],to=dragLine[j+1];
    edges.push({id:from+'>'+to,from,to,feet:5,carryOnly:true,sourceRef:pathRef});
  }
  const freeLane=()=>['wizard','warlock','rogue'].every(i=>able(i)&&!full.view(i).enemies.some(z=>!z.down))&&
    at('warlock')==='area31'&&full.view('warlock').laboratoryCeasefire;
  ordinary('ward-grip',pathRef,o=>{
    const i=o.actorId;
    if(i!==mover||grasp||!channel(i,'main')||proposal.refuge==='court'||at(i)!=='area32'||
        !handFree(i)||at(patient)!==at(i)||examined.get(i)?.get(patient)!=='stable'||
        !prone.has(patient)||allyState(patient)!=='stable'||!freeLane())return [];
    return [{target:patient}];
  },ctx=>yes([],{from:at(mover),target:patient,turn:current(mover).id,held:[...held.get(mover)],
    cost:1,save:'unconscious',wake:lifeRecovery.get(patient),speed:body(mover).p.speed}),
    (ctx,{payload:d})=>{
      grasp={index:0,mode:proposal.refuge}; notes('ward-grip',d);
    });
  function canPull(i){
    if(i!==mover||!grasp||!current(i)||!turnLease||!handFree(i)||!freeLane()||
      !able(i)||prone.has(i)||at(i)!==dragLine[grasp.index]||at(i)!==at(patient)||allyState(patient)!=='stable')return [];
    const left=moveBudget(i), slow=grasp.mode==='heavy';
    if(left<10||slow&&turnLease.moved>=10)return [];
    // In the slow control, take Dash first for a whole five-foot drag.
    if(slow&&channel(i,'main'))return [];
    return [{channel:'movement',target:patient,to:dragLine[grasp.index+1]}];
  }
  ordinary('ward-haul',pathRef,o=>canPull(o.actorId),ctx=>{
    const from=at(mover),to=ctx.attempt.to;
    const transfer=moveEffect([mover,patient],from,to);
    return yes([transfer],{turn:current(mover).id,from,to,cost:10,feet:5,paid:turnLease.moved+10,
      cap:grasp.mode==='heavy'?10:turnLease.movement,items:transfer.loads.map(x=>x.id),awakeAt:lifeRecovery.get(patient)});
  },(ctx,{payload:d})=>{
    need(grasp&&at(mover)===d.from&&at(patient)===d.from&&d.paid<=d.cap,'failed carry');
    turnLease.moved+=d.cost;
    grasp.index++;
    notes('ward-haul',d);
    if(grasp.index===6){
      grasp=null;notes('ward-release',{actor:mover,patient,point:d.to,stable:allyState(patient),wake:lifeRecovery.get(patient)});
      queue.push({event:'approach-arrival',actor:mover});
      queue.push({event:'approach-arrival',actor:patient});
    }
  },{kind:'movement'});
