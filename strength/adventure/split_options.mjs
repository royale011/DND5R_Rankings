// Inputs available at the rendezvous. No referee knowledge of the room,
// remaining enemy HP, missing friends' condition, or future landing.
export function dispatch({ plan, elapsed, delay, missing, cargo, credentials, slots, knownPile }) {
  if (plan === 'courier' || !missing || elapsed < delay) return 'wait';
  if (plan === 'fetch' && cargo === 2) return 'delivered-first';
  if (!credentials) return 'no-route';
  if (slots < 1 || (slots < 2 && plan !== 'risk')) return 'no-return-reserve';
  return plan === 'fetch' && cargo === 1 && knownPile ? 'pile' : 'pad';
}

export function command({ here, approach, attempts, freed, already, healed }) {
  const get = (name) => attempts.find((t) => t.adapterId === name);
  const take = attempts.find((t) => t.adapterId === 'take' && t.item === 'B13-gem' && t.channel === 'free');
  if (here === 'pile' && take && !freed) return take;
  if (approach) return null;
  if (here === 'pad') {
    if (get('split-transfer')) return get('split-transfer');
    if (!healed && get('split-word')) return get('split-word');
    if (!already && get('split-stabilize')) return get('split-stabilize');
  }
  return get('split-jump') ?? get('split-detach') ?? null;
}
