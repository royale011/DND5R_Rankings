// All HP, concentration, temporary HP, reaction and spell-slot changes land
// on the enrolled characters. Only enemies belong to the encounter.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { space, footprint, PAD, mount, ceiling } from './contest_space.mjs';
import { line } from './grid_geometry.mjs';
import { faces } from './reach_contact.mjs';

export function stream(seed) {
  const counts = new Map();
  return (tag, n) => {
    assert.ok(Number.isSafeInteger(n) && n >= 2 && n <= 100);
    const index = 1 + (counts.get(tag) ?? 0);
    counts.set(tag, index);
    for (let retry = 0; retry < 32; retry++) {
      const key = JSON.stringify(['2D/contest-v1', seed, tag, index, n, retry]);
      const word = createHash('sha256').update(key).digest().readUInt32BE(0);
      if (word < 2 ** 32 - (2 ** 32 % n)) return (word % n) + 1;
    }
    throw Error('die stream exhausted');
  };
}

// A traveller who has left B13 retains the last local point for the
// movement log. Exclude that point before checking any area or HP.
export function onField(u) {
  return !u.escaped && (u.hp > 0 || (u.pc && !u.actor.dead));
}
export const bossName = 'Sablewing';
export const dragonDead = (units) => units.find((u) => u.id === bossName).hp === 0;
export const won = (units) => units.length === 4 && dragonDead(units) && units.every((u) => u.hp === 0);
export function initiative(seed, entry, group) {
  const rows = entry.rolls.map((v) => ({ ...v }));
  for (const [role, unit] of Object.entries(group)) {
    if (rows.some((t) => t.role === role)) continue;
    const face = faces(seed, role),
      mod = unit.actor.p.stat[1];
    rows.push({ role, face, mod, total: face + mod, index: rows.length });
  }
  assert.ok(
    rows.length === Object.keys(group).length + 2 && new Set(rows.map((t) => t.role)).size === rows.length,
  );
  return rows.sort((a, b) => b.total - a.total || a.index - b.index);
}

