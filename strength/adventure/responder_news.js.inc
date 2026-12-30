    // A runner must physically clear the fight and use the same passage
    // toward the pool. An announcement is only available after this move.
    function bringNews(r,rd,budget){
      const idx=frame.boundary.index;
      const p=route(pos(r),budget,q=>roads.approach(q)&&q[1]===8,false,r.id,q=>!cave(q));
      if(!p.paid&&!roads.approach(pos(r)))return enemyStep(r,rd);
      if(p.paid){
        own(idx,r.id,'Disengage',ref('Goblin'),()=>({id:r.id}),'bonus');
        travel(r.id,p,budget,'report',{disengage:true});
      }
      if(pos(r)[1]!==8)return true;
      atPost.delete(r.id);
      towards(r,'report-route',pos(r),'courier');
      relief.reporter={id:r.id,rd,at:frame.now,point:pos(r),distance:0};
      return true;
    }
    function message(r,rd){
      const v=relief.reporter;
      if(!v||v.id!==r.id||v.delivered||r.zone!=='report-route')return true;
      const path=v.path??=roads.pathTo('pool-b',v.point[0]===11?2:3).reverse().slice(0,-2);
      let left=r.speedUntil==null?60:40,phase=0;
      let j=v.index??0;
      for(;j+1<path.length;j++){
        const step=roads.cost(deal.grid,path[j],path[j+1],phase);
        if(left<step.feet)break;
        left-=step.feet;v.distance+=step.feet;phase=step.phase;
      }
      own(frame.boundary.index,r.id,'Dash',ref('Dash'),()=>({messenger:true,at:path[j]}));
      v.index=j;r.xy=[...path[j],0];
      if(j===path.length-1){
        const recipient=rear.find(u=>u.zone==='h7'&&u.name==='Goblin'&&u.e.hp>0&&dist(pos(u),path[j])<=30);
        v.delivered=frame.now;v.to=recipient?.id??null;
        const free=path[j];need(!rear.some(u=>u.zone==='h7'&&!dist(free,pos(u))),'occupied messenger destination');
        need(free,'no messenger space');
        towards(r,'h7',free,'report');
        if(!rear.includes(r))rear.push(r);
      }
      return true;
    }
