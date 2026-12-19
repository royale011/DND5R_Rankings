// Controlled exercise, not a module encounter. Observation does not prove delivery.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';
const base = resolve(process.argv[2]);
const [{ openParty }, { Dice }, { AdventureSession }, { createCastingInventory }, info, { endTurn }] =
  await Promise.all(
    [
      ...['party_source', 'native', 'session_core', 'casting_inventory', 'information'].map(
        (n) => 'adventure/' + n + '.mjs'
      ),
      'runtime/standard/tier-adventure-days/trial/healing.mjs',
    ].map((n) => import(pathToFileURL(resolve(base, n))))
  );
const { pick, expected, drop, material, rules } = JSON.parse(readFileSync(0, 'utf8'));
const spell = 'Clairvoyance',
  id = 'wizard',
  sourceRef = 'project:glass-eye-v1',
  turn = 6;
function run(c) {
  let s;
  const clock = () => s?.now ?? 0;
  const ids = [id, 'carrier'],
    items = [{ id: 'book', kind: 'spellbook', holder: c.book ? id : 'carrier', owner: id, sourceRef }];
  if (c.eye)
    items.push({
      id: 'glass-eye',
      holder: id,
      quantity: 1,
      kind: 'material',
      componentText: material.text,
      valueCp: c.eye,
      sourceRef,
    });
  const inv = createCastingInventory({
    actors: ids.map((id) => ({ id, hands: 2, canSpeak: true, sourceRef })),
    items,
    clock,
    locate: () => 'camp',
    withinReach: () => true,
    accepts: () => false,
  });
  const members = ids.map((x, i) => ({
    id: x,
    pick: i ? 'Rogue:5:0:0:0:0' : pick,
    inventory: inv.forActor(x),
    lastLongRestFinished: -16 * 3600,
  }));
  members[0].scribing = { bookId: 'book', workZone: 'camp', sourceRef };
  const party = openParty({
    members,
    clock,
    dice: new Dice(47),
    createInformationState: info.createInformationState,
    bindInformation: (state) => info.createInformationResolver({ state, adapters: { now: clock } }),
  });
  const mage = party.actors[0],
    a = mage.actor;
  assert.deepEqual([...a.prepared].sort(), expected);
  const before = a.slots.slice();
  let actions = 0,
    activeUntil = null,
    claim = null,
    disclosed = null,
    observed = null;
  const basic = {
    sourceRef,
    edition: party.edition,
    testRefs: ['tests/test_routine_preparation.py'],
    propose: () => [],
  };
  function price() {
    const g = mage.sourceInventory.find(
      (g) =>
        g.resource === spell &&
        g.basis === 'spellbook' &&
        g.families.includes('slot') &&
        g.printRef.pointer === rules[spell].ptr &&
        g.printRef.sha256 === rules[spell].document
    );
    assert.ok(g);
    const p = { grantId: g.grantId, rank: 3, spell, route: 'slot' };
    const valid = mage.io
      .enumerate({ actorId: id, claim: p }, mage.io.snapshot())
      .some(
        ({ cost: v }) =>
          v.slotRank === 3 &&
          v.duration === 600 &&
          v.cast.timing.requiresCastingConcentration &&
          v.cast.components.materials.some((m) => m.minCp === 10000 && !m.consumed)
      );
    return valid ? p : null;
  }
  const cast = {
    ...basic,
    id: 'observe-site',
    precheck: (o, d) => {
      assert.ok(o.actorId === id && claim && price() && d.index === actions && clock() === 3600 + actions * turn);
      assert.ok(!actions || a.con === spell);
      return { duration: turn, channel: 'main', payment: actions === 99 ? { timing: 'success', claim } : null };
    },
    begin: () => ({ ok: true, apply: actions === 0 }),
    resolve: () => ({ ok: a.con === spell && !!price(), apply: true }),
    apply: (e) => {
      if (e.phase === 'begin') {
        a.con = spell;
        return;
      }
      if (++actions === 100) {
        assert.ok(e.paid);
        activeUntil = clock() + 600;
        // The sensor is fixed. It has no facts about an unseen manifest.
        if (c.flagVisible) observed = 'visible flag';
      }
    },
  };
  const report = {
    ...basic,
    id: 'received',
    world: () => ({ ok: true, apply: true }),
    apply: () => {
      disclosed = {
        at: clock(),
        distance: c.feet,
        identified: c.identifiable,
        observeBefore: c.limit,
        visualRequest: c.visualRequest,
      };
    },
  };
  s = new AdventureSession({
    actors: party.actors.map((m) => ({ id: m.id, io: m.io, identity: m.identity, zone: 'camp' })),
    sourceSnapshot: party.sourceSnapshot,
    zones: [{ id: 'camp', sourceRef }],
    knowledgeView: () => (disclosed ? [disclosed] : []),
    geometry: { sense: () => ({ zone: 'camp' }) },
    adapters: [cast, report],
  });
  inv.bindSession(s);
  if (c.notice !== null) s.schedule({ adapterId: 'received', at: c.notice, sourceRef });
  assert.equal(price(), null);
  party.rests.begin(id, 'short');
  s.advanceTo(3600);
  const token = party.rests.apply(party.rests.finish(id).recovery).event;
  const prior = [...mage.access().ordinaryPrepared];
  const decision = {
    observation: disclosed,
    book: inv.forActor(id).readableBook(id, { resource: spell }),
    glass: c.eye >= material.cost,
    readyAt: clock(),
  };
  const take = chooseSurvey(decision);
  if (take) {
    assert.ok(prior.includes(drop) && !prior.includes(spell));
    mage.prepare(
      token,
      prior.map((n) => (n === drop ? spell : n))
    );
    // An accepted rest ticket cannot be used a second time.
    assert.throws(() => mage.prepare(token, prior));
    claim = price();
    assert.ok(claim);
    for (let i = 0; i < 100; i++) {
      a.round();
      try {
        const [q] = s.quotes(id, { adapterId: cast.id, index: i });
        assert.ok(q);
        s.start(q);
        s.advanceTo(clock() + turn);
      } finally {
        endTurn(a);
      }
    }
  } else if (c.notice > 3600) s.advanceTo(c.notice);
  assert.equal(s.assessment().scorable, true);
  const fees = s.audit().filter((e) => e.type === 'payment' && e.accepted);
  assert.equal(fees.length, Number(take));
  assert.ok(before.every((v, i) => a.slots[i] === v - Number(take && i === 2)));
  if (c.eye) assert.equal(inv.inspect('glass-eye').quantity, 1);
  if (!take) assert.deepEqual([...a.prepared].sort(), expected);
  return {
    condition: c,
    decision,
    take,
    ready: activeUntil !== null,
    activeUntil,
    observed,
    actions,
    elapsed: clock(),
    slots: [before[2], a.slots[2]],
    final: [...a.prepared].sort(),
    rankEligible: false,
  };
}
function chooseSurvey({ observation: x, book, glass, readyAt }) {
  return !!(
    x &&
    x.visualRequest &&
    x.identified &&
    x.distance <= 5280 &&
    x.distance > 0 &&
    x.observeBefore >= readyAt + 600 &&
    book &&
    glass
  );
}
const conditions = Object.entries({
  ordinary: {},
  hidden: { flagVisible: false },
  late: { notice: 3601 },
  unavailable: { eye: 0 },
  cheap: { eye: 9999 },
  missingBook: { book: false },
  noReport: { notice: null },
  tooLate: { limit: 4199 },
  outOfRange: { feet: 5281 },
  unknownSite: { identifiable: false },
  noRequest: { visualRequest: false },
}).map(([key, z]) => ({
  key,
  eye: 10000,
  book: true,
  notice: 3599,
  feet: 5280,
  identifiable: true,
  visualRequest: true,
  flagVisible: true,
  limit: 4200,
  ...z,
}));
const rows = conditions.map(run);
assert.deepEqual(rows, conditions.slice().reverse().map(run).reverse());
console.log(JSON.stringify(rows));
