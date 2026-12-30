// One conditional itinerary, not a claim about the frequency of the rivals' withdrawal.
// The investigator can fail to recruit an ally. Unreplayed openings stay in the denominator.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { initial, HOUR, Recovery, watch } from './lily_recovery.mjs';
import { ask } from './lily_visit.mjs';
import { encounter, BASE, choose } from './lily_panel.mjs';
import { face } from './outpost_gate.mjs';

const labels = ['Morgan', 'kitchen', 'sentry'];

export async function native(dir, section = dir) {
  const load = (k) =>
    import(pathToFileURL(dir + '/runtime/standard/tier-adventure-days/trial/' + k + '.mjs').href);
  const { Day } = await load('actions');
  const { prepareProfiles } = await load('actors');
  const { battle, enemy, setup, readyCombat } = await load('combat');
  const { actors, world, names, tools, extra = {} } = JSON.parse(readFileSync(section + '/field.json'));
  world.window = { lily: 0 };
  world.sccBarbsMode = 'on';
  world.monsters['Green Hag'] = {
    name: 'Green Hag',
    source: 'MM',
    hp: 82,
    ac: 17,
    cr: 3,
    type: 'fey',
    init: 1,
    initEdge: '',
    save: [4, 1, 3, 1, 2, 2],
    lr: 0,
    mr: false,
    immune: [],
    resist: [],
    condition: [],
    attack: 'Claws',
    hit: 6,
    dice: [[2, 8, 4]],
    swings: 1,
    printedType: 'slashing',
  };
  return { Day, prepareProfiles, battle, enemy, setup, readyCombat, actors, world, names, tools, extra };
}

export function entrance(actors, { inventory = {}, returned = true, skill = true } = {}) {
  // Training and physical possession are independent inputs. A trained
  // assistant can help at the right time, never twice on one check.
  const menu = [];
  for (const a of actors) {
    const x = a.card;
    const strengthHelp = actors.some((b) => b !== a && b.card.trained.includes('Athletics'));
    menu.push({ who: a, index: 0, method: 'Athletics', aid: strengthHelp });
    const tools =
      x.lock ??
      Object.keys(x.levels)
        .map((k) => inventory[k])
        .find((q) => q?.held && q.trained);
    if (!returned || !tools?.held || !tools.trained) continue;
    assert.ok(tools.modifier === x.skill[2] && x.skill[2] === x.stat[1] + 3, 'unverified tool bonus');
    const extra = actors.some(
      (b) =>
        b !== a && Object.keys(b.card.levels).some((k) => inventory[k]?.trained && inventory[k]?.held),
    );
    menu.push({
      who: a,
      index: 2,
      method: 'Tools',
      aid: (skill && tools.sleight) || extra,
      value: skill && tools.sleight ? Math.max(x.skill[2], tools.sleightMod ?? x.skill[2]) : x.skill[2],
    });
  }
  const score = (o) => (o.value ?? o.who.card.skill[o.index]) + (o.aid ? 3.325 : 0);
  // Prefer the less noisy tool when the expected totals tie.
  menu.sort((a, b) => score(b) - score(a) || b.index - a.index);
  return menu[0];
}

