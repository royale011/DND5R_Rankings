// Both policies receive plain role views. No referee, rule catalogue, lookup by
// field number, RNG, quote token or Session is available here.
export function chooseDaily({ordinary, pool, fixed, changes, facts}) {
  const wanted = [];
  for (const f of facts) {
    if (f.predicate === 'medicalSuppliesRequested' && f.value === true) wanted.push('Healing Word', 'Cure Wounds');
    if (f.predicate === 'arcaneSurveyRequested' && f.value === true) wanted.push('Detect Magic', 'Dispel Magic');
  }
  const result = [...ordinary];
  let left = changes;
  for (const n of new Set(wanted)) {
    if (!left || !pool.includes(n) || result.includes(n) || fixed.includes(n)) continue;
    const i = result.findLastIndex(s => !wanted.includes(s));
    if (i < 0) break;
    result[i] = n;
    left--;
  }
  return result;
}

// Generate the same alternatives for the same observations, even on two
// different assignments. In particular a hidden receiver/DC or immunity must
// not change which spell appears on the menu. The resolver checks the effect.
export function proposeField({id, own, observed, casts, vials, inspire, locked}) {
  const rows = [];
  if (own.incapacitated || own.dead || own.hp <= 0) return rows;
  for (const p of observed.people) {
    if (p.wounded) {
      if (own.bonus && p.feet <= 5 && p.willing)
        for (const item of vials) rows.push({kind:'administer', item, target:p.id});
      for (const {spell, rank, reach, channel} of casts)
        if (p.feet <= reach && !(locked && channel === 'main')) rows.push({kind:'cast', spell, rank, target:p.id});
    }
    if (p.id !== id && inspire && own.bonus && p.receivesPerformance && p.feet <= 60 && !p.inspired)
      rows.push({kind:'inspire', target:p.id});
  }
  if (!locked) for (const {ref,skill} of observed.work) rows.push({kind:'check',skill,site:ref});
  return rows;
}

// Prefer a visible handoff/work opportunity to walking. The scene does not
// tell this policy which of several reports is correct or which exit to take.
export function chooseField({attempts}) {
  return attempts.find(a => a.kind === 'administer') ?? attempts.find(a => a.spell === 'Cure Wounds') ??
    attempts.find(a => a.spell === 'Healing Word') ?? attempts.find(a => a.kind !== 'field-walk') ?? attempts[0] ?? null;
}
