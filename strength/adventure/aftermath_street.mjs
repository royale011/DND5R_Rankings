// The search state includes the next diagonal price. Every call on the
// same creature's turn receives the same balance, including a later Dash.
import { step } from './aftermath_distance.mjs';

export function path({ at, price, budget, initial, goal, desired, estimate, legal }) {
  const key = (p, c) => (p[0] * 8192 + p[1]) * 2 + c;
  const first = { p: at, cost: 0, carry: initial, parent: null },
    layers = Array.from({ length: 1 + Math.floor(budget / 5) }, () => []);
  layers[0].push(first);
  const visited = new Map([[key(at, initial), first]]);
  const tie = (p) => Math.abs(p[0] - goal.xy[0]) + Math.abs(p[1] - goal.xy[1]);
  let best = null;
  for (const layer of layers) {
    if (!layer.length) continue;
    layer.sort((x, y) => x.p[0] - y.p[0] || x.p[1] - y.p[1] || x.carry - y.carry);
    for (const node of layer) {
      if (visited.get(key(node.p, node.carry)) !== node) continue;
      if (best && best.score === 0 && node.cost > best.cost) break;
      const here = legal(node.p),
        score = Math.max(0, estimate(node.p) - desired);
      if (!here.contacts.length) {
        const rank = [score, node.cost, tie(node.p), ...node.p, node.carry];
        let better = !best;
        if (best)
          for (let i = 0; i < rank.length; i++) {
            if (rank[i] !== best.rank[i]) {
              better = rank[i] < best.rank[i];
              break;
            }
          }
        if (better) best = { ...node, rank, score };
      }
      if (node.cost + 5 > budget || best?.score === 0) continue;
      for (const dx of [-5, 0, 5])
        for (const dy of [-5, 0, 5])
          if (dx || dy) {
            const p = [node.p[0] + dx, node.p[1] + dy];
            if (dx && dy && (legal([node.p[0], p[1]]).hard.length || legal([p[0], node.p[1]]).hard.length))
              continue;
            const tile = legal(p);
            if (tile.hard.length) continue;
            const [cost, carry] = step(node.p, p, node.carry, price(tile.contacts));
            const total = node.cost + cost,
              tag = key(p, carry);
            if (total > budget || (visited.get(tag)?.cost ?? Infinity) <= total) continue;
            const next = { p, cost: total, stepCost: cost, parent: node, carry };
            visited.set(tag, next);
            layers[total / 5].push(next);
          }
    }
    if (best?.score === 0) break;
  }
  const way = [];
  while (best?.parent) {
    way.push({ p: best.p, cost: best.stepCost });
    best = best.parent;
  }
  return way.reverse();
}

export function planWalk(actor, known, tile, hostile, selected, budget, carry, goal, desired, estimate) {
  const cached = new Map();
  const legal = (p) => {
    const tag = p[0] * 8192 + p[1];
    if (!cached.has(tag)) cached.set(tag, tile(actor, p, known));
    return cached.get(tag);
  };
  selected.push(
    ...path({
      at: [...actor.xy],
      price: (q) => q.some((b) => hostile(actor, b)),
      budget,
      initial: carry,
      goal,
      desired,
      estimate,
      legal,
    }),
  );
}

// After an unanticipated obstruction the move already made still costs
// movement. Consider one visible empty adjacent destination. Resolve
// reactions again before committing. Never use unseen occupants as advice.
export function escapeStep(r, goal, remaining, carry, seen, tile, reject) {
  const [x, y] = r.xy;
  const options = [];
  for (const dx of [-5, 0, 5])
    for (const dy of [-5, 0, 5])
      if (dx || dy) {
        const p = [x + dx, y + dy];
        if (reject && p[0] === reject[0] && p[1] === reject[1]) continue;
        const here = tile(r, p, seen);
        if (here.hard.length || here.contacts.length) continue;
        if (dx && dy && (tile(r, [p[0], y], seen).hard.length || tile(r, [x, p[1]], seen).hard.length))
          continue;
        const [cost, next] = step(r.xy, p, carry, false);
        if (cost <= remaining)
          options.push({ p, cost, next, rank: Math.abs(p[0] - goal[0]) + Math.abs(p[1] - goal[1]) });
      }
  return options.sort((a, b) => a.cost - b.cost || a.rank - b.rank || a.p[0] - b.p[0] || a.p[1] - b.p[1])[0];
}

export function fallOnOverlap(r, others) {
  const rank = (q) => ({ T: 0, S: 1, M: 2, L: 3, H: 4, G: 5 })[q.m?.size ?? 'M'];
  return rank(r) > 0 && others.some((other) => rank(other) >= rank(r));
}
