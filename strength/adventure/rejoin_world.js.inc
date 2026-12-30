  // Observations cost a local action. A general observer cannot see death
  // saving throws or the time remaining on someone's recovery clock.
  const examined=new Map();
  function treatedAlly(id,person,status){
    if(!examined.has(id))examined.set(id,new Map());
    examined.get(id).set(person,status);
  }
  const allyState=g=>body(g).dead?'dead':body(g).hp?'up':body(g).stable?'stable':'dying';
  const patientsNearby=id=>pcIds.filter(t=>t!==id&&at(id)===at(t)&&!body(t).hp&&full.visible(id,t));
  ordinary('bind-wounds',ref('Help'),o=>pcIds.includes(o.actorId)&&handFree(o.actorId)&&channel(o.actorId,'main')?
     patientsNearby(o.actorId).map(target=>({target})):[],ctx=>{
       const actor=ctx.actorId,{target}=ctx.attempt,a=body(actor);
       const roll=allyState(target)!=='dying'?null:lane('aid',actor,target).die(20),mod=a.p.mod.Medicine-2*a.exhaust;
       need(Number.isInteger(mod),'unassigned medicine');
       return yes([],{roll,mod,prior:allyState(target)});
    },(ctx,{payload})=>{
      const actor=ctx.actorId,{target}=ctx.attempt,a=body(target);
      if(payload.prior==='dying'&&payload.roll+payload.mod>=10){
        a.stable=true;a.failures=0;a.successes=0;
        awaiting.delete(target);deathDue.delete(target);collapse.delete(target);
      }
      const status=allyState(target);
      treatedAlly(actor,target,status);
      notes('attended',{actor,target,atPoint:at(actor),status,...payload});
    });
  const knownStatus=id=>[...(examined.get(id)??[])].map(([g,status])=>[g,
    at(id)===at(g)&&full.visible(id,g)&&body(g).hp>0?'up':status]);
  function lookout(id,quietClock=false){
    need(able(id)&&['area31','area32'].includes(at(id))&&!full.view(id).enemies.some(z=>!z.down||z.unstable),'not sheltered');
    const prior=clock(),patients=pcIds.concat(['kelson']).filter(g=>at(id)===at(g)&&
      allyState(g)==='stable'&&(g==='kelson'||examined.get(id)?.get(g)==='stable'));
    need(patients.length,'no known patient');
    const oldLevel=bookAlert;
    const stop=()=>patients.some(g=>allyState(g)!=='stable')||(!quietClock&&bookAlert!==oldLevel)||
      !able(id)||full.view(id).enemies.some(z=>!z.down||z.unstable);
    while(!stop()&&clock()<prior+14400&&clock()+6<horizon)advance(clock()+6);
    notes('kept-watch',{actor:id,since:prior,patients,point:at(id),oldLevel,book:bookAlert});
    return !quietClock&&bookAlert!==oldLevel?'alert':!able(id)||full.view(id).enemies.some(z=>!z.down||z.unstable)?'contact':'update';
  }
  // Preserve the actual order of death saves. Do not give attackers an
  // extra turn when a natural 20 returns an incapacitated actor to play.
  function lastChance(){
    const start=clock();
    if(pcIds.some(able))return;
    while(awaiting.size&&clock()<=start+36){
      const now=clock();
      for(const [id,when] of awaiting)if(when===now){
        settle(id);
        if(able(id))return;
      }
      if(!awaiting.size)return;
      const next=Math.min(...awaiting.values());
      need(next>now,'missed casualty');
      advance(next);
      if(pcIds.some(able))return;
    }
  }

  const whiteId='white35/32';
  ordinary('second-interaction',ref('white-gates'),o=>current(o.actorId)&&channel(o.actorId,'main')&&
    !free(o.actorId)&&gates.canApply(o.actorId,'rebel-key',whiteId)&&gates.fieldActive(whiteId)?[{key:'rebel-key',gate:whiteId}]:[],
    ()=>yes(),ctx=>{gates.applyKey(ctx.actorId,'rebel-key',whiteId);touchKnowledge(ctx,ctx.actorId,'rebel-key');});
