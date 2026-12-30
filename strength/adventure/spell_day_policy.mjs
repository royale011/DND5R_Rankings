// Pure role policy. No itinerary, future rolls, field coordinates, DC or referee.
export function planRelay({ordinary, fixed, pool, changes, facts, protectedSpells=[], timelyRitual=false}) {
  const next = [...ordinary];
  // This Wizard policy deliberately keeps the whole ordinary list if it can
  // meet the survey by the declared ritual plan. Medical supply remains a
  // separate route; do not invent a learned or prepared healing spell.
  if (timelyRitual) return next;
  const received = p => facts.some(f => f.predicate === p && f.value === true);
  const requests = [];
  if (received('arcaneSurveyRequested')) requests.push(['Detect Magic']);
  if (received('medicalSuppliesRequested')) requests.push(['Healing Word', 'Cure Wounds']);
  const protect = new Set([...requests.flat(), ...protectedSpells]);
  for (const names of requests) {
    if (!changes || names.some(n => fixed.includes(n) || next.includes(n))) continue;
    const add = names.find(n => pool.includes(n)), i = next.findLastIndex(n => !protect.has(n));
    if (add && i >= 0) { next[i] = add; changes--; }
  }
  return next;
}

export function chooseTreatment({attempts}) {
  return attempts.find(a => a.kind === 'administer') ?? attempts.filter(a => a.kind === 'cast').sort((a,b) =>
    a.rank-b.rank || Number(b.spell === 'Cure Wounds')-Number(a.spell === 'Cure Wounds'))[0] ?? null;
}

// The crew's visible red pennant or the matching abjuration on its signal box
// calls for the handling sling. Without either warning this policy hand-carries.
export function handleLoad({school, pennant}) {
  return school === 'abjuration' || pennant === 'red' ? 'sling' : 'hand';
}
