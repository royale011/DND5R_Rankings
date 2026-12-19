// S10 local cost probe. A successful read yields the plan, not the cure or a verbal language.
// One actor at a time; party comparison and conditional checks are kept in frozen_note.py.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
const load = (path) => import(pathToFileURL(resolve(process.argv[2], path)));
const [{ openParty }, { Dice }, { AdventureSession }, { createCastingInventory }, info, { endTurn }] =
  await Promise.all(
    [
      ...['party_source', 'native', 'session_core', 'casting_inventory', 'information'].map(
        (n) => 'adventure/' + n + '.mjs'
      ),
      'runtime/standard/tier-adventure-days/trial/healing.mjs',
    ].map(load)
  );
const { picks, rules } = JSON.parse(readFileSync(0, 'utf8'));
const spell = 'Comprehend Languages',
  id = 'reader',
  sourceRef = 'project:inspected-and-held-one-page';
const same = (ref, k) =>
  ref?.path === '5etools-src/data/' + rules[k].path &&
  ref.pointer === rules[k].ptr &&
  ref.sha256 === rules[k].document;
function run(pick, route, book, material) {
  let session = null,
    completed = null,
    steps = 0,
    studied = false;
  const clock = () => session?.now ?? 0;
  const wizard = pick.startsWith('Wizard:');
  const items = material
    ? [
        {
          id: 'pinch',
          holder: id,
          kind: 'material',
          componentText: 'a pinch of soot and salt',
          quantity: 1,
          sourceRef,
        },
      ]
    : [];
  if (wizard && book) items.push({ id: 'book', owner: id, kind: 'spellbook', holder: id, sourceRef });
  const inv = createCastingInventory({
    clock,
    locate: () => 'desk',
    withinReach: () => true,
    accepts: () => false,
    actors: [{ id, hands: 2, canSpeak: true, sourceRef }],
    items,
  });
  const member = { id, pick, inventory: inv.forActor(id), lastLongRestFinished: -16 * 3600 };
  if (wizard && book) member.scribing = { bookId: 'book', workZone: 'desk', sourceRef };
  const party = openParty({
    members: [member],
    clock,
    dice: new Dice(42),
    createInformationState: info.createInformationState,
    bindInformation: (state) => info.createInformationResolver({ state, adapters: { now: clock } }),
  });
  const actor = party.actors[0],
    a = actor.actor;
  const prepared = a.prepared.has(spell),
    needsBook = route === 'ritual' && !prepared;
  const before = a.slots[0],
    count = route === 'slot' ? 1 : 101;
  const rows = actor.sourceInventory.filter(
    (g) => g.resource === spell && g.families?.includes(route) && same(g.printRef, spell)
  );
  function offer() {
    for (const g of rows) {
      if (
        needsBook &&
        (g.basis !== 'wizard-ritual' || !book || !inv.forActor(id).readableBook(id, { resource: spell }))
      )
        continue;
      const claim = { grantId: g.grantId, rank: 1, route, spell };
      const q = actor.io
        .enumerate({ actorId: id, claim }, actor.io.snapshot())
        .find(
          ({ cost: c }) =>
            c.route === route &&
            c.duration === 6 * count &&
            c.slotRank === (count === 1 ? 1 : null) &&
            c.cast.components.materials.length === 1 &&
            c.cast.timing.requiresCastingConcentration === count > 1
        );
      if (q) return { claim, basis: g.basis };
    }
  }
  const m = { edition: party.edition, sourceRef, testRefs: ['tests/test_day_bank.py'], propose: () => [] };
  const channel = {
    ...m,
    id: 'cast',
    precheck: ({ actorId }, d) => {
      assert.equal(actorId, id);
      assert.equal(d.i, steps);
      assert.equal(clock(), steps * 6);
      if (steps) assert.equal(a.con, spell);
      const x = offer();
      assert.ok(x);
      return {
        channel: 'main',
        duration: 6,
        payment: steps === count - 1 ? { timing: count === 1 ? 'start' : 'success', claim: x.claim } : null,
      };
    },
    begin: () => ({ ok: true, apply: steps === 0 && count > 1 }),
    resolve: () => ({ ok: count === 1 || a.con === spell, apply: true }),
    apply: (e) => {
      if (e.phase === 'begin') {
        a.con = spell;
        return;
      }
      if (++steps === count) {
        assert.ok(e.paid);
        completed = clock();
        if (count > 1) a.con = '';
      }
    },
  };
  const read = {
    ...m,
    id: 'read',
    sourceRef: '5etools-src/data/' + rules.desk.path + '#' + rules.desk.ptr,
    precheck: ({ actorId }) => {
      assert.equal(actorId, id);
      assert.ok(completed !== null && clock() + 60 <= completed + 3600);
      return { channel: 'exclusive', duration: 60, payment: null };
    },
    begin: () => ({ ok: true }),
    resolve: () => ({ ok: true, apply: true }),
    apply: () => {
      studied = true;
    },
  };
  session = new AdventureSession({
    actors: [{ id, zone: 'desk', identity: actor.identity, io: actor.io }],
    zones: [{ id: 'desk', sourceRef }],
    sourceSnapshot: party.sourceSnapshot,
    geometry: { sense: () => ({ visible: true, touch: true }) },
    knowledgeView: () => [],
    adapters: [channel, read],
  });
  inv.bindSession(session);
  const price = offer();
  function doAction(action) {
    const [q] = session.quotes(id, action);
    assert.ok(q);
    session.start(q);
    session.advanceTo(clock() + q.duration);
  }
  if (price) {
    for (let i = 0; i < count; i++) {
      a.round();
      try {
        doAction({ adapterId: 'cast', i });
      } finally {
        endTurn(a);
      }
    }
    doAction({ adapterId: 'read' });
  }
  const payments = session.audit().filter((e) => e.type === 'payment' && e.accepted);
  assert.equal(payments.length, Number(studied));
  assert.ok(session.assessment().scorable);
  assert.equal(before - a.slots[0], Number(studied && count === 1));
  return {
    pick,
    book,
    material,
    prepared,
    route,
    steps,
    read: studied,
    basis: price?.basis ?? null,
    elapsed: clock(),
    slots: before - a.slots[0],
    actor: actor.selection,
  };
}
const out = [];
for (const pick of picks)
  for (const route of ['slot', 'ritual'])
    for (const material of [true, false])
      for (const book of pick.startsWith('Wizard:') ? [true, false] : [false])
        out.push(run(pick, route, book, material));
console.log(JSON.stringify(out));
