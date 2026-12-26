  // Only a visible Large creature can motivate the ten-foot buffer.
  // The same room may be crossed earlier in the turn. No bonus speed,
  // initiative swap, current recharge state, or forecast damage.
  let spacing=null;
  function reserveDistance(){
    if(spacing || !h.situation.space || direction!==1 || i<18 || i>=35 || !form.active())return false;
    const t=lease(), left=t.movement-t.moved;
    if(t.movement!==120 || left>30 || left<5)return false;
    const here=pointAt(i,true);
    const visible=watch.visibleThreats(here);
    const near=(n)=>visible.some(c=>watch.buffer(c,pointAt(n,true)));
    if(!visible.length || near(i) || !near(i+1))return false;
    let end=i, paid=0, phase=t.diagonal??0;
    while(end<35){
      const a=pointAt(end,true),b=pointAt(end+1,true);
      const c=rule.cost(a,b,phase);
      if(paid+c.feet>left)break;
      paid+=c.feet;
      phase=c.carry;
      end++;
    }
    if(end===i || end===35 || !near(end))return false;
    spacing={at:clock(),i,end,left,visible};
    return true;
  }
