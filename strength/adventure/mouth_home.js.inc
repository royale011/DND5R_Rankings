    function leaveUnderCover(r){
      // The original passage leads through H3. A clear summit is not
      // required here. Camp, movement and receipts still use this session.
      const route=r.exit;
      need(route&&r.separated&&!r.runner&&!r.escaped&&!r.alertAt,'unsecured exit');
      const moving=[...route.order].sort((a,b)=>b.depth-a.depth);
      const floor=new Set(moving.filter(v=>v.reached).map(v=>v.id));
      need(moving.length===mobile().length&&moving.every(m=>mobile().includes(m.id)&&m.depth>=10),'no clear shaft');
      trip.belowExit={at:s.now,crew:mobile(),base:[...floor],clear:false};
      record('break-contact',{order:moving,clock:s.now,group:body()});
      function byFoot(){
        for(const target of floor){
          if(!actor(target).hp&&!actor(target).stable&&!actor(target).dead){
            const crew=[...floor].filter(id=>able(actor(id)));
            if(!crew.length)continue;
            treating={id:target,crew};
            try{
              for(let k=0;k<5&&!actor(target).dead&&!actor(target).hp&&!actor(target).stable;k++){
                const tryIt=key=>crew.some(id=>step(id,key,t=>t.target===target));
                if(!tryIt('heal')&&!tryIt('stabilize-pc'))break;
              }
            }finally{treating=null;}
          }
        }
      }
      byFoot();
      // A new movement budget starts only on a later turn. Nobody
      // inherits a spare action, movement, or another climber's check.
      pause(6);
      for(const m of moving){
        if(m.reached)continue;
        if(!able(actor(m.id)))return 'approach-unconscious';
        const begin=s.now;
        let owing=0,reason='';
        if(m.due!==null){
          owing=Math.max(0,m.due-s.now);reason='ongoing';
        }else if(m.paid){
          owing=6*Math.ceil(2*(30-m.depth)/equipped(m.id).speed);reason='continue';
        }else{
          if(!step(m.id,'shaft-test'))return 'back-check-open';
          const stepRoll=log.at(-1);
          need(stepRoll.type==='shaft'&&stepRoll.direction==='down','wrong descent');
          reason=stepRoll.result;
          owing=reason==='slow'?594:stepRoll.damage?0:6*(Math.ceil(2*(30-m.depth)/equipped(m.id).speed)-1);
        }
        if(s.now+owing>=END||s.now+owing>=light)return 'return-window-open';
        if(owing)pause(owing);
        floor.add(m.id);
        record('back-foot',{begin,reason,owing,depth:m.depth,id:m.id,crew:[...floor]});
        byFoot();
      }
      // The protected base does not award an automatic short rest.
      for(let k=0;k<18&&!foot()&&conscious().length;k++){
        if(!mobile().every(i=>able(actor(i))||actor(i).stable))return 'below-injury-open';
        if(s.now+900>=END)return 'return-window-open';
        pause(900);
      }
      if(!mobile().length||!foot()||!groupAt('h8'))return 'below-injury-open';
      const lit=log.findLast(t=>t.type==='ignite'&&t.light===light);
      const holder=lit?lit.id:held(striker);
      trip.belowExit.lamp=holder??null;
      if((!mobile().includes(holder)||light<=s.now+60)&&!someone('light')&&!mobile().some(i=>step(i,'ignite')))return 'below-open';
      for(const id of mobile())if(npc.prone.delete(id)){pause(3);record('stand-up',{id,cost:3});}
      trip.belowExit.clear=true;atFoot=true;
      if(!someone('leave-kennel'))return 'below-open';
      if(!someone('travel-party',d=>d.to==='junction'))return 'surface-open';
      prepareLastLeg();
      if(!someone('travel-party',d=>d.to==='village'))return 'surface-open';
      acceptGoods(false);
      return 'returned-from-base';
    }