export function contest({ seed, rule, crew, entry, focus, offTurn, heal }) {
  const geometry = space(rule);
  const { distance, gap, screens } = geometry;
  const tape = [],
    die = stream(seed);
  let round = 0,
    owner = null,
    tempo = 0;
  const record = (kind, ...data) => tape.push([round, owner, kind, ...data]);
  const roll = (key, n) => die(round + '/' + owner + '/' + key, n);
  const dice = (key, n, d) => Array.from({ length: n }, () => roll(key, d));
  const sum = (ds) => ds.reduce((n, x) => n + x, 0);
  const heroes = Object.entries(crew).map(([role, u]) => {
    const actor = u.actor;
    const basic = ['Guide', 'Guard'].includes(actor.p.cls);
    return {
      pc: true,
      role,
      id: u.id,
      actor,
      form: u.form ?? null,
      source: u.source ?? null,
      point: [...(u.point ?? PAD[role])],
      sheltered: u.sheltered,
      escaped: false,
      get hp() {
        return actor.hp;
      },
      get ac() {
        return this.form ? 12 : actor.p.ac + (this.shield ? 5 : 0);
      },
      get save() {
        return this.form ? [6, 2, 4, -3, 1, -2] : basic ? actor.p.stat : actor.p.save;
      },
      get max() {
        return actor.p.hp;
      },
    };
  });
  const [boss, ...mantles] = [
    {
      id: bossName,
      point: [...mount],
      hp: 195,
      max: 195,
      ac: 19,
      save: [6, 7, 5, 2, 6, 4],
      resists: 4,
      legend: 4,
      breath: true,
    },
    ...ceiling.map((p, i) => ({
      id: 'mantle-' + i,
      hp: 22,
      max: 22,
      ac: 11,
      save: [3, 1, 1, -4, 0, -3],
      point: [...p],
      aura: true,
    })),
  ];
  const foes = [boss, ...mantles],
    units = [...heroes, ...foes],
    by = (id) => units.find((u) => u.id === id);
  const live = (xs) => xs.filter((x) => x.hp > 0 && !x.escaped);
  const present = () => heroes.filter((u) => !u.escaped);
  const alive = () => live(heroes);
  const dark = (p) => live(mantles).some((v) => v.dark && rule.distance(v.point, p) <= 15);
  const eyes = (u, v) => {
    if (!u.hp || u.escaped || v.escaped || screens(u, v)) return false;
    if (!u.pc && distance(u, v) <= 60) return true;
    if ((!u.pc && u !== boss) || attached(u).some((w) => w.covers)) return false;
    return !line(u.point, v.point).some(dark);
  };
  const tired = (u) => (u.pc && !breathing(u) ? (u.air ?? 0) * 2 : 0);
  const attached = (u) => live(mantles).filter((m) => m.on === u.id);
  const breathing = (u) => !attached(u).some((m) => m.covers);
  const state = () =>
    units.map((u) => [
      u.id,
      u.hp,
      u.pc ? u.actor.temp : 0,
      u.pc ? u.actor.dead : false,
      u.pc ? u.escaped : false,
      u.pc ? u.actor.con || null : u.dark ? 'darkness' : null,
      [...u.point],
    ]);
  const sortBy = (list, f) => [...list].sort((a, b) => f(a) - f(b) || a.id.localeCompare(b.id));
  const order = initiative(seed, entry, crew);
  const initial = state();
  function save(u, index, dc, source, disadv = false) {
    const advantage = index === 1 && u.dodge;
    const bias = Number(!!advantage) - Number(!!disadv);
    const rs = dice(u.id + '/' + source + '/save', bias ? 2 : 1, 20);
    const penalty = index === 2 && u.static && source === 'aura' ? roll('muddled', 6) : 0;
    const mod = u.save[index] - tired(u);
    const result = (bias > 0 ? Math.max(...rs) : Math.min(...rs)) + mod - penalty >= dc;
    const legendary = !result && u === boss && boss.resists > 0;
    if (legendary) boss.resists--;
    record('save', u.id, source, index, rs, mod, penalty, dc, result, legendary, bias);
    return legendary || result;
  }
  function release() {
    for (const u of heroes.filter((v) => v.form)) {
      if (!u.actor.temp || !u.hp || by(u.source).actor.con !== 'Polymorph') {
        u.actor.temp = 0;
        u.form = null;
        if (by(u.source).actor.con === 'Polymorph') by(u.source).actor.con = '';
        record('revert', u.id);
      }
    }
    for (const m of mantles)
      if (m.hp === 0) {
        m.dark = false;
        m.on = null;
      }
    for (const u of heroes) if (breathing(u)) u.air = 0;
  }
  function harm(u, points, source) {
    assert.ok(!u.escaped || source === 'occupied', 'off-field encounter damage');
    assert.ok(Number.isInteger(points) && points >= 0);
    if (!u.hp) {
      assert.ok(u.pc && !u.actor.dead);
      if (points > 0) {
        const a = u.actor;
        a.stable = false;
        a.failures++;
        if (points >= u.max || a.failures >= 3) a.dead = true;
        record('injury', u.id, points, a.failures, a.dead);
      }
      return;
    }
    const hp = u.hp,
      buffer = u.pc ? u.actor.temp : 0;
    if (u.pc) {
      const a = u.actor;
      const local = {
        die: (n) => roll('concentration/' + u.id, n),
        test: (dc, mod) => {
          const ds = dice(u.id + '/con', u.insects ? 2 : 1, 20);
          record('concentration', u.id, dc, mod, ds);
          return Math.min(...ds) + mod - tired(u) >= dc;
        },
      };
      a.hit(points, local);
    } else {
      u.hp = Math.max(0, hp - points);
      if (u.dark && u.hp > 0 && points && !save(u, 2, Math.max(10, Math.floor(points / 2)), 'aura'))
        u.dark = false;
    }
    record('hit', u.id, source, points, hp, u.hp, buffer, u.pc ? u.actor.temp : 0);
    if (!u.hp) record('down', u.id);
    release();
  }
  function swing(
    u,
    v,
    name,
    bonus,
    number,
    sides,
    add,
    { ranged = false, extra = false, edge = false } = {},
  ) {
    assert.ok(u.hp > 0 && v.hp > 0 && !u.escaped && !v.escaped);
    const advantage = edge || !eyes(v, u);
    const disadvantage =
      (v.dodge && eyes(v, u)) ||
      !eyes(u, v) ||
      u.mock ||
      (ranged && live(u.pc ? foes : heroes).some((x) => distance(x, u) <= 5 && eyes(x, u)));
    u.mock = false;
    const bias = Number(!!advantage) - Number(!!disadvantage);
    const rs = dice(u.id + '/' + name + '/attack', bias ? 2 : 1, 20);
    const natural = bias > 0 ? Math.max(...rs) : Math.min(...rs);
    const attack = natural + bonus - tired(u) - (u.static ? roll('static', 6) : 0);
    const ac = v.ac;
    if (
      natural !== 20 &&
      natural !== 1 &&
      attack >= ac &&
      attack < ac + 5 &&
      v.pc &&
      !v.shield &&
      v.actor.react &&
      breathing(v) &&
      offTurn(v.id, 'Shield')
    ) {
      v.shield = true;
      record('shield', v.id, ac, v.ac);
    }
    const hit = natural === 20 || (natural !== 1 && attack >= v.ac);
    record('attack', u.id, v.id, name, rs, bias, attack, v.ac, hit);
    if (hit) {
      const mult = natural === 20 ? 2 : 1;
      const damage = dice(u.id + '/' + name + '/damage', number * mult, sides);
      if (extra) damage.push(...dice('acid', mult, 8));
      record('dice', name, damage, add);
      harm(v, sum(damage) + add, name);
    }
    return { hit, bias };
  }
  function fly(u, goal, feet, reach) {
    if (u.on) return;
    const path = geometry.advance(
      u,
      goal,
      units.filter((v) => !v.escaped),
      feet,
      reach,
      true,
    );
    record('flight', u.id, path);
  }
  function nearest(u, choices) {
    return sortBy(choices, (v) => distance(u, v))[0];
  }
  function victim() {
    const visible = alive().filter((u) => eyes(boss, u));
    const near = visible.filter((v) => distance(boss, v) <= 10);
    const inReach = near.length ? near : visible;
    if (focus === 'caster') return sortBy(inReach, (u) => Number(!u.revealed) * 100 + distance(boss, u))[0];
    return nearest(boss, inReach);
  }
  function rend() {
    const v = victim();
    if (v && distance(boss, v) <= 10) swing(boss, v, 'rend', 11, 2, 6, 6, { extra: true });
  }
  function dragon() {
    boss.legend = 4;
    boss.cloud = false;
    if (!boss.breath) {
      const d = roll('breath-recharge', 6);
      boss.breath = d >= 5;
      record('recharge', d);
    }
    // The sound and the disputed object identify the entrance area. The
    // dragon must first come around the screen to acquire a target.
    const seen = victim();
    const gate = { point: PAD.pilot };
    if (!seen || distance(boss, seen) > 10) fly(boss, seen ?? gate, 80, 10);
    const rays = [];
    for (const target of alive().filter((u) => eyes(boss, u) && distance(boss, u) <= 60)) {
      const ray = geometry.ray(boss, target, 60);
      const targets = units.filter(
        (u) =>
          onField(u) &&
          u !== boss &&
          !screens(boss, u) &&
          geometry.lineHits(ray, u),
      );
      if (targets.includes(target) && targets.every((u) => u.pc)) rays.push({ ray, targets });
    }
    rays.sort((a, b) => b.targets.length - a.targets.length);
    if (boss.breath && rays.length) {
      const { ray, targets } = rays[0];
      const ds = dice('breath', 12, 8);
      record(
        'breath',
        ray,
        targets.map((t) => t.id),
        ds,
      );
      boss.breath = false;
      for (const u of targets)
        harm(u, Math.floor(sum(ds) / (u.hp && save(u, 1, 18, 'breath') ? 2 : 1)), 'breath');
    } else for (let i = 0; i < 3; i++) rend();
    boss.mock = false;
  }
  function legendary() {
    if (!boss.hp || !boss.legend || !alive().length) return;
    const v = victim();
    if (!v) return;
    if (!boss.cloud && distance(boss, v) <= 120) {
      boss.cloud = true;
      boss.legend--;
      record('legend', 'insects', v.id, boss.legend);
      if (!save(v, 1, 17, 'insects')) {
        const ds = dice('insects', 4, 10);
        record('dice', 'insects', ds, 0);
        harm(v, sum(ds), 'insects');
        v.insects = true;
      }
    } else if (distance(boss, v) <= 10) {
      boss.legend--;
      record('legend', 'pounce', v.id, boss.legend);
      rend();
    }
  }
  function mantle(m) {
    const seen = alive().filter((v) => eyes(m, v));
    const goal = m.on ? by(m.on) : (nearest(m, seen) ?? { point: PAD.pilot });
    if (!m.on) fly(m, goal, 30, 5);
    const target = m.on
      ? by(m.on)
      : nearest(
          m,
          alive().filter((v) => eyes(m, v)),
        );
    if (m.aura && target && distance(m, target) <= 45) {
      m.dark = true;
      m.aura = false;
      record('darkness', m.id);
    } else if (target?.hp && distance(m, target) <= 5) {
      const { hit, bias } = swing(m, target, 'crush', 5, 1, 6, 3, { edge: !!m.on });
      if (hit) {
        m.on = target.id;
        m.point = [...target.point];
        m.covers = !!(m.covers || (bias > 0 && !target.form));
        record('attach', m.id, target.id, m.covers);
      }
    }
    m.mock = false;
  }
  function enemy(u) {
    if (!u.hp || !alive().length) return;
    if (u === boss) dragon();
    else mantle(u);
    if (u.static && (round >= u.static || save(u, 3, 17, 'muddled'))) u.static = null;
  }
  function start(u) {
    owner = u.id;
    if (!u.pc) return;
    u.shield = false;
    u.dodge = false;
    if (breathing(u)) u.air = 0;
    if (!u.hp && !u.actor.dead && !u.actor.stable) {
      const d = roll(u.id + '/death', 20);
      const a = u.actor;
      if (tired(u) && d !== 20 && d !== 1) {
        if (d - tired(u) >= 10) a.successes++;
        else a.failures++;
        a.dead = a.failures >= 3;
        a.stable = a.successes >= 3;
      } else a.deathSave({ die: () => d });
      record('death', u.id, d, a.hp, a.successes, a.failures, a.dead, tired(u));
    }
  }
  function end(u) {
    if (u.pc) {
      u.insects = false;
      if (!breathing(u) && !u.escaped && !u.actor.dead) {
        u.air = (u.air ?? 0) + 1;
        record('air', u.id, u.air);
        if (u.air >= 6) {
          u.actor.hp = 0;
          u.actor.dead = true;
          u.actor.con = '';
          release();
        }
      } else u.air = 0;
    }
    if (u !== boss) legendary();
  }
  function leave(ids) {
    for (const id of ids) {
      const u = by(id);
      assert.ok(u?.pc && u.hp && !u.escaped && !attached(u).length);
      u.escaped = true;
    }
    record('left', ids);
  }
  function next(r) {
    round = r;
    tempo++;
    owner = null;
    record('round', tempo, state());
  }
  function reveal() {
    return {
      order,
      initial,
      tape,
      final: state(),
      round,
      defeated: foes.filter((u) => !u.hp).map((u) => u.id),
      victory: won(foes),
      slain: dragonDead(foes),
    };
  }
  return {
    geometry,
    record,
    roll,
    dice,
    tired,
    sum,
    units,
    heroes,
    alive,
    present,
    boss,
    foes,
    live,
    by,
    attached,
    breathing,
    order,
    eyes,
    release,
    save,
    harm,
    swing,
    start,
    end,
    enemy,
    leave,
    next,
    reveal,
    heal,
    rule,
    sortBy,
    distance,
    gap,
    get round() {
      return round;
    },
  };
}
