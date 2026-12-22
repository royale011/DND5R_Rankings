    // A runner who shoots back is no longer just a lost trail. Decisions
    // use visible threats, never the number the referee rolled.
    const attackers=new Set(),searched=new Map();let lastReport=-1;
    function answerThreat(i,rd){
      const id=ids[i],visible=hostiles(id);
      if(!pack.arrival||!visible.some(v=>v.relay||attackers.has(v.id)))return false;
      const close=visible.filter(r=>dist(spot(id),pos(r))<=5);
      const targets=close.length?close:visible.filter(t=>t.relay||attackers.has(t.id));
      const t=peer(id,rd,'defend-from-fire',targets,e=>e.id,e=>
        dist(spot(id),pos(e))-10*Number(e.e.hp*2<=e.e.m.hp));
      offHand(i,rd);
      log('defense',{id,target:t.id,visible:targets.map(q=>q.id),point:spot(id)});
      if(!counter(i,t,rd))dodge(i);
      return true;
    }
    function seekThreat(i,rd,movement){
      const id=ids[i];
      if(!pack.arrival||lastReport<rd-1||searched.get(id)===lastReport||hostiles(id).length||threat(spot(id)))return false;
      searched.set(id,lastReport);
      // Search from the side of the stream that has already been traversed.
      // Do not know the tile of an enemy behind the corner.
      const plan=route(spot(id),movement,p=>board.mouth(p),true,id,p=>!cave(p)&&!roads.approach(p));
      if(plan.paid&&plan.path.every(t=>!threat(t.point)))travel(id,plan,movement,'peek');
      if(!lamp&&i===1&&cast(i,'Light',0)!==null){
        lamp=id;litTo=frame.now+3600;
        own(i,id,'Light',ref('Light'),()=>{log('lit',{id,point:spot(id)});return {};});return true;
      }
      const options=hostiles(id);
      if(options.length){
        const target=peer(id,rd,'return-fire',options,v=>v.id,v=>dist(spot(id),pos(v)));
        if(!counter(i,target,rd))dodge(i);
      }else dodge(i);
      return true;
    }
