  const wild=opt.path!=='clear';
  const legs=new Map([['junction','snare'],['snare','pit'],['pit','threshold']]);
  const packBlade=()=>'field-'+blade();
  const guideAlong=(from,to)=>opt.path==='traps'&&legs.get(from)===to&&journal().escort?.passed===true;
  const lead=()=>ids.filter(id=>able(actor(id))).sort((a,b)=>
    actor(b).p.mod.Perception-actor(a).p.mod.Perception)[0];
  const blade=()=>npc.custody.available();
  // Take a real abandoned cutting tool for field work, before seeing the
  // first hazard. Only the Rogue handles it. It stays outside the den.
  roadTask('collect','blade',ctx=>{
    const owner=blade(),id=ctx.actorId;
    need(owner&&roomFor(id)>=3&&npc.custody.within(id,owner),'inaccessible blade');
    return apply([{kind:'custody',entityId:packBlade(),fromHolder:owner,toHolder:id,at:'junction'}],
      {at:ctx.now,id,owner,lb:3,room:roomFor(id)});
  },(ctx,{payload})=>{journal().blade=payload;});
  const together=z=>ids.every(id=>able(actor(id))&&at(id)===z)&&wild&&!travel;
  const guiding=z=>journal().escort?.passed===true&&at(journal().capture.target)===z;
  const cutting=z=>!!journal().blade&&held(packBlade())==='rogue'&&at('rogue')===z&&able(actor('rogue'));
  function inspect(z,id){
    if(guiding(z))return {z,id,guide:journal().capture.target,outcome:'bypass'};
    const p=actor(id).p,mod=p.mod.Perception,check=roadRoll(20,z,'notice');
    const result={z,id,mod,check};
    if(mod+check>=15)return {...result,outcome:'seen'};
    const save=roadRoll(20,z,'save'),dex=p.save[1];
    return {...result,save,dex,outcome:save+dex>=10?'saved':z==='snare'?'caught':'fall'};
  }
  const crossing=(z,id)=>together(z)&&journal().legs?.at(-1)?.to===z&&lead()===id;
  action('road-search','captive-trail',o=>{
    const z=o.visible.at;
    return yes(job?.key==='search'&&job.target===z&&crossing(z,o.actorId)&&!journal()[z]);
  },ctx=>apply([],inspect(job.target,ctx.actorId)),{onApply:(ctx,{payload})=>{
    const z=payload.z,a=actor(payload.id);
    journal()[z]={...payload,at:ctx.now,hp:a.hp};
  }});
  action('road-cut','captive-trail',o=>yes(o.actorId==='rogue'&&together('snare')&&
    cutting('snare')&&journal().snare?.outcome==='caught'&&!journal().lowered),ctx=>{
    const lifted=ids.filter(id=>!['rogue',journal().snare.id].includes(id));
    // Project ruling: two allies take the tension on the line while the
    // third cuts it. Clear site, reachable anchor and continuous support.
    need(lifted.length===2&&cutting('snare'),'no spare hands');
    const i=1+(journal().cuts?.length??0);
    const p=actor('rogue').p;
    const mod=p.stat[1];
    const d=roadRoll(20,'snare','slash',i);
    const hit=d===20||d!==1&&d+mod>=11;
    const damage=hit?mod+roadRoll(6,'snare','cut',i)+(d===20?roadRoll(6,'snare','crit',i):0):0;
    return apply([],{lifted,i,d,mod,damage});
  },{onApply:(ctx,{payload})=>{
    (journal().cuts??=[]).push({...payload,at:ctx.now});
    if(payload.damage>=1)journal().lowered=ctx.now;
  }});
  action('road-land','captive-trail',o=>yes(together('pit')&&journal().pit?.outcome==='fall'&&
    journal().pit.id===o.actorId&&!journal().fall),ctx=>{
    const id=ctx.actorId,a=actor(id);
    need(a.hp>0&&!a.con,'unresolved hazard defense');
    const damage=roadRoll(6,'pit','damage');
    return apply([],{id,damage,before:a.hp});
  },{duration:()=>0,onApply:(ctx,{payload})=>{
    const a=actor(ctx.actorId);
    a.hit(payload.damage,h.day.rd[ids.indexOf(ctx.actorId)]);
    npc.prone.add(ctx.actorId);
    journal().fall={...payload,at:ctx.now,after:a.hp};
  }});
  action('road-climb','captive-trail',o=>yes(together('pit')&&journal().fall?.id===o.actorId&&
    !journal().climb&&npc.prone.has(o.actorId)),()=>apply(),
    {channel:'exclusive',duration:o=>6*Math.ceil(.5+20/actor(o.actorId).p.speed),onApply:ctx=>{
      npc.prone.delete(ctx.actorId);journal().climb=ctx.now;
    }});
  action('road-leave','captive-blade',o=>yes(o.actorId==='rogue'&&together('threshold')&&cutting('threshold')),
    ()=>apply([{kind:'custody',entityId:packBlade(),fromHolder:'rogue',toHolder:null,at:'threshold'}]),
    {onApply:ctx=>{journal().stowed=ctx.now;}});
  function hazards(stage,gather){
    const j=journal();
    if(!wild)return true;
    if(stage==='depart'){
      j.ready={at:s.now,body:body()};
      const owner=blade();
      if(owner&&gather('rogue',owner))need(doRoad('rogue','collect'),'blade retrieval');
      return true;
    }
    if(stage==='threshold'){
      j.arrival={at:s.now,body:body()};
      return !cutting(stage)||doRoad('rogue','leave');
    }
    if(stage==='exit')return !j.fall||doRoad(j.fall.id,'climb');
    const id=lead();
    need(doRoad(id,'search',stage),'missing search');
    if(j[stage].outcome==='caught'){
      for(let n=0;n<10&&!j.lowered;n++)if(!doRoad('rogue','cut'))break;
      if(!j.lowered)return false;
      wait(s.now+12);j.released=s.now;
    }
    if(j[stage].outcome==='fall')need(doRoad(id,'land'),'unpaid fall');
    return true;
  }
