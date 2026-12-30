import assert from 'node:assert/strict';
import test from 'node:test';
import { campContact, garrison, PATROLS, HOUR } from '../strength/adventure/stone_clock.mjs';

test('90 feet clears a quiet camp, a visible fire changes the contact perimeter', () => {
  assert.deepEqual(
    [89, 90, 120].map((d) => campContact(d, true)),
    [true, false, false],
  );
  assert.deepEqual(
    [90, 120, 180, 181].map((d) => campContact(d, false)),
    [true, true, true, false],
  );
  assert.throws(() => campContact(-1, true));
});

function roster(broken = true) {
  const npcs = [{ id: 'Great Ulfe', hp: 40, zone: 'cave5' }];
  for (const i of [1, 2, 3, 4]) {
    npcs.push(
      { id: 'archer-' + i, zone: 'post', hp: 0 },
      { id: 'reserve11-' + i, zone: 'cave5', hp: i === 1 ? 0 : 12 },
      { id: 'reserve14-' + i, zone: 'route14', hp: i === 4 ? 12 : 0 },
    );
  }
  return { npcs, stopReason: 'regroup-at-outer-edge', door: { barred: true }, ropes: broken ? [0, 0] : [8, 8] };
}
test('assign available guards only once, never clone a dead guard or refill the room', () => {
  const g = garrison(roster(), 730);
  assert.deepEqual(
    g.moves.map((x) => x.id),
    ['reserve11-2', 'reserve11-3', 'reserve14-4', 'Burdug'],
  );
  assert.equal(g.summary(750).byStation.post, 1);
  assert.equal(g.summary(750).byStation.cave5, 2);
  const unknown = garrison(roster(false), 730);
  assert.equal(unknown.repairBy, null);
  assert.equal(g.summary(730 + 72 * HOUR - 1).bridge, 'repair-time-unknown');
  assert.equal(g.summary(730 + 72 * HOUR).bridge, 'repaired-by-now');
});
test('two scheduled parties, no additional spawns and no unearned patrol arrivals', () => {
  const g = garrison(roster(), 732);
  assert.throws(() => g.admit(1, PATROLS[1]));
  assert.throws(() => g.admit(0, PATROLS[0] - 1));
  g.admit(0, PATROLS[0]);
  assert.equal(g.summary(PATROLS[0]).byStation.room14, 4);
  assert.throws(() => g.admit(0, PATROLS[0]));
  g.admit(1, PATROLS[1]);
  assert.equal(g.summary(PATROLS[1]).byStation.cave5, 6);
  assert.throws(() => g.admit(2, PATROLS[1] + 86400));
});
