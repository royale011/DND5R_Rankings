  const owner=prior.record.loan.owner;
  const mark=prior.record.loan;
  need(ids.includes(owner)&&owner!=='Fighter' && mark.condition==='issued-at-sanctum' &&
    mark.received===true && mark.seenAtRidge===true && mark.remaining===1,
    'unwitnessed charge');
  let uses=1, dropped=false;
  function heldChime(id){
    const t=inventory.inspect('chime');
    return id===owner && !dropped && t.holder===id && t.held && uses===1 && able(id);
  }
  function extendPayment({id,actor,io}){
    const snapshot=()=>{
      const raw=io.snapshot();
      return {...raw,version:digest([raw.version,uses,dropped])};
    };
    function enumerate(req,state){
      if(req.actorId!==id||state.version!==snapshot().version)return [];
      if(req.claim!=='chime-use')return io.enumerate(req,io.snapshot());
      return req.adapterId==='sound-chime'&&heldChime(id)&&kas.current(id)&&kas.saw(id)?
        [{path:'chime',cost:{item:'chime',uses:1,sourceRef:ref('chime')}}]:[];
    }
    function commit(req,ticket){
      const v=snapshot();
      if(ticket.expectedVersion!==v.version||
        !enumerate(req,v).some(p=>p.path===ticket.path&&digest(p.cost)===digest(ticket.cost)))return false;
      if(req.claim!=='chime-use')return io.commit(req,{...ticket,expectedVersion:io.snapshot().version});
      actor.con='';
      uses--;
      note('chime-paid',{id,remaining:uses,key:ticket.actionId});
      return true;
    }
    return {snapshot,enumerate,commit};
  }
