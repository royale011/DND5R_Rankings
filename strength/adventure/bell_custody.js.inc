  // Publish the NPC interaction on the same Session ledger as the PCs.
  // World callbacks cannot recursively schedule events. A melee knockout
  // and a dropped item settle before the next participant is allowed to act.
  function bellOnFloor(){
    const id=holder('chime');
    if(id===null){
      const place=floor.get('chime');
      return place?.room==='center'?place.depth:null;
    }
    if(id==='Vecna'||local.get(id)!=='center'||zone(id)!==cave||pc(id).hp>0)return null;
    return vecna.depth(id);
  }
  add('enemy-object','utilize',{world:ctx=>{
    const {claim}=ctx.attempt;
    const from=claim?null:'Vecna',to=claim?'Vecna':null;
    need(holder('chime')===from&&zone('Vecna')===cave,'lost chime');
    if(claim){
      const at=bellOnFloor();
      need(inTurn('Vecna')&&vecna.alive()&&!vecna.read().asleep&&at!==null&&Math.abs(at-vecna.depth('Vecna'))<=5,
        'unreachable chime');
    }else need(vecna.read().asleep||!vecna.alive(),'active defender');
    return {ok:true,effects:[{kind:'custody',entityId:'chime',at:cave,fromHolder:from,toHolder:to}]};
  }});
  function settleBell(){
    const claim=vecna.claiming();
    const lost=held('Vecna','chime')&&(vecna.read().asleep||!vecna.alive());
    if(!claim&&!lost)return;
    const depth=vecna.depth('Vecna');
    const ground=claim?bellOnFloor():depth;
    session.schedule({adapterId:'enemy-object',at:clock(),sourceRef:ref('utilize'),claim});
    session.advanceTo(clock());
    need(holder('chime')===(claim?'Vecna':null),'unpaid chime transfer');
    vecna.settled(claim);
    if(claim)floor.delete('chime');
    else floor.set('chime',{room:'center',depth,owner:'Vecna'});
    note(claim?'enemy-took':'enemy-dropped',{item:'chime',id:'Vecna',round:encounter.round,depth,ground,asleep:vecna.read().asleep});
  }
