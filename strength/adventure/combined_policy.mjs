// A local deterministic controller, NOT four policies or a strategy census.
// The broker supplies only the public appointment, individuals' own views and
// attempted declarations. No scene selector, arena, ticket, or receiver truth.
export const MAX_DECISIONS=18;
export const scope=Object.freeze([
  'One inquiry, one rest swap, at most one cast per obstacle spell and one native engagement.',
  'Follow only newly visible passage legs to the public court; no blind aim or repeated searches.',
  'Prefer an ordinary delivery that meets the appointment; otherwise try one known object Teleport.',
  'No free casts, alternate destination search, initiative optimization, or general ranking.'
]);

export function chooseCombined({goal,views,tried}){
  const entries=views.flatMap(({observation,attempts})=>attempts.map(d=>({id:observation.actorId,d})));
  const first=p=>entries.find(({id,d})=>p(d,id));
  const notTried=k=>!tried.includes(k);
  const select=(k,e)=>e&&({...e,key:k});
  const courier=goal.courier,view=views.find(v=>v.observation.actorId===courier)?.observation;
  if(!view || view.now>=goal.deadline) return null;
  const inquiry=notTried('ask')&&first((d,id)=>id===courier && d.adapterId==='relocation:learn');
  if(inquiry)return select('ask',inquiry);
  // An open passage is used only when the through-route has become visible.
  for(const zone of [goal.court,null]){
    const move=first((d,id)=>d.adapterId==='walk-passage' && (zone?d.to===zone:
      views.find(v=>v.observation.actorId===id).observation.visible.barriers.some(b=>b.id===d.target && b.opening?.through && b.exits.length===1)));
    if(move)return select('walk',move);
  }
  const engage=notTried('engage')&&first((d,id)=>id===courier && d.adapterId==='engage');
  if(engage)return select('engage',engage);
  const pickup=notTried('pickup')&&first((d,id)=>id===courier && d.adapterId==='lift-dispatch' && d.target===goal.item);
  if(pickup)return select('pickup',pickup);
  const hand=first((d,id)=>id===courier && d.adapterId==='give-dispatch' && d.target===goal.receiver);
  if(hand)return select('hand',hand);
  const road=notTried('road')&&first((d,id)=>id===courier && d.adapterId==='walk-road');
  if(road && view.now+road.d.duration+6<goal.collectAt)return select('road',road);
  const landing=view.facts.find(f=>f.destination===goal.receiptSite && f.kind==='sigil');
  const send=landing && notTried('send')&&first((d,id)=>id===courier && d.adapterId==='relocation:Teleport' &&
      d.route==='slot' && d.objectId===goal.item && d.target.id===landing.destination);
  if(send)return select('send',send);
  // This tagged passage is believed deeper than the 5-ft Stone Shape design.
  // That is a prior in the public briefing, not a material/depth lookup.
  for(const spell of ['Passwall','Stone Shape']){
    const spellCast=notTried(spell)&&first(d=>d.spell===spell && d.adapterId==='obstacle:'+spell && d.route==='slot' && d.design?.kind==='passage');
    if(spellCast)return select(spell,spellCast);
  }
  const rest=notTried('rest')&&first((d,id)=>id===courier && d.adapterId==='rest-prepare' && d.spell==='Passwall');
  if(rest && view.now+rest.d.duration+90<goal.deadline)return select('rest',rest);
  if(road && view.now+road.d.duration+6<goal.deadline)return select('road',road);
  return notTried('wait')?select('wait',first((d,id)=>id===courier && d.adapterId==='wait-for-appointment')):null;
}
