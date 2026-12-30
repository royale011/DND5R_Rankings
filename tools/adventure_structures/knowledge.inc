  // Record and forget/restore both replace arrays. The rewind code restores
  // the previous objects, not a generation number that can repeat on siblings.
  const reported=new Map();
  function projectDecision(actor){
    const at=now();
    const rows=stores.get(ledger).get(actor);
    const masks=memoryMasks.get(ledger).get(actor);
    const prior=reported.get(actor);
    if(prior&&prior.rows===rows&&prior.masks===masks&&at>=prior.at&&at<prior.until)
      return prior.value;
    const value=uncached(actor,at);
    let until=Infinity;
    for(const row of rows??[]){
      if(row.at>at)until=Math.min(until,row.at);
      if(row.validUntil>at)until=Math.min(until,row.validUntil);
    }
    if(rows||masks)reported.set(actor,{rows,masks,at,until,value});
    return value;
  }
  function uncached(actor,at){
    const facts=known(actor,at).map(decisionFact);
