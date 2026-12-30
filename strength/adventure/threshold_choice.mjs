// A single decision on the traveller's own turn, before crossing the known opening.
export function approach(order, { landmark, step, remaining, canAct, spent, used, inward }) {
  if (!['through','wait','dodge'].includes(order)) throw new Error('Unknown order');
  if (order === 'through' || !landmark || used || !inward || !spent || !(step > 0 && step <= remaining))
    return 'continue';
  return order === 'dodge' && canAct ? 'dodge' : 'wait';
}

export function defence(state, { incapacitated, speed, ownTurn, save, attack, visible }) {
  const active = !!state && !incapacitated && speed > 0 && state.turn === ownTurn;
  return { dexterity: active && save === 'dex', disadvantage: active && attack && visible };
}
