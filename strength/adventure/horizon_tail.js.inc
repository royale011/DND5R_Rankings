// Independent second order. A receipt does not move anybody or grant a rest.
export function secondOrder(day,p,q){
  const start=day.result(),offset=start.history.length,first=day.session.audit().length;
  const now=()=>p.result().at;
  const keep=()=>day.party.actors.map(({id,actor:a})=>({
    id,point:where(p,id),hp:a.hp,maximum:a.p.hp,hd:a.hd,dead:a.dead,slots:[...a.slots],
    spent:[...a.used],con:a.con||null,held:p.view(id).visible.held
  }));
  const points=[{name:'handoff',at:now(),team:keep()}];
  const piece=name=>points.push({name,at:now(),team:keep()});
  function close(reason){
    const r=day.result(),log=day.session.audit().slice(first);
    if(r.coverage.execution.executionFaults.length)throw Error('continuation execution fault');
    const later=r.history.slice(offset),seen=new Set(['early-aid','ward-used','reinforcements',
      'healing','fallen','approach-save','stable-recovery','shards-heard','guard-merger','patrol-post','exile-return']);
    const hits=r.damage.slice(start.damage.length).filter(h=>party.includes(h.id))
      .map(h=>[h.at,h.id,h.by??null,h.before.hp,h.amount,h.after.hp,h.warded??false,h.after.dead,h.after.maxHp]);
    const live=r.positions.filter(g=>g.id.startsWith('relief-'));
    const rolled=r.history.find(h=>h.kind==='reinforcements');
    const heads=r.positions.filter(g=>party.includes(g.id));
    return {reason,points,entry:start.at,at:r.at,team:keep(),heads,live,hits,arrival:rolled?.at??null,
      guards:later.filter(h=>h.kind==='guard-action').map(h=>[h.at,h.actor,h.steps]),
      events:later.filter(h=>seen.has(h.kind)),
      spent:log.filter(h=>h.type==='completion'&&party.includes(h.actorId)).map(h=>
       [h.at,h.actorId,h.adapterId,h.channel,h.declaration.to??h.declaration.target??null,h.payment?.cost?.slotRank??null]),
      rests:r.restReceipts.slice(start.restReceipts.length),alert:r.alerts,
      key:r.keys.find(g=>g.id===key).position,giant:r.positions.find(t=>t.id==='troll35'),
      status:heads.every(x=>x.hp>0),originalCreditFrozen:true};
  }
  // The original crew must be able to act. No automatic carry, replacement
  // or appearance of the wizard back in 33.
  if(!start.approachEvidence.receipt)return close('no-handoff');
  if(!party.every(k=>p.view(k).own.state.hp>0))return close('not-ready');
  if(!select(p,'wizard','entry-circle'))return close('meeting');
  if(!march(p,['g33-rim','area33']))return close('meeting');
  p.waitRound();
  const clear=()=>party.every(i=>p.view(i).own.state.hp&&where(p,i)==='area33'&&
    !p.view(i).visible.enemies.some(e=>!e.down||e.unstable));
  if(!clear())return close('unsafe');
  piece('together');
  // Do not run through an unbound patrol. This is an adjudicator stop,
  // not a player anticipating a particular encounter.
  const gate=day.result().alerts;
  if(gate.insideRemainder+3600>=14400||gate.book)return close('alert-before-hour');
  if(q.window==='rest'){
    if(!party.every(id=>p.view(id).attempts.some(is('short-rest'))))return close('unavailable');
    p.rest(party);
  }else{
    if(q.window!=='duty')throw Error('not an assigned duty');
    const s=day.session,quotes=party.map(id=>{
      const d=s.view(id).attempts.find(is('carry-stores'));
      if(!d)return null;
      return s.quotes(id,d)[0];
    });
    if(!quotes.every(Boolean))return close('unavailable');
    for(const z of quotes)s.start(z);
    day.advance(now()+3600);
  }
  piece('hour');
  if(!clear())return close('interrupted');
  // The second task is known only now. A later casting is conditional on
  // remaining stock, an occupied main action and the three recipients.
  if(q.delay){
    p.turn('cleric',v=>v.attempts.find(d=>d.adapterId==='cast-aid'&&d.rank===4&&!d.targets.includes('rogue'))??null);
    piece('offered');
  }
  if(!march(p,['area33','area34','shard-middle','area35']))return close('approach');
  piece('barracks');
  const won=fight(p,{rounds:18});
  if(party.every(g=>!p.view(g).own.state.hp))p.lastChance();
  if(!won)return close('opposition');
  return close('secured');
}
