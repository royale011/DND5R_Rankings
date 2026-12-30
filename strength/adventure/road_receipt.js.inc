// Local account of the last leg. The driver never sends the scout on
// evidence from this stream.
const meeting=history.filter(e=>['meet-start','reach-camp','reach-front','meet-check','door-noise','guard-awakened','source-random-encounter-check'].includes(e.action));
const whom='warlock',handoff=meeting.find(e=>e.action==='meet-check');
const tests=history.filter(e=>e.id===whom&&e.at>10230&&e.channel).map(e=>{
  const {sourceRef,channel,action,at,skill,dc,faces,modifier,passed,door,point,cover,from,to,feet,interaction,received,total}=e;
  return {channel,action,at,skill,dc,faces,modifier,passed,door,point,cover,from,to,feet,interaction,received,total};
});
const road=history.filter(e=>e.id===whom&&e.at>10230&&e.action==='movement');
for(const a of road)assert.ok(a.cost<=a.budget+1e-7 && a.cost+1e-7>=a.feet);
const travel=road.map(e=>[e.at,e.from,e.to,e.feet,e.cost,e.budget,e.gate??'']);
const payments=t.session.audit().filter(e=>e.type==='native-step'&&e.at>10230&&e.payments?.length)
  .flatMap(e=>e.payments.map(q=>[e.at,q.actorId,q.spell,q.rank,q.route]));
const legs={meeting,tests,travel,payments,opened:x.state.mapOpened,
  holder:t.referee.stock.inventory.inspect('d33-rift-map').holder,alive:t.referee.stock.inventory.inspect('d33-rift-map').alive,
  speakers:t.referee.registry.rows.filter(n=>n.id.startsWith("u01-")).map(n=>[n.id,n.sleep]),
  close:reg.pcs.map(k=>[k.id,k.node,k.area,k.xy,k.hidden]),source:t.referee.registry.gift.used};
console.log(JSON.stringify({spec,...evidence,legs,rankEligible:false}));
