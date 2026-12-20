  // A different place to start the same, single limited-use recovery.
  const march={cure:[],answer:null,patron:null};
  function onApproach(){
    return phase==='prior' && roster.every(k=>able(k)&&zone(k)==='prior');
  }
  const flying=cast('library-flight','Fly',o=>
    onApproach() && o.actorId==='warlock'?['threshold']:[],
    ctx=>({ok:true,apply:true}),ctx=>need(ctx.attempt.rank===5,'bad passenger limit'));
  const tend=cast('tend-scout','Cure Wounds',o=>
    onApproach() && o.actorId==='cleric' && member('rogue').actor.hp<member('rogue').actor.p.hp ?
      ['rogue']:[],()=>({ok:true,apply:true}),ctx=>{
    const pc=member('rogue').actor;
    const prior=pc.hp, rank=ctx.attempt.rank, mod=member('cleric').actor.p.prime;
    const dice=Array.from({length:2*rank},(_,i)=>musterRoll(seed,8,'road-heal',march.cure.length,i));
    healAmount(pc,dice.reduce((a,b)=>a+b,mod));
    march.cure.push({prior,rank,mod,dice,after:pc.hp});
  });
  function inquire(who,route){
    const x=unusual('riddle-'+who,'Divination',route,who,()=>onApproach()&&!march.answer,'7');
    x.apply=ctx=>{
      need(ctx.paid && ctx.attempt.rank===4,'unpaid question');
      march.answer={who,route,at:clock(),ticket:ctx.actionId};
    };
    return x;
  }
  const approach=[flying,tend,inquire('wizard','wish'),inquire('cleric','intervention'),
    priorAction('inspect-ward','Study','main')];
  function patron(){
    const pc=member('warlock').actor;
    need(!active && onApproach() && pc.p.cls==='Warlock' && pc.p.level>=9 &&
      pc.prepared.has('Contact Other Plane') && inventory.forActor('warlock').read().canSpeak &&
      !pc.con && !march.patron,'patron unavailable');
    // A full uninterrupted minute. No other activity, spell slot or saving throw.
    const start=clock(),prior=pc.slots.slice();
    march.patron={start,prior,feature:'Contact Patron',questions:1};
    waitOutside(60);
    need(clock()===start+60 && onApproach() && equal(pc.slots,prior),'lost contact');
    march.patron.end=clock();
  }
  const opening=()=>({march:copy(march),rite:riteEntry.view().usage});
  const applyFieldRest=()=>{
    need(!active && onApproach() && !march.pause,'no rest here');
    const at=clock();
    const war=member('warlock').actor;
    const initial=war.slots[4];
    waitOutside(3600);
    need(clock()===at+3600 && onApproach() && !war.con,'rest interrupted');
    war.slots[4]=war.p.slots[4];
    const pc=member('rogue').actor;
    const before=[pc.hp,pc.hd],spent=[],con=pc.p.stat[2];
    while(pc.hd>0 && pc.p.hp-pc.hp>=con+1){
      const die=musterRoll(seed,pc.p.hitDieFaces,'road-dice','rogue',pc.hd);
      --pc.hd;
      spent.push(die);
      healAmount(pc,die+con);
    }
    // Spending HD is elective. No free Arcane Recovery or extra daily use.
    march.pause={at,end:clock(),initial,recovered:war.slots[4],before,con,spent,after:[pc.hp,pc.hd]};
  };
