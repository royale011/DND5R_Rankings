  // The replacement is a single new squad, never a second warrior/troll.
  // Its staging area is outside all rooms. Until the clock fires it offers
  // no targets, actions, knowledge, keys, or extra occupants.
  const old35=['orc','gnoll'].flatMap(s=>Array.from({length:5},(_,j)=>s+'35-'+(j+1)));
  const replacements=old35.map(i=>'relief-'+i);
  const lead=replacements[0],wing=replacements[5],recon=[lead,wing];
  let turnover=null,arrivedAt=null,patrolAt=null,index=0,alerted=false,openedCell=null;
  const plan=w.proposal.dispatch;
  const route=plan==='entrance'||plan==='column'?'entrance':plan==='court'?'court':'post';
  const detail=plan==='column'?replacements:recon;
  function loss(id){
    if(turnover!==null||!old35.includes(id)||!old35.every(g=>body(g).dead))return;
    turnover=clock()+w.proposal.lag;
    schedule(turnover,{event:'shift'});
    note('squad-lost',{soldiers:old35,arrival:turnover});
  }
  function changeShift(){
    if(arrivedAt!==null||turnover!==clock()||!old35.every(g=>body(g).dead))throw Error('premature relief');
    return move(replacements,'reserve35','post35');
  }
  function muster(){
    arrivedAt=clock();
    for(const id of replacements)hostile.get(id).ready=true;
    note('reinforcements',{ids:replacements,route,observed:'fallen squad in barracks',northClosed:gateState().fieldActive('white35/32')});
    patrolAt=clock()+6;enqueue(patrolAt);
  }
  const file33=['near35','area35','lip35','base34','shard-middle','area34','area33'];
  const file32=['near35','area35','white35-rim','white32-rim','area32','survey-south'];
  const itinerary=route==='entrance'?file33:route==='court'?file32:file33.slice(0,2);
  let orderTo=null;
  const checkCell=[];
  for(let i=0;i<ring.length-1;i++){
    const n=ring[(ring.indexOf('south')+i+1)%ring.length];
    if(n==='d0')checkCell.push('survey-bend');
    checkCell.push('survey-'+n);
  }
  function inspect(id){
    return id===lead&&at(id)==='post35'&&arrivedAt!==null&&able(id)&&
     !body('thayan35').hp&&at('key-35')===at(id)&&gateState().keyLive('key-35')&&
     session().position('key-35').holder===null;
  }
  function registerRelief(npcAction,yes){
    npcAction('relief-pickup','area35',id=>inspect(id)?[{}]:[],
       ctx=>yes([w.pickup('key-35',ctx.actorId,at(ctx.actorId))]),ctx=>{
         held.get(ctx.actorId).add('key-35');
         note('recovered-key',{id:ctx.actorId,point:at(ctx.actorId),item:'key-35'});
       });
    npcAction('relief-open','white-gates',id=>id===lead&&gateState().canApply(id,'key-35','white35/32')?[{}]:[],
       ()=>yes(),ctx=>{gateState().applyKey(ctx.actorId,'key-35','white35/32');
       note('patrol-holds',{id:ctx.actorId,point:at(ctx.actorId),item:'key-35'});},'free');
    npcAction('relief-step','area35',id=>{
      if(!orderTo||!detail.includes(id)||!able(id))return [];
      const edge=edges.find(e=>e.from===at(id)&&e.to===orderTo);
      if(!edge||edge.feet>body(id).speed)return [];
      if(orderTo==='white32-rim'&&gateState().fieldActive('white35/32'))return [];
      return [{to:orderTo}];
    },ctx=>{
      const id=ctx.actorId,from=at(id),to=ctx.attempt.to;
      const feet=edges.find(e=>e.from===from&&e.to===to).feet;
      if(to==='white32-rim'&&gateState().whiteCrossing(id,'white35/32').landing!==to)throw Error('closed white gate');
      return yes([move([id],from,to)],{from,to,feet});
    },(ctx,{payload})=>note('patrol-move',{id:ctx.actorId,...payload}),'movement');
    npcAction('patrol-look','area32',id=>id===lead&&at(id).startsWith('survey-d')?[{}]:[],()=>yes(),
      ctx=>{openedCell=at(ctx.actorId).slice(7);note('guard-search',{id:ctx.actorId,door:openedCell});});
  }
  function nextPatrol(){
    if(!patrolAt||clock()<patrolAt||alerted)return;
    patrolAt=null;
    if(detail.some(g=>!able(g)||intruders.some(j=>able(j)&&visible(g,j)))){
      alerted=true;note('patrol-contact',{posts:detail.map(id=>[id,at(id)])});return;
    }
    if(!index){
      act(lead,['relief-pickup']);
      note('patrol-order',{detail,route,holding:gateState().held('key-35',lead),nearby:body('thayan35').dead});
      if(route==='court'&&!gateState().held('key-35',lead))return;
    }else{
      const n=index-1;
      orderTo=itinerary[n]??(route==='court'?checkCell[n-itinerary.length]:null);
      if(!orderTo)return;
      if(orderTo==='white32-rim'){
        act(lead,['relief-open']);
        if(gateState().fieldActive('white35/32'))return;
        for(const id of [wing,lead])act(id,['relief-step']);
      }else{
        for(const id of detail)act(id,['relief-step']);
      }
      if(!detail.every(id=>at(id)===orderTo))throw Error('unsupported patrol movement '+orderTo);
      if(orderTo.startsWith('survey-d'))act(lead,['patrol-look']);
      const occupants=intruders.filter(j=>able(j)&&detail.some(g=>visible(g,j)));
      if(occupants.length){
        alerted=true;note('patrol-contact',{posts:detail.map(id=>[id,at(id)]),observed:occupants});return;
      }
      if(n+1===itinerary.length+(route==='court'?checkCell.length:0)){
        note('patrol-post',{detail,point:orderTo});orderTo=null;return;
      }
      orderTo=null;
    }
    index++;patrolAt=clock()+6;enqueue(patrolAt);
  }
