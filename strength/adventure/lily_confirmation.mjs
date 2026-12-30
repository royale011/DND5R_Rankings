import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { native, journey } from './lily_engagement.mjs';
import { choose } from './lily_panel.mjs';

export const sample = [
  'Ref',
  'Cleric',
  'Monk/Warrior of Mercy/XPHB',
  'Rogue',
  'Ranger',
  'Paladin',
  'Monk',
];
const endpoints = [
  'ilmar',
  'entered',
  'window',
  'departed',
  'started',
  'first',
  'lost',
  'equal',
  'all',
  'afterAll',
  'withdrawFirst',
  'withdrawLost',
  'withdrawEqual',
  'withdrawAll',
];
export function contrast(engine, packet, b, pass) {
  assert.ok((b === 1 || b === 2) && Number.isInteger(pass) && pass >= 0 && pass < 16);
  const by = new Map(packet.rows.filter((x) => x[1] === '').map((row) => [row[0], row]));
  const result = [];
  const begin = 53000000 + b * 100000 + 1000 * pass;
  for (const [t, trio] of packet.teams.entries()) {
    const seed = begin + t;
    const members = trio.map((key, l) => choose(by.get(key), seed, l + 1));
    const row = sample.map((name) => {
      const key = choose(by.get(name), seed, 0);
      const v = journey(engine, [key, ...members], seed, 'paired');
      assert.ok(v.all <= v.withdrawAll && v.lost <= v.withdrawLost && v.equal <= v.withdrawEqual);
      return endpoints.map((k) => v[k]);
    });
    result.push([seed, row]);
  }
  return { b, pass, sample, endpoints, result };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, file, out, b, p] = process.argv.slice(2);
  const engine = await native(root);
  const packet = JSON.parse(readFileSync(file));
  writeFileSync(out, JSON.stringify(contrast(engine, packet, +b, +p)), { flag: 'wx' });
}
