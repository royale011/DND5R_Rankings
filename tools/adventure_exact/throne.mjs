// Conditional close formation on the intact central platform. No campaign or ranking output.
import { grid, occupied } from '../../strength/adventure/grid_geometry.mjs';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { performance } from 'node:perf_hooks';

const digest = (x) => createHash('sha256').update(JSON.stringify(x)).digest('hex');
const stands = [
  [-5, 0],
  [0, 10],
  [10, 5],
  [5, -5],
  [-5, 10],
];
const slots = ['Aid', 'Death Ward', 'Bless', 'Healing Word', 'Heal', 'Mass Heal'];
const BOSS = 5,
  HERO = 4;
function board(mode) {
  const cells = stands.map(([x, y]) => occupied([x, y, 0]));
  cells.push(occupied([0, 0, 0], 2));
  const g = grid(mode),
    distance = cells.map((a) => cells.map((b) => g.between(a, b)));
  assert.equal(new Set(cells.flat().map(String)).size, 9);
  for (const row of distance) assert(row[BOSS] <= 5);
  return distance;
}
function load(profile) {
  const { ac, stat, save, dc, hp, prime, pb, speed, atts, cls } = profile;
  return {
    cls,
    ac,
    stat,
    save,
    dc,
    hp,
    prime,
    pb,
    speed,
    atts,
    medicine: stat[4] + (profile.trained.includes('Medicine') ? pb : 0),
    slots: profile.slots,
    powers: slots.map((s) => profile.known.includes(s)),
  };
}
function party(packet, seed) {
  const options = packet.cards;
  return [
    options.Fighter[0],
    options.Barbarian[seed % 8 === 0 ? 1 : 0],
    options.Rogue[0],
    {
      cls: 'Tirion',
      hp: 202,
      ac: 18,
      stat: [5, 3, 3, 0, 3, 4],
      medicine: 3,
      save: [10, 3, 8, 0, 8, 9],
      pb: 5,
      speed: 30,
      atts: 3,
      slots: [],
      powers: [],
    },
  ];
}

