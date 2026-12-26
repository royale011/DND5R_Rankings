    touch('offer-load');
    assert.equal(where(),'gatehouse');
    touch('confirm-shelter');
    if(select(p,id,'present-remains')){
      assert.ok(select(p,C,'stand'));
      touch('draw',{item:'rebel-key'});
      if(relay)assert.ok(select(p,R,'open-black',{gate:'g31',to:'g33'}));
      p.waitRound();
      const jump=p.result().at,ready=q.formation==='ready';
      const take=(v,op,fields={})=>v.attempts.find(a=>a.adapterId===op&&
          Object.entries(fields).every(([k,x])=>a[k]===x));
      if(ready)p.turn(C,v=>{
        if(v.visible.at==='gatehouse')return take(v,'entry-circle');
        return take(v,'prepare-step')??null;
      });
      for(const who of ready?[W]:[W,C]){
        p.turn(who,v=>{
          if(v.visible.at==='gatehouse')return take(v,'entry-circle');
          if(v.visible.at==='g33-rim'){
            const forward=take(v,'cross-black',{gate:'g33'});
            if(forward){
              if(ready){
                const reaction=take(p.view(C),'step-through');
                assert.ok(reaction);
                p.execute(C,reaction);
              }
              return forward;
            }
            return who===W&&!relay?take(v,'open-black',{gate:'g33',to:'g31'}):null;
          }
          if(v.visible.at==='g31-rim')return take(v,'walk',{to:'area31'});
          if(ready&&v.visible.at==='area31'&&v.visible.people.some(e=>e.id===C&&e.conscious))
            return take(v,'walk',{to:'area32'})??take(v,'dash')??null;
          return null;
        });
        assert.equal(p.result().at,jump);
      }
      if(relay){
        p.turn(R,v=>{
          if(!v.visible.people.some(e=>e.id===C&&e.conscious)||
             !v.visible.people.some(e=>e.id===W&&e.conscious))return null;
          const target=v.visible.at==='g31-rim'?'area31':v.visible.at==='area31'?'area32':null;
          if(!target)return null;
          return take(v,'walk',{to:target})??take(v,'dash');
        });
        assert.equal(p.view(R).visible.at,'area32');
        assert.equal(p.result().at,jump);
      }
      if(ready){
        assert.equal(where(),'area32');assert.equal(p.view(C).visible.at,'g31-rim');
        assert.ok(walkTo(p,C,'area31'));
        go('area31');
      }
    }
