// Conditional, quiet-room continuations. Every player and the ordinary reserve use the same clock.
// All actors included here are consenting and in reach. A field handoff must verify that fact.
import assert from 'node:assert/strict';
import { RestAuthority } from './rest.mjs';
import { face } from './outpost_gate.mjs';

export const HOUR = 3600;
export const SUBJECTS = ['Falthrax', 'Gorba', 'Glitter', 'Sylvarie'];
const fullFlags = (...v) => v.every((x) => typeof x === 'boolean');
const nat = (x) => Number.isSafeInteger(x) && x >= 0;
const remaining = (v, cap) => {
  assert.ok(nat(v) && v <= cap, 'unproved quantity');
  return v;
};

// The authority knows the referents. The policy receives only the subjects
// actually recognized and an anonymous set of matching works to consider.
export function investigation(scene) {
  const {
    study,
    metGorba,
    metGlitter,
    metFalthrax,
    guardNeutral,
    kindConfession,
    gorbaSpoke,
    sawSylvarie,
    handedStory,
    traceChoice,
    light,
  } = scene;
  assert.ok(
    fullFlags(
      study,
      metGorba,
      metGlitter,
      metFalthrax,
      guardNeutral,
      kindConfession,
      gorbaSpoke,
      sawSylvarie,
      handedStory,
      light,
    ),
    'missing observations',
  );
  assert.ok(!kindConfession || metGlitter);
  assert.ok(!gorbaSpoke || metGorba);
  assert.ok(['identify', 'pattern'].includes(traceChoice));
  const f = metFalthrax && guardNeutral;
  const corroborated = f || kindConfession || handedStory;
  const investigated = study && light && corroborated;
  const seen = investigated
    ? [f, metGorba, metGlitter, (gorbaSpoke || kindConfession) && sawSylvarie]
    : [false, false, false, false];
  return {
    seen,
    investigated,
    accounts: f || kindConfession,
    missingFounder: gorbaSpoke || kindConfession,
    quarters: f || kindConfession,
    mayInfer: traceChoice === 'pattern' && investigated && f,
  };
}

// Observed or independently confirmed safety is needed both at the waiting site
// and where work will resume. A message in flight is not a completed alarm.
export function watch({
  coven,
  staff,
  atDoor,
  kitchen,
  reported,
  knownSecure,
  provenUntil,
  deadline,
  now,
}) {
  assert.ok(fullFlags(coven, staff, atDoor, kitchen, reported, knownSecure));
  assert.ok(
    nat(now) && (deadline === null || nat(deadline)) && (provenUntil === null || nat(provenUntil)),
  );
  const secure = coven && staff && atDoor && kitchen;
  // null is an established open window after clearance, never an absent input.
  assert.ok(provenUntil !== null || secure);
  return {
    secure,
    called: reported,
    permitted: knownSecure && secure,
    until: Math.min(provenUntil ?? Infinity, deadline ?? Infinity),
    deadline,
  };
}

function limits(c) {
  const l = c.levels,
    bard = l.Bard ?? 0,
    fighter = l.Fighter ?? 0;
  return {
    wind: fighter >= 4 ? 3 : fighter > 0 ? 2 : 0,
    song: bard ? Math.max(1, c.stat[5]) : 0,
    spark: (l.Cleric ?? 0) >= 2 ? 2 : 0,
    lay: 5 * (l.Paladin ?? 0),
    light: c.celestial ? 1 + l.Warlock : 0,
    focus: c.mercy ? l.Monk : 0,
    freeWord: Number(c.freeWord),
    pact: c.pact[1],
  };
}

export function initial(c) {
  return {
    proof: c.proof,
    hp: c.hp,
    dice: [...c.dice],
    slots: [...c.slots],
    stock: limits(c),
    prayer: false,
    cursed: false,
    prior: 0,
  };
}

function accept(c, p, id, now) {
  assert.ok(
    p.proof === c.proof &&
      nat(now) &&
      nat(p.prior) &&
      p.prior <= now &&
      p.hp > 0 &&
      fullFlags(p.prayer, p.cursed),
    'unverified body or clock',
  );
  remaining(p.hp, c.hp);
  assert.equal(p.slots.length, 3);
  p.slots.forEach((x, i) => remaining(x, c.slots[i]));
  const pool = c.dice.slice();
  for (const die of p.dice) {
    const pos = pool.indexOf(die);
    assert.ok(pos >= 0, 'die duplicated or wrong');
    pool.splice(pos, 1);
  }
  const max = limits(c);
  assert.deepEqual(Object.keys(max).sort(), Object.keys(p.stock).sort());
  for (const k of Object.keys(max)) remaining(p.stock[k], max[k]);
  return {
    card: c,
    id,
    max,
    hp: p.hp,
    slots: [...p.slots],
    stock: { ...p.stock },
    cursed: p.cursed,
    prayer: p.prayer,
    dice: p.dice.slice().sort((x, y) => y - x),
    prior: p.prior,
    rev: 0,
  };
}

