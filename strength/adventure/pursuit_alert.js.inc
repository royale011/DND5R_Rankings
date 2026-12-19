  // Sensitivity only. The gallery trigger in 10a is not used in 11a.
  // Previously encountered group in the east of 10b. One hearing range
  // per sustained exchange, not one new chance for every arrow.
  const distanceRoll=[0,1].map(i=>face(q.seed,6,'audible-11a',i));
  const dieSum=distanceRoll[0]+distanceRoll[1];
  const guardSound=q.loud?50:10;
  const leader=40, within=40;
  const signal={leader,within,distanceRoll,guardSound,from:now(),first:null};
  if(q.hush) {
    const castable=h.party.actors[1].actor.prepared.has('Silence');
    if(castable){
      round('cleric',()=>{
        signal.silence={at:now(),action:perform('cleric','hush-guard',d=>d.rank===2)};
      });
      assert.equal(m('cleric').actor.con,'Silence');
      if(dieSum*10>=leader+within)signal.first=signal.silence.at;
    }
  }
  prefix.alert=signal;
  // The archway affords no firing line while shut. The north door is
  // opened below, then the first arrow can sound against the guards.
