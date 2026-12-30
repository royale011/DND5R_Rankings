import assert from 'node:assert/strict';
import { visit } from './cove_routes.mjs';
const path = visit(['shore', 'west', 'vault']);
// Use the two actual portals. The Guide stands a square nearer the approach.
// The same sound can justify checking a fixture without revealing who made it.
export function sound(key, point) {
  if (!['west', 'pick', 'swing'].includes(key)) return point;
  const x = key === 'west' ? 240 : 305;
  const cell = path.find((p) => p[0] === x && p[1] === (key === 'west' ? 245 : 230));
  assert.deepEqual(point, [cell[0] - 5, cell[1], cell[2]]);
  return cell;
}
export function personal(event, door) {
  assert.ok(['cue', 'source'].includes(door));
  return door === 'source' || !['west', 'pick', 'swing'].includes(event.key);
}
