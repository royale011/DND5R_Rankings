  // This visit exists only inside the same party clock. No new character
  // or purchase is made at the fork.
  let retrace=null;
  const frontDesk=()=>retrace&&groupAt('h6')&&permissions.accepted&&meeting();
  localTask('give-steel','Light',i=>!!retrace&&i!=='cleric'&&at(i)===at('cleric')&&able(actor('cleric'))&&held(striker)===i,
    ctx=>apply([custody(striker,ctx.actorId,'cleric',at('cleric'))]),
    ctx=>record('back-steel',{id:ctx.actorId}));
  localTask('came-back','h6',i=>frontDesk()&&!retrace.talk,
    ()=>apply(),ctx=>{
      const here=npc.signs();
      const prior=log.find(t=>t.type==='opening').signs;
      const admission=retrace.plan.told,runner=retrace.relay;
      const intel=admission?feedback({message:'aborted',arrived:ctx.now,understood:true,at:ctx.now,from:'participant'}):
        feedback({message:'aborted',arrived:runner?.when,understood:!!runner?.when,at:ctx.now,from:'guard'});
      const view={leader:here.chief,prisoner:here.hostage,aim:true,standing:here.standing,
        fit:here.recovered,earlierLosses:prior.seenLosses,report:intel,injury:intel==='eyewitness'&&runner.injury,proof:false};
      const offer=judgment(view);
      retrace.talk={now:ctx.now,who:ctx.actorId,view,offer};
      record('yeemik',retrace.talk);
    },12,'exclusive');
  localTask('renew','influence',i=>frontDesk()&&retrace.talk?.offer==='hesitant'&&!retrace.check,
    ctx=>{
      const id=ctx.actorId,mod=equipped(id).mod.Persuasion;
      const faces=[0,1].map(j=>face(deal.seed,20,'fork-request',id,j));
      const dc=15;
      return apply([],{faces,id,mod,dc,ok:Math.min(...faces)+mod>=dc});
    },(ctx,d)=>{retrace.check=d.payload;record('renew',retrace.check);});
  localTask('kennel-again','H3',i=>retrace&&atFoot&&groupAt('threshold')&&foot()&&light>s.now+36,
    ctx=>apply([transfer('threshold','h8',mobile(),ctx.positions)]),
    ()=>{npc.relocated('h8',mobile());record('to-kennel',{seconds:36,feet:120});},36,'exclusive');

  // Existing 60 ft stair and 120 ft gallery. Include time to leave and
  // resume the sentry position in H8, plus a separate spoken report.
  const messagePath=[['h8','h7',30],['h7','h6',24],['h6','h6',6],['h6','h7',24],['h7','h8',30]];
  world('pass-report','H7',(ctx,{step})=>{
    const r=retrace.relay,[from,to,elapsed]=messagePath[step];
    need(r.legs.length===step&&at(r.who)===from&&ctx.now===(r.legs.at(-1)?.at??r.sent)+elapsed,'missing messenger');
    return apply(from===to?[]:[transfer(from,to,[r.who],ctx.positions)],{from,to,step,elapsed});
  },(ctx,{payload:t})=>{
    const r=retrace.relay;
    npc.relayLeg(r.who,t.from,t.to);
    r.legs.push({at:ctx.now,...t});
    if(t.step===2&&meeting())r.when=ctx.now;
    record('guard-report',{who:r.who,...t,spoken:!!r.when});
    if(t.step<4)schedule('pass-report',ctx.now+messagePath[t.step+1][2],{step:t.step+1});
  });

  // Upper bridge alternative. A live, aware lookout can go east before
  // the party traverses the 120 ft connection. It remains one actor.
  world('move-watch','H7',ctx=>{
    need(at('bridge-watch')==='threshold'&&npc.liveBridge(),'missing bridge guard');
    return apply([transfer('threshold','h7',['bridge-watch'],ctx.positions)]);
  },ctx=>record('bridge-guard',npc.postBridge(ctx.now)));
