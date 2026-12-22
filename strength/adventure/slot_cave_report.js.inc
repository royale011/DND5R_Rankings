  result.selection=t.referee.registry.choicesMade();
  result.budget=t.referee.registry.costs();
  result.words=t.referee.registry.words();
  result.tape=stamp(audit);
  result.paid=audit.filter(e=>e.type==='native-step'&&e.payments?.length)
     .map(e=>[e.at,e.boundary.index,e.payments.map(x=>[x.actorId,x.spell,x.rank])]);
  result.firstVitals=initial;
  result.endSlots=final.map(s=>s.slots);
  result.access=events('approach').some(e=>e.detail.arrived);
  result.giftCredit=r.goals.supplies.value;
  result.air=audit.filter(e=>e.detail?.hatched).map(e=>[e.at,e.detail.reach,e.detail.hatched.length]);
  result.ventApproach=events('approach').filter(e=>e.detail.arrived).map(e=>[e.at,e.detail.actorId]);
  result.startBattle=audit.find(e=>e.type==='native-step')?.before?.wizard?.state?.slots;
  result.falls=audit.filter(e=>e.type==='native-step').flatMap(e=>actors
    .filter(id=>e.before?.[id]?.state?.hp>0&&e.after?.[id]?.state?.hp===0).map(id=>[e.at,id]));
  result.reactions=audit.filter(e=>['Multiattack','Bite'].includes(e.detail?.action)).map(e=>[e.at,e.detail.actorId,e.detail.attacks]);
  result.breaths=events('Scalding Breath').map(x=>[x.actorId,x.detail.aim,x.detail.targets.length]);
  return result;