export function visit(cards, seed, conditions, log = false) {
  const { coin, room, gear, nightContact, trust, distraction, split, daylight, keys, interrupted } =
    conditions;
  assert.ok(Number.isSafeInteger(coin) && coin >= 0);
  assert.ok(
    [room, gear, nightContact, trust, distraction, split, daylight, keys, interrupted].every(
      (x) => typeof x === 'boolean',
    ),
  );
  // Start with the missing-person request and the portal already open. Crossing is immediate.
  // Only settled arrival / conversational intervals are advanced here. No credit for an unsecured rest.
  const c = new Recovery(cards, cards.map(initial), { now: 0, permitted: true, until: Infinity }, seed, {
    audit: log,
  });
  const out = { seed, entered: 0, ilmar: 0, heard: 0, door: 0, tries: 0, at: 0, cost: 0 };
  const tries = conditions.tries ?? 1;
  assert.ok([1, 3, 10].includes(tries));
  const end = (reason) => ({ ...out, at: c.now, reason, trace: c.log });
  if (coin < 21) return end('fare');
  c.spend(6);
  c.note('cross-portal');
  c.spend(300);
  c.note('T1', 'daytime');
  c.spend(60);
  out.cost = 20;
  c.note('T2', 'store-and-keep-keys');
  c.spend(600);
  out.cost++;
  c.note('T7', 'haircut');
  out.ilmar = Number(ask(c, 'Ilmar', 17));
  if (coin < 37 || !room) return end('no-room');
  out.cost += 16;
  // The party waits for the observed overnight contact, keeping the spent time.
  // This arm starts at 08:00 following a previous long rest. Six hours of
  // sleep, a light conversation, then the rest of the eight-hour period.
  c.spend(16 * HOUR - c.now);
  const api = c.authority();
  const alert = c.actors.slice().sort((a, b) => b.card.skill[5] - a.card.skill[5])[0];
  for (const a of c.actors) api.begin(a.id, 'long');
  c.spend(2 * HOUR);
  if (interrupted) {
    for (const a of c.actors) {
      const receipt = api.interrupt(a.id, { kind: 'initiative', sourceRef: 'T9' });
      if (receipt) api.apply(receipt);
    }
    return end('night-alarm');
  }
  if (nightContact) {
    api.activity(alert.id, 'light');
    c.spend(120);
    c.note('Glitter', alert.id, trust);
    out.heard = Number(trust);
    api.activity(alert.id, 'sleep');
  }
  c.spend(24 * HOUR - c.now);
  for (const a of c.actors) assert.equal(api.apply(api.finish(a.id).recovery).status, 'applied');
  if (!gear || !keys) return end('missing-gear');
  c.spend(15 * 60);
  c.note('reclaim-and-equip');
  if (!out.heard || !out.ilmar || !distraction || !split || !daylight) return end('another-approach');
  c.spend(60);
  c.note('separation-observed');
  // Work until the first real success or loss of the opening. Choose based on the
  // party's trained capability, not on the next d20. Other attempts and entry routes remain open.
  const { who, index, method, aid, value } = entrance(c.actors, conditions);
  out.door = 1;
  out.usingTools = Number(method === 'Tools');
  let opened = false;
  while (out.tries < tries && !opened) {
    out.tries++;
    c.spend(6);
    const roll = Math.max(c.roll('T13', who, 20), aid ? c.roll('T13-help', who, 20) : 0);
    c.note('tower-door', who.id, method, roll);
    opened = roll + (value ?? who.card.skill[index]) >= 15;
  }
  if (!opened) return end('door-retry');
  c.spend(6);
  out.entered = 1;
  c.note('sentry-departs');
  c.spend(18);
  c.note('T13-to-T16');
  // T13 reports to a hag. Arrival at the kitchen of exactly Morgan and
  // this sentry is an explicit test condition, not a measured travel time.
  return { ...end('engaged'), state: c.snapshot() };
}

export function tower(seed, diagnostic) {
  let turn = 0,
    sequence = [];
  const order = new Map();
  return {
    order(e) {
      if (!order.has(e.m.name)) order.set(e.m.name, face(seed, 20, 'tower-init', e.m.name));
      return order.get(e.m.name);
    },
    round(arr) {
      turn++;
      sequence = arr.map(([id]) => id);
    },
    get orderOfTurns() {
      return sequence;
    },
    get turn() {
      return turn;
    },
    target(day, e, living) {
      // At the local crossroads all presently active opponents can be reached.
      // Ties use unchanging priorities per actor. Only the original position
      // preference probe permits a second chance for seat 1.
      const id = e.tag;
      if (diagnostic === 'seat' && living.includes(1) && face(seed, 100, id, turn, 'bias') <= 38)
        return 1;
      const ranks = living.map((i) => [face(seed, 1000000, 'tower-tie', id, turn, i), i]);
      ranks.sort(([a], [b]) => a - b);
      return ranks[0][1];
    },
    attack(e, r) {
      let swing = 0,
        n = 0;
      return {
        swing(i) {
          swing = i;
          n = 0;
        },
        die(s) {
          return face(seed, s, 'tower-damage', e.tag, r, swing, n++);
        },
        sum(k, s) {
          let v = 0;
          for (let i = 0; i < k; i++) v += this.die(s);
          return v;
        },
      };
    },
  };
}

