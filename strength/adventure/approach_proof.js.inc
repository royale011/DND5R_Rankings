  if(haul.split){
    const d=haul.split.driver;
    assert.equal(q.driver,d);
    assert.equal(haul.received,haul.split.counter+600);
    assert.equal(end.trip.split.spent,28800);
    const route=haul.verdict?.decision;
    assert.ok(route==='meet'||route==='intervene');
    assert.deepEqual(haul.endpoints.slice(0,4).map(r=>r.slice(1)),[
      ['village','barthen'],['village','barthen'],['village','supply-wagon'],['village','barthen']]);
    const alone=audit.filter(e=>e.at>haul.split.leave&&e.at<(haul.meeting?.at??Infinity));
    const paid=alone.filter(e=>e.actorId===d&&['payment','completion'].includes(e.type));
    assert.equal(paid.length,0);
    assert.ok(haul.legs.filter(l=>l.at>haul.split.leave&&l.at<(haul.meeting?.at??Infinity)).every(l=>!l.roster.includes(d)));
    if(route==='meet'){
      assert.equal(haul.meeting.member,d);
      assert.ok(haul.meeting.at<checkpoint.entered);
      assert.equal(haul.lodging.to,haul.meeting.start);
      assert.ok(haul.restored.some(([id,at,k])=>id===d&&k==='long-rest'&&at===haul.lodging.to));
    }else{
      assert.ok(!haul.meeting);
      assert.equal(t.session.position(d).at,'village');
      assert.ok(!combat.some(([room,i,,target])=>room!=='road'&&(i===d||target===d)));
    }
    haul.split.events=audit.filter(e=>['drive-alone','cart-arrives','cart-intake','cart-signs'].includes(e.adapterId)
       &&['completion','world'].includes(e.type)).map(e=>[e.adapterId,e.at,e.actorId??null]);
    assert.equal(haul.split.events.length,4);
    haul.split.native=alone.filter(e=>e.type==='native-step'&&e.boundary?.kind==='turn')
      .map(e=>e.boundary.index);
    assert.ok(!haul.split.native.includes(ids.indexOf(d)));
    haul.look.actions=audit.filter(e=>e.type==='completion'&&['look-outside','join-at-fork'].includes(e.adapterId))
        .map(e=>[e.adapterId,e.actorId,e.at]);
  }else throw Error('only previously witnessed dispatches allowed');
