  // One member of the pair on its actual V10 duty, through the junction
  // into the bay. A pass card is not authority over the pedestal lock.
  const relief=rr.relief, arrivals=[];
  if(relief){
    const [entered,watcher,reached,wasLocked,allowed]=relief;
    need(['ore-guard','ore-partner'].includes(watcher)&&entered>=reached&&reached>=7512,'wrong roster');
    for(const [id,from,to,when] of [
      ['leave-V10','archaeology','ore',reached],
      ['enter-passage','ore','bay',reached],
      ['enter-V13','bay','gallery',entered]]){
      world(id,CARD,ctx=>{
        need(clock()===when&&at(watcher)===from,'different guard');
        if(to==='gallery')need(locked===wasLocked&&(!locked||allowed),'key does not bypass the spell');
        return {ok:true,apply:true,effects:[transfer(ctx,watcher,to)]};
      },()=>{
        stages.set(watcher,{phase:'responding'});
        arrivals.push([when,watcher,to]);
      });
      timed(when,id,CARD);
    }
  }
