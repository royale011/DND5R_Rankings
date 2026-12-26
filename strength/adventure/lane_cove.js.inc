  // One lateral step at the landing. No free change to a surveyed return.
  // Only this locally assumed apron is walkable. Preserve the original PAD
  // cells, even after their owners shift to the side.
  const footprintRisk=(target,at,friends)=>{
    const self={...target,point:at},all=[self,...friends];
    let risk=0;
    for(const v of all){
      const shot=geometry.ray(boss,v,60);
      if(!geometry.lineHits(shot,self))continue;
      risk=Math.max(risk,friends.filter(t=>geometry.lineHits(shot,t)).length);
    }
    return risk;
  };
  const witnessed=new Set(), shifted=new Set();
  const atBase=u=>close(u.point,PAD[u.role]);
  function stepOffer(u,lease,back){
    if(!u?.pc||!lease||!u.hp||u.escaped||attached(u).length||u.form||!breathing(u))return null;
    const pos=u.point;
    const available=lease.movement-lease.moved;
    if(available<5||lease.moved>0)return null;
    if(back){
      if(!shifted.has(u.id)||!won(foes))return null;
      const home=PAD[u.role];
      if(!geometry.valid(u,home,units.filter(v=>v!==u&&!v.escaped)))return null;
      return {src:[...pos],to:home,back:true,cost:rule.cost(pos,home,lease.diagonal??0)};
    }
    if(!offsets||!atBase(u)||!witnessed.has(u.id)||!boss.hp||!eyes(u,boss))return null;
    const friends=alive().filter(t=>t!==u&&eyes(u,t));
    const before=footprintRisk(u,pos,friends);
    if(!before)return null;
    const seen=live(foes).filter(t=>eyes(u,t)&&!t.on);
    const physical=v=>[...footprint(v)].map(p=>p.join('/'));
    const reserved=Object.values(PAD).map(p=>p.join('/'));
    const here=seen.filter(e=>distance(u,e)<=(e===boss?10:5)).length;
    const options=[];
    for(let a=-1;a<=1;a++)for(let b=-1;b<=1;b++){
      if(!a&&!b)continue;
      const to=[pos[0]+a*5,pos[1]+b*5,pos[2]];
      const tile=to.join('/');
      if(reserved.includes(tile)||!eyes(u,{...u,point:to})||
         friends.some(f=>physical(f).includes(tile))||seen.some(t=>physical(t).includes(tile)))continue;
      const cost=rule.cost(pos,to,lease.diagonal??0);
      if(cost.feet>available)continue;
      const mover={...u,point:to,sheltered:false};
      const near=seen.filter(v=>distance(mover,v)<=(v===boss?10:5)).length;
      // No voluntary provocation in this conservative comparison. Read only
      // known enemies and visible squares, then check actual blockers again.
      if(near>here||seen.some(e=>threatens({start:distance(u,e),end:distance(mover,e),
          reach:e===boss?10:5,visible:eyes(e,u)})))continue;
      const pressure=footprintRisk(u,to,friends);
      if(pressure>=before)continue;
      options.push({src:[...pos],to,before,pressure,near,cost,back:false});
    }
    const pick=chooseCell(options,x=>[x.pressure,x.near,x.cost.feet],x=>x.to.join(','),
       seed,u.id,round,'b13-step');
    return pick?{...pick.plan,selection:pick.choice}:null;
  }
  function stepCommit(u,t,move){
    const before=t.moved;
    assert.deepEqual(move,stepOffer(u,t,move.back));
    const dest={...u,point:move.to};
    const cost=rule.cost(u.point,move.to,t.diagonal??0);
    assert.ok(cost.feet>0&&t.moved+cost.feet<=t.movement);
    const nearby=live(foes).filter(e=>!e.on);
    const openings=nearby.filter(e=>threatens({start:distance(u,e),end:distance(dest,e),
       reach:e===boss?10:5,visible:eyes(e,u),ready:e.ready!==false}));
    const valid=geometry.valid(u,move.to,units.filter(x=>!x.escaped&&x!==u))&&
        !heroes.some(x=>x!==u&&onField(x)&&footprint(x).some(p=>close(p,move.to)));
    // A hidden obstruction stops this attempt, without disclosing a
    // second destination or allowing an action through the blocker.
    t.moved+=cost.feet;t.diagonal=cost.carry;
    if(valid){
      for(const e of openings){
        if(!u.hp)break;
        e.ready=false;
        record('parting',e.id,u.id,move.src,move.to);
        if(e===boss)swing(e,u,'rend',11,2,6,6,{extra:true});
        else{
          const {hit,bias}=swing(e,u,'crush',5,1,6,3);
          if(hit&&e.hp){
            e.on=u.id;e.point=[...u.point];e.covers=bias>0;
            record('attach',e.id,u.id,e.covers);
          }
        }
      }
      if(u.hp){
        u.point=move.to;u.sheltered=move.back;
        for(const e of attached(u))e.point=[...u.point];
        if(move.back)shifted.delete(u.id);else shifted.add(u.id);
      }
    }
    record('sidestep',u.id,{...move,at:[...u.point],valid,beforeMove:before,used:t.moved,budget:t.movement,
      actual:nearby.map(e=>[e.id,e===boss?10:5,geometry.distance({...u,point:move.src},e),geometry.distance(dest,e)])});
  }
  // Count only physically distinct target options. Repeated template
  // anchors must not buy additional chances to hit a particular group.
  let decision=0;
  function select(actor,scope,candidates,key,rank){
    if(!candidates.length)return;
    const pick=chooseCell(candidates,rank,key,seed,owner,round,'b13-'+actor.id+'-'+scope+'-'+(++decision));
    if(pick.choice.peers.length>1)record('tied',actor.id,scope,pick.choice);
    return pick.plan;
  }
