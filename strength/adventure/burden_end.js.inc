for(const q of JSON.parse(jobs)) {
  const {observation:b,decisions}=run(q,'usual');
  const {epoch,preparation,before,initialEquipment,endingEquipment,dropped}=b;
  // Work on the same clock. Only the reporting origin moves to room entry.
  const effects=b.events.filter(e=>e.at>=epoch && ['follow','surge-dash','patient-at-release','death-step',
    'lay','wind','rage','resist','aura','death-aura','death-roll','indomitable','relentless','dodge',
    'aid-heal','aid-lift','aid-check','set-down','aid-route','opportunity-attack','enemy-turn','mage-spell'].includes(e.type));
  for (const e of effects) {
    e.at-=epoch;
    if(e.type==='enemy-turn' && e.attacks)
      e.attacks=e.attacks.map(a=>[a.id,a.faces,a.ac,a.hit,a.damageDice,a.damage?.amount??0]);
  }
  const w=b.withdrawal;
  for (const k of ['deadline','workshopDisabledAt','end'])if(w[k]!==null)w[k]-=epoch;
  for (const a of w.arrivals)a.at-=epoch;
  for (const e of b.checks)e.at-=epoch;
  for (const e of b.reactions)e[4]-=epoch;
  const prepaid=b.paid.filter(x=>x[2]<epoch);
  const paid=b.paid.filter(x=>x[2]>=epoch).map(([k,id,at,...rest])=>[k,id,at-epoch,...rest]);
  b.objective.at-=epoch;
  b.freedom.at-=epoch;
  console.log(JSON.stringify({q,rankEligible:false,decisions,at:b.now-epoch,stop:b.stop,begin:b.begin,
    before,preparation,epoch,initialEquipment,endingEquipment,dropped,prepaid,
    freedom:b.freedom,goal:b.objective,withdrawal:w,loc:b.loc,end:b.end,paid,checks:b.checks,
    reactions:b.reactions,orders:b.orders,effects,tape:b.tape}));
}
