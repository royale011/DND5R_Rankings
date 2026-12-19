  // One real turn each before entry. Mage Armor consumes its slot and
  // component permission on the same person who will receive attacks.
  const before=start(h);
  const preparation=[];
  for (const m of h.party.actors) {
    const id=m.id;
    if(m.identity==='Wizard') {
      h.begin(id);
      const action=h.player.view(id).attempts.find(x=>x.adapterId==='prior-armor' && x.rank===1);
      assert.ok(action,'Mage Armor not on this actual sheet');
      const [ticket]=h.quotes(id,action);
      assert.ok(ticket);
      const key=h.commit(ticket);
      h.end();
      preparation.push([id,key]);
    }
  }
  const begin=start(h);
  const actors=h.party.actors.map(x=>x.actor);
  assert.equal(new Set(actors).size,4);
  assert.equal(new Set(actors.map(x=>x.slots)).size,4);
  assert.deepEqual(begin.team.map(x=>x[1]),['Wizard',q.who,'Warlock','Rogue']);
  h.enter();
  const epoch=h.result().entryAt;
  assert.equal(epoch,6);
  const initialEquipment=h.baggage();
  for(const x of initialEquipment)assert.equal(x.actual,x.expected);
