    const out=new Set(),hauling=new Map();
    let fleeing=null;
    function passageBack(){
      if(fleeing)return;
      fleeing=note.breakAway={...instant(),at:frame.now,checkpoint:orders(),logSize:note.log.length,
        stance:deal.pursuit,line:deal.edge,covered:[],grips:[]};
      board.exitLane(true);log('rally',{});
    }
    function divert(id){
      const target=hauling.get(id);
      if(target&&(!able(hero(id))||hero(target).dead||able(hero(target))))hauling.delete(id);
    }
    function secured(id){
      const point=spot(id);
      need(point[1]>=deal.edge&&!out.has(id),'lost route');
      out.add(id);
      fleeing.covered.push({id,point,at:frame.now,hp:hero(id).hp});
    }
    function getAway(i,rd){
      const id=ids[i],a=hero(id);
      if(out.has(id)||!able(a))return true;
      let left=a.p.speed;
      if(prone.has(id)){left/=2;prone.delete(id);log('rise',{id,paid:left});}
      for(const by of hauling.keys())divert(by);
      const danger=spot(id);
      if(triage(i,rd))return true;
      divert(id);
      // A visible stable ally within reach may be moved at double cost.
      const patient=squad().find(k=>hero(k).stable&&!hero(k).hp&&
        ![...hauling.values()].includes(k)&&dist(danger,spot(k))<=5);
      const cunning=i===3&&day.lv>=2&&a.bonus;
      let busy=false;
      if(deal.assist&&patient&&!hauling.has(id)&&!threat(danger)){
        own(i,id,'Grapple',ref('turn'),()=>({id,patient,reach:dist(danger,spot(patient)),stable:true}));
        hauling.set(id,patient);
        fleeing.grips.push({id,patient,point:danger,to:spot(patient),at:frame.now});
        busy=true;
      }
      const other=hauling.get(id);
      const cost=other?2:1;
      const ceiling=left+(busy?0:a.p.speed)+(cunning?a.p.speed:0);
      const goal=p=>p[1]>=deal.edge+(other?1:0);
      const walk=budget=>route(danger,Math.floor(budget/cost),goal,true,id,p=>p[0]>=5&&p[0]<=8&&p[1]>=15);
      let plan=walk(ceiling);
      const exposed=[danger,...plan.path.slice(0,-1).map(p=>p.point)].some(threat);
      if(exposed){
        if(busy&&!cunning)return true;
        own(i,id,'Disengage',ref(cunning?'Cunning Action':'Disengage'),()=>({id} ),cunning?'bonus':'main');
        if(cunning)a.bonus=false;else busy=true;
      }
      const extra=cunning&&!exposed;
      if(busy||exposed)plan=walk(left+(busy?0:a.p.speed)+(extra?a.p.speed:0));
      const allowance=left;
      if(!busy&&plan.paid*cost>left){
        own(i,id,'Dash',ref('Dash'),()=>({id}));
        left+=a.p.speed;
      }
      if(plan.paid*cost>left){
        need(extra&&a.bonus,'unavailable bonus');
        own(i,id,'Dash',ref('Cunning Action'),()=>({id}),'bonus');
        a.bonus=false;left+=a.p.speed;
      }
      log('escape-actions',{id,left,allowance,exposed,busy,cunning});
      // The dragged person occupies the square just vacated. Do not
      // stop in another living creature's space or leave half the pair
      // exposed across a bend treated as blocking line of sight.
      if(other&&plan.paid){
        const occupied=squad().filter(k=>k!==id&&k!==other).map(spot).concat(living().map(pos));
        const blocked=p=>occupied.some(q=>dist(p,q)===0);
        let path=plan.path.slice();
        while(path.length){
          const to=path.at(-1).point,trail=path.at(-2)?.point??danger;
          if(!blocked(to)&&!blocked(trail)&&dist(to,spot(other))!==0&&
               (to[1]<deal.edge||trail[1]>=deal.edge))break;
          path.pop();
        }
        const paid=path.reduce((n,e)=>n+e.step,0);
        plan={...plan,paid,path,end:path.at(-1)?.point??danger};
      }
      if(plan.paid){
        travel(id,plan,Math.floor(left/cost),'west-exit',{disengaged:exposed,charged:plan.paid*cost,left,carried:other??null});
        if(other){
          pc[ids.indexOf(other)]=[...(plan.path.at(-2)?.point??danger),0];
          log('carried',{id,target:other,point:spot(other)});
        }
      }
      if(goal(spot(id))){
        secured(id);
        if(other){secured(other);hauling.delete(id);}
      }
      return true;
    }
    function exitState(){
      if(!fleeing)return false;
      if(!up().length&&squad().every(id=>hero(id).stable)){
        const all=crew.every(id=>hero(id).dead||out.has(id));
        endNow(all&&out.size?'out-of-sight':out.size?'separated':'down');
      }
      return true;
    }
