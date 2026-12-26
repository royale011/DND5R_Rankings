// Verify spell payment on a rest-qualified travel day.
// One berry per traveler at the same time of day. Surplus berries never carry.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const load = (name) => import(pathToFileURL(resolve(process.argv[2], name)));
const [{ openParty }, { Dice }, { AdventureSession }, { createCastingInventory }, info, { endTurn }] =
  await Promise.all(
    [
      ...['party_source', 'native', 'session_core', 'casting_inventory', 'information'].map(
        (n) => 'adventure/' + n + '.mjs'
      ),
      'runtime/standard/tier-adventure-days/trial/healing.mjs',
    ].map(load)
  );
const { picks, hash } = JSON.parse(readFileSync(0, 'utf8'));
const id = 'provider',
  sourceRef = 'project:four-travelers-at-camp',
  spell = 'Goodberry';
const day = 86400;
function travel(pick, material, rest, days, staff = false, held = true) {
  let session = null,
    served = 0;
  const clock = () => session?.now ?? 0;
  const inventory = createCastingInventory({
    clock,
    locate: () => 'camp',
    withinReach: () => true,
    accepts: () => false,
    actors: [{ id, hands: 2, canSpeak: true, sourceRef }],
    items: staff
      ? [
          {
            id: 'issued-staff',
            kind: 'plain',
            holder: id,
            held,
            sourceRef: 'XPHB:druid/startingEquipment/A',
          },
          {
            id: 'shield',
            kind: 'plain',
            holder: id,
            held: true,
            sourceRef: 'XPHB:druid/startingEquipment/A',
          },
        ]
      : material
        ? [
            {
              id: 'sprig',
              holder: id,
              kind: 'material',
              componentText: 'a sprig of mistletoe',
              quantity: 1,
              sourceRef,
            },
          ]
        : [],
  });
  const party = openParty({
    clock,
    dice: new Dice(42),
    members: [{ id, pick, inventory: inventory.forActor(id), lastLongRestFinished: -16 * 3600 }],
    createInformationState: info.createInformationState,
    bindInformation: (state) => info.createInformationResolver({ state, adapters: { now: clock } }),
  });
  const person = party.actors[0],
    a = person.actor;
  const abilities = person.sourceInventory.filter(
    (g) =>
      g.resource === spell &&
      g.families?.includes('slot') &&
      g.printRef.path === '5etools-src/data/spells/spells-xphb.json' &&
      g.printRef.pointer === '/spell/164' &&
      g.printRef.sha256 === hash
  );
  assert.ok(abilities.length && a.prepared.has(spell));
  function cost(route) {
    for (const g of abilities) {
      const claim = { grantId: g.grantId, rank: 1, route, spell };
      const q = person.io.enumerate({ actorId: id, claim }, person.io.snapshot());
      if (route === 'ritual') assert.equal(q.length, 0);
      else if (
        q.some(
          (u) =>
            u.cost.slotRank === 1 &&
            u.cost.route === 'slot' &&
            u.cost.duration === 6 &&
            u.cost.cast.components.materials.length === 1
        )
      )
        return claim;
    }
    return null;
  }
  const spellAction = {
    id: 'cast',
    edition: party.edition,
    sourceRef,
    testRefs: ['tests/test_frozen_journey.py'],
    propose: () => [],
    precheck: ({ actorId }) => {
      assert.equal(actorId, id);
      const claim = cost('slot');
      assert.ok(claim);
      return { channel: 'main', duration: 6, payment: { timing: 'start', claim } };
    },
    begin: () => ({ ok: true }),
    resolve: () => ({ ok: true, apply: true }),
    apply: (e) => {
      assert.ok(e.paid);
      served++;
    },
  };
  session = new AdventureSession({
    actors: [{ id, zone: 'camp', identity: person.identity, io: person.io }],
    zones: [{ id: 'camp', sourceRef }],
    sourceSnapshot: party.sourceSnapshot,
    geometry: { sense: () => ({ visible: true }) },
    knowledgeView: () => [],
    adapters: [spellAction],
  });
  inventory.bindSession(session);
  const first = a.slots[0],
    receipts = [];
  for (let i = 0; i < days; i++) {
    if (i) {
      session.advanceTo((i - 1) * day + 16 * 3600);
      if (rest) party.rests.begin(id, 'long');
      session.advanceTo(i * day);
      if (rest) {
        const done = party.rests.finish(id);
        assert.equal(done.status, 'finished');
        assert.equal(party.rests.apply(done.recovery).status, 'applied');
      }
    }
    const before = a.slots[0];
    if (rest) assert.equal(before, first);
    a.round();
    try {
      cost('ritual');
      const payment = cost('slot');
      assert.equal(!!payment, (material || (staff && held && pick.startsWith('Druid:'))) && before > 0);
      if (payment) {
        const [quote] = session.quotes(id, { adapterId: 'cast' });
        assert.ok(quote);
        session.start(quote);
        session.advanceTo(clock() + quote.duration);
        assert.equal(a.slots[0], before - 1);
        receipts.push([clock(), before, a.slots[0], clock() + day]);
      }
    } finally {
      endTurn(a);
    }
  }
  assert.equal(session.audit().filter((e) => e.type === 'payment' && e.accepted).length, served);
  assert.ok(session.assessment().scorable);
  return {
    pick,
    prepared: a.prepared.has(spell),
    material,
    staff,
    held,
    rest,
    days,
    startingSlots: first,
    served,
    receipts,
  };
}
console.log(
  JSON.stringify(
    picks.flatMap((pick) => [
      travel(pick, true, true, 8),
      travel(pick, false, false, 1),
      travel(pick, true, false, 4),
      travel(pick, false, false, 1, true, false),
      ...(pick.startsWith('Druid:')
        ? [travel(pick, false, true, 8, true), travel(pick, false, false, 4, true)]
        : []),
    ])
  )
);
