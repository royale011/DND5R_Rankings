  const replaces=new Map();
  const resolveId=id=>replaces.get(id)??id;
  const inTown=deal.refit;
  const merchandise=catalogue(prices,loans.some(x=>x.entityId==='ref-bow'));
  entities.push({id:'linene',kind:'passenger',zone:'village'});
  for(const t of merchandise)entities.push({id:t.code,kind:'item',holder:t.shop});
  const equipment=new Set(entities.map(e=>e.id));
  equipment.add('priest-fire-steel');
  function owns(id){
    if(!equipment.has(id)&&!replaces.has(id))return false;
    return ids.includes(s.position(resolveId(id)).holder);
  }
  const holy=()=>owns('symbol')&&s.position(resolveId('symbol')).holder==='cleric';
  const held=id=>s?(equipment.has(id)||replaces.has(id)?s.position(resolveId(id)).holder:
     (['Dagger','symbol','sickle','town-quiver'].includes(id)?null:s.position(id).holder)):entities.find(x=>x.id===id)?.holder;
  const position=id=>s?.position(resolveId(id));
  const at=id=>s.position(resolveId(id)).at,actor=id=>h.party.actors.find(m=>m.id===id)?.actor;
