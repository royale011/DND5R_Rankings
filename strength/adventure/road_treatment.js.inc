const screens=history.filter(e=>e.action==='seek-patient'||e.action==='sight-after-move');
const firstDecision=history.findIndex(e=>e.at>=9724);
const same=digest(firstDecision<0?history:history.slice(0,firstDecision));
const aided=history.filter(e=>e.action==='Healing Word').map(e=>[e.at,e.target,e.rank,e.before.hp,e.after.hp]);
const blows=history.filter(e=>e.action==='damage'&&e.id==='wizard').map(e=>[e.at,e.cause,e.after.hp,e.witnesses]);
const turns=history.filter(e=>e.action==='native death save resolved').map(e=>[e.at,e.id,e.after.hp,e.after.failures,e.after.dead]);
const risk=history.filter(e=>e.opportunity).map(e=>[e.at,e.id,e.target,e.damage]);
const band=history.filter(e=>e.id==='cleric'&&e.action==='movement'&&e.at>=9630).map(e=>[e.at,e.from,e.to,e.cost,e.budget]);
const fees=t.session.audit().filter(e=>e.type==='native-step'&&e.payments?.length)
   .flatMap(e=>e.payments.map(q=>[e.at,q.actorId,q.spell,q.rank,q.route]));
const treatment={contacts:reg.contactLog,screens,firstDecision,same,aided,blows,turns,risk,band,fees};
console.log(JSON.stringify({spec,...evidence,treatment,rankEligible:false}));