function transfer(a, c, initialState) {
  const q = structuredClone(initialState);
  assert.ok(a.hp > 0 && !a.dead && a.hp <= c.hp);
  q.hp = a.hp;
  assert.equal(a.hd, q.dice.length);
  q.slots = q.slots.map((_, i) => (c.levels.Warlock && !a.p.named ? 0 : (a.slots[i] ?? 0)));
  q.stock.wind = Number(a.wind);
  q.stock.song = a.inspire;
  if (c.levels.Cleric) q.stock.spark = a.channel;
  if (c.levels.Paladin) q.stock.lay = a.lay;
  if (c.celestial) q.stock.light = a.healPool;
  if (c.mercy) q.stock.focus = a.focus;
  if (c.levels.Warlock) q.stock.pact = a.p.named ? a.namedPact : a.slots[2];
  if (c.freeWord && a.used.has('Healing Word')) q.stock.freeWord = 0;
  return q;
}

// Preserve actual initiative at the last takedown. No fresh first turn.
export function emergency(a, b, c, seed, cycle, i, j) {
  if (a.dead || a.hp <= 0 || b.dead || b.hp > 0) return false;
  const gain = (points) => {
    b.hp = Math.min(points, b.p.hp);
    if (b.hp > 0) {
      b.stable = false;
      b.failures = 0;
      b.successes = 0;
    }
    return b.hp > 0;
  };
  if (a.lay > 0) {
    a.lay--;
    return gain(1);
  }
  if (a.channel > 0 && a.p.cls === 'Cleric') {
    a.channel--;
    return gain(Math.max(1, face(seed, 8, 'spark', cycle, i, j) + a.p.stat[4]));
  }
  if (a.healPool > 0 && c.celestial) {
    a.healPool--;
    return gain(face(seed, 6, 'heal-light', cycle, i, j));
  }
  if (a.focus > 0 && c.mercy) {
    a.focus--;
    return gain(Math.max(1, face(seed, 8, 'hand', cycle, i, j) + a.p.stat[4]));
  }
  for (const n of ['Healing Word', 'Cure Wounds']) {
    if (!a.prepared.has(n) || !Object.hasOwn(c.access, n)) continue;
    const permission = a.can(n);
    if (permission?.[0] !== 'slot' || !a.pay(n, permission)) continue;
    const rank = permission[1];
    let amount = c.access[n] + (c.life ? 2 + rank : 0);
    for (let die = 0; die < rank * 2; die++)
      amount += face(seed, n === 'Healing Word' ? 4 : 8, 'aid', cycle, i, j, die);
    return gain(Math.max(0, amount));
  }
  return false;
}

// The same side must observe the end of the threat and have cover to wait.
// Actual rival withdrawal is a separate external condition, never produced
// solely by defeating the creatures at this contact.
export function safeToStay({
  morganDown,
  escaped,
  confirmedWithdrawal,
  rivalsGone,
  otherMinionsGone,
  observed,
}) {
  assert.ok(
    [morganDown, escaped, confirmedWithdrawal, rivalsGone, otherMinionsGone, observed].every(
      (v) => typeof v === 'boolean',
    ),
  );
  return morganDown && (!escaped || confirmedWithdrawal) && rivalsGone && otherMinionsGone && observed;
}

function aid(day, state, seed, cards, healing) {
  const actors = day.party;
  let ticks = 0,
    healed = 0;
  function unresolved() {
    return actors.some((a) => !a.hp && !a.dead && (!a.stable || (healing && ticks === 0)));
  }
  let order = state.tower.orderOfTurns;
  const meet = order.indexOf(state.last);
  assert.ok(meet >= 0);
  order = order
    .slice(meet + 1)
    .concat(order.slice(0, meet + 1))
    .filter((i) => i < 4);
  for (let cycle = 0; cycle < 12 && unresolved(); cycle++) {
    ticks++;
    for (const i of order) {
      const a = actors[i];
      if (a.dead) continue;
      a.deathSave(day.rd[i]);
      if (a.hp <= 0) continue;
      a.slotTurn = false;
      const b =
        actors.find((x) => !x.hp && !x.dead && !x.stable) ??
        (healing && actors.find((x) => !x.hp && !x.dead && x.stable));
      if (b && healing && emergency(a, b, cards[i], seed, cycle, i, actors.indexOf(b))) {
        healed++;
        continue;
      }
      if (b?.stable) continue;
      if (b && face(seed, 20, 'medicine', cycle, i, actors.indexOf(b)) + a.p.skills[12] >= 10)
        b.stable = true;
    }
  }
  assert.ok(!unresolved());
  const down = actors.filter((a) => !a.hp && !a.dead);
  let wait = 0;
  for (const a of down) {
    wait = Math.max(wait, face(seed, 4, 'wake', actors.indexOf(a)) * HOUR);
    a.hp = 1;
    a.stable = false;
    a.failures = 0;
    a.successes = 0;
  }
  return { dead: actors.filter((a) => a.dead).length, wait, ticks, healed };
}

