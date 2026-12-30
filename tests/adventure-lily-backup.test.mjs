import assert from 'node:assert/strict';
import test from 'node:test';
import { hit, willing, responder } from '../strength/adventure/lily_backup.mjs';
function open(hp = 18) {
  const worker = {
    id: '0',
    hp,
    stock: { lay: 5 },
    card: { hp: 32, stat: [1, 1, 1, 1, 1], access: {} },
  };
  const priest = {
    id: '1',
    hp: 28,
    stock: {},
    slots: [1, 0, 0],
    card: { hp: 35, stat: [0, 0, 1, 0, 4], access: { 'Cure Wounds': 4 } },
  };
  const who = {
    now: 100,
    limit: 300,
    actors: [worker, priest],
    plan: 'watch',
    beforeNext: true,
    used: { injury: 0 },
    observed: 16,
    options(a, name) {
      return a.slots?.[0] && name === 'Cure Wounds' ? [[1, 'slot']] : [];
    },
    single(a, b, spell) {
      assert.ok(a !== b && b.hp === 0 && spell === 'Cure Wounds');
      a.slots[0]--;
      b.hp += 8;
      this.now += 6;
      return true;
    },
    note() {},
    strengthEffect: { owner: '0' },
  };
  return { worker, priest, who };
}
test('The worker cannot promise their own revival. Only witnessed harm and available future care can help.', () => {
  const { worker, priest, who } = open();
  assert.ok(willing(who, worker));
  who.observed = 18;
  assert.ok(!willing(who, worker));
  who.observed = 14;
  who.beforeNext = false;
  assert.ok(!willing(who, worker));
  who.beforeNext = true;
  who.limit = 111;
  assert.ok(!willing(who, worker));
  who.limit = 112;
  assert.ok(willing(who, worker));
  priest.slots[0] = 0;
  assert.equal(responder(who, worker), null);
  assert.ok(!willing(who, worker));
});
test('A real drop ends concentration and a real cure costs time, even in a cleared room', () => {
  const { worker, priest, who } = open();
  hit(who, worker, 18);
  assert.equal(worker.hp, 8);
  assert.equal(priest.slots[0], 0);
  assert.equal(who.now, 106);
  assert.equal(who.strengthEffect, null);
  assert.equal(who.used.injury, 18);
  assert.equal(who.observed, 18);
});
test('One loss consumes the trial permission. An ally swap does not reset it', () => {
  const { worker, priest, who } = open(1);
  who.plan = 'oneRisk';
  assert.ok(willing(who, worker));
  hit(who, worker, 15);
  priest.slots[0] = 1;
  assert.ok(!willing(who, worker));
  who.plan = 'continue';
  assert.ok(willing(who, worker));
  who.plan = 'care';
  worker.hp = 24;
  assert.ok(!willing(who, worker));
  worker.hp = 25;
  assert.ok(willing(who, worker));
});
