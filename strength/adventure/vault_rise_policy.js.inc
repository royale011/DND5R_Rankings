function answerAlarm(p,hears){
  const cue=p.issueCue(hears),observer='wizard';
  const here=i=>where(p,i)==='area32';
  const enter=id=>{
    if(here(id)||where(p,id)!=='area31'||!p.view(id).own.state.hp)return;
    p.turn(id,v=>{
      if(v.visible.at==='area31')return v.attempts.find(is('walk',{to:'area32'}))??null;
      return v.attempts.find(is('2e-dodge'))??null;
    });
  };
  // The same cue is sufficient for the watcher to take cover, not
  // sufficient to pick a target for a damaging spell.
  for(const id of cue){
    if(here(id))select(p,id,'2e-dodge');
    else enter(id);
  }
  p.waitRound();
  for(let i=0;i<12;i++){
    const live=party.filter(k=>p.view(k).own.state.hp);
    const hostiles=v=>v.visible.enemies.filter(e=>!e.down||e.unstable);
    if(p.linked())return 'var';
    if(!live.length){p.lastChance();return 'alarm casualties';}
    if(!live.some(k=>hostiles(p.view(k)).length)){
      if(live.some(here))break;
      return 'lost contact';
    }
    for(const id of [observer,'cleric','warlock','rogue']){
      if(!p.view(id).own.state.hp)continue;
      if(!here(id)){
        // In the late response, confirmed combat sounds replace the
        // earlier signal. No private hit points are used for this move.
        if(!p.clash())continue;
        enter(id);
        continue;
      }
      p.turn(id,v=>respond(id,v,hostiles));
    }
    if(p.linked())return 'var';
    if(live.every(k=>!hostiles(p.view(k)).length))break;
    p.waitRound();
  }
  if(p.linked())return 'var';
  if(!party.some(k=>p.view(k).own.state.hp&&here(k)))return 'lost contact';
  if(party.some(k=>p.view(k).visible.enemies.some(e=>!e.down)))return 'alarm active';
  if(!p.view(observer).own.state.hp)return 'watcher down';
  return null;
}
