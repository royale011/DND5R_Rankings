// Do not mistake this turn's slot limit for a permanent loss of access.
// A finite second chance requires a route the helper can actually see.
let screened = null;
if (
  !plan &&
  !retry &&
  concealed() &&
  pilot.identity === 'Bard' &&
  actor.slots[0] > 0 &&
  actor.prepared.has(word)
) {
  const approach = path.filter((p) => p.effort <= pace).at(-1);
  if (approach) {
    const target = path.find(
      (p) =>
        p.i <= approach.i &&
        p.clear &&
        p.gap <= 60 &&
        p.gap > 30 &&
        rule.walk(track.slice(p.i, approach.i + 1).reverse()).feet <= 2 * actor.p.speed,
    );
    if (target) {
      screened = {
        time: clock(),
        stop: approach.i,
        goal: target.i,
        remaining: rule.walk(track.slice(target.i, approach.i + 1).reverse()).feet,
      };
      reviewAfter = clock() + 6;
    }
  }
}
const protectedSearch = !!screened;
