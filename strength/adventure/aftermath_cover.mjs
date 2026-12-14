// XDMG 2024, Playing on a Grid, Cover. Target one occupied square.
// The existing encounter has already tested the line of sight in 3D.
// For partial tent cover use the best reachable four-ray origin.
// Different objects' cover degrees are not added together.
export function tentCover(from, to, buildings, blocked) {
  const signs = [-1, 1],
    epsilon = 1e-6;
  let minimum = 4;
  for (const x of signs)
    for (const y of signs) {
      const a = [
        from.xy[0] + x * (from.width / 2 - epsilon),
        from.xy[1] + y * (from.width / 2 - epsilon),
        (from.z ?? 0) + (from.actor?.prone ? 1 : from.height) / 2,
      ];
      for (let i = 0; i < to.width; i += 5)
        for (let j = 0; j < to.width; j += 5) {
          const centre = [to.xy[0] - to.width / 2 + i + 2.5, to.xy[1] - to.width / 2 + j + 2.5];
          let n = 0;
          for (const u of signs)
            for (const v of signs) {
              const b = [
                centre[0] + u * (2.5 - epsilon),
                centre[1] + v * (2.5 - epsilon),
                (to.z ?? 0) + (to.actor?.prone ? 1 : to.height) / 2,
              ];
              n += Number(buildings.some((w) => w.hp > 0 && blocked(a, b, w)));
            }
          minimum = Math.min(n, minimum);
        }
    }
  return { blocked: minimum, bonus: minimum >= 3 ? 5 : minimum ? 2 : 0 };
}
