  // Only read receipts here, after the controller has finished. A resistance
  // may start the next turn at the same second. Cut on the event, not time.
  if(b.entered){
    const log=r.scene.audit(), events=r.report.notes;
    const stop=events.findIndex(n=>n.kind==='chime-resolution');
    const first=log.find(e=>e.type==='completion'&&e.adapterId==='r2-ruby');
    const last=log.find(e=>e.type==='completion'&&e.adapterId==='chime');
    const seen=events.slice(events.findIndex(n=>n.kind==='r2-ruby-used')+1,stop<0?undefined:stop);
    const ids=['Wizard','Bard','Paladin','Rogue'];
    const health=row=>ids.map(id=>[row[id].state.hp,!!row[id].state.dead]);
    const affected=new Set();
    for(const e of seen){
      if(e.kind==='afterthought'&&e.hit)affected.add(e.target);
      if(e.kind==='afterthought-ongoing'&&e.result>=e.dc)affected.delete(e.id);
    }
    b.risk={
      start:first.at, from:health(first.after), signals:r.signals??[],
      end:last?health(last.before):b.occupants.map(o=>o.slice(0,2)),
      events:seen.filter(n=>['death-save','afterthought','afterthought-ongoing','rotten-fate',
        'injury','recovery-blocked','dropped-to-zero'].includes(n.kind)),
      locked:ids.filter(id=>affected.has(id))
    };
  }
