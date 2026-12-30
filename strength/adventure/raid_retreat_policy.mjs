// One fixed plan, using only the acting character's observations and declarations.
export function chooseRetreat({observation:o,attempts}){
  const v=o.visible,role=o.briefing.roles[o.actorId];
  const get=(name,key,value)=>attempts.find(a=>a.adapterId===name&&(!key||a[key]===value));
  const walk=to=>get('walk','to',to);
  const block=v.foes?.find(f=>f.group==='D');
  const attack=()=>get('unarmed','target',block?.id)??get('unarmed');
  const exit=to=>{
    if(v.foes?.length&&!v.disengaged&&walk(to)&&get('disengage'))return get('disengage');
    return walk(to);
  };
  if(get('stand'))return get('stand');
  switch(v.at){
    case 'approach':
      if(role==='diverter'&&!v.diversionTried)return get('rear-diversion');
      if(v.rearQuiet)return walk('rear');
      return null;
    case 'rear':
      if(role==='messenger'||v.villagersPast||v.rearBraced){
        if(block)return attack()??get('dodge');
        if(role==='escort'&&v.villagersOut&&!v.rearBraced&&!v.interiorOccupied&&get('brace-rear'))return get('brace-rear');
        return exit('road30')??(v.feet<30&&get('dash'))??get('dodge');
      }
      if(v.rearQuiet&&!v.rearDoorOpen&&role==='leader')return get('request-unbar');
      if(role==='leader'&&!v.orders||role==='diverter'&&v.villagersInside)return walk('temple');
      if(v.foes?.length)return attack()??get('dodge');
      return null;
    case 'temple':
      if(!v.orders&&role==='leader')return get('request-relay')??get('dodge');
      if(role==='diverter'&&get('front-diversion'))return get('front-diversion');
      if(role==='diverter'&&v.villagersInside)return walk('threshold')??get('dodge');
      return exit('rear')??get('dodge');
    case 'threshold':
      if(v.villagersInside)return get('dodge');
      return exit('temple');
    case 'road30': case 'road60': case 'gate': {
      const to={road30:'road60',road60:'gate',gate:'shelter'}[v.at];
      return walk(to)??get('dash');
    }
    case 'shelter':return v.garrison==='available'?get('report'):null;
    default:return null;
  }
}
