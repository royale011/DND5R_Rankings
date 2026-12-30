// A continuous vertical drop through the throat into the weapons room.
// The two inner lanes continue south. Outer lanes fan out after leaving
// the shaft. The last edge includes getting over the three-foot lip.
import { grid, modes } from "./grid_geometry.mjs";

let result = {};
for (const mode of modes) {
  const g = grid(mode);
  const readings = {};
  for (const height of [15, 30]) {
    readings[height] = Array.from({ length: 4 }, (_, i) => {
      const x = i % 2 ? 5 : 0;
      const side = x === 5 ? 10 : -5;
      const top = [x, 5, height];
      const cells = i < 2 ? [top] : [[side, 10, height], top];
      const start = cells[0];
      for (let z = height; z >= 0; z -= 5) cells.push([x, 0, z]);
      for (let y = 5; y <= 35; y += 5) cells.push([i >= 2 && y >= 10 ? side : x, y, 0]);
      let carry = 0;
      const prices = cells.slice(1).map((_, j) => {
        const move = g.walk(cells.slice(j, j+2), { carry });
        carry = move.carry;
        return move.feet;
      });
      return {cells, prices, start};
    });
    for (const line of readings[height]) {
      line.links = readings[height].map(other => g.distance(line.start, other.start));
    }
  }
  result[mode] = readings;
}
process.stdout.write(JSON.stringify(result));
