// Pure player policy. Inputs are public per-character views / already observed
// ally conditions, never the referee registry, a future rest roll or a KO timer.
export const ableView=v=>v.observation.own.state.hp>0&&!v.observation.own.state.dead&&!v.observation.own.state.incapacitated;
export function chooseAction(views,adapter,match=()=>true){
  for(const v of views)if(ableView(v)){
    const declaration=v.attempts.find(d=>d.adapterId===adapter&&match(d,v));
    if(declaration)return {actorId:v.id,declaration};
  }
  return null;
}
// This is the cleared-site controller, where no concurrent attack is planned.
// Both bindings spend the same lowest currently payable slot; if actual touch
// and a main action are available, Cure Wounds restores more HP per slot.
// Combat keeps its separate Healing Word bonus-action policy.
export function chooseHealing(views,match=()=>true){
  return chooseAction(views,'cure-wounds',match)??chooseAction(views,'heal',match);
}
export function chooseRecovery(views){
  const down=views.filter(v=>v.observation.own.state.hp===0&&!v.observation.own.state.dead).map(v=>v.id);
  const living=views.filter(v=>!v.observation.own.state.dead);
  const knocked=new Set(views.filter(ableView).flatMap(v=>v.observation.visible.knocked??[])
    .filter(id=>living.some(v=>v.id===id)));
  // Zero HP has immediate consequences. For a witnessed KO at a cleared site,
  // existing adjacent first aid can preserve scarce spell slots; actual failed
  // checks consume their actions and the next decision observes the new state.
  const heal=chooseHealing(views,d=>down.includes(d.target));if(heal)return heal;
  const healers=[...views].sort((a,b)=>(b.observation.own.state.mod?.Medicine??0)-(a.observation.own.state.mod?.Medicine??0));
  return chooseAction(healers,'first-aid',(d,v)=>knocked.has(d.target)&&v.observation.visible.knocked?.includes(d.target))??
    chooseHealing(views,(d,v)=>knocked.has(d.target)&&v.observation.visible.knocked?.includes(d.target)&&living.some(v=>v.id===d.target&&
      v.observation.own.state.hp<v.observation.own.state.maxHp));
}
export function healingWordTarget(patients){
  // Same declared sight lane used by the scene's public casualty observation.
  // A generic incapacitation flag alone is not a healing-removable condition.
  return patients.filter(p=>p.visible&&p.alive&&p.canRegainHP&&p.feet<=60&&(p.down||p.knockedOut))
    .sort((a,b)=>Number(b.id==='guide')-Number(a.id==='guide'))[0]?.id??null;
}
