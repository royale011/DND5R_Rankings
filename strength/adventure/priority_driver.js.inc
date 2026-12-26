  // End with the observable receipt. Never run the other three as a four-person team.
  const trip=opening.trip, leg=trip.legs.find(v=>v.to==='village'), done=trip.received;
  const positions=Object.fromEntries([...ids,'bearer1','bearer2','ox-a','ox-b','provisions','supply-wagon','barthen']
    .map(id=>[id,t.session.position(id)]).map(([id,v])=>[id,[v.at,v.holder]]));
  const road=opening.battle.road;
  assert.equal(opening.coverage.rankEligible,false);
  assert.equal(opening.coverage.complete,false);
  assert.equal(opening.battle.h6.started,false);
  assert.equal(t.party.rests.history().length,0);
  const draws=receipt(),personnel=t.party.actors.map(m=>[m.id,m.actor.hp,!!m.actor.dead]);
  if(road.lost){
    assert.equal(done,null);
    assert.equal(leg,undefined);
    assert.equal(trip.receipts.length,0);
  }else{
    assert.ok(leg&&leg.driver==='warlock');
    assert.deepEqual(leg.roster,['warlock','supply-wagon','ox-a','ox-b']);
    assert.equal(trip.receipts.length,1);
    const r=trip.receipts[0];
    assert.equal(r.id,'hand-over');
    assert.equal(r.who,leg.driver);
    assert.equal(r.at,done);
    assert.equal(r.at-r.start,600);
    assert.equal(leg.delta,14400);
    assert.ok([14400,14403].includes(leg.seconds));
    assert.equal(leg.spent,28800);
    for(const i of [...ids,'bearer1','bearer2'])assert.equal(positions[i][0],i==='warlock'?'village':'junction');
    for(const i of ['supply-wagon','ox-a','ox-b'])assert.deepEqual(positions[i],['village','barthen']);
    assert.deepEqual(positions.provisions,['village','supply-wagon']);
    assert.equal(positions.barthen[0],'village');
    assert.equal(opening.score.parts[0].value,null);
    // Only the cargo predicate is queried once the contract's clock closes.
    t.player.wait(times.horizon);
    const after=t.result();
    assert.deepEqual(after.coverage.executionFaults,[]);
    assert.equal(after.score.parts[0].value,true);
    assert.equal(after.trip.received,done);
  }
  return {q,road,receipts:trip.receipts,leg,done,positions,now:opening.at,draws,rankEligible:false,
          assignment:opening.controller.stopped,personnel};
}
