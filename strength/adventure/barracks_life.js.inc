  // Turns at a shared timestamp follow the actual policy order. A PC who
  // has already had a save cannot act again just because healing arrives.
  const collapse=new Map(),awaiting=new Map(),slotSpent=new Map(),streams=new Map();
  function settle(id){
    if(awaiting.get(id)===clock()){
      emit({event:'approach-save',actor:id});
      reconcile();
    }
  }
  function lane(...key){
    const tag=JSON.stringify(['vault/approach/v2',seed,level,...key]);
    if(!streams.has(tag))streams.set(tag,new Dice(createHash('sha256').update(tag).digest().readUInt32LE()));
    return streams.get(tag);
  }
