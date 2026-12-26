// Fixed public roles are chosen before unknown rolls/guard orders. This is one
// lawful route controller, not a claim of exhaustive strategy discovery.
export function choose({observation:o,attempts}){
  const v=o.visible,b=o.briefing,role=b.roles[o.actorId];
  const get=(adapterId,fields={})=>attempts.find(a=>a.adapterId===adapterId&&Object.entries(fields).every(([k,x])=>a[k]===x));
  if(v.at==='approach'){
    if(role==='diverter'&&!v.diversionTried)return get('rear-diversion');
    if(v.rearQuiet)return get('walk',{to:'rear'});
  }
  if(v.at==='rear'){
    if(role==='messenger')return get('walk',{to:'road30'});
    if(!v.rearDoorOpen)return role==='leader'?get('call-priest'):null;
    if(!v.orders&&(role==='leader'||role==='diverter'))return get('walk',{to:'temple'});
  }
  if(v.at==='temple'){
    if(role==='diverter'&&!v.frontDiversionTried)return get('front-diversion');
    if(role==='leader'&&!v.orders)return get('instruct-priest');
    if(v.orders&&v.frontDistracted)return get('walk',{to:'rear'});
  }
  if(['road30','road60','gate'].includes(v.at)){
    if(role==='messenger')return get('walk',{to:v.at==='road30'?'road60':v.at==='road60'?'gate':'shelter'});
  }
  if(v.at==='shelter'&&role==='messenger'&&!v.reported&&v.garrison==='available')return get('report');
  return null;
}
