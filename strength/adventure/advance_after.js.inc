  // This extension ends BEFORE entering the kennel or approaching the bridge.
  // Nothing below is available to a party still fighting, withdrawing, or
  // facing a loose wolf. Only an actually lit tool enables the interaction.
  let watchLight=null,task=null;
  function litTool(until){
    need(held(striker)==='cleric'&&held('cleric-tinderbox')==='cleric'&&until>s.now,'lost steel');
    light=until;litSteel=true;
  }
  function eligibleHere(id){
    return !s.nativeActive&&here(id,'threshold')&&atWork().includes(id)&&
       journal().post?.operation.stop==='controlled'&&light>s.now&&litSteel&&!!watchLight&&!watchLight.closed;
  }
  function seesKennel(id){
    const a=journal().post.operation.end.players.find(v=>v.id===id);
    return eligibleHere(id)&&a?.hp>0&&a.point[1]===11&&a.point[0]>=10&&a.point[0]<=12;
  }
  localTask('screen-light','Light',id=>task==='screen'&&id==='cleric'&&eligibleHere(id)&&
    held(striker)===id&&held(id+'-tinderbox')===id,()=>apply(),
    ctx=>{watchLight.closed=ctx.now;});
  localTask('settle-wolves','H3',id=>task==='calm'&&seesKennel(id)&&!watchLight.calm,ctx=>{
    const id=ctx.actorId;
    // The four fixed profiles have no training or expertise in Animal Handling.
    // Do not manufacture food from the wagon or anonymously loan a ration.
    const mod=actor(id).p.stat[4];
    need(!hasSkill(id,'Animal Handling'),'check skill source');
    const die=face(seed,20,'H3','soothe',id,'first');
    return apply([],{id,mod,die,dc:15,passed:die+mod>=15,at:ctx.now});
  },(ctx,{payload})=>{watchLight.calm=payload;});
  function finishPost(){
    const o=journal().post.operation;
    const lamp=o.log.find(t=>['lit','uncover'].includes(t.type));
    const v=watchLight={exit:s.now,stop:o.stop,until:light,open:lamp?.at??null,kind:lamp?.type??null,
      closed:null,calm:null,choices:[],actions:[],end:s.now,body:body(),gear:held(striker)};
    trip.follow=v;
    if(o.stop!=='controlled'||!lamp)return;
    need(held(striker)==='cleric'&&light>s.now,'light custody');
    function attempt(id,key,tag){
      task=tag;
      const d=view(id).attempts.find(t=>t.adapterId===key);
      need(d,'no independent action '+key);
      const before=s.now;
      const span=start(id,d);wait(s.now+span);
      const e=lastAction(id);
      need(e?.status==='completion'&&e.actorId===id&&e.adapterId===key&&span===6,'failed follow-up '+key);
      v.actions.push({id,key,before,at:e.at});
      task=null;
    }
    // A conditional entry option, never a reason to enter the room for points.
    v.choices=atWork().filter(seesKennel).map(id=>({id,wis:actor(id).p.stat[4]}));
    if(deal.follow==='parley'&&v.choices.length){
      const best=peer('party',0,'H3-calm',v.choices,a=>a.id,a=>-a.wis);
      attempt(best.id,'settle-wolves','calm');
    }
    if(eligibleHere('cleric'))attempt('cleric','screen-light','screen');
    v.end=s.now;v.after=body();
  }
