// Only the current posting and the subject's already quoted ordinary methods.
// The priorities are those of the watch, not probabilities of passing Con saves.
export function chooseWatch({concentrating, offers}) {
  if (concentrating) return {kind:'maintain', spell:concentrating};
  // Conceal identity if exposed, otherwise keep one's footing, then read the
  // signal. Prefer certainty for a strictly visual observer; break equivalent
  // offers by actual slot expenditure. No useful effect -> ordinary watch.
  const order = ['conceal badge', 'impair observer', 'keep footing', 'read signal'];
  const sorted = offers.filter(o => order.includes(o.purpose)).sort((a,b) =>
    order.indexOf(a.purpose)-order.indexOf(b.purpose) || a.rank-b.rank || a.spell.localeCompare(b.spell));
  return sorted.length ? {kind:'cast', ...sorted[0]} : {kind:'guard'};
}
