  const peers=()=>h.party.actors.filter(m=>m.actor.hp>0 && !m.actor.incapacitated && !m.actor.special?.incapacitated &&
    h.player.view(m.id).observation.visible.room==='13').map(m=>m.id);
  const useLink=['link','patient'].includes(q.coord);
  let linkCost=null;
  if(useLink){
    h.begin('wizard');
    const offer=h.player.view('wizard').attempts.find(x=>x.adapterId==='prior-link');
    assert.ok(offer,'no source-qualified bond');
    const [ticket]=h.quotes('wizard',offer);
    const key=h.commit(ticket);
    linkCost={key,rank:ticket.cost.rank,slot:ticket.cost.slotRank,route:ticket.cost.route,components:ticket.cost.cast.components};
    h.end();
  }
