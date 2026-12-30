    let decision = route('advance',t.round,id,here.room,pillars,!!carry,!!spell);
    // One disabled pillar is sufficient. Do not spend more magic on a
    // second one. Room 11c still executes its own original instructions.
    if (here.room==='13' && !carry && stoppedHere(here)) decision='exit';
    if (here.room==='13' && !carry && target && spell && decision.startsWith('work')) {
      const prior=lastByActor.get(id)??null;
      const who=id,place=here.room,now=t.round*6;
      const choice=retryPillar(prior,{who,place,target:target.id,now,next:prior?prior.at+6:now,
        mode:order,pressure:'live',count:prior?.sequence??0,changed:false,by:24,cost:6,
        available:!!spell,same:true,renew:true});
      if (!['retry','first'].includes(choice)) decision='exit';
      decisions.push([t.round,id,here.room,target.id,choice,spell.rank,decision]);
    }
