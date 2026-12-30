// Controllers receive only current own-state / observed positions and offered
// declarations. No target stat block, hidden perception score or collapse cap.
const find=(v,id,p=()=>true)=>v.attempts.find(d=>d.adapterId===id&&p(d));
const toward=(v,target)=>{
  const at=v.observation.visible.at;
  const next={sea:'fire-safe','fire-safe':'doorstep',doorstep:'entry',entry:'aisle',aisle:'beam',
    beam:target==='bar'?'bar-half':'door','bar-half':target==='bar'?'bar':'beam',bar:'bar-half',
    door:target==='kitchen'?'kitchen':'beam',kitchen:'door'};
  return find(v,'move',d=>d.to===next[at]);
};
export function evacuationPolicy(v){
  const at=v.observation.visible.at;
  if(at==='fire-safe')return null;
  const stand=find(v,'stand');if(stand)return stand;
  const next={kitchen:'door',door:'beam',bar:'bar-half','bar-half':'beam',beam:'aisle',aisle:'entry',entry:'doorstep',doorstep:'fire-safe'}[at];
  return find(v,'move',d=>d.to===next)??find(v,'dash');
}
export function rescuePolicy(v){
  const {visible}=v.observation;
  const here=find(v,'rescue');if(here)return here;
  const signals=visible.rescueSignals??[];
  // Availability is the actor's actual observation; every arriving PC can
  // perform each ordinary rescue, not a predetermined operator pair.
  const task=signals.find(t=>t.unconscious)??signals.find(t=>t.locked)??signals.find(t=>t.pinned);
  if(!signals.length&&['sea','fire-safe'].includes(visible.at)){
    // The actor actually saw these three obstacles removed. This remembers
    // release/awakening only; NPC arrival at safety still needs its own turn.
    const history=visible.rescueHistory??[];
    if([['pinned','pinned'],['unconscious','unconscious'],['kitchen','locked']].every(([id,key])=>
      history.some(h=>h.id===id&&h[key]===false)))return null;
    if(['pinned','unconscious','kitchen'].every(id=>visible.people.some(n=>n.id===id&&n.at==='fire-safe')))return null;
    return toward(v,'entry')??find(v,'dash');
  }
  if(!task)return evacuationPolicy(v);
  if(visible.at===task.at)return null; // an already spent main action is not a new attempt
  return toward(v,task.at)??find(v,'dash');
}
