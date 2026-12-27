// These are additional recoveries only. Do not combine a voluntary helper
// with this route. The same unresolved case can be read under each condition.
import { readFileSync, writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { trial, sites, geometry } from './lily_roof_access.mjs';
const format = () => ({
  n: 0,
  roof: 0,
  step: 0,
  flew: 0,
  climbed: 0,
  actor: 0,
  pact: 0,
  charge: 0,
  normal2: 0,
  normal3: 0,
  met: 0,
  raised: 0,
  safe: 0,
  back: 0,
  both: 0,
  time: 0,
  knots: 0,
  torches: 0,
  tooLate: 0,
  slotCost: 0,
});
function put(q, s, t) {
  q.n++;
  q.roof += Number(t.roof !== null);
  q.step += Number(t.method === 'Misty Step');
  q.flew += Number(t.method === 'Fly');
  q.climbed += Number(t.method === 'climb');
  q.actor += Number(t.actor === 0);
  q.normal2 += Number(!t.pact && t.rank === 2);
  q.normal3 += Number(!t.pact && t.rank === 3);
  q.pact += t.pact;
  q.charge += t.charge;
  if (t.charge) {
    const a = s.people.find((a) => a.seat === t.actor);
    assert.equal(t.bankLeft, a.bank - 1);
    assert.deepEqual(a.slots, t.slots);
    assert.equal(a.pact, t.pactLeft);
  }
  q.slotCost += t.rank;
  q.met += Number(t.met !== null);
  q.raised += Number(t.raised !== null);
  q.safe += Number(t.safe !== null);
  q.back += Number(t.back !== null);
  q.both += Number(t.safe !== null && t.back !== null);
  if (t.safe !== null) q.time += t.safe - s.when;
  q.knots += t.knots;
  q.torches += t.lit;
  q.tooLate += Number(t.now >= 144000);
  if (t.rank) {
    const a = s.people.find((a) => a.seat === t.actor);
    assert.ok(a && t.cast !== null && a.pact - t.pactLeft === t.pact);
    for (const j of [0, 1, 2]) assert.equal(a.slots[j] - t.slots[j], Number(!t.pact && t.rank === j + 1));
  }
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, source, out] = process.argv.slice(2);
  const read = (p) => JSON.parse(readFileSync(p)),
    records = read(source);
  const versions = read(root + '/engines.json'),
    loaded = new Map();
  const paired = [];
  for (const group of records) {
    const { i, mode, batch } = group;
    const [key, co] = versions[i];
    const addr = key + '/' + co;
    if (!loaded.has(addr)) loaded.set(addr, read(root + '/' + addr + '/field.json'));
    const engine = loaded.get(addr);
    const data = Object.fromEntries(
      Object.keys(sites).map((k) => [k, { team: format(), team3: format() }]),
    );
    const starts = new Set();
    for (const s of group.stranded) {
      const where = s.seed - 53000000 - batch * 100000;
      assert.ok(!starts.has(s.seed) && where >= 0 && where < 16000 && where % 1000 < 286);
      starts.add(s.seed);
      for (const p of s.people) {
        const c = engine.actors[p.proof];
        assert.ok(c.level === 5 && c.cls === p.cls && p.hp > 0 && p.hp <= c.hp);
        for (const spell of p.learned) assert.ok(c.releasable.includes(spell) && c.known.includes(spell));
        if (p.seat === 0) {
          const extra = {
            296: ['Psi Warper', 'Misty Step'],
            410: ['Archfey', 'Misty Step'],
            414: ['Feline Court', 'Misty Step'],
            377: ['Faerzress', 'Misty Step'],
            378: ['Frost', 'Misty Step'],
            376: ['Draconic', 'Fly'],
            380: ['Haunted', 'Fly'],
            427: ['Primordial', 'Fly'],
            422: ['Horned King', 'Fly'],
          }[i];
          if (extra) {
            assert.equal(c.short, extra[0]);
            if (i === 427 && p.names.includes('Fly'))
              assert.ok(c.known.includes('Feather Fall') && c.known.includes('Shatter'));
            if (p.names.includes(extra[1])) p.additional = extra[1];
            if (i === 296) p.bank = 1;
            if (i === 410) p.bank = Math.max(1, c.stat[5]);
          }
        }
        if (p.cls === 'Artificer' && c.short === 'Maverick' && p.learned.includes('Misty Step')) {
          assert.ok(c.prepCapacity === 9 && c.releasable.length === 9);
          p.maverickTools =
            !!engine.extra[p.proof] &&
            !!engine.tools.Artificer?.held &&
            !!engine.tools.Artificer?.trained;
        }
      }
      for (const [setting, flags] of Object.entries(sites)) {
        const t = trial(s, mode, flags);
        put(data[setting].team3, s, t);
        if (s.tries === 1) put(data[setting].team, s, t);
      }
    }
    paired.push({
      i,
      mode,
      batch,
      data,
      geometry: Object.fromEntries(Object.entries(sites).map(([k, v]) => [k, geometry(mode, v)])),
    });
  }
  writeFileSync(out, JSON.stringify(paired), { flag: 'wx' });
}
