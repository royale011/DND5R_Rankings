  const tactic=x.expedition.storage.method;
  const runOp=(id,k)=>{
    if(p.stopped())return false;
    assert.ok(take(p,id,k),k);
    return !p.stopped();
  };
  if(tactic==='cache'){
    for(const k of ['enter-bay','fetch-suit','stage-suit','leave-bay','tell-site'])
      if(!runOp(guide,k))return finish('contact');
  }
  if(x.expedition.prep.resources.native&&guide!=='examined')assert.ok(take(p,'examined','loan-kit'));
  // SPLIT
  {
    p.wait(close-300);
    if(!runOp(traveler,'check-shift'))return finish('contact');
    const info=local(traveler).shift;
    let wanted=close-180;
    // Staff information covers only the disclosed visit. No schedule
    // is inferred from a quiet check or a lack of a warning.
    if(info.until!==null && info.until>wanted)wanted=Math.min(close-90,info.until);
    p.wait(wanted);
    if(p.stopped())return finish('contact');
    let sent=false,entered=false;
    while(p.now()+12<close){
      if(!runOp(traveler,'examine-bay'))return finish('contact');
      const glance=local(traveler).bayCheck;
      assert.equal(glance.at,p.now());
      if(!sent && (tactic!=='exchange'||p.now()+90>=close)){
        const post=p.view(guide).attempts.find(a=>a.adapterId==='take-post');
        assert.ok(post);
        p.start(guide,post);
        sent=true;
      }
      if(info.until!==null && p.now()<info.until){
        // A known window later than the guide's deadline: depart
        // separately and recheck after it, not a lucky early entry.
        p.wait(Math.min(close-12,info.until));
        if(p.stopped())return finish('contact');
        continue;
      }
      if(glance.busy)continue;
      if(!runOp(traveler,'enter-bay'))return finish('contact');
      entered=true;
      if(!sent){
        for(const k of ['enter-bay','fetch-suit','hand-suit','leave-bay','take-post'])
          if(!runOp(guide,k))return finish('contact');
      }
      break;
    }
    if(!entered)return finish('blocked');
  }
  p.wait(close);
  if(p.stopped())return finish('contact');
  const begin=(id,op)=>{
    const a=p.view(id).attempts.find(a=>a.adapterId===op);
    return a?p.start(id,a):null;
  };
  const pickup=tactic==='cache'?begin(traveler,'recover-suit'):null;
  const rig=begin(guide,'prepare-exit');
  assert.ok(rig>=close+6);
  if(pickup!==null){p.wait(pickup);if(p.stopped())return finish('contact');}
  begin(traveler,'fit-suit');
  if(p.now()<rig)p.wait(rig);
  while(!p.stopped()&&take(p,guide,'prepare-exit')){}
  if(p.stopped())return finish('contact');
  p.wait(x.expedition.cut);
  if(p.stopped())return finish('contact');
