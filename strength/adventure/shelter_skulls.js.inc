  // The sealed cluster is a separate, observable formation, not a rule
  // that a whole enemy encounter fits into a sphere. Each skull occupies
  // a different 2.5-foot cube. Above the ground lane and clear of walls.
  function screen(a){
    const archer=m('rogue').actor, mage=m('wizard').actor, ally=m('cleric').actor;
    const log=prefix.response={at:now(),volley:salvo(),actions:[],saves:[]};
    const act=(id,adapter,rank)=>{
      const token=perform(id,adapter,d=>d.rank===rank);
      log.actions.push([id,adapter,now(),token,rank]);
    };
    function death(id) {
      const c=m(id).actor;
      if(c.hp||c.stable||c.dead)return;
      const die=face(q.seed,20,'11a-emergency',id);
      assert.equal(c.successes,0);
      if(die===20){c.hp=1;c.failures=0;}
      else if(die>=10)c.successes++;
      else c.failures+=die===1?2:1;
      if(c.failures>=3)c.dead=true;
      log.saves.push([id,die,c.hp,c.dead,c.failures,c.successes]);
    }
    assert.ok(archer.hp && m('warlock').actor.hp && a.open===now());
    death('wizard');
    if(!mage.hp)return 'no-screen-caster';
    // Radius 5, centre 12.5 feet above the floor. A 40 ft sight
    // lane to the aperture. In the spread comparison the readied
    // formation doesn't exist; do not assume an invisible enclosure.
    if(!q.compact)return 'no-enclosure';
    const enclosure=h.enclose();
    if(!enclosure)return 'no-open-volume';
    log.geometry=enclosure;
    h.begin('wizard');
    act('wizard','seal-skulls',5);
    h.end();
    log.until=now()+600;
    assert.equal(mage.con,'Wall of Force');
    death('cleric');
    if(ally.dead)return 'fallen';
    // The cleric sees the group under the same lamp and acts after the
    // wizard. No ninth-level priest spell is granted to a replacement.
    if(ally.hp && ally.prepared.has('Mass Heal') && h.party.actors.some(k=>k.actor.hp*2<=k.actor.p.hp)){
      h.begin('cleric');act('cleric','mend-party',9);h.end();
    }
    h.waitOutside(6);
    if(!ally.hp){
      // Use the safe duplication route from this actual wizard's grants.
      round('wizard',()=>act('wizard','mend-ally',6));
    }
    log.recovered=state(h);
    assert.equal(mage.con,'Wall of Force');
    if(!ally.hp)return 'aid-incomplete';
    // One further round lets anyone who regained consciousness stand.
    // No enemies in reach. Quiver and wounded bodies are not reset.
    h.waitOutside(6);
    log.continueAt=now();
    return null;
  }
