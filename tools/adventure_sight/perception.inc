// Suppress only a repeated update with the same visibility set, clock and
// observable facts. Never reuse a different character's knowledge or report.
let repeated=false,previousStamp,actorsSeen=[],marks=[];
function observe(){
  const views=observation(), now=clock();
  const stable=repeated&&now===previousStamp;
  if(!repeated){
    const all=new Set();
    for(const v of views.values())for(const t of v.targets)all.add(t);
    actorsSeen=[...all];marks=[];
  }
  let changed=!stable;
  let index=0;
  for(const t of actorsSeen){
    const down=t.actor.hp===0,dead=t.actor.dead,action=t.lastAction??null,stupor=hypnotized(t);
    const prior=marks[index];
    if(!prior||prior.down!==down||prior.dead!==dead||!Object.is(prior.action,action)||prior.stupor!==stupor){
      changed=true;marks[index]={stupor,down,dead,action};
    }
    index++;
  }
  // Check formation status before updating the current targets. Last turn's
  // observation, including a witnessed death, can be decisive even if nobody moved.
  const forceRefresh=changed;
  for(const [p,{targets,whole}] of views){
    const k=knowledge.get(p.id);
    k.places.add(p.node);
    if(['secret','treasure'].includes(p.area))k.search.add('entered-secret-route');
    for(let i=0;i<2;i++){
      if(whole[i])k.formations.add(i+1);
      if(groups[i].every(r=>k.actions.get(r.id)?.dead===true))k.halted.add('force'+(i+1));
    }
    if(!forceRefresh)continue;
    for(const t of targets){
      k.seen.add(t.id);
      const fact=marks[actorsSeen.indexOf(t)];
      k.actions.set(t.id,{at:now,stupor:fact.stupor,down:fact.down,dead:fact.dead,action:fact.action});
    }
  }
  repeated=true;previousStamp=now;
}
