// Loaded only in the dedicated child running the original scenario tests.
// Observe the native stream, without inserting rolls into gameplay.
import { globSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
const target = process.env.DRAW_INVENTORY;
const root = dirname(resolve(process.argv[2]));
assert.ok(target);
const calls = new Map();
const pools = new Map();
const routes = [];
const touched = new Set();
for (const relative of globSync('*/runtime/standard/tier-adventure-days/trial/actors*.mjs', {
  cwd: root,
}).sort()) {
  const file = resolve(root, relative);
  if (!readFileSync(file, 'utf8').includes('export class Dice')) continue;
  const { Dice } = await import(pathToFileURL(file));
  if (touched.has(Dice)) continue;
  touched.add(Dice);
  const original = Dice.prototype.uniform;
  assert.ok(original);
  Dice.prototype.uniform = function observed() {
    const before = this.x;
    const value = original.call(this);
    const frames = new Error().stack.split('\n').slice(2);
    const names = frames.flatMap((line) => {
      const m = line.match(/\/([\w.-]+\.mjs):(\d+):\d+/);
      if (!m || (/actors[^/]*\.mjs/.test(m[1]) && line.includes('Dice.'))) return [];
      return [m[1] + ':' + m[2]];
    });
    const caller = names.find((n) => !n.startsWith('adventure_')) ?? names[0] ?? 'unknown';
    if (!pools.has(this)) pools.set(this, new Set());
    pools.get(this).add(caller);
    calls.set(caller, (calls.get(caller) ?? 0) + 1);
    // One offline draw from a copy of the current state. No feedback.
    const copy = Object.create(Dice.prototype);
    copy.x = before;
    assert.equal(original.call(copy), value);
    const next = original.call(copy);
    if (!routes.some((r) => r[0] === caller)) routes.push([caller, before, value * 2 ** 32, next * 2 ** 32]);
    return value;
  };
}
assert.ok(touched.size > 0);
process.on('exit', (code) => {
  if (code !== 0) return;
  const sets = new Map();
  for (const path of pools.values()) {
    const tag = [...path].sort().join('|');
    sets.set(tag, 1 + (sets.get(tag) ?? 0));
  }
  writeFileSync(
    target,
    JSON.stringify({ sites: [...calls].sort(), instances: [...sets].sort(), draws: routes.sort() }),
    { flag: 'wx' },
  );
});
