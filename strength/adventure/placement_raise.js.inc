    // This is a conditional continuation, never a pre-combat choice based on a future die.
    if(!a.hp){
      const previous=structuredClone(finish('down'));
      assert.ok(haul.snapshot().completed && h.at(gem)===at(W) && !h.holder(gem));
      const start=aftermathRun.settle(s,{...previous,night:first.night});
      assert.ok(start.wake==='immediate' && direction===1 && a.hp===1);
      const clockAtWake=clock();
      let trade=null;
      const count=watch.log.length;
      reason=null;
      for(let n=0;i!==45;n++){
        assert.ok(n<5);
        const origin=i;
        s.sceneTurn(W,(v)=>{
          if(!start.airborne()){
            if(!start.end().stood){
              // Wild Resurgence is neither a spell nor the free object interaction.
              if(!a.wild){
                assert.ok(!trade && h.leaseFor(W) && a.slots[0]>0 && a.p.level>=5);
                const slot=a.slots[0];
                world(()=>{a.slots[0]--;a.wild++;});
                trade={at:clock(),rank:1,slot,after:a.slots[0],wild:a.wild,source:h.situation.resurgence};
              }
              return start.choose(v);
            }
            if(!form.active())return start.choose(v);
            if(h.holder(gem)!==W){
              const grab=v.attempts.find(x=>x.adapterId===gather.id);
              assert.ok(grab);
              return grab;
            }
            return start.choose(v);
          }
          if(i===45)return;
          return v.attempts.find(x=>x.adapterId===move.id)??v.attempts.find(x=>x.adapterId==='dash');
        });
        const rec=s.turns().at(-1);
        assert.ok(start.airborne()&&i>origin&&h.holder(gem)===W);
        turns.push([rec.at,origin,i,rec.moved,rec.movementBudget]);
        if(!join.first)s.session.advanceTo(s.session.nextOwnTurnAt(W));
        watch.act(i,100+n);
        haul.loss();
        if(!a.hp)break;
      }
      second={previous,clockAtWake,trade,watchIndex:count,fall:start.end(),picked:recovered};
      if(!a.hp){
        const next=aftermathRun.settle(s,{i,join,night:first.night,watch:watch.log,outcome:'down'});
        second.again=next.end();
        return finish('second-drop');
      }
    }
