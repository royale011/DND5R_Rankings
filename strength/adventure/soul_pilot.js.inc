  const id='wizard',touch=(op,fields={})=>assert.ok(select(p,id,op,fields),op);
  const where=()=>p.view(id).visible.at;
  const go=next=>assert.ok(walkTo(p,id,next),'move '+where()+' -> '+next);
  const when=p.result().at,mark=day.session.audit().length;
  assert.equal(stop,'requested');
  // The four parties already paid for a second call to Syranna.
  touch('ask-about-restoration');
  go('area32');
  if(q.variant.startsWith('survey')){
    go('area31');
    go('survey-north');
    let found=false;
    const circuit=order((q.seed%2===0)!==(q.variant==='survey-reverse'),null);
    for(const door of circuit){
      for(const room of travel(where().slice(7),door).slice(1))go('survey-'+room);
      touch('open-quarter',{door});
      const shown=p.view(id).facts.find(f=>f.subject===door&&f.predicate==='inside-room');
      if(shown?.value!=='desk')continue;
      touch('check-desk',{door});
      touch('take',{item:'ritual-note'});
      assert.ok(p.view(id).visible.held.includes('ritual-note'));
      found=true;
      break;
    }
    assert.ok(found);
    for(const room of travel(where().slice(7),'north').slice(1))go('survey-'+room);
    go('area31');
  }else{
    touch('stow',{item:'rebel-key'});
    touch('leave-pack');
    touch('lift-body');
    for(let i=0;i<8&&where()!=='g31-rim';i++)touch('haul-body');
    assert.equal(where(),'g31-rim');
    select(p,id,'offer-load');
  }
  const rr=day.result();
  const moves=day.session.audit().slice(mark).filter(t=>t.type==='completion'&&t.actorId===id)
    .map(t=>[t.at,t.adapterId,t.channel,t.declaration?.to??t.declaration?.item??t.declaration?.door??null]);
  const events=rr.history.filter(t=>t.at>when&&['soul-question','checked-room','desk-lore','hauled','cache-pack','lifted','soul-delivery'].includes(t.kind));
  transfer={when,moves,events,at:rr.at,ledger:rr.soul,alert:rr.alerts,
    prefix:r.positions.filter(t=>['cleric','wizard','rogue','warlock'].includes(t.id)),startCall:r.communication.at(-1)};
