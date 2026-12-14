import test from 'node:test';
import assert from 'node:assert/strict';
import { grid } from '../strength/adventure/grid_geometry.mjs';
import { order, response, sense } from '../strength/adventure/reach_contact.mjs';
import { bindReach } from '../strength/adventure/reach_scene.mjs';

const ledge = {
  dragon: [100, 50, 40],
  mantles: [
    [135, 75, 80],
    [150, 85, 80],
    [160, 95, 80],
  ],
};
const spot = 'B13-entry',
  zone = 'B13-hoard',
  entry = [160, 90, 0],
  target = [150, 110, 0];

test('an open view of an unhidden hand does not require Blindsight', () => {
  const fixed = sense(grid(), ledge, entry, target, 'three-quarters', 2);
  const other = sense(grid('alternating'), ledge, entry, target, 'three-quarters', 2);
  assert.deepEqual(fixed[0], { voice: 55, target: 55, heard: false, blind: true, sight: true });
  assert.deepEqual(other[0], { voice: 75, target: 75, heard: false, blind: false, sight: true });
  assert.ok(other.slice(1).every((x) => !x.blind && !x.sight));
  assert.throws(() => sense(grid(), ledge, entry, target, 'partial', 7));
  assert.throws(() => sense(grid(), ledge, entry, target, 'total', 13));
});
test('all 36 normal noise outcomes are separate from the sight line', () => {
  for (const [mode, count] of [
    ['square', 26],
    ['alternating', 15],
  ]) {
    let n = 0;
    for (let a = 1; a <= 6; a++)
      for (let b = 1; b <= 6; b++) {
        const r = sense(grid(mode), ledge, entry, target, 'total', a + b);
        assert.ok(r.every((v) => !v.blind && !v.sight));
        n += Number(r.some((v) => v.heard));
      }
    assert.equal(n, count);
  }
});
test('hearing, seeing, separation, agreement and the first turn gate different responses', () => {
  const base = {
    signals: [{ heard: true, sight: false }],
    contact: false,
    first: 'pilot',
    near: true,
    consent: true,
    reply: 'contest',
  };
  assert.equal(response(base), 'first-withdrawal');
  assert.equal(response({ ...base, signals: [] }), 'undisturbed');
  assert.equal(response({ ...base, reply: 'unknown' }), 'unknown-response');
  assert.equal(response({ ...base, first: 'guide' }), 'intervention');
  assert.equal(response({ ...base, first: 'Sablewing', reply: 'hail' }), 'warning');
  assert.equal(response({ ...base, first: 'Sablewing', reply: 'hail', contact: true }), 'intervention');
  assert.equal(response({ ...base, consent: false }), 'separated');
  assert.equal(response({ ...base, near: false }), 'separated');
  const actors = { wizard: 3, rogue: 3 };
  assert.equal(order(8191280, 'wizard', actors)[0].role, 'pilot');
  assert.equal(order(8191257, 'wizard', actors)[0].role, 'Sablewing');
  assert.deepEqual(
    order(8191257, 'wizard', actors).map((x) => x.face),
    [16, 17, 15, 14],
  );
  assert.deepEqual(order(8191257, 'wizard', actors), order(8191257, 'warlock', { warlock: 3, rogue: 3 }));
});

// Test the information barrier with a minimal referee fixture. The real IO
// and component commitment is checked separately on all completed replays.
function local({ object = 'loose', chosen = true, grant = true, roll = 2 } = {}) {
  const observer = { actorId: 'wizard' };
  let when = 1;
  const stub = {
    at: (k) => (k === 'B13-gem' || k === 'sapphire-hand' ? zone : spot),
    holder: (k) => (k === 'B6-gem' ? 'rogue' : null),
    able: () => true,
    clock: () => when,
    channelFree: () => true,
    action: (id, source, propose, resolve, apply) => ({ id, propose, resolve, apply }),
    operation: (id, source, ops) => ({ id, ...ops }),
    nightAt: 1000,
    member: () => ({
      actor: { p: { known: new Set(chosen ? ['Mage Hand'] : []) } },
      access: () => ({ classCantrips: chosen ? ['Mage Hand'] : [] }),
      sourceInventory: [
        {
          resource: 'Mage Hand',
          basis: 'class-cantrip',
          families: ['cantrip'],
          grantId: 'x',
          printRef: {
            sourceId: 'XPHB:5etools-src/data/spells/spells-xphb.json#/spell/217',
            sha256: '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
          },
        },
      ],
      io: {
        snapshot: () => ({}),
        enumerate: () => (grant ? [{ cost: { grantId: 'x', duration: 6, channel: 'main' } }] : []),
      },
    }),
  };
  const config = {
    situation: { object, noise: roll, reply: 'contest' },
    rule: grid(),
    lookouts: ledge,
    coords: { [spot]: entry, [zone]: target },
    seed: 8191280,
    b13Cover: 'total',
    briefings: new Map([['wizard', { facts: ['blue sapphire eyes'] }]]),
    agreements: new Map([['rogue', { zone: spot, to: 'wizard' }]]),
  };
  const room = bindReach(stub, config);
  const [study, offer, draw] = room.adapters;
  const inspect = () => {
    when += 6;
    const ctx = { ...observer, actionId: 'check' };
    study.apply(ctx, study.resolve(ctx));
  };
  return {
    initial: room.view('wizard'),
    inspect,
    room,
    options: () => offer.propose(observer),
    draw: () => draw.propose(observer),
  };
}
test('no free information, and an apparent target never proves a spell grant', () => {
  const a = local(),
    b = local({ object: 'buried', roll: 12 });
  assert.deepEqual(a.initial, b.initial);
  for (const l of [
    a,
    b,
    local({ object: 'blocked' }),
    local({ object: 'heavy' }),
    local({ object: 'unknown' }),
    local({ chosen: false }),
    local({ grant: false }),
  ]) {
    assert.deepEqual(l.options(), []);
    l.inspect();
    assert.equal(l.options().length, Number(l === a));
    assert.equal(l.room.view('rogue').inspection, null);
    assert.deepEqual(l.draw(), []);
  }
  assert.equal(local({ object: 'heavy' }).room.mass('B13-gem'), 11);
  assert.equal(local().room.mass('B13-gem'), 1);
});
