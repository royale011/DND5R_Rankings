    // Same initial collapse as the wolf branch. No finished-fate filter.
    // A visible nearby casualty is enough to stay and watch. A dropped item
    // is accessible only at its actual square. The guard may not perform
    // another main action while picking it up and putting it away.
    const watchLog=note.safekeeping=[];
    const seized=new Map();
    function recoverPrize(r){
      if(!r||!stationed().includes(r)||!still||!arrest.length||up().length)return false;
      const start=pos(r);
      const local=p=>dist(start,p)<=5&&seeFrom(start,p);
      const witnesses=crew.filter(id=>local(spot(id)));
      if(!witnesses.length)return false;
      const objects=[...dropped].filter(([item,d])=>d.zone===zone&&held(item)===null&&
        local(d.point)&&position(item).at===zone&& !seized.has(item));
      const collect=deal.ground!=='guard'&&objects.length>0;
      const near=peer(r.id,frame.boundary.round,'guard-loose',objects,t=>t[0],t=>dist(start,t[1].point));
      if(!collect&&deal.ground==='take')return false;
      const id=r.id;
      const el={...atTurn(),atPoint:start,witnesses,available:objects.map(([item,d])=>[item,d.point.slice(0,2)]),
        prefix:note.log.length};
      if(collect){
        const [item,d]=near;
        need(position(id)?.at===zone&&position(item).holder===null,'unreachable item');
        own(frame.boundary.index,id,'Utilize',ref('turn'),()=>{
          events({action:'stow-loose-weapon',sourceRef:ref('turn'),item,interaction:1},
            [{kind:'custody',entityId:item,fromHolder:null,toHolder:id,at:zone}]);
          el.took=item;
          seized.set(item,{...d,keeper:id});dropped.delete(item);
          return {item,interaction:1};
        });
      }else{
        own(frame.boundary.index,id,'Dodge',ref('well-dodge'),()=>({id}));
        r.guarded=true;
      }
      watchLog.push(el);
      return true;
    }
    function losePrize(r){
      for(const [item,d]of seized)if(d.keeper===r.id){
        need(held(item)===r.id,'unheld item');
        const point=pos(r);
        events({action:'fall-with-loot',item,point},[{kind:'custody',entityId:item,fromHolder:r.id,toHolder:null,at:zone}]);
        dropped.set(item,{owner:d.owner,zone,point:[...point,0]});
        seized.delete(item);
        watchLog.push({...atTurn(),keeper:r.id,released:item,point});
      }
    }
    // If a conscious archer has lost the bow and still has the melee
    // weapon, use the current turn's remaining movement. No enemy behind
    // a wall is eligible, and no opportunity attack can be bypassed here.
    function reachWithBlade(i,rd,budget){
      if(!watchLog.length||!seized.size||!budget)return false;
      const id=ids[i],a=hero(id),rogue=i===3;
      if(!rogue&&a.p.cls!=='Ref')return false;
      const ranged=rogue?'Shortbow':'ref-bow',blade=rogue?'Rapier':'ref-dagger';
      if(!seized.has(ranged)||held(blade)!==id||threat(spot(id)))return false;
      const enemies=hostiles(id).filter(t=>see(id,pos(t)));
      if(!enemies.length)return false;
      const dash=rogue&&day.lv>=2&&a.bonus;
      const available=budget+(dash?a.p.speed:0);
      const plans=enemies.map(r=>({r,plan:route(spot(id),available,
        p=>dist(p,pos(r))===5&&board.touch(p,pos(r)),true,id,p=>!cave(p))}))
        .filter(({plan})=>plan.paid&&plan.path.slice(0,-1).every(p=>!threat(p.point)));
      if(!plans.length)return false;
      const {r,plan}=peer(id,rd,'close-with-blade',plans,t=>t.r.id,
        t=>t.plan.need===null?10000:t.plan.need);
      if(plan.paid>budget){
        need(dash,'missing pursuit');
        own(i,id,'Dash',ref('Cunning Action'),()=>({id}),'bonus');a.bonus=false;
        budget+=a.p.speed;
      }
      travel(id,plan,budget,'switch-to-blade');
      if(!see(id,pos(r))||dist(spot(id),pos(r))!==5||!counter(i,r,rd))dodge(i);
      return true;
    }
