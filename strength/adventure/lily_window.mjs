// Inspect action prefixes after a departing guardian. The replay cannot see
// the observation time. Never infer safety, actual messenger arrival or a second long rest.
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
import { choose, BASE, encounter } from './lily_panel.mjs';
import { sample } from './lily_confirmation.mjs';

export const horizons = [0, 30, 60, 120, 180, 300, 600, 1800, 3600];
export const lead = { short: 18, spoken: 126 };
export function completed(trace, origin, limit) {
  const names = new Set();
  for (const [at, tag, id, target] of trace) {
    assert.ok(at >= origin);
    if (at >= origin + limit) break;
    if (tag === 'long-rest' || tag === 'short-rest') break;
    if (tag === 'destroy') {
      assert.ok(!names.has(target));
      names.add(target);
    }
  }
  const first = Number(names.has(0));
  return { first, all: Number(names.size === 4), lost: first * 8 + names.size, equal: 3 * names.size };
}

export async function inspect(packet, engine, game, b, rep) {
  const by = new Map(packet.rows.filter((x) => !x[1]).map((x) => [x[0], x]));
  const rows = [];
  for (let t = 0; t < 286; t++) {
    const seed = 53000000 + b * 100000 + 1000 * rep + t;
    const party = packet.teams[t].map((k, j) => choose(by.get(k), seed, j + 1));
    const observed = [];
    for (const key of sample) {
      const cards = [choose(by.get(key), seed, 0), ...party];
      let captured;
      const q = game.journey(engine, cards, seed, 'paired', game.CONDITIONAL, (x) => {
        captured = x;
      });
      const label = [
        q.lost,
        q.equal,
        q.all,
        q.withdrawLost,
        q.withdrawEqual,
        q.withdrawAll,
        q.departed,
        q.started,
      ];
      if (!q.departed || !q.local || q.down || q.dead) {
        observed.push([label, null]);
        continue;
      }
      assert.ok(captured && q.wait === 0);
      // No time is gifted here for learning an unobserved intervention.
      const { hand, site, postAt } = captured;
      assert.ok(postAt + 726 === site.now && hand.every((x) => x.hp > 0));
      const cuts = [];
      for (const cost of Object.values(lead)) {
        // Well-known destination, or a deliberate fresh enquiry. The trial
        // stops before consequences that would require a secure hour.
        const start = postAt + cost;
        const v = encounter(cards, hand, { ...BASE, now: start }, seed, 'available', true);
        cuts.push(
          horizons.map((sec) => {
            const y = completed(v.trace, postAt, sec);
            return [y.lost, y.equal, y.all];
          }),
        );
      }
      observed.push([label, cuts]);
    }
    rows.push([seed, observed]);
  }
  return { b, rep, sample, horizons, lead, rows };
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [hook, nativeDir, packet, out, b, rep] = process.argv.slice(2);
  const game = await import(pathToFileURL(hook).href);
  const engine = await game.native(nativeDir);
  const rows = await inspect(JSON.parse(readFileSync(packet)), engine, game, +b, +rep);
  writeFileSync(out, JSON.stringify(rows), { flag: 'wx' });
}
