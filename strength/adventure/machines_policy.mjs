// Public assignments are made before the watch report. Each call sees one
// person's sheet, senses, heard testimony and currently offered actions only.
export function choose({observation:o,attempts}) {
  const v=o.visible,b=o.briefing;
  const get=(adapterId,fields={})=>attempts.find(a=>a.adapterId===adapterId&&Object.entries(fields).every(([k,x])=>a[k]===x));
  const walk=to=>get('walk',{to}),lead=o.actorId===b.lead,spokes=o.actorId===b.spokesperson;
  if(v.at==='entry')return walk('warehouse');
  if(v.at==='warehouse'){
    if(v.approaching)return null; // assemble for the approaching watch, don't slip past
    if(!v.innerOpen&&o.actorId===b.latchOperator)return get('release-latch');
    if(lead&&(!v.drawerOpen||v.looseKey))return get('search-drawer');
    if(spokes&&!v.testimony.length)return get('petition');
    if(lead&&!v.carrier&&(!v.testimony.length||v.bellAt!==null&&o.now<=v.bellAt+24))return null;
    if(v.innerOpen)return walk('switch-bank');
  }
  if(v.at==='switch-bank'){
    const mine=b.stations.indexOf(o.actorId);
    if(mine>=0&&!v.raised[mine]&&o.now<b.windows[mine]-5){const a=get('raise',{bridge:mine+1});if(a)return a;}
    if(b.startZone==='switch-bank'&&(lead||spokes)&&!v.testimony.length&&!v.carrier)return walk('warehouse');
    if(lead&&v.sawEmptySafe&&!v.carrier)return walk('warehouse');
    // Keep the non-operators HERE, 20 ft from the floor-box and not above it.
    if(lead)return walk('landing');
  }
  if(v.at==='landing'&&lead){
    if(v.runeOff&&v.socketOccupied&&!v.stopped)return walk('symbol');
    if(v.carrier===o.actorId)return v.workshopGuard?null:get('disarm-symbol');
    return walk(v.sawEmptySafe?'switch-bank':'loft');
  }
  if(v.at==='loft'&&lead){
    if(v.carrier||v.sawEmptySafe)return walk('landing');
    if(!v.safeOpen){for(const word of [...v.testimony.map(t=>t.name),...v.names])if(!v.tried.includes(word))return get('speak-name',{word});
      return get('listen-safe',{skill:'Perception'});}
    return get('take-key')??get('inspect-safe');
  }
  if(v.at==='symbol'&&v.runeOff&&!v.stopped)return get('turn-left');
  return null;
}