// A conditional interception. Restrict free-hand claims to an unarmored Monk
// who has actually closed to melee, is ready to react, and sees the escape.
export function flightCheck(frame, crew, seed, r, { rule = 'check', ready = [] } = {}) {
  const captive = frame.held;
  if (captive !== null) {
    const who = crew[captive];
    if (who.hp > 0) {
      frame.struggle++;
      if (face(seed, 20, 'escape', r) + 2 < frame.dc) return;
    }
    frame.held = null;
  }
  if (!frame.broken) {
    frame.attempted++;
    if (rule === 'check' && face(seed, 20, 'smash', r) + 2 < 12) return;
    if (rule === 'strike') {
      // One bite and one claw, each able to target the object.
      for (let j = 0; j < 2 && frame.glass > 0; j++) {
        const roll = face(seed, 20, 'glass-to-hit', r, j);
        if (roll === 20 || roll + 4 >= 13) {
          frame.glass = Math.max(
            0,
            frame.glass -
              2 -
              face(seed, 6, 'glass-hit', r, j, 0) -
              (roll === 20 ? face(seed, 6, 'glass-hit', r, j, 1) : 0),
          );
        }
      }
      if (frame.glass > 0) return;
    }
    frame.broken = true;
  } else if (captive === null) {
    // No action was spent to escape or break the pane this turn. Disengage.
    frame.departed = true;
    return;
  }
  for (const i of ready) {
    const a = crew[i];
    if (a.hp <= 0 || !a.react || a.p.cls !== 'Monk') continue;
    a.react = false;
    frame.reactions++;
    const dc = 8 + a.p.pb + Math.max(a.p.stat[0], a.p.stat[1]);
    if (face(seed, 20, 'grab', r, i) + 2 < dc) {
      frame.held = i;
      frame.dc = dc;
      frame.caught++;
      return;
    }
  }
  frame.departed = true;
}

export function freshWindow() {
  return {
    broken: false,
    attempted: 0,
    glass: 3,
    held: null,
    dc: null,
    struggle: 0,
    departed: false,
    caught: 0,
    reactions: 0,
  };
}

export function clash(engine, cards, seed, mode) {
  const { Day, prepareProfiles, battle, enemy, setup, readyCombat, actors, world } = engine;
  assert.ok(arms.includes(mode));
  const profiles = prepareProfiles(
    cards.map((c) => actors[c.proof]),
    world,
  );
  for (const p of profiles) {
    // Class AC may include Mage Armor. No spell, no magical base AC.
    if (p.cls === 'Wizard' && !p.known.has('Mage Armor')) p.ac = Math.min(p.ac, 10 + p.stat[1]);
    readyCombat(p);
  }
  const day = new Day(world, profiles, 5, 'lily', 0, 'ordinary', seed);
  for (const [i, a] of day.party.entries()) {
    assert.deepEqual([...a.prepared].sort(), actors[cards[i].proof].known.slice().sort());
    if (a.p.cls === 'Wizard' && a.prepared.has('Mage Armor')) setup(a);
  }
  const foes = ['Green Hag', 'Gargoyle', 'Gargoyle'].map((name, i) => {
    const e = enemy(day, name);
    e.tag = labels[i];
    e.m = { ...e.m, swings: i && mode !== 'claw' ? 2 : 1 };
    return e;
  });
  const engineClock = tower(seed, mode);
  const track = { last: null, tower: engineClock };
  const frame = freshWindow();
  const close = new Set();
  const rule = mode === 'window' ? 'auto' : mode === 'strike' ? 'strike' : 'check';
  const q = battle(day, foes, {
    reach: 20,
    rounds: 16,
    needKill: true,
    healer: true,
    tower: engineClock,
    phase(day, i) {
      if (foes.some((e) => e.hp > 0)) track.last = i;
      if (frame.held !== null && day.party[frame.held].hp <= 0) frame.held = null;
    },
    position(day, i, r, alive, near) {
      if (near && day.party[i].p.cls === 'Monk' && alive[0].tag === 'kitchen') close.add(i);
      return near;
    },
    enemyAction(d, e, r) {
      if (e.tag !== 'kitchen' || e.hp > 26 || e.hp <= 0) return false;
      flightCheck(frame, d.party, seed, r, { rule, ready: mode === 'grab' ? [...close] : [] });
      if (frame.departed) {
        // Active combat uses hp>0 as its participation mask. Preserve the living
        // guardian separately, not as a casualty or a confirmed alarm.
        frame.remaining = e.hp;
        e.hp = 0;
      }
      return true;
    },
  });
  assert.ok(
    foes[1].order === foes[2].order || (foes[1].order === undefined && foes[2].order === undefined),
  );
  const local = q.won;
  if (frame.departed) {
    q.won = false;
    assert.ok(frame.remaining > 0 && frame.remaining <= 26);
    foes[1].hp = frame.remaining;
    q.killed -= 1;
    q.hp += frame.remaining;
  }
  return { day, q, track, frame, local };
}

