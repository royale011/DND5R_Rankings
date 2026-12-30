  const tests=rr.tests, forcedBy=rr.relief, findings=[];
  const [crossed,guardId,arrival,closed,privilege]=forcedBy;
  let didOpen=false;
  need(!privilege&&closed&&tests.length>0&&['ore-guard','ore-partner'].includes(guardId),'not a force attempt');
  function segmentShift(id,from,to,when){
    world(id,CARD,ctx=>{
      need(clock()===when&&at(guardId)===from,'guard not on route');
      if(to==='gallery')need(locked&&didOpen,'entry without opening');
      return {ok:true,apply:true,effects:[transfer(ctx,guardId,to)]};
    },()=>{
      stages.set(guardId,{phase:'responding'});
      findings.push([when,guardId,to]);
    });
    timed(when,id,CARD);
  }
  segmentShift('leave-V10','archaeology','ore',arrival);
  segmentShift('enter-passage','ore','bay',arrival);
  let attempts=0;
  world('force-passage',CARD,()=>{
    const test=tests[attempts], [when,,who,start,roll,ok]=test;
    need(!didOpen&&locked&&when===clock()&&start===arrival&&start<when&&at(guardId)==='bay'&&
      guardId===(who==='V9-1'?'ore-guard':'ore-partner')&&(!attempts||when>tests[attempts-1][0])&&
      Number.isInteger(roll)&&roll>=1&&roll<=20&&(roll+1>=20)===ok,'unpaid attempt');
    return {ok:true,apply:true,payload:test};
  },(_,d)=>{
     didOpen=d.payload[5];attempts++;
     findings.push([clock(),guardId,didOpen?'open':'failed']);
  });
  for(const [when]of tests)timed(when,'force-passage',CARD);
  if(crossed!==null)segmentShift('enter-V13','bay','gallery',crossed);
