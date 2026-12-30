  const haul=end.trip;
  haul.endpoints=['ox-a','ox-b','provisions','supply-wagon','barthen'].map(k=>[k,t.session.position(k).at,t.session.position(k).holder]);
  haul.activity=audit.flatMap(e=>(e.effects??[]).filter(z=>z.entityId==='supply-wagon'||z.ids?.includes('supply-wagon')).map(z=>[e.at,e.actorId,e.adapterId,z.kind,z.from??z.fromHolder,z.to??z.toHolder,z.loads?.filter(l=>['supply-wagon','provisions'].includes(l.id))??null]));
  haul.restored=t.party.rests.history().filter(e=>e.type==='recovery-applied').map(e=>[e.actorId,e.at,e.event.kind]);
  haul.settled=end.score.parts.map(k=>[k.id,k.weight,k.value,k.reasons]);
  assert.equal(haul.received!==null,goals[0]===true);
  assert.equal(haul.safe!=null,delivered);
