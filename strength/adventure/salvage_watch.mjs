// Bind only the special ship attack and the level-four seats. The scenario
// starts at the upper-deck relay. No spellbook retrofit or guessed box size.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { companionSkills } from './companion_skills.mjs';
const { picks, hash } = JSON.parse(readFileSync(0, 'utf8'));
const load = (key) => import(pathToFileURL(resolve(process.argv[2], key)));
const [
  { openParty },
  { Dice },
  { AdventureSession },
  { createCastingInventory },
  info,
  { endTurn },
  { commoner },
] = await Promise.all(
  [
    ...['party_source', 'native', 'session_core', 'casting_inventory', 'information'].map(
      (n) => 'adventure/' + n + '.mjs'
    ),
    ...['healing', 'actors'].map((n) => 'runtime/standard/tier-adventure-days/trial/' + n + '.mjs'),
  ].map(load)
);
const keys = [
  'Athletics',
  'Stealth',
  'Tools',
  'Investigation',
  'Arcana',
  'Perception',
  'Survival',
  'Insight',
  'Persuasion',
  'Deception',
  'Intimidation',
  'Nature',
  'Medicine',
];
function associate(role) {
  const src = commoner(
    {
      level: 4,
      pb: 2,
      mod: Object.fromEntries(keys.map((k) => [k, 0])),
      skills: keys.map(() => 0),
      speed: 30,
      skillTraits: [],
    },
    role
  );
  const a = companionSkills(src);
  return {
    role,
    hp: a.hp,
    dex: a.stat[1],
    ath: a.mod.Athletics,
    trained: a.trained.has('Athletics'),
    speed: a.speed,
  };
}
const spell = 'Scorching Ray',
  id = 'support',
  zone = 'starboard',
  sourceRef = 'project:salvage-conditional-printed-attack';
function trial(pick, blocked) {
  let session = null,
    elapsed = 0;
  const clock = () => session?.now ?? 0;
  const inventory = createCastingInventory({
    clock,
    locate: () => zone,
    withinReach: () => true,
    accepts: () => false,
    actors: [{ id, hands: 2, canSpeak: true, sourceRef }],
    items: blocked ? [{ id: 'gear', kind: 'plain', hands: 2, holder: id, held: true, sourceRef }] : [],
  });
  const party = openParty({
    clock,
    dice: new Dice(308),
    members: [{ id, pick, inventory: inventory.forActor(id), lastLongRestFinished: -16 * 3600 }],
    createInformationState: info.createInformationState,
    bindInformation: (state) => info.createInformationResolver({ state, adapters: { now: clock } }),
  });
  const m = party.actors[0],
    a = m.actor;
  const gs = m.sourceInventory.filter(
    (g) =>
      g.resource === spell &&
      g.families?.includes('slot') &&
      g.printRef?.sha256 === hash &&
      g.printRef?.pointer === '/spell/295'
  );
  assert.ok(gs.length && a.prepared.has(spell));
  function price() {
    for (const g of gs) {
      const claim = { grantId: g.grantId, spell, route: 'slot', rank: 2 };
      const q = m.io.enumerate({ actorId: id, claim }, m.io.snapshot());
      if (
        q.some(
          (x) =>
            x.cost.slotRank === 2 &&
            x.cost.route === 'slot' &&
            x.cost.duration === 6 &&
            x.cost.cast.components.somatic
        )
      )
        return claim;
    }
    return null;
  }
  const cast = {
    id: 'cover',
    sourceRef,
    edition: party.edition,
    testRefs: ['tests/test_salvage_watch.py'],
    propose: () => [],
    precheck: () => {
      const claim = price();
      assert.ok(claim);
      return { channel: 'main', duration: 6, payment: { timing: 'start', claim } };
    },
    begin: () => ({ ok: true }),
    resolve: () => ({ ok: true, apply: true }),
    apply: (ctx) => {
      assert.ok(ctx.paid);
      elapsed++;
    },
  };
  session = new AdventureSession({
    actors: [{ id, zone, identity: m.identity, io: m.io }],
    zones: [{ id: zone, sourceRef }],
    sourceSnapshot: party.sourceSnapshot,
    geometry: { sense: () => ({ visible: true }) },
    knowledgeView: () => [],
    adapters: [cast],
  });
  inventory.bindSession(session);
  const slots = a.slots[1],
    left = a.slots[0];
  for (let i = 0; i <= slots; i++) {
    a.round();
    try {
      const can = price();
      assert.equal(!!can, !blocked && i < slots);
      if (!can) break;
      const [q] = session.quotes(id, { adapterId: 'cover' });
      assert.ok(q);
      session.start(q);
      session.advanceTo(clock() + q.duration);
      assert.equal(a.slots[1], slots - i - 1);
    } finally {
      endTurn(a);
    }
  }
  assert.equal(a.slots[0], left);
  assert.ok(session.assessment().scorable);
  assert.equal(session.audit().filter((e) => e.type === 'payment' && e.accepted).length, elapsed);
  return { pick, blocked, hp: a.p.hp, dex: a.p.save[1], slots, paid: elapsed, remaining: a.slots[1] };
}
console.log(
  JSON.stringify({
    carriers: ['Guard', 'Guide'].map(associate),
    trials: picks.flatMap((k) => [trial(k, false), trial(k, true)]),
  })
);
