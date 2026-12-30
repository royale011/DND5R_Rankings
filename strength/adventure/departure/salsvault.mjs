// Partial application of XPHB in Frozen Sick S1. Do not convert alerts into kills or a failed adventure.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { chooseReading } from './salsvault_policy.mjs';
const base = resolve(process.argv[2]);
const load = (name) => import(pathToFileURL(resolve(base, name)));
const [{ openParty }, { Dice }, { AdventureSession }, { createCastingInventory }, info, { endTurn }] =
  await Promise.all(
    [
      ...['party_source', 'native', 'session_core', 'casting_inventory', 'information'].map(
        (x) => 'adventure/' + x + '.mjs'
      ),
      'runtime/standard/tier-adventure-days/trial/healing.mjs',
    ].map(load)
  );
const { cases, rules } = JSON.parse(readFileSync(0, 'utf8'));
const need = (v, msg) => {
  if (!v) throw Error(msg);
};
const spell = 'Comprehend Languages',
  id = 'wizard',
  ids = [id, 'reader', 'guard', 'rear'];
const turn = 6;
const sourceRef = 'project:salsvault-entry-v1';
const actualRef = (k) => '5etools-src/data/' + rules[k].path + '#' + rules[k].ptr;
const same = (ref, k) =>
  ref?.path === '5etools-src/data/' + rules[k].path &&
  ref?.pointer === rules[k].ptr &&
  ref?.sha256 === rules[k].document;