export class Recovery {
  constructor(cards, entry, clock, seed, { audit = false, draw = null } = {}) {
    assert.equal(cards.length, 4);
    assert.equal(entry.length, 4);
    assert.ok(clock.permitted === true && nat(clock.now) && clock.now <= clock.until);
    this.cards = cards;
    this.now = clock.now;
    this.start = this.now;
    this.limit = clock.until;
    this.present = cards.map((c, i) => {
      if (entry[i].status === 'dead') {
        assert.ok(
          entry[i].hp === 0 &&
            entry[i].proof === c.proof &&
            entry[i].confirmed === true &&
            nat(entry[i].at) &&
            entry[i].at <= clock.now,
          'no death record',
        );
        return null;
      }
      assert.ok(!Object.hasOwn(entry[i], 'status'), 'unresolved actor');
      return accept(c, entry[i], String(i), clock.now);
    });
    this.actors = this.present.filter(Boolean);
    this.absences = entry.map((v, i) => (this.present[i] ? null : Object.freeze({ ...v })));
    assert.ok(this.actors.length > 0, 'no surviving actor');
    this.seed = seed;
    this.draw = draw;
    this.counters = new Map();
    this.log = audit ? [] : null;
    this.used = {
      seconds: 0,
      actions: 0,
      short: 0,
      long: 0,
      hd: 0,
      magic: 0,
      spellLevels: 0,
      restored: 0,
      cures: 0,
      berries: 0,
      pulses: 0,
      pool: 0,
      injury: 0,
      tried: 0,
      boost: 0,
      prayer: 0,
      interruptions: 0,
    };
    this.rests = null;
  }

  note(event, ...fields) {
    if (this.log) this.log.push([this.now, event, ...fields]);
  }

  // The address never depends on absolute time, the score, the actor's class,
  // or on how many unrelated decisions the other party made.
  roll(tag, who, sides, n = 1) {
    const domain = who.id + '/' + tag;
    const count = this.counters.get(domain) ?? 0;
    this.counters.set(domain, count + 1);
    let total = 0;
    for (let i = 0; i < n; i++) {
      const x = this.draw
        ? this.draw(tag, who.id, count, i, sides)
        : face(this.seed, sides, 'lily', domain, count, i);
      assert.ok(x > 0 && nat(x) && x <= sides);
      total += x;
    }
    return total;
  }

  spend(seconds) {
    assert.ok(nat(seconds));
    if (this.now + seconds > this.limit) return false;
    this.now += seconds;
    this.used.seconds += seconds;
    if (seconds === 6) ++this.used.actions;
    return true;
  }

  heal(a, points, why) {
    assert.ok(nat(points));
    const gain = Math.min(a.card.hp - a.hp, points);
    a.hp += gain;
    a.rev++;
    this.used.restored += gain;
    this.note(why, a.id, points, gain, a.hp);
    return gain;
  }

  reset(a, kind) {
    const before = a.hp;
    const used = [];
    if (kind === 'long') {
      a.stock = { ...a.max };
      a.dice = a.card.dice.slice();
      a.slots = a.card.slots.slice();
      a.prayer = false;
      a.prior = this.now;
      this.heal(a, a.card.hp - a.hp, 'long');
    } else {
      assert.equal(kind, 'short');
      while (a.dice.length && a.hp < a.card.hp) {
        const sides = a.dice.shift();
        const die = this.roll('hd' + sides, a, sides);
        this.used.hd++;
        used.push([sides, die]);
        this.heal(a, Math.max(1, die + a.card.stat[2]), 'hit-die');
      }
      a.stock.pact = a.max.pact;
      a.stock.focus = a.max.focus;
      if (a.card.levels.Bard >= 5) a.stock.song = a.max.song;
      for (const k of ['wind', 'spark']) a.stock[k] = Math.min(a.max[k], a.stock[k] + 1);
    }
    a.rev++;
    return { ok: true, evidence: { kind, before, hp: a.hp, dice: used } };
  }

  authority() {
    return (this.rests ??= new RestAuthority({
      clock: () => this.now,
      health: (id) => ({ hp: this.present[id].hp, dead: false }),
      revision: (id) => this.present[id].rev,
      actors: this.actors.map((a) => ({ id: a.id, lastLongRestFinished: a.prior })),
      recover: (e) => this.reset(this.present[e.actorId], e.kind),
    }));
  }

