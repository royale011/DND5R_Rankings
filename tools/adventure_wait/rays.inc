// Keep the same candidate test as the original ray caster. A moving obstacle
// invalidates only pairs it might have entered, left or continued to obstruct.
export function coverReader(compute) {
  const test = process.env.STEADING_CROSSCHECK === 'on';
  const state = new WeakMap(),
    cache = new WeakMap();
  const same = (r, z) =>
    z &&
    r === z.r &&
    r.xy[0] === z.x &&
    r.xy[1] === z.y &&
    r.xy[2] === z.z &&
    r.width === z.w &&
    r.bodyWidth === z.b &&
    r.height === z.h &&
    r.surface === z.s &&
    r.size === z.size &&
    r.actor?.prone === z.down;
  const key = (r) => ({
    r,
    x: r.xy[0],
    y: r.xy[1],
    z: r.xy[2],
    w: r.width,
    b: r.bodyWidth,
    h: r.height,
    s: r.surface,
    size: r.size,
    down: r.actor?.prone,
  });
  return (bodies) => {
    const active = new Set(bodies);
    const seen = new Map();
    const read = (r) => {
      if (!seen.has(r)) {
        const prior = state.get(r);
        if (!same(r, prior)) state.set(r, key(r));
        seen.set(r, state.get(r));
      }
      return seen.get(r);
    };
    return (a, b) => {
      if (!active.has(a) || !active.has(b)) return compute(a, b, bodies).total;
      const origin = read(a),
        target = read(b);
      const half = a.width / 2;
      const left = Math.min(a.xy[0], b.xy[0]) - half,
        right = Math.max(a.xy[0], b.xy[0]) + half;
      const low = Math.min(a.xy[1], b.xy[1]) - half,
        high = Math.max(a.xy[1], b.xy[1]) + half;
      const blockers = [];
      for (const body of bodies) {
        if (
          body !== a &&
          body !== b &&
          body.xy[0] + 8 >= left &&
          body.xy[0] - 8 <= right &&
          body.xy[1] + 8 >= low &&
          body.xy[1] - 8 <= high
        )
          blockers.push(read(body));
      }
      if (!cache.has(a)) cache.set(a, new WeakMap());
      const prev = cache.get(a).get(b);
      if (
        prev &&
        prev.origin === origin &&
        prev.target === target &&
        prev.blockers.length === blockers.length &&
        prev.blockers.every((v, i) => v === blockers[i])
      ) {
        if (test && prev.total !== compute(a, b, bodies).total) throw Error('changed cover');
        return prev.total;
      }
      const total = compute(a, b, bodies).total;
      // Never retain previous ray caches through references from a moving target.
      cache.get(a).set(b, { origin, target, blockers, total });
      return total;
    };
  };
}
