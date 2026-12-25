  // The guide can already be walking to V15. An observation mid-action never
  // cancels that walk or unlocks the bag remotely.
  const assigned=x.expedition.responseToStaff;
  const send=()=>{
    if(sent)return;
    const a=p.view(guide).attempts.find(v=>v.adapterId==='take-post');
    if(a){p.start(guide,a);sent=true}
  };
  const backup=()=>{
    if(!sent)send();
    if(p.now()+60<close&&take(p,traveler,'change-shelter')){
      p.wait(close);return 'V15';
    }
    return 'closing outside';
  };
  let sent=false;
  p.wait(close-300);
  assert.ok(take(p,traveler,'check-shift'));
  const info=local(traveler).shift;
  const wanted=Math.max(close-180,Math.min(close-90,info.until??0));
  p.wait(wanted);
  function initial(){
    while(p.now()+12<close){
      if(!runOp(traveler,'examine-bay'))return 'encounter';
      const glance=local(traveler).bayCheck;
      if(!sent&&(tactic!=='exchange'||p.now()+90>=close))send();
      if(info.until!==null&&p.now()<info.until){
        p.wait(Math.min(close-12,info.until));
        continue;
      }
      if(glance.busy){
        if(p.now()+66>=close)return backup();
        continue;
      }
      if(!runOp(traveler,'enter-bay')||p.interrupted())return 'noticed';
      if(!sent){
        for(const k of ['enter-bay','fetch-suit','hand-suit','leave-bay','take-post']){
          if(k==='take-post')sent=true;
          if(!runOp(guide,k)||p.interrupted())return 'noticed';
        }
      }
      p.wait(close);
      return p.interrupted()?'noticed':null;
    }
    return 'no return';
  }
  function redirect(){
    assert.ok(local(traveler).staff.identified);
    p.acknowledge();
    // Close is a real deadline. Do not squeeze another hearing into it.
    if(p.now()+6>=close){
      if(p.now()+6===close)assert.ok(take(p,traveler,'return-to-gala'));
      return 'closing outside';
    }
    if(!take(p,traveler,'return-to-gala'))return 'visitor occupied';
    if(!sent&&local(guide).at==='bay'){
      if(local(guide).staff.hand)assert.ok(take(p,guide,'return-armor'));
      assert.ok(take(p,guide,'leave-bay'));
    }
    if(assigned==='watch')return backup();
    if(assigned==='appeal'){
      const guests=[traveler,guide].filter(g=>local(g).staff.questioning&&
        p.view(g).attempts.some(t=>t.adapterId==='appeal-to-guard'));
      guests.sort((a,b)=>local(b).staff.mod-local(a).staff.mod);
      if(!guests.length||!take(p,guests[0],'appeal-to-guard'))return 'no exchange';
      if(p.stopped())return 'guard called backup';
    }
    // Only review what the visitor can see now. A successful answer
    // never changes the time that the supply-worker spends in the hall.
    while(p.now()+12<close){
      assert.ok(take(p,traveler,'examine-bay'));
      if(local(traveler).bayCheck.busy)continue;
      const pass=tactic==='exchange'&&!sent&&local(guide).staff.suitInBag&&p.now()+90<close;
      if(!pass)send();
      assert.ok(take(p,traveler,'enter-bay'));
      if(pass){
        for(const op of ['enter-bay','fetch-suit','hand-suit','leave-bay','take-post'])
          assert.ok(take(p,guide,op),op);
        sent=true;
      }
      if(!sent)return 'missed post';
      p.wait(close);
      return null;
    }
    return 'no return';
  }
  let status=initial();
  if(status==='noticed')status=redirect();
  if(status)return finish(status);
  if(p.stopped())return finish('encounter');