  // Given a site with verified cover for everyone still participating.
  // A real interruption ends this observation. Resuming the long rest
  // needs a new safety assessment, never an assumed completion.
  pause(kind, { stopAfter = null } = {}) {
    assert.ok(['long', 'short'].includes(kind));
    const long = kind === 'long';
    const wait = long ? Math.max(0, ...this.actors.map((a) => a.prior + 16 * HOUR - this.now)) : 0;
    const duration = (long ? 8 : 1) * HOUR;
    assert.ok(stopAfter === null || (nat(stopAfter) && stopAfter < duration));
    if (this.now + wait + (stopAfter ?? duration) > this.limit) return false;
    if (wait) {
      this.spend(wait);
      this.note('wait-for-eligibility', wait);
    }
    const api = this.authority();
    for (const a of this.actors) api.begin(a.id, kind);
    this.spend(stopAfter ?? duration);
    if (stopAfter !== null) {
      for (const a of this.actors) {
        const receipt = api.interrupt(a.id, { kind: 'initiative', sourceRef: 'observed-threat' });
        if (receipt) assert.equal(api.apply(receipt).status, 'applied');
        api.abandon(a.id);
      }
      if (long && stopAfter >= HOUR) this.used.short++;
      this.limit = this.now;
      this.used.interruptions++;
      this.note('interrupted', kind);
      return false;
    }
    for (const a of this.actors) {
      const end = api.finish(a.id);
      assert.equal(end.status, 'finished');
      assert.equal(api.apply(end.recovery).status, 'applied');
    }
    this.used[kind]++;
    this.note(kind + '-rest');
    return true;
  }

  options(who, spell, minimum) {
    if (!Object.hasOwn(who.card.access, spell)) return [];
    const seats = [];
    if (spell === 'Healing Word' && who.stock.freeWord) seats.push([1, 'freeWord']);
    if (who.stock.pact > 0 && who.card.pact[0] >= minimum) seats.push([who.card.pact[0], 'pact']);
    for (let i = minimum - 1; i < 3; i++) if (who.slots[i] > 0) seats.push([i + 1, 'slot']);
    return seats.sort((a, b) => a[0] - b[0]);
  }

  cast(a, spell, min, seconds = 6) {
    const tier = {
      'Healing Word': 1,
      'Cure Wounds': 1,
      'Prayer of Healing': 2,
      Goodberry: 1,
      'Aura of Vitality': 3,
      'Mass Healing Word': 3,
    };
    assert.ok(
      this.actors.includes(a) &&
        tier[spell] === min &&
        seconds === (spell === 'Prayer of Healing' ? 600 : 6),
      'invalid spell payment',
    );
    const pick = this.options(a, spell, min)[0];
    if (!pick || !this.spend(seconds)) return 0;
    const [rank, source] = pick;
    a.rev++;
    if (source === 'slot') a.slots[rank - 1]--;
    else a.stock[source]--;
    this.used.magic++;
    if (source !== 'freeWord') this.used.spellLevels += rank;
    this.note('cast', a.id, spell, source, rank);
    return rank;
  }

  prayer(a) {
    const candidates = this.actors.filter((t) => !t.prayer);
    if (!candidates.length) return false;
    const rank = this.cast(a, 'Prayer of Healing', 2, 600);
    if (!rank) return false;
    // All chosen creatures remain within 30 feet throughout this separate
    // ten-minute spell. Same benefit, no second physical hour or free slot.
    const heal = this.roll('prayer', a, 8, rank);
    for (const t of candidates) {
      t.prayer = true;
      this.reset(t, 'short');
      this.heal(t, heal + (a.card.life ? rank + 2 : 0), 'prayer');
    }
    this.used.prayer++;
    return true;
  }

  single(a, b, spell) {
    assert.ok(this.actors.includes(a) && this.actors.includes(b));
    assert.ok(['Healing Word', 'Cure Wounds'].includes(spell));
    const rank = this.cast(a, spell, 1);
    if (!rank) return false;
    const points =
      this.roll(spell, a, spell === 'Cure Wounds' ? 8 : 4, 2 * rank) +
      a.card.access[spell] +
      (a.card.life ? rank + 2 : 0);
    this.heal(b, Math.max(0, points), spell);
    this.used.cures++;
    return true;
  }

