  const preparations=[];
  function prepareTrail(where){
    const who='cleric',before=s.now;
    need(atWork().includes(who)&&together(where)&&!s.nativeActive,'unauthorized trail pause');
    const j=journal();
    const facts={mode:deal.forethought,where,told:j.location?.passed===true,guide:j.escort?.passed===true,
       able:here(who,where),materials:held('cleric-pouch')===who,steel:held(striker)===who,
       box:held('cleric-tinderbox')===who,free:view(who).attempts.some(e=>e.adapterId==='light'),
       active:litSteel&&light>s.now};
    const choice=trailPlan(facts);
    const state={...choice,facts,before,after:before,prior:light,at:null,closed:null,expires:null};
    preparations.push(state);
    if(choice.decision!=='attempt')return;
    need(where!=='threshold','do not assume the west bank is quiet');
    function pay(key){
      const d=view(who).attempts.find(e=>e.adapterId===key);
      need(d,'no '+key);
      const dt=start(who,d);wait(s.now+dt);
      const receipt=lastAction(who);
      need(receipt?.status==='completion'&&receipt.adapterId===key&&receipt.actorId===who&&dt===6,'unpaid '+key);
      return receipt.at;
    }
    state.at=pay('light');state.expires=light;
    need(litSteel&&light===state.at+H,'missing ongoing effect');
    const shut=pay('close-tinder');
    need(state.closed===shut,'incomplete cover');
    state.after=s.now;
  }
  function checkMouth(){
    prepareTrail('threshold');
    need(driver&&trip.split&&together('threshold'),'lost trail');
    paidRoad('look-outside');
    trip.look.watch=preparations;
    trip.look.march=trip.legs.filter(t=>['snare','pit','trail-break','threshold'].includes(t.to));
    trip.look.clues={location:journal().location??null,escort:journal().escort??null,tracks:journal().tracks};
