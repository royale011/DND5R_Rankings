    // A guard may approach a casualty he can see. No path to a hidden wolf
    // is ever requested. Stop and reconsider the situation after each step.
    function crossWatch(r,open){
      const start=pos(r),id=r.id;
      const prospects=crew.filter(k=>dist(start,spot(k))<=60&&seeFrom(start,spot(k)));
      if(!prospects.length)return null;
      const by=peer(id,frame.boundary.round,'inspect-body',prospects,k=>k,k=>dist(start,spot(k)));
      const p=spot(by),near=q=>dist(q,p)===5&&seeFrom(q,p);
      if(near(start))return null;
      const occupied=[...crew.map(spot),...stationed().filter(t=>t!==r).map(pos),...teeth().map(pos)];
      const speed=r.e.m.speed-(r.speedUntil==null?0:10);
      const rise=r.onGround?speed/2:0;
      const budget=speed-rise;
      const path=board.walk({grid:deal.grid,start,budget,occupied,blocked:occupied,
        allowed:q=>!(q[0]===15&&q[1]===10),goal:near});
      if(!path.paid)return null;
      const steps=[];
      let end=start,paid=0;
      for(const t of path.path){
        steps.push(t);paid+=t.step;end=t.point;
        if(custodySight(end,open).length)break;
      }
      need(paid<=budget,'overspent movement');
      const move={...atTurn(),id,by,p,start,end,paid,budget,rise,path:steps,occupied};
      r.onGround=false;r.xy=[...end,0];
      log('move',{...move,why:'guard-to-body'});
      return move;
    }
    const custodySight=(p,open)=>kennelResponse.observable(p,open,dist,seeFrom);