// Named event streams. Rolls for another actor never advance this actor's tape.
// The per-encounter index is also recorded so that omissions can be detected.
function play(group, hero, seed, dist) {
  const records = [],
    cursor = new Map();
  const die = (who, tag, faces) => {
    const key = (who + 1) * 4096 + tag;
    let i = cursor.get(key) || 0;
    for (;;) {
      let x = (seed ^ Math.imul(key, 0x9e3779b1) ^ Math.imul(++i, 0x85ebca77)) >>> 0;
      x = Math.imul(x ^ (x >>> 16), 0x7feb352d);
      x = Math.imul(x ^ (x >>> 15), 0x846ca68b);
      x = (x ^ (x >>> 16)) >>> 0;
      if (x >= 4294967296 - (4294967296 % faces)) continue;
      cursor.set(key, i);
      const face = (x % faces) + 1;
      records.push([0, who, tag, i, faces, face]);
      return face;
    }
  };
  function total(id, tag, n, faces, blessing = false) {
    let sum = 0;
    for (let i = 0; i < n; i++) {
      const value = die(id, tag, faces);
      sum += blessing && value <= 2 ? die(id, tag + 1000, faces) : value;
    }
    return sum;
  }
  const members = [...group, hero].map((p, i) => ({
    i,
    p,
    hp: p.hp,
    max: p.hp,
    fatigue: 0,
    dead: false,
    down: false,
    success: 0,
    fails: 0,
    stable: false,
    ward: false,
    react: true,
    reckless: false,
    damage: 0,
    impact: 0,
  }));
  const priest = members[HERO],
    reserve = hero.cls === 'Ref';
  let round = 0,
    turn = 0,
    boss = 500,
    actions = 4,
    winter = true,
    burst = false,
    defile = true,
    curse = null,
    quaked = false,
    final = false;
  let surge = 2,
    reroll = 3,
    luck = true,
    blessing = false,
    relentless = 10,
    raging = false;
  const remaining = hero.slots.slice();
  function pay(spell, rank) {
    assert(hero.powers[spell] && remaining[rank - 1] > 0);
    remaining[rank - 1]--;
    records.push([1, turn, spell, rank, remaining[rank - 1]]);
  }
  if (!reserve) {
    // Two unopposed preparation actions out of sight. Never assume a free ward.
    if (hero.powers[0] && remaining[4]) {
      pay(0, 5);
      for (const i of [0, 1, 4]) {
        members[i].max += 20;
        members[i].hp += 20;
      }
    }
    if (hero.powers[1] && remaining[3]) {
      pay(1, 4);
      priest.ward = true;
    }
  }
  function check(a, attr, dc, tag) {
    if (!a.hp && attr === 1) return false;
    const roll = () => {
      let n = die(a.i, tag, 20);
      if (attr === 1 && a.i === 1 && a.hp) n = Math.max(n, die(a.i, tag, 20));
      return (
        n +
        a.p.save[attr] -
        a.fatigue * 2 +
        (blessing && [0, 1, 2].includes(a.i) ? die(a.i, tag + 200, 4) : 0)
      );
    };
    let x = roll();
    if (x < dc && a.i === 0 && reroll && a.hp) {
      reroll--;
      x = roll() + 20;
    }
    records.push([2, turn, a.i, attr, x, dc]);
    return x >= dc;
  }
  function restore(a, n) {
    assert(!a.dead && n > 0);
    a.hp = Math.min(a.hp + n, a.max);
    a.stable = false;
    a.fails = a.success = 0;
    records.push([3, turn, a.i, n, a.hp]);
  }
  function hurt(a, n, critical = false) {
    if (a.dead || !n) return;
    const old = a.hp;
    if (!old) {
      a.stable = false;
      a.fails += critical ? 2 : 1;
      if (n >= a.max || a.fails >= 3) a.dead = true;
    } else {
      a.hp = Math.max(0, old - n);
      if (!a.hp && a.ward) {
        a.ward = false;
        a.hp = 1;
      }
      if (!a.hp && n - old >= a.max) a.dead = true;
      if (!a.hp && !a.dead && a.i === 1 && raging) {
        if (check(a, 2, relentless, 15)) a.hp = 40;
        relentless += 5;
      }
      if (!a.hp) {
        a.down = true;
        if (a.i === 1) raging = false;
      }
      if (
        a.i === HERO &&
        blessing &&
        (!a.hp || !check(a, 2, Math.min(30, Math.max(10, Math.floor(n / 2))), 14))
      )
        blessing = false;
    }
    records.push([4, turn, a.i, old, n, a.hp, a.fails, a.dead]);
  }
  function deal(a, n) {
    const before = boss;
    a.damage += Math.min(n, boss);
    boss = Math.max(0, boss - n);
    records.push([5, turn, a.i, n, boss]);
    if (!quaked && before > 250 && boss <= 250) {
      quaked = true;
      for (const v of members)
        if (!v.dead && !check(v, 1, 23, 16)) {
          v.down = true;
          if (v.i === HERO) blessing = false;
        }
      records.push([6, turn]);
    }
    if (!final && before > 125 && boss <= 125) burst = true;
  }
  const awake = () => members.filter((a) => a.hp > 0 && !a.dead);
  function snow(special) {
    records.push([7, turn, special, actions]);
    if (actions > 0) actions--;
    winter = false;
    const n = total(BOSS, 23, 7, 6);
    for (const a of members)
      if (!a.dead && dist[BOSS][a.i] <= 30) {
        const ok = check(a, 2, 23, 17);
        hurt(a, ok ? Math.floor(n / 2) : n);
        if (!ok && !a.dead && ++a.fatigue >= 6) {
          a.dead = true;
          a.hp = 0;
        }
      }
  }
  // A legal, bounded enemy policy. Ice Burst is also a melee attack.
  // Decline the optional push. No unmodeled Frostmourne branch scores here.
  function strike() {
    const choices = awake().sort((a, b) => b.impact - a.impact || b.damage - a.damage || a.i - b.i);
    if (!choices.length) return;
    const a = choices[0];
    let face = die(BOSS, 19, 20);
    if ((a.down || a.reckless) && a.i !== 2) face = Math.max(face, die(BOSS, 19, 20));
    const hit = face === 20 || (face !== 1 && face + 15 >= a.p.ac);
    records.push([8, turn, a.i, face, hit]);
    if (!hit) return;
    let n = total(BOSS, 21, face === 20 ? 18 : 9, 8);
    if (a.i === 2 && a.react) {
      n = Math.floor(n / 2);
      a.react = false;
    }
    hurt(a, n, face === 20);
  }
  function magic(spell, rank) {
    if (!hero.powers[spell] || !remaining[rank - 1]) return false;
    if (defile && (reaction === 'repeat' || curse === null) && dist[HERO][BOSS] <= 60) {
      defile = false;
      if (!check(priest, 2, 23, 37)) {
        curse = turn;
        records.push([9, turn, spell]);
        return true;
      }
    }
    pay(spell, rank);
    const wounded = members
      .filter((v) => !v.dead && v.hp < v.max)
      .sort((a, b) => a.hp / a.max - b.hp / b.max || Number(a.stable) - Number(b.stable) || a.i - b.i);
    if (spell === 5) {
      let hp = 700;
      for (const a of wounded) {
        if (!hp) break;
        const n = Math.min(hp, a.max - a.hp);
        restore(a, n);
        hp -= n;
        priest.impact += n;
      }
    } else if (spell === 4 || spell === 3) {
      const n = spell === 4 ? 70 + 10 * (rank - 6) : total(HERO, 35, 2 * rank, 4) + hero.prime;
      restore(wounded[0], n);
      priest.impact += n;
    } else if (spell === 2) blessing = true;
    return true;
  }
  function deathCheck(a) {
    const i = a.i;
    if (!a.hp && !a.stable && !a.dead) {
      const x = die(i, 38, 20);
      if (x === 20) restore(a, 1);
      else if (x !== 1 && x - 2 * a.fatigue + (i < 3 && blessing ? die(i, 39, 4) : 0) >= 10) {
        if (++a.success === 3) {
          a.stable = true;
          a.success = a.fails = 0;
        }
      } else {
        a.fails += x === 1 ? 2 : 1;
        if (a.fails >= 3) a.dead = true;
      }
    }
  }
  function act(a) {
    const i = a.i;
    a.impact = 0;
    a.react = true;
    a.reckless = false;
    deathCheck(a);
    if (!a.hp || a.dead) return;
    if (a.down && a.p.speed - a.fatigue * 5 > 0) {
      a.down = false;
      records.push([10, turn, i]);
    }
    if (i === HERO && !reserve) {
      const wounded = members.filter((v) => !v.dead && v.hp < v.max);
      const need = wounded.reduce((s, v) => s + v.max - v.hp, 0);
      if (need >= 240 && magic(5, 9)) return;
      if (wounded.some((v) => !v.hp) && magic(3, 1)) {
        // Bonus Action. Only an ordinary weapon attack follows.
      } else {
        if (wounded.some((v) => 2 * v.hp <= v.max) && magic(4, 6)) return;
        if (!blessing && magic(2, 1)) return;
      }
    }
    let attacks = a.p.atts;
    if (i === 0 && surge) {
      attacks *= 2;
      surge--;
    }
    if (i === 1) {
      a.reckless = true;
      raging = true;
    }
    for (let n = 0; n < attacks && boss > 0; n++) {
      let face = die(i, 30, 20);
      if (a.reckless !== a.down) face = (a.down ? Math.min : Math.max)(face, die(i, 30, 20));
      const mod = i === 3 ? 13 : a.p.pb + (i === 0 || i === 2 ? a.p.stat[1] : a.p.stat[0]);
      let hit =
        face === 20 ||
        (face !== 1 && face + mod - 2 * a.fatigue + (i < 3 && blessing ? die(i, 31, 4) : 0) >= 20);
      if (!hit && i === 2 && luck) {
        face = 20;
        hit = true;
        luck = false;
      }
      records.push([11, turn, i, n, face, hit]);
      if (!hit) continue;
      const m = face === 20 ? 2 : 1;
      let amount;
      if (i === 3) amount = total(i, 32, 2 * m, 6) + 8 + total(i, 33, 7 * m, 10);
      else {
        const ability = i === 0 || i === 2 ? a.p.stat[1] : a.p.stat[0];
        amount = total(i, 32, m, i === 1 ? 12 : i === HERO ? 6 : 8, true) + ability + (i === 1 ? 4 : 0);
        if (i === 2 && !a.down && members.some((z) => z.i !== i && z.hp && dist[z.i][BOSS] <= 5))
          amount += total(i, 33, 10 * m, 6, true);
      }
      deal(a, Math.max(0, amount));
      a.impact += amount;
    }
  }
  function endCurse(i) {
    if (i === HERO && curse !== null && curse < turn) {
      curse = null;
      const n = total(BOSS, 22, 2, 10);
      for (const a of members) if (dist[HERO][a.i] <= 10) hurt(a, n);
    }
  }
  let last = null;
  const initiative = [
    ...members.map((a) => [
      a.i,
      a.p.stat[1] + (a.i === 1 ? Math.max(die(a.i, 1, 20), die(a.i, 1, 20)) : die(a.i, 1, 20)),
    ]),
    [BOSS, 18 + die(BOSS, 1, 20)],
  ];
  initiative[3][1] += 5;
  initiative.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  records.push([12, initiative]);
  outer: for (round = 1; round <= 15; round++) {
    for (const [i] of initiative) {
      if (!boss || !members.some((a) => !a.dead)) break outer;
      if (i !== BOSS && members[i].dead) continue;
      turn++;
      last = i;
      if (i === BOSS) {
        actions = 4;
        winter = true;
        defile = true;
        strike();
        strike();
      } else {
        act(members[i]);
        endCurse(i);
        if (boss && burst && !final) {
          final = true;
          burst = false;
          snow(true);
        } else if (boss && actions) {
          if (winter) snow(false);
          else if (awake().length) {
            actions--;
            strike();
          }
        }
      }
    }
  }
  // The written release follows death. Record only a witnessed, completed
  // investiture when a living officiant remains in this uncontested ending.
  const released = boss === 0;
  let officiant = null;
  const custody = [];
  if (released) {
    // Declared unobstructed ending, after the host's death. Preserve a pending
    // Defile or a last-chance rescue rather than fast-forwarding through harm.
    custody.push(['release']);
    // Advance initiative from the actual killing blow. A dead target whose
    // remaining curse has no active turn is unresolved, never silently cleared.
    records.push([13, turn, 'release']);
    defile = false;
    const unsettled = () => members.some((a) => !a.hp && !a.dead && !a.stable);
    const pending = () => curse !== null || unsettled() || awake().some((a) => a.down);
    let pos = initiative.findIndex((q) => q[0] === last);
    for (let t = 0; t < initiative.length * 10 && pending(); t++) {
      pos = (pos + 1) % initiative.length;
      const i = initiative[pos][0];
      if (i === BOSS || members[i].dead) continue;
      turn++;
      const a = members[i];
      if (!a.hp) deathCheck(a);
      if (a.hp) {
        if (a.down && a.p.speed - 5 * a.fatigue > 0) a.down = false;
        const injured = members.filter((v) => !v.dead && !v.hp && !v.stable);
        if (injured.length) {
          const cast =
            i === HERO && !reserve && ((injured.length > 1 && magic(5, 9)) || magic(3, 1) || magic(4, 6));
          const target = injured.find((v) => dist[v.i][i] <= 5);
          if (!cast && target) {
            const result = die(i, 44, 20) + a.p.medicine - 2 * a.fatigue;
            if (result >= 10) {
              target.stable = true;
              target.success = 0;
              target.fails = 0;
            }
            records.push([15, turn, i, target.i, result]);
          }
        }
      }
      endCurse(i);
      if (priest.dead && curse !== null && !unsettled()) break;
    }

    if (curse === null && !members.some((a) => a.hp === 0 && !a.dead && !a.stable)) {
      const candidates = awake()
        .filter((a) => !a.down && a.p.speed - 5 * a.fatigue >= 5)
        .sort((a, b) => Number(b.i === 3) - Number(a.i === 3) || a.i - b.i);
      // Each bearer is within reach of the corpse. Two hands can be freed
      // after combat. The occupied spaces of allies never give free passage.
      const goal = [0, -15],
        busy = new Set(stands.map(String));
      const key = ([x, y]) => x + ',' + y;
      for (const a of candidates) {
        const open = [stands[a.i]],
          from = new Map([[key(stands[a.i]), null]]);
        for (let k = 0; k < open.length && !from.has(key(goal)); k++) {
          const [x, y] = open[k];
          for (const [dx, dy] of [
            [0, -5],
            [-5, 0],
            [5, 0],
            [0, 5],
          ]) {
            const cell = [x + dx, y + dy],
              code = key(cell);
            if (from.has(code) || busy.has(code) || Math.max(...cell.map(Math.abs)) > 15) continue;
            if ([0, 5].includes(cell[0]) && [0, 5].includes(cell[1])) continue;
            from.set(code, open[k]);
            open.push(cell);
          }
        }
        if (!from.has(key(goal))) continue;
        const path = [];
        for (let t = goal; t; t = from.get(key(t))) path.push(t);
        path.reverse();
        const speed = a.p.speed - 5 * a.fatigue;
        const steps = Math.ceil(((path.length - 1) * 5) / speed);
        // The agreed recipient is at (0,-20) on this safe branch only.
        custody.push(['take', a.i], ['carry', path, steps], ['accept', 'Bolvar'], ['place', a.i, 'Bolvar']);
        officiant = a;
        break;
      }
    }
  }
  const crowned = !!officiant;
  records.push([14, turn, custody]);
  const end = [
    boss,
    Math.min(round, 15),
    released,
    officiant?.i ?? null,
    crowned,
    custody,
    remaining,
    surge,
    reroll,
    luck,
    actions,
    quaked,
    final,
    curse,
    blessing,
    members.map((a) => [
      a.hp,
      a.max,
      a.dead,
      a.stable,
      a.fatigue,
      a.ward,
      a.down,
      a.success,
      a.fails,
      a.react,
      a.damage,
    ]),
  ];
  return [end, digest(records), records.length];
}
function run(packet, seed, mode, fast) {
  const positions = boards[mode];
  const group = party(packet, seed);
  const all = [...packet.cards.Cleric, packet.cards.Ref[0]];
  const memo = new Map(),
    results = [];
  for (const h of all) {
    // The policy can ask every spell in powers, including an unsuccessful attempt.
    // Compare all relevant fields, without using the label, the outcome, or a digest as a key.
    const key = fast ? JSON.stringify(h) : null;
    if (!fast || !memo.has(key)) memo.set(key, play(group, h, seed, positions));
    results.push(memo.get(key));
  }
  return { runs: fast ? memo.size : all.length, results };
}
const boards = { square: board('square'), alternating: board('alternating') };
const [file, path, offset, stride, request, reaction] = process.argv.slice(2);
assert.ok(['repeat', 'hold'].includes(reaction));
const source = JSON.parse(readFileSync(file));
const packet = {
  cards: Object.fromEntries(
    Object.entries(source).map(([name, list]) => [name, list.map((l) => load(l.profile))]),
  ),
};

const todo = Array.from({ length: 572 }, (_, j) => j).filter((j) => j % Number(stride) === Number(offset));
const start = performance.now();
const rows = [];
let count = 0;
for (const index of todo) {
  const seed = (index < 286 ? 58222001 : 60077001) + (index % 286);
  for (const mode of ['square', 'alternating']) {
    const result = run(packet, seed, mode, request === 'shared');
    rows.push([seed, mode, result.results]);
    count += result.runs;
  }
}
const duration = performance.now() - start;
writeFileSync(path, JSON.stringify(rows), { flag: 'wx' });
console.log(
  JSON.stringify({ duration, count, boards, cards: packet.cards.Cleric.map(digest), size: rows.length }),
);
