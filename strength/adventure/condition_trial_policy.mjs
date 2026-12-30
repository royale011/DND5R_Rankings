// Pure ordering over actual offers visible to the designated caregiver.
// Prefer reusable access (a legal slot) to the single expedition scroll;
// prefer reaching without Dash, then the lowest spell/slot rank.
export function choose(offers) {
  return offers.filter(o=>o.ready).sort((a,b)=>
    Number(a.route==='scroll')-Number(b.route==='scroll') ||
    Number(a.dash)-Number(b.dash) || a.rank-b.rank || a.range-b.range
  )[0]??null;
}
