  // Road actions are committed on the same clock as the carts and H6.
  // Surrender under guard is conditional. No rope, fresh NPC or free heal.
  const opt=deal.captive;
  const journal=()=>npc.custody.observed;
  const onSite=id=>at(id)==='junction'&&able(actor(id))&&roadClear()&&!travel;
  const guardPresent=()=>journal().guard&&onSite(journal().guard.id)&&
    npc.custody.within(journal().guard.id,journal().capture.target);
  const roadRoll=(n,...parts)=>face(seed,n,'1A-road',...parts);
  let job=null,assist=null,spellAid=null,roadSerial=0;
  const readyFor=(id,k)=>job?.id===id&&job.key===k&&onSite(id);
  function roadTask(key,k,resolve,onApply,duration=6){
    action('road-'+key,'captive-'+k,o=>yes(readyFor(o.actorId,key)),
      ctx=>{need(readyFor(ctx.actorId,key),'invalid road assignment');return resolve(ctx);},
      {onApply,duration:()=>duration});
  }
  roadTask('gather','horses',ctx=>apply([],npc.custody.quote(ctx.actorId,job.target,++roadSerial)),
    (ctx,{payload})=>npc.custody.move(payload));
  roadTask('guard','road',ctx=>{
    const cap=journal().capture;
    if(ctx.now>=cap.wake||!npc.custody.within(ctx.actorId,cap.target))return no('no custody before recovery');
    return apply([],{id:ctx.actorId,at:ctx.now,point:npc.custody.position(ctx.actorId)});
  },(ctx,{payload})=>{journal().guard=payload;});
  world('road-awake','road',ctx=>apply([],{at:ctx.now,guarded:!!guardPresent()}),
    (ctx,{payload})=>{journal().awake=payload;});
  const hasSkill=(id,key)=>actor(id).p.trained.has(key);
  const parley=id=>onSite(id)&&journal().awake?.guarded&&guardPresent()&&
    npc.custody.within(id,journal().capture.target);
  roadTask('assist','assist',ctx=>{
    need(parley(ctx.actorId)&&ctx.actorId!==job.target&&hasSkill(ctx.actorId,'Persuasion'),'invalid support');
    return apply([],{target:job.target,by:ctx.actorId,at:ctx.now,expires:ctx.now+6});
  },(ctx,{payload})=>{assist=payload;(journal().help??=[]).push(payload);},0);
  action('road-guidance','captive-Guidance',
    o=>yes(readyFor(o.actorId,'guidance')&&spell(o,'Guidance')&&npc.custody.within(o.actorId,job.target)),
    ctx=>{
      need(ctx.paid&&onSite(job.target)&&npc.custody.within(ctx.actorId,job.target),'unpaid Guidance');
      return apply([],{by:ctx.actorId,target:job.target,skill:'Persuasion',at:ctx.now,until:ctx.now+60});
    },{payment:o=>planSpell(o,'Guidance'),onApply:(ctx,{payload})=>{
      spellAid=payload;journal().guidance=payload;
    }});
  roadTask('question','propose',ctx=>{
    const id=ctx.actorId,request=job.target;
    need(parley(id)&&['location','escort'].includes(request)&&!journal()[request],'invalid or repeated request');
    const helper=assist?.target===id&&parley(assist.by)?assist.by:null;
    const spell=spellAid?.target===id&&onSite(spellAid.by)?spellAid:null;
    const result=ask({request,mod:actor(id).p.mod.Persuasion,helper,at:ctx.startedAt,
      expires:assist?.expires,spell,neutral:opt.talk==='neutral',roll:roadRoll});
    return apply([],{id,...result,end:ctx.now});
  },(ctx,{payload})=>{journal()[payload.request]=payload;assist=null;});
  roadTask('tracks','trail',ctx=>{
    const id=ctx.actorId,mod=actor(id).p.mod.Survival,d20=roadRoll(20,'tracks');
    return apply([],{at:ctx.now,id,mod,d20,dragged:d20+mod>=10});
  },(ctx,{payload})=>{journal().tracks=payload;});
  function doRoad(id,key,target=null){
    job={id,key,target};
    try{
      const d=view(id).attempts.find(v=>v.adapterId==='road-'+key);
      if(!d)return false;
      const cost=start(id,d);wait(s.now+cost);
      const event=lastAction(id);
      need(event&&!event.modelError,'road execution failed '+key);
      return event.status==='completion';
    }finally{job=null;}
  }
  function processCaptive(stage){
    const j=journal(),c=j.capture,cap=c?.target,can=ids.filter(onSite);
    const best=skill=>[...can].sort((a,b)=>actor(b).p.mod[skill]-actor(a).p.mod[skill])[0];
    function gather(id,to){
      if(id===to)return true;
      for(let n=0;n<4&&!npc.custody.within(id,to);n++){
        // A just-awakened owner may have dropped a blade in this square.
        // Recover only a visible, reachable possession before walking away.
        if(n===0&&stage!=='depart'&&['wizard','rogue'].includes(id)){
          for(let j=0;j<4;j++){
            const v=view(id);
            if(!v.observation.visible.looseWeapons.length)break;
            const take=v.attempts.find(d=>d.adapterId==='retrieve-weapon');
            if(!take){wait(s.now+6);continue;}
            const delay=start(id,take);wait(s.now+delay);
            need(lastAction(id)?.status==='completion','weapon recovery');
            (journal().retrievals??=[]).push({at:s.now,id,weapon:take.weapon});
          }
          need(!view(id).observation.visible.looseWeapons.length,'departed before pickup');
        }
        const past=npc.custody.position(id);
        if(!doRoad(id,'gather',to)||equal(past,npc.custody.position(id)))break;
      }
      return npc.custody.within(id,to);
    }
    if(stage==='guard'){
      j.clear=s.now;
      if(!c)return;
      need(s.now<c.wake,'wake during combat requires active opposition');
      schedule('road-awake',c.wake);
      const volunteers=can.map(id=>({id,move:npc.custody.quote(id,cap,roadSerial+1)}));
      volunteers.sort((a,b)=>Number(!npc.custody.within(a.id,cap))-Number(!npc.custody.within(b.id,cap))||
        a.move.feet-b.move.feet);
      for(const {id} of volunteers)if(!j.awake&&gather(id,cap)&&doRoad(id,'guard'))break;
      return;
    }
    if(!['guard','talk'].includes(stage))return hazards(stage,gather);
    need(stage==='talk'&&tracked,'missing inspection');
    need(doRoad(best('Survival'),'tracks'),'no tracker');
    if(!c||!guardPresent()||opt.talk==='silent')return;
    // Allow a short conversation at the secured junction. Poll observations,
    // never use the hidden wake time to select or schedule the next action.
    const deadline=s.now+(opt.wake===3600?3600:300);
    while(!j.awake&&s.now<deadline)wait(s.now+6);
    const id=best('Persuasion');
    if(!j.awake?.guarded||!gather(id,cap))return;
    const other=can.find(a=>a!==id&&a!==j.guard.id&&hasSkill(a,'Persuasion'))??
      can.find(a=>a!==id&&hasSkill(a,'Persuasion'));
    const team=opt.talk!=='alone';
    if(team&&opt.talk!=='no-spell'&&can.includes('cleric')&&
      (j.guard.id!=='cleric'||npc.custody.within('cleric',id))&&gather('cleric',id))
      doRoad('cleric','guidance',id);
    if(team&&other)gather(other,cap);
    need(npc.custody.within(j.guard.id,cap),'unguarded prisoner');
    for(const request of ['location','escort']){
      wait(s.nextOwnTurnAt(id));
      if(team&&other&&parley(other))need(doRoad(other,'assist',id),'unable to assist');
      need(doRoad(id,'question',request),'no attempt');
    }
  }