  power(a, b, kind) {
    const possible = Object.hasOwn(a.stock, kind) && a.stock[kind] > 0;
    assert.ok(this.actors.includes(a) && this.actors.includes(b));
    if (
      !possible ||
      !['lay', 'wind', 'light', 'focus', 'spark'].includes(kind) ||
      (kind === 'spark' && a === b) ||
      (kind === 'wind' && a !== b) ||
      b.hp === b.card.hp ||
      !this.spend(6)
    )
      return false;
    const size = kind === 'lay' ? Math.min(a.stock.lay, b.card.hp - b.hp) : 1;
    a.stock[kind] -= size;
    const hp =
      kind === 'lay'
        ? size
        : kind === 'light'
          ? this.roll(kind, a, 6)
          : kind === 'wind'
            ? this.roll(kind, a, 10) + a.card.levels.Fighter
            : this.roll(kind, a, 8) + a.card.stat[4];
    a.rev++;
    this.used.pool++;
    this.note('pool', kind, a.id, b.id, size);
    this.heal(b, Math.max(0, hp), kind);
    return true;
  }

  // All participants are present and in range. Never assume a second use
  // of the same preparation or allow overnight stockpiles to appear.
  groupCare(a, spell, preferred) {
    assert.ok(this.actors.includes(a) && this.actors.includes(preferred));
    const b = preferred;
    if (spell === 'Goodberry') {
      if (b.cursed || this.now + 66 > this.limit || !this.cast(a, spell, 1)) return false;
      for (let i = 0; i < 10; i++) {
        const t = b.hp < b.card.hp ? b : this.actors.find((x) => x.hp < x.card.hp);
        if (!t) break;
        this.spend(6);
        this.heal(t, 1, 'berry-eaten');
        this.used.berries++;
      }
    } else if (spell === 'Aura of Vitality') {
      if (this.now + 60 > this.limit || !this.cast(a, spell, 3)) return false;
      // Creation plus nine starts strictly before the minute expires.
      for (let j = 0; j < 10; j++) {
        const t = b.hp < b.card.hp ? b : this.actors.find((x) => x.hp < x.card.hp);
        if (!t) break;
        if (j) this.spend(6);
        this.heal(t, this.roll('aura', a, 6, 2) + (j === 0 && a.card.life ? 5 : 0), 'aura');
        this.used.pulses++;
      }
      this.note('drop-aura', a.id);
    } else if (spell === 'Mass Healing Word') {
      if (!this.cast(a, spell, 3)) return false;
      const amount = this.roll(spell, a, 4, 2) + a.card.access[spell] + (a.card.life ? 5 : 0);
      for (const t of this.actors) this.heal(t, Math.max(0, amount), spell);
    } else throw Error('unreviewed group spell');
    this.used.cures++;
    return true;
  }

  renewable(crew) {
    return this.actors.some(
      (a) =>
        (crew.includes(a) && a.max.wind > a.stock.wind) ||
        (a.max.spark > a.stock.spark && crew.some((b) => a !== b)) ||
        a.max.focus > a.stock.focus ||
        (a.max.pact > a.stock.pact &&
          ['Cure Wounds', 'Healing Word'].some((s) => Object.hasOwn(a.card.access, s))),
    );
  }

  // A bounded policy, not a claim that other healing sources cannot exist.
  treat(b) {
    for (const kind of ['wind', 'spark', 'focus', 'light', 'lay']) {
      for (const a of this.actors) if (this.power(a, b, kind)) return true;
    }
    if (this.actors.filter((t) => t.hp <= t.card.hp - 7).length >= 3) {
      for (const spell of ['Aura of Vitality', 'Mass Healing Word'])
        for (const a of this.actors) if (this.groupCare(a, spell, b)) return true;
    }
    const list = [];
    for (const a of this.actors)
      for (const spell of ['Cure Wounds', 'Healing Word']) {
        const debit = this.options(a, spell, 1)[0];
        if (!debit) continue;
        const [rank, pool] = debit;
        const avg =
          rank * (spell === 'Cure Wounds' ? 9 : 5) + a.card.access[spell] + (a.card.life ? rank + 2 : 0);
        list.push({
          a,
          spell,
          rank: pool === 'freeWord' ? 0 : rank,
          avg: Math.min(avg, b.card.hp - b.hp),
        });
      }
    list.sort((a, b) => a.rank - b.rank || b.avg - a.avg);
    if (list.length && (list[0].rank <= 1 || list[0].avg >= 10))
      return this.single(list[0].a, b, list[0].spell);
    if (this.actors.some((a) => this.groupCare(a, 'Goodberry', b))) return true;
    return list.length > 0 && this.single(list[0].a, b, list[0].spell);
  }

  snapshot() {
    return this.present.map((a, i) =>
      !a
        ? { ...this.absences[i] }
        : {
            proof: a.card.proof,
            hp: a.hp,
            dice: a.dice.slice(),
            slots: a.slots.slice(),
            stock: { ...a.stock },
            prayer: a.prayer,
            cursed: a.cursed,
            prior: a.prior,
          },
    );
  }
}
