// A known list is not a schedule or a receipt. One fixed successful audience roll.
// Vary only briefing and collection of known information in the existing 3C edition.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const load = (name) => import(pathToFileURL(resolve(process.argv[2], 'adventure', name + '.mjs')));
const { openAlliesFleet } = await load('allies_fleet');
const { TARGETS } = await load('allies_fleet_policy');
const W = 'wizard',
  B4 = 'B4 private audience',
  B5 = 'B5 berth',
  BEACH = 'B1 west beach';
function run(variant) {
  const scheduled = variant === 'delivered-brief';
  const game = openAlliesFleet({ seed: 2026, knownIntel: scheduled ? TARGETS : [] });
  const ctrl = game.control(W),
    ref = game.authority,
    s = ref.session;
  const views = () => ctrl.view().facts.map((f) => f.predicate);
  const counts = () =>
    ['listed-focus-transport', 'published-sailing'].map((k) => views().filter((z) => z === k).length);
  function step(id, name, seconds, valid = () => true) {
    const c = game.control(id);
    const action = c.candidates().find((a) => a.adapterId === name && valid(a));
    assert.ok(action, name);
    const t = s.now,
      first = c.execute(action);
    assert.equal(first.status, seconds ? 'begin' : 'completion');
    if (seconds) {
      c.advance(t + seconds);
      const result = s.audit().findLast((e) => e.actorId === id && e.adapterId === name);
      assert.equal(result.type, 'completion', name);
      assert.equal(result.at, t + seconds);
    }
  }
  const act = (...args) => step(W, ...args);
  const walk = (to) => act('cove-walk', 60, (x) => x.to === to);
  const opening = counts();
  assert.equal(opening[1], scheduled ? 2 : 0);
  act('road', 1800);
  act('trade-gate', 6);
  step('cleric', 'meet-yev', 60);
  const read = ['two', 'unreceived'].includes(variant) ? 2 : variant === 'one' ? 1 : 0;
  for (let i = 0; i < read; i++) act('read-manifest', 60, (x) => x.ship === i);
  const before = counts();
  assert.equal(before[1], scheduled ? 2 : read);
  act('hire-keelboat', 60);
  act('board-keelboat', 6);
  act('hire-cove-passage', 60);
  act('sail-keelboat', 108000);
  act('disembark', 6);
  ctrl.openTurn();
  act('parley-lookout', 6);
  walk(B4);
  act('meet-sharlei', 60);
  act('explain-mission', 60);
  walk('B9 secured exit');
  act('take-cove-property', 60, (x) => x.item.includes('map'));
  act('take-cove-property', 60, (x) => x.item.includes('cart'));
  walk(B4);
  act('settle-cove-bargain', 60);
  const rights = ctrl
    .candidates()
    .filter((x) => x.adapterId === 'issue-sealed-order')
    .map((x) => x.ship);
  assert.equal(rights.length, before[1]);
  for (const i of rights) act('issue-sealed-order', 60, (x) => x.ship === i);
  if (rights.length && variant !== 'unreceived') {
    walk(B5);
    for (const i of rights) act('deliver-sealed-order', 60, (x) => x.ship === i);
    walk(B4);
  }
  walk(BEACH);
  act('board-keelboat', 6);
  act('sail-keelboat', 108000);
  act('disembark', 6);
  act('trade-gate', 6);
  act('road', 1800);
  act('request-ritual', 0);
  ctrl.advance(s.now + 600);
  const arrival = s.now;
  const { deadline } = ref.conditions();
  ctrl.advance(deadline);
  const outcome = ref.outcome();
  assert.deepEqual(outcome.executionFaults, []);
  const signed = ref.fleet().filter((x) => x.receipt).length;
  const intercepted = s
    .audit()
    .flatMap((e) => e.effects ?? [])
    .filter((x) => x.kind === 'observed' && x.value === 'intercepted').length;
  assert.equal(intercepted, signed);
  assert.equal(outcome.value, 0.5 + 0.25 * intercepted);
  return {
    variant,
    opening,
    read,
    after: before,
    issued: rights.length,
    signed,
    intercepted,
    arrival,
    value: outcome.value,
  };
}
const names = ['list-only', 'one', 'two', 'unreceived', 'delivered-brief'];
const rows = names.map(run);
assert.deepEqual(rows, names.slice().reverse().map(run).reverse());
console.log(JSON.stringify({ rankEligible: false, seed: 2026, rows }));
