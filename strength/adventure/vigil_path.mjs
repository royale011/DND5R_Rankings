// A short detour can require moving away from the goal. Keep the diagonal
// phase in the search state. Nothing in this search reads a hidden player.
export function approach(board, rule, dragon, foes, goal) {
  const distance = (p) =>
    rule.between(
      Array.from({ length: 9 }, (_, i) => [
        p[0] + 5 * ((i % 3) - 1),
        p[1] + 5 * (Math.floor(i / 3) - 1),
        p[2],
      ]),
      [goal],
    );
  const rest = (p) =>
    Math.max(
      0,
      Math.abs(p[0] - goal[0]) - 10,
      Math.abs(p[1] - goal[1]) - 10,
      Math.abs(p[2] - goal[2]) - 5,
    );
  const start = dragon.point,
    seen = new Map(),
    queue = [{ p: start, path: [[...start]], debt: 0, cost: 0, rank: rest(start) }];
  const map = new Map();
  function blocked(v) {
    const k = v.join(',');
    if (!map.has(k)) map.set(k, !board.valid(dragon, v, foes));
    return map.get(k);
  }
  while (queue.length) {
    queue.sort(
      (a, b) =>
        a.rank - b.rank ||
        a.cost - b.cost ||
        a.p[0] - b.p[0] ||
        a.p[1] - b.p[1] ||
        a.p[2] - b.p[2] ||
        a.debt - b.debt,
    );
    const { p, path, debt, cost } = queue.shift(),
      key = [...p, debt].join(',');
    if (seen.has(key)) continue;
    seen.set(key, cost);
    if (distance(p) <= 5) {
      dragon.point = [...p];
      return { cells: path, feet: cost, budget: 80 };
    }
    for (let i = 0; i < 27; i++) {
      if (i === 13) continue;
      const next = p.map((x, j) => x + 5 * ((Math.floor(i / 3 ** j) % 3) - 1));
      const step = rule.walk([p, next], { carry: debt, blocked });
      if (!step || seen.has([...next, step.carry].join(','))) continue;
      const price = cost + step.feet;
      const rank = price + rest(next);
      if (rank <= 80)
        queue.push({ p: next, path: [...path, next], cost: price, rank, debt: step.carry });
    }
  }
  return { cells: [start], feet: 0, budget: 80, blocked: true };
}
