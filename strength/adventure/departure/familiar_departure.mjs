// One real preparation cost; having the spell is not proof a pet can scout.
// Uses the same opening party API as the S1 comparison. Effects stop at arrival.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const root = resolve(process.argv[2]);
const [{ openParty }, { Dice }, { AdventureSession }, { createCastingInventory }, info, { endTurn }] =
  await Promise.all(
    [
      ...['party_source', 'native', 'session_core', 'casting_inventory', 'information'].map(
        (n) => 'adventure/' + n + '.mjs'
      ),
      'runtime/standard/tier-adventure-days/trial/healing.mjs',
    ].map((n) => import(pathToFileURL(resolve(root, n))))
  );
const { pick, rules, expected } = JSON.parse(readFileSync(0, 'utf8'));
const spell = 'Find Familiar',
  id = 'wizard',
  sourceRef = 'project:verified-camp-v1';
const need = (ok, m) => {
  if (!ok) throw Error(m);
};
const prepared = expected.includes(spell);
const controls = [
  ['short', 3599, 1000, true],
  ['hour', 3600, 1000, true],
  ['before-ritual', 4199, 1000, true],
  ['ritual', 4200, 1000, true],
  ['bad-value', 4200, 999, true],
  ['book-left', 4200, 1000, false],
  ['disrupted', 4200, 1000, true],
  ['already-serves', 0, 0, true],
  ['lost', 0, 0, true],
];
function run([key, lead, value, book]) {
  const items = [{ id: 'book', kind: 'spellbook', owner: id, holder: book ? id : 'carrier', sourceRef }];
  if (value)
    items.push({
      id: 'incense',
      holder: id,
      kind: 'material',
      valueCp: value,
      quantity: 1,
      sourceRef,
      componentText: 'burning incense worth 10+ GP, which the spell consumes',
    });
  let session,
    offer,
    turns = 0,
    stopped = null,
    pet = key === 'already-serves',
    started = false;
  const clock = () => session?.now ?? 0;
  const ids = [id, 'carrier'];
  const inv = createCastingInventory({
    actors: ids.map((x) => ({ id: x, hands: 2, canSpeak: true, sourceRef })),
    items,
    clock,
    locate: () => 'camp',
    withinReach: () => true,
    accepts: () => false,
  });
  const members = ids.map((x, i) => ({
    id: x,
    pick: i ? 'Rogue:2:0:0:0:0' : pick,
    inventory: inv.forActor(x),
    lastLongRestFinished: -16 * 3600,
  }));
  members[0].scribing = { bookId: 'book', workZone: 'camp', sourceRef };
  const party = openParty({
    members,
    clock,
    dice: new Dice(73),
    createInformationState: info.createInformationState,
    bindInformation: (state) => info.createInformationResolver({ state, adapters: { now: clock } }),
  });
  const mage = party.actors[0],
    a = mage.actor;
  need(JSON.stringify([...a.prepared].sort()) === JSON.stringify(expected), 'altered manuscript');
  function price(route) {
    if (route === 'ritual' && !prepared && !inv.forActor(id).readableBook(id, { resource: spell })) return;
    const g = mage.sourceInventory.find(
      (x) =>
        x.resource === spell &&
        x.families.includes(route) &&
        x.basis === (route === 'slot' || prepared ? 'spellbook' : 'wizard-ritual') &&
        x.printRef.sha256 === rules[spell].document &&
        x.printRef.pointer === rules[spell].ptr
    );
    if (!g) return;
    const claim = { spell, route, grantId: g.grantId, rank: 1 };
    const q = mage.io
      .enumerate({ actorId: id, claim }, mage.io.snapshot())
      .find(
        ({ cost: c }) =>
          c.route === route &&
          c.duration === (route === 'slot' ? 3600 : 4200) &&
          c.slotRank === (route === 'slot' ? 1 : null) &&
          c.cast.timing.requiresCastingConcentration &&
          c.cast.components.materials.some((m) => m.consumed && m.minCp === 1000)
      );
    if (q) return { claim, duration: q.cost.duration };
  }
  const meta = {
    edition: party.edition,
    testRefs: ['tests/test_routine_preparation.py'],
    sourceRef,
    propose: () => [],
  };
  const channel = {
    ...meta,
    id: 'conjure',
    precheck: ({ actorId }, d) => {
      need(
        actorId === id &&
          !pet &&
          offer &&
          turns === d.i &&
          clock() === turns * 6 &&
          (!turns || a.con === spell) &&
          price(offer.claim.route),
        'invalid casting state'
      );
      return {
        duration: 6,
        channel: 'main',
        onInterrupt: true,
        payment: (turns + 1) * 6 === offer.duration ? { timing: 'success', claim: offer.claim } : null,
      };
    },
    begin: () => ({ ok: true, apply: !turns }),
    resolve: () => ({ ok: a.con === spell && !!price(offer.claim.route), apply: true }),
    interrupt: () => ({ ok: true, apply: true }),
    apply: (e) => {
      if (e.phase === 'begin') {
        started = true;
        a.con = spell;
        return;
      }
      if (e.phase === 'interrupt') {
        a.con = '';
        stopped = e.now;
        return;
      }
      turns++;
      if (turns * 6 === offer.duration) {
        need(e.paid && !pet, 'summoning without payment or duplicate pet');
        pet = true;
        a.con = '';
      }
    },
  };
  const alarm = {
    ...meta,
    id: 'unexpected',
    world: () => ({
      ok: true,
      apply: true,
      interruptActors: [id],
      reason: 'caster elects to stop when interrupted',
    }),
    apply: () => {},
  };
  session = new AdventureSession({
    actors: party.actors.map((m) => ({ id: m.id, io: m.io, identity: m.identity, zone: 'camp' })),
    sourceSnapshot: party.sourceSnapshot,
    zones: [{ id: 'camp', sourceRef }],
    knowledgeView: () => [],
    geometry: { sense: () => ({ at: 'camp' }) },
    adapters: [channel, alarm],
  });
  inv.bindSession(session);
  const before = a.slots[0],
    ritual = price('ritual'),
    slot = price('slot');
  // Known time before departure; a later interruption is not supplied to this decision.
  offer = [ritual, slot].find((x) => x && x.duration <= lead);
  if (key === 'disrupted') session.schedule({ adapterId: 'unexpected', at: 4197, sourceRef });
  if (offer && !pet) {
    for (let i = 0; i < offer.duration / 6; i++) {
      a.round();
      try {
        const [q] = session.quotes(id, { adapterId: 'conjure', i });
        need(q, 'no action');
        session.start(q);
        session.advanceTo(clock() + 6);
      } finally {
        endTurn(a);
      }
      if (stopped !== null) break;
    }
  }
  const paid = session.audit().filter((e) => e.type === 'payment' && e.accepted);
  const left = value ? inv.inspect('incense').quantity : 0;
  need(paid.length === Number(pet && started) && session.assessment().scorable && !a.con, 'partial payment');
  need(
    left === Number(!!value) - paid.length && (!paid.length || (!price('ritual') && !price('slot'))),
    'duplicate incense'
  );
  need(before - a.slots[0] === Number(!!paid.length && offer.claim.route === 'slot'), 'wrong slot');
  return {
    key,
    prepared,
    pet,
    lead,
    value,
    book,
    offered: [!!slot, !!ritual],
    turns,
    elapsed: clock(),
    stopped,
    route: offer?.claim.route ?? null,
    slots: [before, a.slots[0]],
    consumed: paid.length,
    remaining: left,
  };
}
console.log(JSON.stringify(controls.map(run)));
