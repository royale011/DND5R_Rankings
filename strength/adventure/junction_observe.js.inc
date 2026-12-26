  function observedAt(phase){
    const facts=journal();
    return {phase,at:s.now,location:facts.location?.passed?'eating-cave':null,
      dragged:!!facts.tracks?.dragged,volunteer:!!facts.escort?.passed,
      members:ids.map(id=>{
        const a=actor(id),o=view(id).observation;
        const claim=spell(o,'Healing Word')??deferredHealing(o,'Healing Word');
        return {id,able:able(a),hp:a.hp,max:a.p.hp,hd:a.hd,slots:[...a.slots],
          kit:held("Healer's Kit")===id?stock.kit:0,word:claim?.rank??null};
      })};
  }
