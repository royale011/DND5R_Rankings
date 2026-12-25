  // This branch runs only when the V13 supply passage is occupied.
  // Noticing a visitor is not an arrest. No new personnel are spawned.
  const reactionPlan=rr.responseToStaff;
  const guardFace=n=>{
    for(let k=0;k<64;k++){
      const word=createHash('sha256').update(JSON.stringify(['1C/roster',n,k])).digest().readUInt32BE();
      if(word<2**32-2**32%12)return 1+word%12;
    }
    throw Error('guard draw');
  };
  const witness='wing-guard';
  const journal=[];
  let interruption=false,galaChallenge=null,spoken=null;
  const offDuty=()=>clock()>=close;
  const guestLog=(event,extra={})=>journal.push({at:clock(),event,...extra});
  function spotted(){
    // After the gala the worker needs to travel before the officer hears
    // the description. No automatic knowledge of a specific PC or class.
    if(offDuty()){
      later('staff-report',12);
    }else{interruption=true;}
    guestLog('seen',{who:contact.who,from:at(porter),where:at(traveler),side:visit.from});
  }
  world('staff-report',CARD,ctx=>{
    need(contact&&at(porter)==='bay'&&at(witness)==='gallery','unavailable report');
    return {ok:true,apply:true,effects:[transfer(ctx,porter,'gallery')]};
  },()=>{
    guestLog('report',{who:porter,heardBy:witness,place:'bay'});
    later('check-door',6);
  });
  world('check-door',CARD,ctx=>{
    need(at(witness)==='gallery'&&at(porter)==='gallery'&&!locked,'not at assigned door');
    return {ok:true,apply:true,effects:[transfer(ctx,witness,'bay')]};
  },()=>{
    const present=ids.filter(k=>at(k)==='bay');
    guestLog('guard-arrives',{who:witness,present,armor:defense(),dressing:(occupied.get(traveler)??0)>clock()});
    encounter={at:clock(),actors:present,sourceRef:book+'027',status:'after-hours-contact',reason:'actual approach, neither surrender nor custody'};
  });
  // A guest steps back to the public side. This is not the later egg route.
  action('return-to-gala',6,o=>contact&&o.now<close&&within(o.actorId)&&[guide,traveler].includes(o.actorId)?[{}]:[],{
    sourceRef:book+'021',resolve:ctx=>move(ctx,'gallery'),
    apply(ctx,d){
      onMove(ctx,d); guestLog('returned',{actor:ctx.actorId,carried:armorHeld()===ctx.actorId});
      if(ctx.actorId===traveler&&reactionPlan!=='redirect'){
        need(at(witness)==='gallery','no local guard');
        const name=guardFace(seed);
        galaChallenge={at:clock(),actor:witness};
        guestLog('questioned',{who:witness,face:name});
      }
    }
  });
  action('return-armor',6,o=>contact&&o.actorId===guide&&within(guide)&&beforeClose(o)&&
    armorHeld()===guide&&pos('loan-bag').holder===guide?[{}]:[],{
      sourceRef:CARD,resolve:()=>({ok:true,apply:true,effects:[custody(suit,'bay',guide,'loan-bag')]}),
      apply:()=>guestLog('packed',{actor:guide})
  });
  // Only a present, free guest who was actually seen may try the single
  // pre-alarm appeal. All bases come from that character's source sheet.
  const manner=id=>checkBasis(member(id),'Persuasion','Charisma',5);
  const maySpeak=id=>!!galaChallenge&&!spoken&&!offDuty()&&at(witness)==='gallery'&&at(id)==='gallery'&&
      able(id)&&available(id)&&contacts.some(e=>e[2]===id);
  action('appeal-to-guard',6,o=>maySpeak(o.actorId)&&o.now+6<close?[{}]:[],{
    sourceRef:book+'022',
    resolve(ctx){
      const actor=ctx.actorId,basis=manner(actor),face=draw(actor,'gala-persuasion');
      const total=face+basis.modifier;
      need(maySpeak(actor),'no exchange');
      return {ok:true,apply:true,payload:{actor,face,basis,total,dc:10,success:total>=10}};
    },apply(ctx,d){
      spoken=d.payload;guestLog('appeal',spoken);
      if(!spoken.success){
        guestLog('shout',{who:witness});
        encounter={at:clock(),actors:[spoken.actor],status:'backup-called',reason:'gala check failed, backup requested',sourceRef:book+'022'};
      }else galaChallenge=null;
    }
  });
  action('change-shelter',60,o=>o.actorId===traveler&&o.visible.at==='gallery'&&
    briefed&&peered&&o.now+60<close?[{}]:[],{
    sourceRef:book+'02a',resolve:ctx=>move(ctx,'V15'),apply(ctx,d){guestLog('stall',{actor:traveler});}
  });
  const fieldObservation=id=>({
    spoken:!!spoken,identified:!!contact&&contacts.some(e=>e[2]===id),
    questioning:maySpeak(id),mod:manner(id).modifier,
    hand:armorHeld()===id,
    suitInBag:pos('loan-bag').holder===id&&armorHeld()==='loan-bag'
  });
  const staffProof=()=>({response:reactionPlan,journal,officer:at(witness),at:clock(),runner:at(traveler),guide:at(guide),
    suit:pos(suit),hasEgg:pos(egg).holder===traveler});
