// Only a personal observation and a paid movement budget enter a choice.
export function approach(plan, v, style) {
  const companion = v.allies.find(t => t.visible && t.down && !t.carriedBy &&
    t.approach !== null && t.approach === plan.goal && (t.loadMode || v.spells.includes('Cure Wounds')));
  if (style === 'previous' || plan.main !== 'wait' || !companion || plan.goal <= v.point ||
      plan.bonus || plan.target || !v.own.able || v.rescue.passenger || v.rescue.carriedBy) return plan;
  const stand = v.own.prone ? Math.floor(v.own.speed / 2) : 0;
  const travel = v.own.speed - stand;
  // A visible danger matters if the patient cannot be treated in time
  // and even the straight unencumbered trip via them cannot reach cover.
  const help = v.spells.includes('Cure Wounds') && companion.distance <= travel + 5;
  const toCover = plan.goal - v.point + Math.max(0, plan.goal - 20);
  const atRisk = v.own.hp===1 && v.foes.length>0 && !help && toCover > travel &&
    !v.allies.some(t => t.id !== v.id && t.visible && !t.down && !t.dead);
  if (style === 'cautious' || (style === 'covered' && atRisk)) {
    return {...plan, main: 'Dash', bonus: null, target: null, goal: 20,
      choiceReason: 'withdraw', shoulder: companion.id};
  }
  return {...plan, choiceReason: 'approach', shoulder: companion.id};
}

export function onArrival(v, choice) {
  const patient=v.allies.find(t=>t.id===choice.shoulder);
  if (!patient?.visible || !patient.down || patient.carriedBy || !patient.reachable ||
      !v.own.able || v.rescue.passenger || v.rescue.carriedBy) return null;
  if (v.spells.includes('Cure Wounds'))return {main:'Cure Wounds',patient:patient.id};
  if (patient.sameZone && patient.loadMode)return {main:'lift',patient:patient.id};
  return null;
}
