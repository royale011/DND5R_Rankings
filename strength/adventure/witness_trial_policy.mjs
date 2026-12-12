// Decisions get only public notices, observed geometry, and actors' own usable
// resources. No variant/arm, world mark, witness memory, or projected result.
const priority = {interview:0, corpse:1, clairvoyance:2, eye:2};
export function choose({offers}) {
  return offers.filter(o=>o.available && o.reachable)
    .sort((a,b)=>priority[a.method]-priority[b.method] || Number(a.route==='scroll')-Number(b.route==='scroll'))[0]?.id ?? null;
}

// The notice asks for the routing glyph, not for a guessed number or color.
export function interviewQuestions({brief}) {
  return brief === 'routing glyph' ? ['station','routing glyph'] : [];
}