const plain = (duration, channel = 'main') => ({ channel, duration, payment: null });
const ok = () => ({ ok: true });
function run(c) {
  let session,
    cast = null,
    until = null,
    alert = null,
    readBy = null;
  const initial = c.ahead ? 'covered' : 'entry';
  const clock = () => session?.now ?? 0;
  const zone = (who) => session?.position(who)?.at ?? initial;
  const items = [{ id: 'book', kind: 'spellbook', holder: c.book ? id : 'guard', owner: id, sourceRef }];
  if (c.material)
    items.push({
      id: 'salt',
      kind: 'material',
      holder: id,
      componentText: 'a pinch of soot and salt',
      quantity: 1,
      sourceRef,
    });
  const inv = createCastingInventory({
    actors: ids.map((who) => ({ id: who, hands: 2, canSpeak: true, sourceRef })),
    items,
    clock,
    locate: zone,
    withinReach: ({ actorId, at }) => zone(actorId) === at,
    accepts: () => false,
  });
  const members = ids.map((n, i) => ({
    id: n,
    pick: [c.pick, 'Rogue:2:0:0:0:0', 'Fighter:2:0:0:0:0', 'Fighter:2:0:0:0:0'][i],
    inventory: inv.forActor(n),
    lastLongRestFinished: -16 * 3600,
  }));
  members[0].scribing = { bookId: 'book', workZone: 'covered', sourceRef };
  const party = openParty({
    members,
    clock,
    dice: new Dice(411),
    createInformationState: info.createInformationState,
    bindInformation: (state) => info.createInformationResolver({ state, adapters: { now: clock } }),
  });
  const [mage, reader] = party.actors,
    a = mage.actor;
  const basis = [...a.prepared].sort();
  need(JSON.stringify(basis) === JSON.stringify(c.expected) && a.p.level === 2, 'unexpected initial preparation');
  const before = a.slots[0],
    walkSeconds = turn * Math.ceil(c.feet / a.p.speed);
  const meta = {
    edition: party.edition,
    sourceRef,
    testRefs: ['tests/test_routine_preparation.py'],
    propose: () => [],
  };
  const readable = () => inv.forActor(id).readableBook(id, { resource: spell });
  function price(kind) {
    // The general ritual rule requires preparation. Ritual Adept instead requires
    // reading this actual spellbook when the spell is not prepared.
    const fromBook = kind === 'ritual' && !a.prepared.has(spell);
    if (fromBook && !readable()) return null;
    const g = mage.sourceInventory.find(
      (g) =>
        g.resource === spell &&
        g.basis === (fromBook ? 'wizard-ritual' : 'spellbook') &&
        g.families.includes(kind) &&
        same(g.printRef, spell)
    );
    if (!g) return null;
    const claim = { spell, grantId: g.grantId, route: kind, rank: 1 };
    const pos = mage.io
      .enumerate({ actorId: id, claim }, mage.io.snapshot())
      .find(
        ({ cost: v }) =>
          v.route === kind &&
          v.cast.components.verbal &&
          v.cast.components.somatic &&
          v.cast.components.materials.length === 1 &&
          v.duration === (kind === 'ritual' ? 606 : 6) &&
          v.slotRank === (kind === 'ritual' ? null : 1) &&
          v.cast.timing.requiresCastingConcentration === (kind === 'ritual')
      );
    return pos ? { claim, duration: pos.cost.duration } : null;
  }
  const edges = [
    ['entry', 'covered'],
    ['covered', 'entry'],
  ].map(([from, to]) => ({ id: from + '>' + to, from, to, feet: c.feet, sourceRef }));
  const walk = {
    ...meta,
    id: 'walk',
    precheck: (o, d) => {
      need(o.actorId === id && edges.some((e) => e.from === zone(id) && e.to === d.to), 'unavailable walk');
      return plain(walkSeconds, 'movement');
    },
    begin: ok,
    resolve: (e) => ({
      ok: true,
      effects: [
        {
          kind: 'transfer',
          mode: 'movement',
          from: zone(id),
          to: e.attempt.to,
          edgeId: zone(id) + '>' + e.attempt.to,
          ids: [id],
          loads: [{ id, units: 1 }],
          capacity: 1,
        },
      ],
    }),
  };
  const channel = {
    ...meta,
    id: 'translation',
    sourceRef: actualRef(spell),
    precheck: (o, d) => {
      need(
        cast &&
          o.actorId === id &&
          d.turn === cast.actions &&
          price(cast.kind) &&
          clock() === cast.start + turn * cast.actions,
        'invalid spell channel'
      );
      if (cast.actions) need(a.con === spell, 'lost concentration');
      if (cast.kind === 'slot')
        return { duration: turn, channel: 'main', payment: { timing: 'start', claim: cast.claim } };
      return {
        duration: turn,
        channel: 'main',
        payment: d.turn === 100 ? { timing: 'success', claim: cast.claim } : null,
      };
    },
    begin: (e) => ({ ok: true, apply: cast.actions === 0 }),
    resolve: () => ({ ok: cast.kind === 'slot' || a.con === spell, apply: true }),
    apply: (e) => {
      if (e.phase === 'begin') {
        if (cast.kind === 'ritual') a.con = spell;
        if (zone(id) === 'entry' && c.sentries)
          alert = { at: e.now, source: actualRef('s1'), reason: 'audible-verbal' };
      } else {
        cast.actions++;
        if (cast.actions * turn === cast.duration) {
          need(e.paid, 'no final payment');
          until = e.now + 3600;
          if (cast.kind === 'ritual') a.con = '';
        }
      }
    },
  };
  const inspect = {
    ...meta,
    id: 'read',
    sourceRef: actualRef('s1'),
    precheck: ({ actorId: who }) => {
      need(
        zone(who) === 'entry' && !alert && c.visible && (who === 'reader' || c.touch),
        'no uninterrupted reading'
      );
      if (who === 'reader') {
        need(c.reader && reader.actor.hp > 0, 'unknown language');
        return plain(c.studySeconds);
      }
      need(who === id && until !== null && clock() + 60 <= until, 'missing translation');
      return plain(60);
    },
    begin: ok,
    resolve: () => ({ ok: true, apply: true }),
    apply: (e) => {
      readBy = e.actorId;
    },
  };
  session = new AdventureSession({
    actors: party.actors.map((m) => ({
      id: m.id,
      io: m.io,
      identity: m.identity,
      zone: m.id === id ? initial : 'entry',
    })),
    sourceSnapshot: party.sourceSnapshot,
    zones: ['covered', 'entry'].map((n) => ({ id: n, sourceRef })),
    edges,
    knowledgeView: () => [],
    geometry: { sense: ({ actorId }) => ({ at: zone(actorId) }) },
    adapters: [walk, channel, inspect],
  });
  inv.bindSession(session);
  const receipt = [];
  function act(who, d) {
    const [q] = session.quotes(who, d);
    need(q, 'illegal action: ' + d.adapterId);
    const step = session.start(q);
    session.advanceTo(clock() + q.duration);
    const done = session.trace(5).find((e) => e.actionId === step && e.type === 'completion');
    need(done, 'incomplete action');
    if (d.adapterId !== 'translation') receipt.push([d.adapterId, who, clock()]);
  }
  const initialOffers = { canCast: !!price('slot'), canRitual: !!price('ritual') };
  const decide = () =>
    chooseReading({
      ...initialOffers,
      wantsText: c.requested,
      quiet: c.quiet,
      canReturn: c.retreat,
      visible: c.ahead ? null : c.visible,
      touch: c.ahead ? null : c.touch,
      frontLoaded: c.ahead,
      walk: walkSeconds,
      reader: c.reader,
      studySeconds: c.studySeconds,
      remaining: c.budget,
    });
  const method = decide();
  if (method === 'reader') act('reader', { adapterId: 'read' });
  if (method === 'slot' || method === 'ritual') {
    if (!c.ahead && c.quiet) act(id, { adapterId: 'walk', to: 'covered' });
    cast = { kind: method, start: clock(), actions: 0, ...price(method) };
    for (let i = 0; i < cast.duration / turn; i++) {
      a.round();
      try {
        act(id, { adapterId: 'translation', turn: i });
      } finally {
        endTurn(a);
      }
      // Stop where a new contact decision is necessary. Do not credit future
      // text, a completed ritual or infer that the armor definitely got there.
      if (alert) break;
    }
    if (!alert) {
      need(until !== null, 'missing effect');
      if (zone(id) === 'covered') act(id, { adapterId: 'walk', to: 'entry' });
      if (c.visible && c.touch) act(id, { adapterId: 'read' });
    }
  }
  const payments = session.audit().filter((x) => x.type === 'payment' && x.accepted);
  need(payments.length === Number(until !== null), 'duplicate or premature payment');
  need(before - a.slots[0] === Number(method === 'slot'), 'unpaid slot');
  need(session.assessment().scorable, 'execution gap');
  need(JSON.stringify(basis) === JSON.stringify([...a.prepared].sort()), 'retroactive change');
  return {
    name: c.name,
    method,
    initialOffers,
    cast,
    until,
    alert,
    readBy,
    receipt,
    elapsed: clock(),
    slots: [before, a.slots[0]],
    payments: payments.map((x) => ({ route: x.payment.cost.route, slot: x.payment.cost.slotRank, at: x.at })),
    concentration: a.con || null,
    paymentDigest: mage.selection,
    rankEligible: false,
  };
}
console.log(JSON.stringify(cases.map(run)));
