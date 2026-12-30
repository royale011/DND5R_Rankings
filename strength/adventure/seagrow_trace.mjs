// Read-only replay of one archived arm. The event list begins at the first
// recorded vent opening, with real payments and actual custody transfers.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { pathToFileURL } from 'node:url';
const [folder, num, role, mode, phase = 'primary', condition = 'primary'] = process.argv.slice(2);
assert.ok(['primary', 'repeat'].includes(phase));
const path = new URL(
  '../../docs/work-notes/seagrow-rescue-20261218/' + (phase === 'repeat' ? 'repeat/' : '') + 'trials.json.gz',
  import.meta.url
);
const raw = JSON.parse(gunzipSync(readFileSync(path)));
const matches = raw.rows.filter(
  (x) => x.index === Number(num) && x.key === role && x.response === mode && x.condition === condition
);
assert.equal(matches.length, 1, 'index, participant, mode and condition must identify a single route');
const c = matches[0];
const { seed, geometry, policy, response, strict, snakeStops, proficient, armor } = c;
const { openFungi, playFungi } = await import(
  pathToFileURL(resolve(folder, raw.paths[role], 'adventure/fungi.mjs'))
);
const t = openFungi({
  level: 2,
  seed,
  geometry,
  policy,
  pursuit: 'active',
  response,
  strict,
  snakeStops,
  proficient,
  observeUntil: 36 * 3600,
});
const r = playFungi(t, { armor, departure: 'stable' });
const ids = t.player.ids;
assert.equal(r.battle.verifiedFinish, true);
assert.deepEqual(r.coverage.executionFaults, []);
assert.equal(r.openedAt, c.opened);
assert.equal(r.tarakAt, c.delivered);
assert.equal(r.giftAt, c.received);
assert.equal(r.survivorDelivery, c.safe);
assert.equal(r.battle.rounds, c.rounds);
assert.deepEqual(r.battle.active, c.active);
assert.deepEqual(
  t.day.party.map((a) => a.hp),
  c.hp
);
assert.deepEqual(
  r.dead,
  ids.filter((_, i) => c.status[i] === 'D')
);
assert.deepEqual(
  ids.map((id) => t.session.position(id).at),
  c.positions
);
const id = (x) => (role === 'reference' && x === 'wizard' ? 'reference' : x);
const events = [];
let seen = false;
for (const e of t.session.audit()) {
  const d = e.detail ?? {};
  if (d.action === 'Shatter Fire Crystal') seen = true;
  if (c.opened !== null && !seen) continue;
  const change = e.changes?.find((x) => x.id === 'supplies' && x.holder && x.oldHolder !== x.holder);
  const name =
    d.action ??
    (change
      ? 'transfer-gift'
      : e.type === 'world' && e.adapterId === 'stable-return' && e.information?.[0]?.to === 1
        ? 'wake'
        : null);
  if (
    !name ||
    [
      'pc-decision',
      'candidate-before-withdrawal',
      'withdrawal-choice',
      'Recharge',
      'movement',
      'stop-at-lip',
    ].includes(name)
  )
    continue;
  events.push({
    at: e.at,
    event: e.id,
    action: name,
    actor: id(d.actorId ?? e.actorId ?? d.id ?? change?.oldHolder ?? e.information?.[0]?.subject),
    target: id(d.target ?? d.patient ?? change?.holder),
    channel: d.channel ?? (e.payment?.cost?.main ? 'main' : undefined),
    spent: d.spent,
    points: d.points,
    hp: e.after && ids.map((a) => e.after[a].state.hp),
    paths: d.paths?.map((x) => ({ ...x, id: id(x.id) })),
  });
}
assert.equal(
  events.filter((x) => x.action === 'transfer-gift').length,
  Number(c.received !== null) + Number(c.delivered !== null)
);
assert.equal(events.filter((x) => x.action === 'wake').length, c.woke);
console.log(
  JSON.stringify({
    phase,
    index: c.index,
    seed,
    role,
    armor,
    geometry,
    policy,
    response,
    condition,
    order: ids.map(id),
    events,
    status: c.status,
    paidHolds: c.held,
    received: r.giftAt,
    delivered: r.tarakAt,
  })
);
