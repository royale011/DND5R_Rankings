    // The H8 arena includes the foot and shaft. The map-room transfer
    // alone never places a climber on the upper floor.
    function approach(){
      const order=npc.marchOrder();
      const flame=log.findLast(v=>v.type==='ignite'&&v.light===light);
      let lamp=flame?.id??'cleric';
      if(!order.length||!order.includes(lamp)||!able(actor(lamp)))return 'lamp-open';
      const head=flame?lamp:order[0];
      if(flame){order.splice(order.indexOf(head),1);order.unshift(head);}
      const via={order,head,kind:flame?'torch':'Light',shade:false,when:null,below:{},noise:[],glow:null};
      written.add('h6>h8');
      if(!march('h6','h8'))return 'approach-open';
      staging=via;
      if(!flame){
        // Cast only on the priest's own small fire steel before any handoff.
        if(!litSteel||light<=s.now+3000){
          if(!step('cleric','light'))return 'lamp-open';
        }
        if(!step('cleric','pass-light'))return 'lamp-open';
        lamp=head;
        if(deal.cover&&!step(head,'shade-light'))return 'shade-open';
      }
      if(via.kind==='torch'&&held(lamp+'-torch')!==lamp)return 'lamp-open';
      if(light<=s.now+300)return 'lamp-open';
      const start=s.now;
      record('lineup',{order,head,kind:via.kind,shade:via.shade,light});
      const emit=(kind,when)=>{
        if(!via.noise.some(n=>n.kind===kind))via.noise.push({kind,when});
      };
      emit('soft',start);
      const decide=()=>{
        const info={intent:deal.intent,brace:deal.brace,signals:Object.values(via.below).filter(v=>v.ready).length,
          people:order.length,elapsed:s.now-via.when,lightLeft:light-s.now};
        const decision=pausePlan(info);
        record('choice',{...info,decision});
        return decision;
      };
      let reason=null;
      climbLine: for(const [j,id] of order.entries()){
        const depth=5*(j+1),a=actor(id);
        const b=via.below[id]={depth:30,attempt:0,ready:false,due:null};
        for(;;){
          if(!able(a))return 'climb-aid-open';
          const since=s.now;
          if(!step(id,'shaft-test'))return 'climb-open';
          const e=log.at(-1);
          need(e.type==='shaft'&&e.direction==='up'&&e.who===id,'wrong climb');
          b.attempt=e.attempt;
          if(e.damage){
            emit('fall',s.now);
            // A PC who is already above cannot administer a kit from the foot.
            // A downed climber is a rescue decision, not an automatic retry.
            if(!able(a)&&(!rescue()||!able(a)))return 'climb-aid-open';
            if(npc.prone.delete(id)){pause(3);record('stand-up',{id,cost:3});}
            if(b.attempt>deal.retries||a.hp<=3)return 'shaft-open';
            if(j>0&&decide()!=='wait')return 'hold-interrupted';
            continue;
          }
          const slow=e.result==='slow',cost=dropBudget(j,depth,equipped(id).speed);
          const due=since+(slow?600:cost.elapsed);
          const deadline=j&&deal.brace==='grip'?via.when+60:Infinity;
          if(slow&&since+60<=Math.min(deadline,due))emit('scrape',since+60);
          if(j&&due>deadline){
            if(deadline>s.now)pause(deadline-s.now);
            b.due=due;
            // Only elapsed time and the missing signal are visible to the leader.
            reason=decide();need(reason!=='wait','unexpired hold');
            break climbLine;
          }
          if(due>s.now)pause(due-s.now);
          b.depth=depth;b.ready=true;
          if(!j){
            via.when=s.now;
            if(!via.shade)via.glow=s.now;
          }
          record('rung',{id,stage:j,depth,from:since,slow,elapsed:s.now-since});
          reason=decide();
          if(reason!=='wait')break climbLine;
          break;
        }
      }
      for(const id of order)via.below[id]??={depth:30,attempt:0,ready:false,due:null};
      need(via.when!==null&&reason&&reason!=='wait','premature reveal');
      if(!foot()||light<s.now+300)return 'timing-open';
      // The final 5 ft is paid on the approach. Only then is the source
      // uncovered. The rest of the file must still spend its own movement.
      const leave=s.now;
      if(!step(head,'cross-lip'))return 'lip-open';
      if(via.glow!==null&&leave===via.when)via.glow=null;
      via.below[head].depth=0;
      via.contact=s.now;
      via.cues=observe({seed:deal.seed,listen:deal.listen,noise:via.noise,glow:via.glow,
         contact:via.contact,external:deal.alert});
      record('breach',{...via,leave,reason,start});
      npc.formLine(order);
      npc.receive(via);
      staging=null;
      return null;
    }
