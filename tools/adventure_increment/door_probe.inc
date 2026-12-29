  const history=t.history;
  const focus=picks.findIndex((_,i)=>i===hero);
  const personal={},moments=[];
  for(const row of history){
    if(row.actorId===ids[focus]||(!row.actorId&&row.id===ids[focus])){
      personal[row.action]=(personal[row.action]??0)+1;
      if(row.potent)personal.potent=(personal.potent??0)+1;
      if(row.critical&&row.face===19)personal.expanded=(personal.expanded??0)+1;
    }
    if(row.action==='Preserve Life'){
      assert.equal(row.before,row.after+1);
      assert.equal(row.grants.reduce((a,b)=>a+b[1],0)+row.left,15);
    }
    if(row.action==='pc-decision'||row.action==='injury'||row.main||row.bonus)
      moments.push([row.at,row.actorId??row.id,row.action,row.choice??null,row.raw??null,row.rank??null,row.amount??null,row.target??null]);
  }
  assert.deepEqual(s.assessment().executionFaults,[]);
  const live=read(r);
  const count={};let paid=0;
  for (const e of history){
    count[e.action]=(count[e.action]??0)+1;
    if(e.action==='movement')assert.ok(e.feet<=e.cost+1e-7&&e.cost<=e.budget+1e-7);
    if(e.action==='second-wind'||e.action==='surge-dash')assert.equal(e.after,e.before-1);
    if(e.action==='force-door'){
      assert.equal(e.modifier,h.day.party[ids.indexOf(e.actorId)].p.stat[0]);
      if(e.mind){
        assert.equal(e.mind.before-e.mind.after,Number(e.passed));
        if(e.passed)paid++;
      }
    }
  }
  assert.ok(!credit.withdrawal||credit.entry);
  const resources=()=>h.day.party.map(a=>[a.hp,a.p.ac,a.wind,a.surge,[...a.slots],a.pact??0,a.successes,a.failures]);
  const end=resources();
  for(let i=0;i<4;i++){
    assert.ok(end[i][0]>=0 && end[i][0]<=h.day.party[i].p.hp);
    assert.ok(end[i][2]>=0&&end[i][3]>=0&&end[i][4].every((x,j)=>x>=0&&x<=begin[i][4][j]));
    assert.ok(h.burden()[i][1]<=h.referee.gear.kits[i].strength*1500);
    assert.equal(begin[i][2]-end[i][2],history.filter(e=>e.action==='second-wind'&&e.id===ids[i]||e.actorId===ids[i]&&e.mind&&e.passed).length);
    assert.equal(begin[i][3]-end[i][3],history.filter(e=>e.action==='surge-dash'&&e.id===ids[i]).length);
  }
  const result={order:logOrder.ledger.map(q=>q.order),starts:begin,final:end,pre:initial,live,reason,
    entered:r.state.reached,departed:r.state.departed,clock:r.at,first:front.at,resumed,
    personal,steps:moments.map(q=>[q[0],q[1],q[2],digest(q)]),figures:credit.halfUnits,dead,paid,counts:count,burden:h.burden(),opening:prefix,
    material:r.state.material.map(x=>x.reason),journal:digest(history),state:digest(r.state),
    payments:traceKey(s),rankEligible:false};
  result.casting=settle(query,begin,end,s.audit(),result);
  return result;
