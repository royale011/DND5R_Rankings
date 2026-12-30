// Limit to this search on the 31 side of the door. A shared room
// marker supplies the five-foot contact control, not a room-wide reach.
  let bedAttack=false,bedHit=false,projectedDown=false;
  const bedsideContact=()=>checkedDoor&&at(owner)==='area31'&&at(scout)==='area31'&&visible(owner,scout);
  function bedside(order){
    if(!bedsideContact()||!visible(scout,owner)||!able(scout)||kind(scout)!=='Wight'||!hostile.get(scout).ready)
      throw Error('no working patrol');
    if(order==='check'){
      act(scout,['relief-check']);
      return;
    }
    if(!['attack','finish'].includes(order)||dist(scout,owner)!==5||!empty(scout))throw Error('unsupported bedside');
    const used=committed.get(scout)??0;
    bedAttack=order;bedHit=false;
    try{act(scout,['2e-guard-attack']);}finally{bedAttack=false;}
    if(committed.get(scout)!==used+1)throw Error('no attack');
    note('relief-reaction',{wight:body(scout).hp,cleric:body(owner).hp,dead:body(owner).dead,
      failed:body(owner).failures,stable:body(owner).stable,prone:prone.has(owner),left:loads.get(scout)??null});
    return bedHit;
  }
