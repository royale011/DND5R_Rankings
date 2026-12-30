for(const q of JSON.parse(jobs)) {
  const {observation:b,decisions}=run(q,'usual');
  const effects=b.events.filter(e=>['lay','wind','rage','resist','aura','death-aura','death-roll','indomitable','relentless','dodge',
    'aid-heal','aid-lift','aid-check','set-down','aid-route','opportunity-attack','enemy-turn','mage-spell'].includes(e.type));
  for(const e of effects) if(e.type==='enemy-turn' && e.attacks){
    e.attacks=e.attacks.map(a=>[a.id,a.faces,a.ac,a.hit,a.damageDice,a.damage?.amount??0]);
  }
  console.log(JSON.stringify({q,rankEligible:false,decisions,at:b.now,stop:b.stop,begin:b.begin,
    freedom:b.freedom,goal:b.objective,withdrawal:b.withdrawal,loc:b.loc,end:b.end,paid:b.paid,checks:b.checks,
    reactions:b.reactions,orders:b.orders,effects,tape:b.tape}));
}
