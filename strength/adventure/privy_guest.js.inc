  assert.equal(status,'V15');
  const begin=(id,k)=>{
    const item=p.view(id).attempts.find(a=>a.adapterId===k);
    assert.ok(item,k);
    return p.start(id,item);
  };
  if(local(guide).staff.suitInBag&&x.expedition.storage.method!=='spell'){
    for(const op of ['meet-stalls','unpack-at-stalls','give-at-stalls'])assert.ok(take(p,guide,op),op);
    begin(traveler,'dress-at-stalls');
  }
  while(!p.stopped()&&take(p,guide,'prepare-exit')){}
  assert.ok(!p.stopped());
  p.wait(7470);
  assert.ok(take(p,traveler,'stage-aisle'));
  while(take(p,traveler,'hide-at-turn')){}
  if(p.now()<7488)p.wait(7488);
  assert.ok(take(p,traveler,'pass-aisle'));
  assert.ok(take(p,traveler,'through-aperture'));
  assert.equal(p.now(),7500);
