    const pad=h.where()[id];
    if(pad==='11a'){
      spend(find('Lay on Hands'));aid(choice.filter(k=>k!=='aid-lift'));
      h.end();return;
    }
    if(pad==='retreat-safe'){
      // The two independent ferries don't get an extra reaction or an
      // advance look at who's still in 13 or on the northern route.
      if(q.method==='rally'&&id==='wizard'&&spend(find('linked-return'))){h.end();return;}
      const plenty=options().filter(x=>x.adapterId==='corner-pair');
      const choose=who=>plenty.find(d=>d.target===who);
      const patient=plenty.find(d=>!m(d.target).actor.hp);
      const ally=id!=='cleric'?choose('cleric'):null;
      const pick=patient??(id==='wizard'?ally:choose('wizard')??ally);
      const partner=plenty.find(d=>d.target!==id);
      const canWait=t.round<q.limit-1;
      if(!spend(pick??partner??(!canWait?choose(id):null))) {
        spend(find('Lay on Hands'));aid(choice.filter(k=>k!=='aid-lift'));
        spend(find('life-dodge'));
      }
      h.end();return;
    }
    // The group contracted for a return together, even if a passenger is
    // now incapacitated. The fixed caster can see all three at this station.
    // Casting is considered before optional recovery that could take its slot.
    const together=q.method==='linked' && pad==='13' && t.round<q.limit;
    const leave=t.round===q.limit-1 || stoppedHere(h.player.view(id).observation.visible);
    if (together && id==='wizard' && leave && spend(find('linked-return'))){
      h.end();return;
    }
