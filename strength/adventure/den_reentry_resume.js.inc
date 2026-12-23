    function fromFork(){
      const rest=trip.rests.at(-1),last=trip.legs.at(-1);
      const v={alreadyPaid:trip.received!==null,accepted:permissions.accepted,capable:conscious().length,
        restHere:rest?.place==='junction'&&rest.from>=last.at&&rest.to===s.now,now:s.now,deadline:END,march:marchTime};
      if(!leaveFork(v)||retrace||!deal.fork)return false;
      need(groupAt('junction')&&atFoot&&stockpile.coins===0&&!permissions.freed,'unexpected return');
      const receipt=trip.received;
      const state={v,receipt,body:body(),stock,light,steel:held(striker),lastDawn,posts:npc.snapshotPosts(),
          camps:trip.rests.length,legs:trip.legs.length,above:npc.interior()};
      record('fork',state);
      retrace={plan:deal.fork,departure:s.now};
      // Give all alternative responses at this visit the same independent
      // addresses, unrelated to the first attempt or which plan is tested.
      deal.seed=face(seed,2147483647,'1A','fork-visit',deal.fork.repeat);
      switchDice(deal.seed);secondAddress(deal.seed);
      climbs.clear();staging=null;belowParty.clear();
      const seen=log.find(t=>t.type==='rim-decision').study.found;
      const hits=state.above.calls.filter(v=>v.type==='strike');
      const direct=seen.includes('Klarg')||hits.some(v=>v.guard==='Klarg');
      const reform=npc.resetForSecondVisit({clock:s.now,alarm:direct,picket:!!deal.fork.picket});
      retrace.first={seen:seen.slice(),hits:hits.map(v=>[v.guard,v.hit]),direct};
      record('upper-memory',retrace.first);
      if(deal.fork.relay&&seen.includes('guard-a')&&at('guard-a')==='h8'){
        const sentry=reform.posts.find(v=>v.id==='guard-a');
        if(sentry&&sentry.hp>0){
          retrace.relay={sent:s.now,who:sentry.id,injury:hits.some(v=>v.guard===sentry.id&&v.hit),legs:[]};
          schedule('pass-report',s.now+30,{step:0});
        }
      }
      record('guard-return',{...reform,newSeed:deal.seed,after:npc.snapshotPosts()});
      return true;
    }
    function resume(){
      const plan=retrace.plan;
      if(held(striker)!=='cleric'&&!step(held(striker),'give-steel'))return end('steel-open');
      if(!someone('travel-party',d=>d.to==='threshold'))return end('trail-open');
      need(marchTime===6000,'lost return march');
      if(!spellLight())return end('return-light-open');
      record('arrive-again',{people:body(),stock,light});
      let word='unasked';
      if(!plan.direct){
        deal.forkLight=lightOwner();
        need(mobile().includes(deal.forkLight)&&able(actor(deal.forkLight)),'absent lamp');
        if(!goWest())return end('repeat-west-open');
        if(!foot()&&!rescue())return end('west-aid-open');
        if(!someone('travel-party',d=>d.to==='h6'))return end('den-travel-open');
        if(!step(speaker(),'came-back'))return end('repeat-den-open');
        word=retrace.talk.offer;
        if(word==='hesitant'){
          if(!step(speaker(),'renew'))return end('request-open');
          word=retrace.check.ok?'continue':'hold';
        }
      }
      const states=mobile().map(id=>actor(id));
      const view={word,fit:states.filter(a=>able(a)&&a.hp*2>a.p.hp).length,
        healer:able(actor('cleric'))&&actor('cleric').slots[0]>0&&actor('cleric').prepared.has('Healing Word'),
        people:conscious().length,seconds:END-s.now,route:plan.path};
      const route=tryAgain(view);
      record('second-choice',{view,route,group:body(),stock});
      if(route==='home'){
        if(!groupAt('threshold')&&!someone('travel-party',d=>d.to==='threshold'))return end('decline-open');
        if(!someone('travel-party',d=>d.to==='junction'))return end('decline-trail');
        prepareLastLeg();
        return end(someone('travel-party',d=>d.to==='village')?'declined-home':'decline-road');
      }
      if(route==='stairs'){
        deal.path='stairs';
        npc.stagesForStairs();
        if(npc.liveBridge())schedule('move-watch',s.now+18);
        if(!march('h6','h7'))return end('bridge-open');
        if(!fight('h7'))return end('pool-open');
        if(!rescue()||!spellLight())return end('pool-aid-open');
        rearm();
        const view={people:conscious().length,fit:conscious().filter(id=>2*actor(id).hp>equipped(id).hp).length,
          healer:able(actor('cleric'))&&actor('cleric').slots[0]>0&&actor('cleric').prepared.has('Healing Word'),
          exitOpen:npc.cleared('h7')&&foot(),seconds:END-s.now};
        const order=plan.insist?'press':reviewMidway(view);
        record('twin-choice',{view,order,group:body()});
        if(order==='leave'){
          if(!march('h7','h6')||!someone('travel-party',d=>d.to==='threshold'))return end('pool-exit-open');
          if(!someone('travel-party',d=>d.to==='junction'))return end('pool-road-open');
          prepareLastLeg();
          return end(someone('travel-party',d=>d.to==='village')?'pool-home':'pool-village-open');
        }
        if(!march('h7','h8'))return end('stair-open');
        npc.stagesForStairs();
      }
      return expedition(route==='shaft');
    }
