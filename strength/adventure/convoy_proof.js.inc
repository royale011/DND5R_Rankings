  if(haul.split){
    const d=haul.split.driver;
    assert.equal(q.driver,d);
    assert.equal(haul.received,haul.split.counter+600);
    assert.equal(end.trip.split.spent,28800);
    assert.ok(haul.legs.filter(l=>l.at>haul.split.leave).every(l=>!l.roster.includes(d)));
    assert.ok(haul.restored.every(([id,at])=>id!==d||at<=haul.split.start));
    assert.equal(t.session.position(d).at,'village');
    assert.deepEqual(haul.endpoints.slice(0,4).map(r=>r.slice(1)),[
      ['village','barthen'],['village','barthen'],['village','supply-wagon'],['village','barthen']]);
    const later=audit.filter(e=>e.at>haul.split.leave);
    const paid=later.filter(e=>e.actorId===d&&['payment','completion'].includes(e.type));
    assert.equal(paid.length,0);
    assert.ok(!combat.some(([room,i,,target])=>room!=='road'&&(i===d||target===d)));
    const driver=t.party.actors.find(m=>m.id===d).actor;
    const snap=haul.split.from[ids.indexOf(d)];
    assert.deepEqual([driver.hp,driver.dead,driver.hd,driver.slots],snap.slice(0,4));
    haul.split.events=audit.filter(e=>['drive-alone','cart-arrives','cart-intake','cart-signs'].includes(e.adapterId)
       &&['completion','world'].includes(e.type)).map(e=>[e.adapterId,e.at,e.actorId??null]);
    assert.equal(haul.split.events.length,4);
    haul.split.native=later.filter(e=>e.type==='native-step'&&e.boundary?.kind==='turn')
      .map(e=>e.boundary.index);
    assert.ok(!haul.split.native.includes(ids.indexOf(d)));
  }else assert.ok(checkpoint.road.lost||!q.driver);
