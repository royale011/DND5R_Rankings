  // The small steel remains part of the issued tinderbox. A light handoff
  // transfers that component and prevents re-ignition using the old box.
  let staging=null,litSteel=false;
  const striker='priest-fire-steel';
  entities.push({id:striker,kind:'item',holder:'cleric'});
  localTask('pass-light','Light',id=>id==='cleric'&&staging&&litSteel&&light>s.now&&held(striker)===id,
    ()=>apply(staging.head==='cleric'?[]:[custody(striker,'cleric',staging.head,'h8')]),
    ()=>record('lamp',{from:'cleric',to:staging.head,light}));
  localTask('shade-light','Light',id=>staging?.head===id&&litSteel&&held(striker)===id&&
    held(id+'-tinderbox')===id&&light>s.now,()=>apply(),
    ctx=>{staging.shade=true;record('shade',{id:ctx.actorId});});
  localTask('cross-lip','movement',id=>staging?.head===id&&staging.below[id]?.depth===5&&
    (staging.kind==='torch'?held(id+'-torch')===id:held(striker)===id)&&light>s.now,
    ctx=>apply(staging.kind==='torch'?[custody(ctx.actorId+'-torch',ctx.actorId,null,'h8')]:[]),
    ctx=>record('expose',{id:ctx.actorId,object:staging.kind,uncover:staging.shade,feet:10}),6,'exclusive');
