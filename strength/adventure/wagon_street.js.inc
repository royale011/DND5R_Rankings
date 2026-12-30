  // A printed, avoidable change of focus in the town. Only the timing is
  // varied. A confrontation does not undo a completed transfer of custody.
  function confront(){
    need(metShop&&trip.received!==null&&trip.news&&ids.every(k=>here(k,'village')),'wrong street');
    wait(Math.max(s.now,...ids.map(k=>s.nextOwnTurnAt(k)))+12);
    const info=trip.street={at:s.now,before:body(),when:deal.street,marched:false};
    if(!s.startNative({zone:'village',npcOperationId:'village'}))throw Error('street entry '+JSON.stringify(s.assessment().executionFaults));
    while(s.nativeActive&&s.now-info.at<240)wait(s.now+1);
    need(!s.nativeActive,'street clock');
    const state=npc.status();
    info.result=state.village;
    info.gang=state.enemies.filter(o=>o.id.startsWith('red-'));
    info.end=s.now;info.after=body();
    if(!info.result.finished||info.result.lost||!mobile().length)return false;
    // Stop at a broken formation; a new lineup needs its own binding.
    if(mobile().length!==ids.length)return false;
    if(!foot()){
      for(let round=0;round<245&&!foot();round++){
        if(mobile().some(k=>!able(actor(k))&&!actor(k).stable))return false;
        wait(s.now+60);
      }
    }
    if(!foot()||mobile().length!==ids.length)return false;
    if(deal.street==='morning'){
      wait(Math.max(s.now,...ids.map(k=>s.nextOwnTurnAt(k))));
      for(const id of ids)h.party.rests.begin(id,'short');
      wait(s.now+H);
      for(const id of ids){
        const r=h.party.rests.finish(id);
        need(r.status==='finished'&&h.party.rests.apply(r.recovery).status==='applied','street short rest');
      }
    }
    info.fit=body();info.marched=true;info.leave=s.now;
    return true;
  }
