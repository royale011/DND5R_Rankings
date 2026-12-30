// This recorder lives in the referee process. It is never a player signal.
import assert from 'node:assert/strict';
import { jobs } from './draw_jobs.mjs';
let latest;
export function records() {
  return latest;
}
export function referee(day, seed, dice, paired, noise) {
  const independent = jobs(day, seed);
  const log = [];
  latest = log;
  const job = (...parts) => {
    const row = [parts, []];
    log.push(row);
    const roll = independent(...parts);
    return (sides) => {
      const face = paired ? roll(sides) : dice.die(sides);
      assert.ok(Number.isInteger(face) && face >= 1 && face <= sides);
      row[1].push([sides, face]);
      return face;
    };
  };
  if (noise) job('discard')(20);
  return job;
}
