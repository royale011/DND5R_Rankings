// Player-side only. A local, deliberate attempt on visible humming architecture,
// not a DC19 identification, HP oracle or a discovery of all four triggers.
export function chooseDispel({attempts}) {
  return attempts.find(d=>d.adapterId==='dispel-pillar')??null;
}

// Advisory follow-up only. A received eyewitness claim is not a 15-point result.
export function followup({observation:{facts}}) {
  const f=facts.filter(f=>f.subject==='slab-body' || f.predicate==='reportedClaim'&&f.value?.subject==='slab-body').at(-1);
  const appearance=f?.predicate==='reportedClaim'?f.value.value:f?.value;
  return appearance==='awake'?'warn of awake caster':appearance==='destroyed'?'report ruined vessel':'request local account';
}
