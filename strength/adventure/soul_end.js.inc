 const atTable=actors(),tableAt=p.result().at;
 const testimony=(k)=>p.view(W).facts.some(f=>c(f).predicate===k);
 assert.equal(transfer.ledger.issue.holder,W);
 select(p,W,'stow',{item:'ritual-note'});
 let still=true;
 for(let attempt=0;attempt<q.limit&&still;attempt++){
   // Select only from the actually available payment actions.
   const caster=[W,C].find(g=>p.view(g).attempts.some(d=>d.adapterId==='perform-restoration'));
   if(!caster)break;
   p.waitRound();
   p.beginTable(caster);
   if(caster===W)assert.ok(select(p,C,'guide-at-table',{target:W}));
   assert.ok(select(p,caster===W?A:W,'assist-at-table',{target:caster}));
   still=p.finishTable().bound;
 }
 // The original mission can continue while the patient is still bound.
 // Never send this patient outside; only the wizard hands off at the gatehouse.
 const afterTable={at:p.result().at,bound:still,actors:actors(),hd:day.party.actors.find(m=>m.id===C).actor.hd};
 const awake=()=>p.view(C).visible.people.some(x=>x.id==='kelson'&&x.conscious);
 if(!awake())chooseOne(p,C,d=>!awake()&&d.adapterId==='cast-healing-word'&&d.route==='slot'&&d.target==='kelson');
 if(!awake()||!select(p,W,'interview',{target:'kelson'}))stop='Kelson';
 else stop=completeLore(p,q.seed%2===0);
 const checkpoint={at:p.result().at,actors:actors(),stop};
 if(!stop){
   assert.ok(testimony('need-disruption'));
   if(!gateWork(p,'g31',q.kind,phases))stop='holder unavailable';
   else if(!returnToOutpost(p))stop='outpost';
   else if(!gateWork(p,'g33',q.kind,phases))stop='holder unavailable';
   else stop=deliverRoute(p);
 }
 const n=day.result(),history=day.session.audit();
 assert.deepEqual(n.coverage.execution.executionFaults,[]);
 const follow=n.approachEvidence.receipt;
 const additional=history.filter(e=>e.at>=tableAt&&e.type==='completion'&&
   ['perform-restoration','assist-at-table','guide-at-table','cast-healing-word','cast-cure-wounds','cast-spirit-guardians','cast-fireball','cast-dispel-magic','disrupt','cross-black','open-black','interview','read-quarter','give','report','return-gatehouse'].includes(e.adapterId))
   .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.target??e.declaration?.gate??null,e.declaration?.rank??null,e.declaration?.item??null]);
 return {q,rankEligible:false,atTable,tableAt,afterTable,checkpoint,additional,atCall,when:transfer.when,
   states:n.positions.filter(x=>[C,W,A,'rogue'].includes(x.id)),stop,phases,bound:n.soul.bound,proof:follow??null,passed:!!follow,halted:n.nodes,reusable:n.reusable,at:n.at,alert:n.alerts,
   outcome:n.history.filter(x=>x.at>=tableAt&&(['approach-save','fallen','var-notice','return-check','footsteps','healing','gate-casualty','stable-recovery','self-cure','reading-complete'].includes(x.kind)||x.kind.startsWith('table-'))),
   rolls:n.checks.filter(e=>e.operation==='disrupt').map(e=>[e.at,e.actor,e.gate,e.modifier,e.floor,e.faces,e.advantage,e.total]),balance:actors()};
