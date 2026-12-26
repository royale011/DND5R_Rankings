    function leaveBeforeBreach(reason) {
      // Relinquish the approach only after the actual controller stopped.
      // Do not inspect future rolls, the unseen den or the score.
      const entered=staging;
      need(entered&&permissions.accepted&&!trip.leftShaft&&
        !log.some(t=>t.type==='breach'||t.type==='contact'),'different withdrawal');
      const steps=Object.entries(entered.below).filter(([,v])=>v.ready)
        .sort(([,a],[,b])=>b.depth-a.depth);
      const floor=new Set(mobile().filter(i=>!entered.below[i]?.ready));
      const fallingOrder=steps.map(([id,v])=>[id,v.depth]);
      trip.retreat={reason,at:s.now,fallingOrder,base:[...floor],before:body(),down:[]};
      staging=null;
      function assist(){
        for(const id of floor){
          const patient=actor(id);
          if(patient.dead||able(patient))continue;
          const crew=[...floor].filter(k=>!actor(k).dead);
          if(!crew.some(who=>able(actor(who))))return;
          treating={id,crew};
          const attempt=k=>crew.some(who=>able(actor(who))&&step(who,k,d=>d.target===id));
          try{
            for(let i=0;i<6&&!patient.dead&&!able(patient);i++){
              if(attempt('heal'))continue;
              if(patient.stable||!attempt('stabilize-pc'))break;
            }
          }finally{treating=null;}
        }
      }
      assist();
      for(const [id,depth] of fallingOrder){
        if(!able(actor(id))||light<=s.now)return 'below-open';
        const before=s.now;
        if(!step(id,'shaft-test'))return 'below-open';
        const r=log.at(-1);
        need(r.type==='shaft'&&r.who===id&&r.direction==='down','unpaid descent');
        const cost=r.damage?6:r.result==='slow'?600:6*Math.ceil(2*(30-depth)/equipped(id).speed);
        if(cost>6)pause(cost-6);
        floor.add(id);
        trip.retreat.down.push({id,depth,before,at:s.now,cost,result:r.result,crew:[...floor]});
        assist();
      }
      if(!mobile().length||!mobile().every(k=>floor.has(k)))return 'below-open';
      // No emergency retreat through a live enemy room. Wait only at the
      // secured foot; unresolved lethal injuries continue to use the clock.
      for(let n=0;n<18&&!foot();n++){
        if(!conscious().length||mobile().some(i=>!able(actor(i))&&!actor(i).stable))return 'below-open';
        pause(900);
      }
      if(!mobile().length||!foot())return 'below-open';
      for(const id of mobile())if(npc.prone.delete(id)){pause(3);record('stand-up',{id,cost:3});}
      atFoot=true;
      if(!spellLight()||!someone('leave-kennel'))return 'below-open';
      if(!someone('travel-party',d=>d.to==='junction'))return 'surface-open';
      prepareLastLeg();
      if(!someone('travel-party',d=>d.to==='village'))return 'surface-open';
      acceptGoods(false);
      return 'returned-without-hostage';
    }
