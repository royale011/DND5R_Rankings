// All state comes from the real session. Waiting is bounded by the next
// independent alert or a real change in a patient, never by a guessed die.
function tend(p,id,options){
  const view=()=>p.view(id),known=g=>view().visible.assessed.find(x=>x[0]===g)?.[1];
  const needs=()=>view().visible.people.filter(x=>party.includes(x.id)&&x.prone&&!x.conscious);
  const threat=()=>view().visible.enemies.some(x=>!x.down||x.unstable);
  const delay=()=>{
    if(threat())return 'new threat';
    const answer=p.lookout(id,options.quietClock);
    return answer==='update'?null:answer;
  };
  for(let i=0;i<20;i++){
    if(threat()||!view().own.state.hp)return 'new threat';
    const here=needs();
    if(!here.length)return null;
    // Prefer immediate stabilization to spending an extra round examining.
    const due=here.find(x=>!known(x.id)||known(x.id)==='dying');
    if(due){
      let attempted=false;
      p.turn(id,v=>{
        if(!v.visible.held.includes(key)){
          const recover=v.attempts.find(is('take',{item:key,channel:'free'}));
          if(recover)return recover;
        }
        if(attempted)return null;
        const action=v.attempts.find(is('bind-wounds',{target:due.id}));
        attempted=!!action;
        return action??null;
      });
      if(!attempted&&needs().some(x=>x.id===due.id))return 'unable to examine';
      continue;
    }
    if(here.some(x=>known(x.id)==='dead')&&where(p,id)==='area32'&&
        view().visible.held.includes(key)&&walkTo(p,id,'stone32')&&select(p,id,'contact-stone'))return 'requested';
    if(here.some(x=>known(x.id)==='stable')){
      const stop=delay();
      if(stop)return stop;
      if(p.view('cleric').own.state.hp&&where(p,'cleric')===where(p,id))regroup(p);
      continue;
    }
    if(here.some(x=>known(x.id)==='dead')){
      return 'dead companion';
    }
    return 'uncertain';
  }
  return 'aid unresolved';
}

export function fallenWindow(p,stop,options){
  if(!stop)return;
  if(party.every(g=>!p.view(g).own.state.hp)){
    options.check('last');
    p.lastChance();
    if(party.some(g=>p.view(g).own.state.hp)){
      // Among the old approach casualties a new 20 can be followed by a
      // current turn. No access to the actual death-save faces is required.
      if(party.some(g=>p.view(g).own.state.hp&&p.view(g).visible.enemies.some(e=>!e.down||e.unstable)))
        fight(p,{rounds:16});
      p.lastChance();
    }
    return;
  }
  if(stop==='contact'){
    for(const id of others){
      const a=p.view(id);
      if(!a.own.state.hp||a.visible.at!=='area32'||a.visible.enemies.some(g=>!g.down||g.unstable))continue;
      if(!a.visible.people.some(x=>party.includes(x.id)&&x.prone&&!x.conscious))continue;
      options.check('contact');
      const result=tend(p,id,options);
      p.lastChance();
      return result??'reassess';
    }
  }
}
