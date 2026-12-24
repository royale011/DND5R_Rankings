  // The walk and the message use the same opportunities as before.
  // If a new threat is already visible, finish paid work, then reassess.
  const wizard='wizard';
  const active=v=>v.visible.enemies.filter(g=>!g.down||g.unstable);
  let reaction=false,logged=false,phase=0;
  const record=(id,v)=>{
    if(logged||!v.own.state.hp||v.visible.area!=='32'||!active(v).length)return;
    logged=true;reaction=true;
    options.note({at:v.now,phase,observer:id,point:v.visible.at,seen:active(v).map(e=>[e.id,e.at]),
      down:v.visible.people.filter(e=>party.includes(e.id)&&e.prone&&!e.conscious).map(e=>e.id)});
  };
  function notice(){
    for(const actor of party)record(actor,p.view(actor));
  }
  function settle(){
    // The wizard's own turn may already have been used. The other
    // adventurers did not spend their actions on the contact stone.
    for(const actor of others.slice(0,3)){
      if(p.view(actor).visible.area==='32')p.turn(actor,v=>respond(actor,v,active));
    }
    if(party.some(actor=>active(p.view(actor)).length)){
      if(!fight(p,{rounds:40}))return false;
    }else regroup(p);
    reaction=false;
    return true;
  }
  for(let i=0;i<12&&phase<3;i++){
    logged=false;
    notice();
    if(reaction){if(!settle())return 'renewed contact';continue;}
    const dest=phase===0?'stone32':'area32';
    let used=false;
    p.turn(wizard,v=>{
      record(wizard,v);
      if(reaction)return respond(wizard,v,active);
      if(phase===1){
        if(used)return null;
        const d=v.attempts.find(is('contact-stone'));
        used=!!d;return d??null;
      }
      if(v.visible.at===dest)return null;
      return v.attempts.find(is('walk',{to:dest}))??v.attempts.find(is('dash'))??null;
    });
    notice();
    if(phase===1?used&&knowsZones(p.view(wizard),key,'Dread Legion Outpost','Hall of Necromancy'):where(p,wizard)===dest)phase++;
    else if(!reaction)return 'contact';
    if(reaction&&!settle())return 'renewed contact';
  }
  if(phase!==3)return 'new danger at stone';
  return null;
}