export const CONDITIONAL = {
  coin: 40,
  room: true,
  gear: true,
  nightContact: true,
  trust: true,
  distraction: true,
  split: true,
  daylight: true,
  keys: true,
  interrupted: false,
  rivalsGone: true,
  otherMinionsGone: true,
  observed: true,
};

export function journey(engine, cards, seed, mode, conditions = CONDITIONAL, capture = null) {
  const intro = visit(cards, seed, {
    ...conditions,
    inventory: engine.tools,
    returned: mode !== 'stored',
    skill: mode !== 'bare',
    tries: mode === 'longer' ? 3 : mode === 'minute' ? 10 : conditions.tries,
  });
  const { ilmar, entered, door } = intro;
  const result = {
    ilmar,
    entered,
    door,
    tries: intro.tries,
    usingTools: intro.usingTools ?? 0,
    attempted: 0,
    window: 0,
    departed: 0,
    held: 0,
    reacted: 0,
    local: 0,
    escapeHP: 0,
    conditionalAll: 0,
    withdrawAll: 0,
    withdrawLost: 0,
    withdrawEqual: 0,
    withdrawFirst: 0,
    blindLost: 0,
    blindEqual: 0,
    stockGain: 0,
    stockLoss: 0,
    recovered: 0,
    unpaid: 0,
    withLoss: 0,
    aid: 0,
    rounds: 0,
    won: 0,
    wait: 0,
    dead: 0,
    active: 0,
    carried: 0,
    spent: 0,
    down: 0,
    remainingHP: 0,
    started: 0,
    clock: 0,
    first: 0,
    all: 0,
    lost: 0,
    equal: 0,
    afterAll: 0,
    afterLost: 0,
    afterEqual: 0,
    afterLong: 0,
    firstRest: 0,
    fullStock: 0,
  };
  if (!intro.entered) return result;
  const { day, q, track, frame, local } = clash(engine, cards, seed, mode);
  Object.assign(result, {
    rounds: q.turns,
    attempted: Number(frame.attempted > 0),
    window: Number(frame.broken),
    departed: Number(frame.departed),
    escapeHP: frame.remaining ?? 0,
    held: Number(frame.caught > 0),
    reacted: Number(frame.reactions > 0),
    local: Number(local),
    won: Number(q.won && !frame.departed),
    active: day.party.filter((a) => a.hp > 0).length,
    dead: day.party.filter((a) => a.dead).length,
    down: Number(day.party.some((a) => a.hp === 0 && !a.dead)),
  });
  if (!local) return result;
  // Separate, favourable continuation. The value of the rivals' response
  // is never assumed for the unresolved encounter or the baseline campaign.
  const exit = {
    morganDown: !q.foes[0].hp,
    escaped: frame.departed,
    confirmedWithdrawal: false,
    rivalsGone: conditions.rivalsGone,
    otherMinionsGone: conditions.otherMinionsGone,
    observed: conditions.observed,
  };
  if (!safeToStay({ ...exit, confirmedWithdrawal: true })) return result;
  const end = aid(day, track, seed, cards, mode !== 'mundane');
  result.aid = end.healed;
  result.wait = end.wait;
  result.dead = end.dead;
  const accountedAt = intro.at + (q.turns + end.ticks) * 6;
  const now = accountedAt + end.wait + 600 + 126;
  const hand = day.party.map((a, i) =>
    a.dead
      ? { status: 'dead', confirmed: true, at: accountedAt, proof: cards[i].proof, hp: 0 }
      : transfer(a, cards[i], intro.state[i]),
  );
  const spent = hand.reduce(
    (n, c, i) =>
      c.status === 'dead'
        ? n
        : n +
          c.slots.reduce((m, x, j) => m + (j + 1) * (cards[i].slots[j] - x), 0) +
          (cards[i].pact[1] - c.stock.pact) * cards[i].pact[0],
    0,
  );
  const gap = hand.reduce((n, x, i) => n + cards[i].hp - x.hp, 0);
  assert.ok(gap >= 0 && spent >= 0);
  result.carried = gap;
  result.spent = spent;
  result.started = Number(safeToStay(exit));
  result.remainingHP = hand.reduce((t, c) => t + c.hp, 0);
  // Falthrax can speak, the party has met the three victims and Ilmar
  // corroborates the identity of his old friend in this conditional branch.
  const site = { ...BASE, now };
  const paid = encounter(cards, hand, site, seed, 'later');
  result.withdrawAll = paid.day.all;
  result.withdrawLost = paid.day.lost;
  result.withdrawEqual = paid.day.equal;
  result.withdrawFirst = paid.day.first;
  if (!result.started) {
    result.conditionalAll = paid.day.all;
    return result;
  }
  const confirmed = encounter(
    cards,
    hand,
    { ...site, now: now - 126, hasLikeness: false },
    seed,
    'night',
  );
  result.blindLost = confirmed.final.lost;
  result.blindEqual = confirmed.final.equal;
  const renewed = encounter(
    cards,
    cards.map((c, i) => (hand[i].status === 'dead' ? hand[i] : { ...initial(c), prior: hand[i].prior })),
    site,
    seed,
    'untilNight',
  );
  if (capture) capture({ hand, site, paid, renewed });
  Object.assign(result, {
    first: paid.day.first,
    withLoss: Number(end.dead > 0 && paid.day.all),
    all: paid.day.all,
    lost: paid.day.lost,
    equal: paid.day.equal,
    afterAll: paid.final.all,
    afterLost: paid.final.lost,
    afterEqual: paid.final.equal,
    afterLong: paid.spent.long,
    clock: paid.at,
    firstRest: paid.spent.short,
    fullStock: renewed.final.all,
    stockGain: Number(renewed.final.all > paid.day.all),
    stockLoss: Number(renewed.final.all < paid.day.all),
    recovered: paid.day.rescued,
    unpaid: Number(paid.day.rescued === 4 && gap === 0 && spent === 0),
  });
  return result;
}
export const arms = [
  'paired',
  'claw',
  'seat',
  'window',
  'strike',
  'grab',
  'longer',
  'minute',
  'mundane',
  'stored',
  'bare',
];
export function make(engine, packet, batch, start = 0, step = 1) {
  const byName = new Map(packet.rows.filter((x) => x[1] === '').map((row) => [row[0], row]));
  const outcomes = [];
  for (let i = start; i < engine.names.length; i += step) {
    const hero = engine.names[i];
    const agg = Object.fromEntries(arms.map((t) => [t, {}]));
    const delta = [];
    for (const [t, trio] of packet.teams.entries()) {
      const seed = 51238000 + 1000 * batch + t;
      const group = [hero, ...trio].map((v, j) => choose(byName.get(v), seed, j));
      for (const arm of arms) {
        let details;
        const item = journey(
          engine,
          group,
          seed,
          arm,
          CONDITIONAL,
          arm === 'paired'
            ? (d) => {
                details = d;
              }
            : null,
        );
        if (arm === 'paired' && (item.stockGain || item.stockLoss || item.withLoss)) {
          const { hand, site } = details;
          delta.push({
            t,
            hero,
            seed,
            trio,
            hand,
            site,
            mode: item.stockLoss ? 'lost' : item.stockGain ? 'gained' : 'casualty',
          });
        }
        for (const [k, x] of Object.entries(item)) {
          assert.ok(Number.isSafeInteger(x) && x >= 0, k);
          agg[arm][k] = (agg[arm][k] ?? 0) + x;
        }
      }
    }
    outcomes.push([batch, hero, agg, delta]);
  }
  return outcomes;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, file, out, batch, start, step] = process.argv.slice(2);
  const engine = await native(root);
  const packet = JSON.parse(readFileSync(file));
  writeFileSync(out, JSON.stringify(make(engine, packet, +batch, +start, +step)), { flag: 'wx' });
}
