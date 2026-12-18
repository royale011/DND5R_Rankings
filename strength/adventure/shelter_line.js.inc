  // Enemy knowledge of the scout's departure is not shared with the
  // other room. Only the scout who saw the awake body can warn on arrival.
  let escaped=null, warning=null, sawAwake=false;
  const beyond=id=>site(id)==='border-north'||site(id)==='border-south';
  function flight(side){
    if(escaped || c.active!=='wizard' || !able('wizard') || c.phase!=='segment')return null;
    if(side==='north'){
      if(!warning || !closing || offset!==0 || !c.roster.every(i=>arrived(i)&&able(i)))return null;
      return {side,warning,party:[...c.roster],feet:[0,5,5,5]};
    }
    const party=c.roster.slice(0,3);
    if(!party.every(i=>able(i)&&southern(i)&&!aid.subject(i)&&position(i)>20))return null;
    const along=party.map(position);
    const feet=along.map((v,i)=>i?Math.max(5,Math.abs(v-along[0])):0);
    // A straight run or adjacent squares in the same line, no diagonal
    // move purchased here. Force barriers are not bypassed by this cast.
    if(feet.some(v=>v>10))return null;
    return {side,party,feet,along};
  }
  function recordFlight(action,d){
    need(!escaped && d && d.party.every(i=>!beyond(i)),'unavailable traveller');
    escaped={...d,action,when:clock()};
    logAt('border-flight',escaped);
  }
  function reportDanger(id){
    if(id!=='rogue'||!arrived('rogue')||!able('rogue')||!sawAwake||warning||
       !arrived('wizard')||!able('wizard'))return;
    if(!inventory.forActor('rogue').read().canSpeak)return;
    warning={at:clock(),speaker:'rogue',listener:'wizard',room:'11a'};
    logAt('scout-warning',{warning});
  }
