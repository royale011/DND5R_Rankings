// Register possible interruptions as movement destinations for the referee.
// None are proposals or exits. Only a committed move can expose one.
export function stops(rule, links, points) {
  const byLeg = new Map(),
    byId = new Map();
  const edges = [],
    zones = [];
  for (const { from, to, sourceRef } of links) {
    const path = points(from, to);
    if (!path || !/^B(6|13)-/.test(from) || !/^B(6|13)-/.test(to)) continue;
    const leg = from + '>' + to,
      interior = to.endsWith('entry') ? from : to;
    const visits = path.slice(1, -1).map((point, index) => {
      const id = 'stop/' + leg + '/' + (index + 1);
      const step = { id, from, to, point, interior, cells: path.slice(0, index + 2) };
      byId.set(id, step);
      zones.push({ id, sourceRef });
      edges.push({ id: from + '>' + id, from, to: id, sourceRef });
      return step;
    });
    byLeg.set(leg, visits);
  }
  function first(from, to, detect) {
    for (const v of byLeg.get(from + '>' + to) ?? []) {
      const event = detect(v.interior, v.point);
      if (event.seen || event.uncertain) return v.id;
    }
    return to;
  }
  const lookup = (id) => byId.get(id);
  const charge = (id, carry) => (byId.has(id) ? rule.walk(lookup(id).cells, { carry }) : null);
  return { zones, edges, first, lookup, charge };
}
