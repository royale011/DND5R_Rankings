  assert.ok(take(p,traveler,'survey-vent'));
  assert.ok(take(p,traveler,'compare-exits'));
  if(x.expedition.prep.resources.native&&guide!=='examined')assert.ok(take(p,'examined','loan-kit'));
  assert.ok(take(p,guide,'stay-upstairs'));
  for(const i of ids){
    if(i===traveler)assert.ok(move(i,'bay'));
    else if(i!==guide)assert.ok(move(i,'street','public-visit'));
  }
  p.wait(close);
  while(take(p,guide,'prepare-exit')){}
  p.wait(x.expedition.cut);
  if(local(receiver).looseEgg&&x.control!=='nobody'){
    assert.ok(take(p,receiver,'recover-egg'));
    if(x.control!=='unidentified')receive(p,receiver);
  }
  return finish('route observation');
}
for(const q of JSON.parse(body)){
 const h=openMuseum(q),p=h.player;
 const route=run(p,q),r=h.result();
 assert.deepEqual(r.assessment.executionFaults,[]);
 const transitions=r.events.filter(e=>e.type==='completion'||e.type==='world'&&e.adapterId==='roof-step')
   .map(e=>[e.at,e.actorId??null,e.adapterId,e.changes.map(x=>[x.id,x.at,x.holder])]);
 const packet={q,transitions,route,award:r.awarded,at:r.at,stone:r.object,
    dead:r.encounter,check:r.checks.map(s=>[s.actor,s.method,s.roll,s.success]),gate:r.gate,
    body:r.participants.map(t=>[t.id,t.position.at,t.state.hp,t.state.slots]),
    receiver:r.recipient,box:r.watch.crystal,rankEligible:false};
 console.log(JSON.stringify(packet));
}
