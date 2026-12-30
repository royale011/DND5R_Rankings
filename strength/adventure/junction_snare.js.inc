  const bothHere=()=>porters().length===2&&porters().every(p=>at(p.id)==='snare'&&able(p));
  const trapped=id=>mobile().length===1&&mobile()[0]===id&&together('snare')&&bothHere()&&
    journal().snare?.outcome==='caught';
  action('road-hand-blade','captive-blade',o=>yes(job?.key==='hand-blade'&&trapped(o.actorId)&&
    cutter()===o.actorId&&deal.snare==='anchor'&&!journal().lowered),ctx=>
    apply([custody(packBlade(),ctx.actorId,'bearer1','snare')]),
    {onApply:ctx=>{journal().inReach=ctx.now;}});
  action('road-give-back','captive-blade',o=>yes(job?.key==='give-back'&&trapped(o.actorId)&&
    cutter()==='bearer1'&&journal().lowered&&journal().drop),ctx=>
    apply([custody(packBlade(),'bearer1',ctx.actorId,'snare')]),
    {onApply:ctx=>{journal().returned=ctx.now;}});
  action('road-cut','captive-trail',o=>yes(job?.key==='cut'&&trapped(o.actorId)&&
    cutter()===(deal.snare==='anchor'?'bearer1':o.actorId)&&!journal().lowered),ctx=>{
    const anchor=deal.snare==='anchor',who=cutter();
    const helpers=porters();
    const support=helpers.filter(p=>p.id!==who).map(p=>p.id);
    const i=1+(journal().cuts?.length??0);
    // Both porters support the conscious trapped traveler when the
    // tether is within reach. The anchor control grants no safe lowering.
    const bonus=anchor?Math.floor((helpers.find(t=>t.id===who).m.strength-10)/2):actor(who).p.stat[1];
    const first=roadRoll(20,'snare','slash',i);
    const second=anchor?null:roadRoll(20,'snare','restrained',i);
    const d=anchor?first:Math.min(first,second),hit=d===20||d!==1&&d+bonus>=11;
    const damage=hit?Math.max(0,bonus+roadRoll(6,'snare','cut',i)+(d===20?roadRoll(6,'snare','crit',i):0)):0;
    return apply([],{who,support,i,first,second,d,bonus,damage});
  },{onApply:(ctx,{payload})=>{
    (journal().cuts??=[]).push({...payload,at:ctx.now});
    if(payload.damage>=1)journal().lowered=ctx.now;
  }});
