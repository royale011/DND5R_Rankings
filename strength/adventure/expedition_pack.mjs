// The three questions are separate: what left town, what is still carried,
// and what can be bought or retrieved AFTER an observed problem.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { binding } from './mountain_turns.mjs';
import { HOUR } from './stone_clock.mjs';
import { source } from './stone_party.mjs';
const { catalog, policies } = JSON.parse(readFileSync(new URL('./expedition_stock.json', import.meta.url)));
const price = (k) => catalog.prices[k];
export const rule = (k) => '5etools-src/data/' + catalog.sources[k][0] + '#' + catalog.sources[k][1];
export const roadZones = ['road1', 'road2', 'town'];
const route = ['forest', ...roadZones];
export const roadEdges = route.slice(1).flatMap((b, i) =>
  [
    [route[i], b],
    [b, route[i]],
  ].map(([from, to]) => ({
    id: from + '>' + to,
    from,
    to,
    feet: 52800,
    sourceRef: source('town'),
  })),
);
const med = "Healer's Kit";
const depot = 'forest';

// The first combat is held fixed: no new items in hand at the gate.
// Everything checked out here must also fit its owner on the way from town.
export function provision({ env, opts, io }) {
  const { ids, entities, session, gear } = env;
  const plan = structuredClone(policies[opts.policy]);
  assert.ok(plan?.provisioned && plan.refill && plan.days === 8);
  const { initial } = plan;
  const issuer = plan.initial.cash;
  let cash = issuer - plan.spent;
  const counted = { ...initial.contents };
  for (const row of plan.journal) {
    if (row.paid) {
      assert.equal(row.cp, row.count * price(row.item).cp);
      cash -= row.cp;
      counted[row.item] += row.count;
    }
    assert.ok(row.balance === cash && cash >= 0);
  }
  assert.deepEqual(counted, plan.stock);
  assert.equal(cash, plan.cash);
  // Aggregate daily food and water are kept separate from individually
  // transferable gear. Water needs a verified refill for every travel day.
  let food = counted.Rations;
  const loads = [],
    stock = [],
    ledger = [],
    used = [],
    carried = {};
  const medical = { capacity: counted[med] * 10, remaining: counted[med] * 10 };
  const owner = opts.medicalOwner ?? 'warlock';
  function item(id, name, zone, holder) {
    stock.push({ id, name, holder });
    entities.push({ kind: 'item', id, zone });
  }
  if (counted[med]) item('first-aid', med, depot, owner);
  if (counted['Grappling Hook']) item('hook', 'Grappling Hook', depot, 'rogue');
  const ropes = [];
  for (let i = 0; i < counted.Rope; i++) {
    const id = 'line-' + i;
    item(id, 'Rope', depot, 'rogue');
    ropes.push(id);
  }
  if (opts.revisit) entities.push({ kind: 'item', id: 'line-town', zone: 'town' });
  // Pack gross weight already includes listed contents. Charge additions
  // once and allow externally lashed gear. No extra pack gold or resale.
  for (const [i, id] of ids.entries()) {
    const pack = initial.packs[i];
    const gross = price(pack);
    const embedded =
      catalog.classes[{ wizard: 'Wizard', rogue: 'Rogue', warlock: 'Warlock', cleric: 'Cleric' }[id]].A.contents;
    const added =
      (8 - (embedded.rations ?? 0)) * price('Rations').lb +
      (2 - (embedded.waterskin ?? 0)) * price('Waterskin').lb +
      stock.filter((x) => x.holder === id).reduce((w, x) => w + price(x.name).lb, 0) -
      (embedded.rope ?? 0) * price('Rope').lb;
    assert.ok(added >= 0);
    loads.push({ id, pack, other: gear.weight(id), book: gross.lb + added, index: gross.inventoryLb + added });
  }
  for (const [i, key] of ['book', 'index'].entries())
    assert.equal(
      loads.reduce((n, x) => n + x[key], 0),
      plan.lb[i],
    );
  function allocate(day, at) {
    assert.ok(food >= 4 && counted.Waterskin === 8 && !used.some((x) => x.day === day));
    food -= 4;
    used.push({ day, at, foodLeft: food, issuedRations: 4, pints: 32 });
  }
  const trace = { policy: opts.policy, issuedCp: issuer, loads, ledger, used, medical };
  function open(report) {
    report.supplies = trace;
    for (const row of loads) {
      const { id } = row;
      assert.ok(gear.weight(id) <= row.other);
      row.capacity = 15 * binding.qualified[binding.picks[ids.indexOf(id)]].strength;
      assert.ok(row.capacity && row.other + Math.max(row.book, row.index) + 1 <= row.capacity);
    }
    for (let i = -3; i <= 0; i++) allocate(i, i * 24 * HOUR);
  }
  function startDay(day) {
    const s = session();
    assert.equal(s.now, day * 24 * HOUR);
    allocate(day, s.now);
  }
  function collect() {
    const s = session();
    for (const id of ids) {
      const inventory = stock.filter((q) => q.holder === id);
      if (!inventory.length) continue;
      assert.equal(io.at(id), depot);
      const lb = inventory.reduce((n, x) => n + price(x.name).lb, 0);
      assert.ok(lb + gear.weight(id) <= loads.find((x) => x.id === id).capacity);
      const [e] = io.step([id], 'take-field-gear', 6 * inventory.length, rule('start'), () =>
        inventory.map((q) => ({
          kind: 'custody',
          entityId: q.id,
          fromHolder: null,
          toHolder: id,
          at: depot,
        })),
      );
      for (const q of inventory) assert.equal(s.position(q.id).holder, id);
      carried[id] = { items: inventory.map((x) => x.id), lb, at: e.at, event: e.id };
    }
    trace.collection = carried;
  }
  function signOff() {
    const s = session();
    trace.cash = cash;
    trace.foodLeft = food;
    trace.returnReserve = 12;
    trace.stock = stock.map((x) => {
      const p = s.position(x.id);
      return { id: x.id, at: p.at, holder: p.holder };
    });
    trace.reserved = food >= 12;
  }
  // Reserve the full second trip before buying a task-specific extra line.
  // A day on the road here covers one third of the printed route, not a
  // claim that the PHB speed table mandates a particular stage length.
  function shop(known, report) {
    const s = session();
    assert.ok(
      opts.revisit && known.has('shaft') && report.found < s.now && ids.every((id) => io.at(id) === depot),
    );
    const routeToTown = [...route.slice(1), ...route.slice(0, -1).reverse()];
    const nights = routeToTown.length + 1;
    const refill = nights * 4;
    const cost = refill * price('Rations').cp + price('Rope').cp;
    assert.equal(ropes.length, 1);
    if (cash < cost) return 'return-unfunded';
    for (let i = 0; i < nights; i++) {
      const next = (16 + i * 24) * HOUR;
      assert.ok(s.now <= next);
      s.advanceTo(next);
      report.rests.push(io.rest('long', Infinity, false));
      startDay(i + 1);
      if (i === nights - 1) break;
      const to = routeToTown[i];
      const leg = io.move(ids, to, 8 * HOUR, source('town'), 'walk-' + to);
      ledger.push({ at: s.now, to, leg: leg.map((e) => e.id) });
      if (to === 'town') {
        assert.ok(ids.every((id) => io.at(id) === 'town') && s.position('line-town').at === 'town');
        if (opts.soldOut) return 'shop-stock-unknown';
        const [e] = io.step(
          ['rogue'],
          'buy-and-carry',
          600,
          source('town'),
          () => [
            {
              kind: 'custody',
              entityId: 'line-town',
              at: 'town',
              fromHolder: null,
              toHolder: 'rogue',
            },
          ],
          () => {
            cash -= cost;
            food += refill;
          },
        );
        ledger.push({ at: s.now, purchase: e.id, cost, refill, cash, food });
        assert.ok(cash >= 0 && food <= 32);
        const alt = loads.find((x) => x.id === 'rogue');
        assert.ok(Math.max(alt.book, alt.index) + alt.other + price('Rope').lb + 1 <= alt.capacity);
      }
    }
    assert.equal(io.at('rogue'), depot);
    assert.equal(s.position('line-town').holder, 'rogue');
    ropes.push('line-town');
    stock.push({ id: 'line-town', name: 'Rope', holder: 'rogue' });
    return null;
  }
  return { open, collect, signOff, ropes, medical, shop, startDay };
}
