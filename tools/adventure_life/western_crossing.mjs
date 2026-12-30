// The western lane is a conditional route. Hearing the fight is not receipt
// of a flood order. An actor already up the slope must pay to return.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { createHash } from "node:crypto";
import { gzipSync, gunzipSync } from "node:zlib";
import { data, link } from "./company.mjs";
import { guardSpell } from "./road.mjs";
import { lamp } from "./lantern.mjs";
import { corners } from "./acid.mjs";
import { prepare, assets } from "./west_arrival.mjs";
const { face } = await link("outpost_gate");
const { peer } = await link("field_picker");
const { labelled, receipt } = await link("well_dice");
const U = process.env.MTH,
  boardName = "adventure/return_map.mjs";
const file = resolve(U, boardName);
const hash = (b) => createHash("sha256").update(b).digest("hex");
assert.equal(
  hash(readFileSync(file)),
  JSON.parse(readFileSync(resolve(U, "manifest.json")))[boardName],
);
const map = await import(pathToFileURL(file));
const stamp = (v) => hash(JSON.stringify(v));
const allowRestore = (process.env.WEST_LIGHT ?? "restore") === "restore";
const approach = process.env.WEST_PAUSE === "actual" ? "rested" : "first";
const upstream = (j) =>
  JSON.parse(
    gunzipSync(
      readFileSync(
        resolve(process.env.RIDGE, approach, process.env.LIFE_FORK, j + ".gz"),
      ),
    ),
  );
const eq = (p, q) => p[0] === q[0] && p[1] === q[1];
const pathToTop = [6, 5],
  edge = [9, 6],
  turnoff = [10, 6],
  bank = [11, 6];
const all = [turnoff, bank, [11, 7], [12, 7]];
const bridge = [
  [14, 4, 4],
  [15, 5, 4],
  [16, 6, 4],
  [17, 6, 4],
  [18, 7, 4],
  [19, 7, 4],
];
const rows = ["serpent", "bridge", "pool"];
const plus = (arr) => arr.reduce((a, b) => a + b, 0);
const live = (a) => a.hp > 0 && !a.dead;
export function play(
  u,
  r,
  pass,
  seed,
  sources,
  continueWith = null,
  past = null,
) {
  const { persons: p, clock } = u;
  const now = () => clock.now - r.arrival;
  const fromBill = u.receipts.length,
    fromTape = receipt().length;
  const stat = sources.edition[r.edition];
  const entered = now();
  const before = p.map(assets);
  assert.deepEqual(before, pass.party);
  const grid = r.ruler;
  const distance = (p, q) => {
    const d = [0, 1, 2]
      .map((k) => Math.abs((p[k] ?? 0) - (q[k] ?? 0)))
      .sort((a, b) => a - b);
    return (
      Math.max(...d) * 5 +
      (grid === "alternating" ? 5 * Math.floor(d[1] / 2) : 0)
    );
  };
  const alive = () => p.filter((v) => live(v.a));
  const standing = () => p.filter((v) => !v.a.dead);
  const id = (w) => w.id;
  const who = (k) => p.find((w) => w.id === k);
  const order = p
    .slice()
    .sort(
      (x, y) =>
        y.a.p.mod.Perception - x.a.p.mod.Perception ||
        y.h.ac - x.h.ac ||
        x.i - y.i,
    );
  const leader = order[0];
  const source = lamp(p, pass.light, now);
  source.arrange(clock, leader);
  const pace = 6 * Math.ceil(40 / Math.min(...p.map((w) => w.a.p.speed)));
  for (const [i, w] of order.entries()) {
    w.pos = all[i];
    w.path = null;
    w.prone = w.dodge = w.shield = false;
    w.a.react = true;
  }
  clock.now += pace;
  let rd = 0,
    by = "approach",
    turn;
  const draws = [],
    log = [],
    queue = [];
  const boss = data.enemies.Goblin[r.edition];
  const snake = {
    id: "serpent",
    hp: stat.hp,
    ac: stat.ac,
    point: [8, 6],
    dex: stat.dex,
    wis: stat.wis,
    mocked: false,
  };
  const watch = {
    id: "bridge",
    hp: boss.hp,
    ac: boss.ac.ac ?? boss.ac,
    point: bridge[0],
    dex: Math.floor((boss.dex - 10) / 2),
    wis: -1,
    mocked: false,
  };
  let visibleFight = false,
    disrupted = false,
    water = null,
    spent = 0,
    alarm = null,
    lastWave = 0;
  if (past) {
    assert.ok(!past.snake && !past.water && (!past.watch || past.spent === 2));
    snake.hp = 0;
    watch.hp = past.watch;
    disrupted = past.disrupted;
    spent = past.spent;
    alarm = past.alarm;
    // Neither another flood nor a replacement snake comes with a new visit.
  }
  const active = () => standing().filter((w) => !queue.includes(w.id));
  const emit = (what, ...args) => log.push([rd, now(), by, what, ...args]);
  const addresses = new Set();
  const roll = (n, tag, k = "", j = 0) => {
    // The die size changes the mapping, not the address, in outpost_gate.
    // Only the shared falling-rock damage is supposed to be common.
    const address = JSON.stringify([rd, by, tag, k, j]);
    assert.ok(!addresses.has(address), "duplicate draw " + address);
    addresses.add(address);
    const mark = face(seed, n, "west-lane", rd, by, tag, k, j);
    draws.push([rd, by, tag, k, j, n, mark]);
    return mark;
  };
  const pool = (n, sides, tag, k = "") =>
    plus(Array.from({ length: n }, (_, j) => roll(sides, tag, k, j)));
  const lit = (point) => source.visible(distance, point, false);
  const bright = (point) => source.visible(distance, point, true);
  const reached = (w) => queue.includes(w.id);
  const washed = (w) => w.pos[1] >= 12;
  const initiative = [];
  const bonus = (w) => w.bless?.a.con === "Bless" && now() < w.bless.blessUntil;
  const notice = (w) => 10 + w.a.p.mod.Perception;
  const upland = (point) => point[0] <= 10 && point[1] <= 6;
  const canSee = (w, q) => live(w.a) && !reached(w) && lit(q) && !washed(w);
  for (const w of order) {
    by = w.id;
    const surprised = !past && notice(w) - Number(!bright(w.pos)) * 5 < 13;
    const a = roll(20, "initiative");
    const second = surprised ? roll(20, "initiative", "", 1) : a;
    initiative.push([
      w.id,
      Math.min(a, second) + w.a.p.stat[1],
      w.i,
      surprised,
    ]);
  }
  for (const [i, n] of rows.entries()) {
    by = n;
    initiative.push([
      n,
      roll(20, "initiative") + (i === 0 ? 4 : 2),
      16 + i,
      false,
    ]);
  }
  initiative.sort((a, b) => b[1] - a[1] || a[2] - b[2]);
  const seats = initiative.map((x) => x[0]);
  const began = now();
  const save = (w, index, dc, kind) => {
    if (!live(w.a) && [0, 1].includes(index)) return false;
    const face = roll(20, kind, w.id);
    const extra = bonus(w) ? roll(4, kind + "-bless", w.id) : 0;
    const pass = face + extra + w.a.p.save[index] >= dc;
    emit("save", kind, w.id, face, extra, w.a.p.save[index], dc, pass);
    return pass;
  };
  function damage(w, n, why) {
    const a = w.a,
      old = a.hp,
      temp = a.temp;
    if (a.dead || n <= 0) return;
    const d = labelled(u.day.rd[w.i], "western", rd, w.id, "harm", why);
    if (bonus(w)) d.test = (dc, mod) => d.die(20) + d.die(4) + mod >= dc;
    if (!old) {
      if (a.stable) {
        a.failures = 0;
        a.successes = 0;
      }
      a.stable = false;
      if (n >= a.p.hp || ++a.failures >= 3) a.dead = true;
    } else a.hit(n, d, true);
    if (!a.hp) {
      w.prone = true;
      source.down(w);
    }
    emit("injury", why, w.id, old, temp, n, a.hp, a.temp, a.dead);
  }
  function adjust(v, n, name) {
    const old = v.hp;
    v.hp = Math.max(0, old - n);
    if (v === snake) visibleFight = true;
    emit("impact", v.id, old, n, v.hp, name);
  }
  function spend(w, name, to) {
    const old = w.a.slots.slice();
    assert.ok(u.act(w, name, to));
    emit("cast", name, to, old, w.a.slots.slice());
  }
  function snakeTurn() {
    if (!snake.hp) return;
    if (snake.hold) {
      snake.hold = false;
      emit("halted");
      return;
    }
    const inReach = active().filter(
      (w) => live(w.a) && distance(w.pos, snake.point) <= 10,
    );
    const v = peer("serpent", rd, "disturbance", inReach, id, (w) =>
      distance(w.pos, snake.point),
    );
    if (!v) return;
    visibleFight = true;
    const adv = upland(v.pos) || v.prone;
    const edge = Number(adv) - Number(!!v.dodge || snake.mocked);
    snake.mocked = false;
    const d = [roll(20, "bite", v.id)];
    if (edge) d.push(roll(20, "bite", v.id, 1));
    const n = edge > 0 ? Math.max(...d) : Math.min(...d);
    const landed = () =>
      n === 20 || (n !== 1 && n + 6 >= v.h.ac + 5 * Number(!!v.shield));
    const prior = landed();
    if (!source.carriedBy(v) || !v.h.held("Shield")) guardSpell(u, v, prior, n);
    const hit = landed();
    let fang = 0,
      venom = 0,
      resisted = false;
    if (hit) {
      const mult = n === 20 ? 2 : 1;
      fang = pool(mult, 4, "piercing", v.id) + 4;
      if (r.edition === "MM") {
        venom = pool(3, 6, "poison", v.id);
        resisted = save(v, 2, 11, "poison-save");
        if (resisted) venom = Math.floor(venom / 2);
      } else venom = pool(mult, 8, "poison", v.id);
    }
    emit(
      "bite",
      v.id,
      d,
      edge,
      v.h.ac,
      prior,
      !!v.shield,
      hit,
      fang,
      venom,
      resisted,
    );
    if (hit) {
      const ice = !!v.agathys && v.a.temp > 0;
      damage(v, (v.a.rageOn ? Math.floor(fang / 2) : fang) + venom, "bite");
      if (ice) adjust(snake, 5, "Armor of Agathys");
    }
  }
  function floodTurn() {
    if (!water) return;
    if (rd === water.round + 1) {
      water.open = rd;
      emit("loosen", spent + 1);
      return;
    }
    if (rd !== water.round + 2) return;
    assert.equal(water.open, rd - 1);
    spent++;
    lastWave = rd;
    const risk = active().filter((v) => !upland(v.pos) && !washed(v));
    emit("flood", spent, risk.map(id));
    source.surge(risk);
    for (const w of risk) {
      if (
        (distance(w.pos, turnoff) <= 10 && save(w, 1, 10, "shelter")) ||
        save(w, 0, 15, "grip")
      )
        continue;
      const origin = w.pos;
      w.pos = [
        [9, 12],
        [8, 12],
        [9, 13],
        [8, 13],
      ][w.i];
      w.prone = true;
      emit("swept", w.id, origin, w.pos);
      damage(w, pool(2, 6, "water", w.id), "water");
    }
    water = null;
  }
  function visibleGuard(w) {
    if (!canSee(w, watch.point) || !watch.hp || !eq(watch.point, bridge[0]))
      return false;
    return notice(w) - 5 * Number(!bright(watch.point)) >= 12;
  }
  function report() {
    if (!watch.hp || spent >= 2 || !visibleFight) return;
    const dist = grid === "alternating" ? 30 : 25;
    if (!eq(watch.point, bridge[0])) {
      if (!water) {
        watch.point = bridge[0];
        emit("back-at-bridge", dist);
      }
      return;
    }
    if (water || !active().some((w) => live(w.a) && !washed(w))) return;
    if (spent && rd <= lastWave) return;
    const eyes = active().filter(visibleGuard).map(id);
    alarm = now();
    watch.point = bridge.at(-1);
    water = { round: rd };
    emit("message", spent + 1, eyes, dist);
  }
  function walk(w, dest) {
    const rank = reached(w) ? queue.indexOf(w.id) : 0;
    const path = map.trail(w.pos, dest);
    const cost = map.distance(grid, path, rank);
    if (cost > turn.left) {
      if (u.clock.turn.main || cost > turn.left + w.a.p.speed) return false;
      u.clock.turn.main = true;
      turn.left += w.a.p.speed;
      emit("dash", turn.left);
    }
    if (p.some((y) => y !== w && !reached(y) && eq(y.pos, dest))) return false;
    if (reached(w)) queue.splice(rank, 1);
    if (
      live(snake) &&
      distance(w.pos, snake.point) <= 10 &&
      distance(dest, snake.point) > 10
    )
      return false;
    turn.left -= cost;
    emit("walk", w.id, path, cost, rank, turn.left);
    w.pos = dest;
    return true;
  }
  function help(w) {
    if (!source.active()) return false;
    const a = w.a;
    const allies = standing().filter((z) => !z.a.hp && z !== w && !reached(z));
    if (!allies.length) return false;
    const plans = [];
    for (const v of allies) {
      const d = distance(w.pos, v.pos);
      const remote =
        d <= 60 &&
        lit(v.pos) &&
        !reached(w) &&
        !washed(w) &&
        u.offer(w, "Healing Word") &&
        a.bonus;
      if (remote) {
        plans.push({ v, kind: "Healing Word", cost: 0, path: null, d });
        continue;
      }
      if (washed(v) || washed(w) || (live(snake) && d > 5)) continue;
      if (reached(w) && (!disrupted || !eq(v.pos, edge))) continue;
      const rank = reached(w) ? queue.indexOf(w.id) : 0;
      const path = map.connect(w.pos, v.pos, grid, rank);
      if (
        path.paid > turn.left ||
        p.some((z) => z !== w && !reached(z) && eq(z.pos, path.end))
      )
        continue;
      if (!disrupted && path.path.some((q) => eq(q, edge))) continue;
      const kind =
        a.lay && a.bonus
          ? "Lay on Hands"
          : u.offer(w, "Cure Wounds")
            ? "Cure Wounds"
            : v.a.stable
              ? null
              : "Help";
      if (kind) plans.push({ v, kind, path, cost: path.paid, d });
    }
    const target = peer(
      w.id,
      rd,
      "aid",
      plans,
      (q) => q.v.id,
      (q) =>
        Number(q.kind === "Help") * 1000 + Number(q.v.a.stable) * 100 + q.cost,
    );
    if (!target) return false;
    const { v, kind, path, cost } = target;
    if (
      kind !== "Healing Word" &&
      w.h.held("Shield") &&
      !source.release(w, turn, "treat")
    )
      return false;
    if (path && cost && !walk(w, path.end)) return false;
    if (kind !== "Healing Word") assert.ok(distance(v.pos, w.pos) <= 5);
    let n = 0;
    if (kind === "Help") {
      u.clock.turn.main = true;
      const value = roll(20, "first-aid", v.id) + a.p.mod.Medicine;
      if (value >= 10) {
        v.a.successes = v.a.failures = 0;
        v.a.stable = true;
      }
      emit("first-aid", v.id, value, v.a.stable);
      return true;
    }
    if (kind === "Lay on Hands") {
      n = Math.min(5, a.lay);
      a.lay -= n;
      a.bonus = false;
      u.clock.turn.bonus = true;
    } else {
      spend(w, kind, v.id);
      n = pool(2, kind === "Healing Word" ? 4 : 8, "care", v.id) + a.p.prime;
    }
    v.a.hp = Math.min(v.a.p.hp, n);
    v.a.stable = false;
    v.a.successes = v.a.failures = 0;
    emit("recover", kind, v.id, distance(w.pos, v.pos), n, v.a.hp, a.lay);
    return true;
  }
  function cover(w) {
    const more = order.filter(
      (q) => !reached(q) && q !== w && live(q.a) && !washed(q),
    );
    const to = more.find((q) => eq(q.pos, turnoff));
    if (!to) return;
    if (w.h.held("Shield") && source.carriedBy(w)) return;
    if (
      to.a.hp * 2 > to.a.p.hp ||
      w.a.lay <= 0 ||
      !w.a.bonus ||
      distance(w.pos, to.pos) > 5
    )
      return;
    const cost = Math.min(w.a.lay, to.a.p.hp - to.a.hp);
    const prev = to.a.hp;
    w.a.lay -= cost;
    w.a.bonus = false;
    u.clock.turn.bonus = true;
    to.a.hp += cost;
    emit("protect", to.id, prev, cost, to.a.hp, w.a.lay);
  }
  function attack(w, v) {
    const a = w.a;
    const reach = distance(w.pos, v.point);
    if (reach > 120 || reached(w) || !lit(v.point) || washed(w)) return false;
    const angle = reach <= 5;
    const threatened =
      v === snake &&
      active().some(
        (m) =>
          live(m.a) && distance(m.pos, v.point) <= 10 && m.a.hp * 2 <= m.a.p.hp,
      );
    const index = (k) =>
      (seats.indexOf(k) - seats.indexOf(w.id) + seats.length) % seats.length;
    const ready =
      rd > 1 &&
      active().filter(
        (z) =>
          z !== w &&
          live(z.a) &&
          !washed(z) &&
          index(z.id) < index(v.id) &&
          ((z.h.ammo > 0 && z.h.held("Shortbow")) ||
            (z.a.prepared.has("Magic Missile") && z.a.slots[0] > 0) ||
            z.a.p.known.has("Sacred Flame")),
      );
    // On the first exchange the party has no observed initiative order.
    // Preserve an option for the next crisis when there is time to do so.
    const holding = source.carriedBy(w) && w.h.held("Shield");
    const missiles =
      (!holding || !data.spells["Magic Missile"].components.s) &&
      !!u.offer(w, "Magic Missile");
    const reserve = !!(
      v === snake &&
      (!threatened || (ready && ready.length > 0))
    );
    if (missiles && !a.slotTurn) {
      emit(
        "available",
        v.id,
        threatened,
        ready ? ready.map(id) : [],
        reserve,
        a.slots[0],
      );
      if (!reserve) {
        spend(w, "Magic Missile", v.id);
        adjust(v, pool(3, 4, "missiles", v.id) + 3, "Magic Missile");
        return true;
      }
    }
    const spells = [
      "Sacred Flame",
      "Vicious Mockery",
      "Eldritch Blast",
      ...(angle ? ["Shocking Grasp"] : []),
      "Ray of Frost",
      "Sorcerous Burst",
      "Produce Flame",
      "Acid Splash",
    ];
    for (const name of spells) {
      const acid=name==="Acid Splash";
      const area=acid&&u.offer(w,name)?corners({source:w,foes:[{id:v.id,pos:v.point}],protectedActors:standing(),grid,initial:v.id}):null;
      if(acid&&!area)continue;
      if (
        reach >
        (["Eldritch Blast", "Sorcerous Burst"].includes(name) ? 120 : 60)
      )
        continue;
      const previous = name === "Produce Flame" && w.flame && source.flame(w);
      if (
        !previous &&
        (!u.offer(w, name) || (name === "Produce Flame" && !a.bonus))
      )
        continue;
      if (
        data.spells[name].components.s &&
        w.h.held("Shield") &&
        source.carriedBy(w) &&
        !source.release(w, turn, "cast")
      )
        continue;
      if (!previous) spend(w, name, v.id);
      if(acid)emit("area",area);
      if (name === "Produce Flame") {
        u.clock.turn.main = true;
        w.flame = true;
      }
      if (["Sacred Flame", "Vicious Mockery", "Acid Splash"].includes(name)) {
        const ps = name === "Vicious Mockery",
          mod = ps ? v.wis : v.dex;
        const d = roll(20, "save", v.id);
        const saved = d + mod >= a.p.dc;
        emit("spell-save", v.id, name, d, mod, a.p.dc, saved);
        if (!saved) {
          if (ps) v.mocked = true;
          adjust(
            v,
            roll(name === "Sacred Flame" ? 8 : 6, "damage", v.id),
            name,
          );
        }
        return true;
      }
      const hit = attackRoll(
        w,
        v,
        name,
        a.p.prime + a.p.pb,
        name !== "Shocking Grasp",
        false,
      );
      if (hit) {
        let n = 0,
          extra = 0;
        for (let i = 0; i < hit; i++) {
          let d = roll(name === "Eldritch Blast" ? 10 : 8, "ray", v.id, i);
          n += d;
          while (name === "Sorcerous Burst" && d === 8 && extra < a.p.prime) {
            d = roll(8, "burst", v.id, extra++);
            n += d;
          }
        }
        adjust(v, n, name);
      }
      return true;
    }
    const h = w.h;
    const throwing = ["Javelin", "Handaxe", "Dagger"].find((item) =>
      h.held(item),
    );
    let bow =
      h.ammo > 0 && ["Longbow", "Shortbow"].find((item) => h.held(item));
    if (bow && !angle && !source.release(w, turn, "bow")) bow = null;
    if (!bow && !throwing && !angle) return false;
    const melee =
      angle &&
      [
        "Greataxe",
        "Longsword",
        "Spear",
        "Shortsword",
        "Scimitar",
        "Quarterstaff",
        "Mace",
        "Sickle",
        "Dagger",
      ].find((item) => h.held(item));
    let weapon = angle ? melee || "Unarmed Strike" : bow || throwing;
    if (
      (weapon === "Greataxe" || h.held("Shield")) &&
      !source.release(w, turn, "weapon")
    ) {
      if (!angle) return false;
      weapon = "Unarmed Strike";
    }
    const ranged = !angle;
    const range = { Javelin: 30, Shortbow: 80, Longbow: 150 }[weapon] ?? 20;
    if (ranged && reach > 3 * range) return false;
    const sides = {
      Greataxe: 12,
      Longsword: 8,
      Shortsword: 6,
      Spear: 6,
      Mace: 6,
      Quarterstaff: 6,
      Sickle: 4,
      Dagger: 4,
      Scimitar: 6,
      Longbow: 8,
      Shortbow: 6,
      Javelin: 6,
      Handaxe: 6,
      "Unarmed Strike": 1,
    }[weapon];
    if (angle && eq(w.pos, edge) && !disrupted) {
      balance(w, "melee");
      if (!live(a) || w.prone || !live(v)) return true;
    }
    const monk = w.cls === "Monk";
    const dex =
      monk ||
      (ranged && bow) ||
      (["Shortsword", "Dagger", "Scimitar"].includes(weapon) &&
        a.p.stat[1] > a.p.stat[0]);
    const attribute = a.p.stat[dex ? 1 : 0];
    const bonus =
      attribute + a.p.pb + (ranged && bow && w.cls === "Fighter" ? 2 : 0);
    if (ranged) {
      if (bow) h.ammo--;
      else {
        h.have.set(weapon, h.have.get(weapon) - 1);
        h.revision++;
      }
      emit("missile", weapon, bow ? h.ammo : h.have.get(weapon));
    }
    u.clock.turn.main = true;
    const n = attackRoll(w, v, weapon, bonus, ranged, ranged && reach > range);
    if (n) {
      const die = monk ? Math.max(6, sides) : sides;
      const damage = die === 1 ? 1 : pool(n, die, "weapon", v.id);
      const sneak =
        w.cls === "Rogue" &&
        ["Shortbow", "Shortsword", "Dagger"].includes(weapon) &&
        active().some(
          (q) => q !== w && live(q.a) && distance(q.pos, v.point) <= 5,
        ) &&
        !(ranged && live(snake) && distance(w.pos, snake.point) <= 5);
      adjust(
        v,
        Math.max(
          0,
          damage + attribute + (sneak ? pool(n, 6, "sneak", v.id) : 0),
        ),
        weapon,
      );
    }
    return true;
  }
  function attackRoll(w, v, name, mod, ranged, long) {
    const bad =
      ranged &&
      (long || (live(snake) && distance(w.pos, snake.point) <= 5) || w.prone);
    const rolls = [roll(20, "hit", v.id)];
    if (bad) rolls.push(roll(20, "hit", v.id, 1));
    const n = Math.min(...rolls);
    const add = bonus(w) ? roll(4, "bless", v.id) : 0;
    const hit = n === 20 || (n !== 1 && n + mod + add >= v.ac);
    emit("attack", v.id, name, mod, rolls, add, v.ac, hit);
    return hit ? (n === 20 ? 2 : 1) : 0;
  }
  function balance(w, kind) {
    const mod = w.a.p.mod.Acrobatics ?? w.a.p.stat[1];
    const die = roll(20, "balance", w.id);
    emit("balance", w.id, kind, die, mod);
    if (die + mod >= 10) return true;
    disrupted = true;
    const n = pool(2, 6, "rubble", w.id);
    const injured = active().filter((k) => map.inFall(k.pos, "slope"));
    assert.ok(injured.includes(w));
    emit("collapse", w.id, n, injured.map(id));
    if (snake.hp) {
      const v = roll(20, "snake-save", snake.id);
      adjust(snake, v + snake.dex >= 10 ? Math.floor(n / 2) : n, "rubble");
    }
    for (const k of injured) {
      const passed = save(k, 1, 10, "rubble-save");
      damage(k, passed ? Math.floor(n / 2) : n, "rubble");
      if (!passed) k.prone = true;
    }
    return live(w.a) && !w.prone;
  }
  function advance(w) {
    if (!eq(w.pos, edge) && !walk(w, edge)) return false;
    if (!disrupted && !balance(w, "move")) return true;
    if (!live(w.a) || w.prone || standing().some((g) => !g.a.hp)) return true;
    // Every hero reaches a distinct spot in the staging queue. No
    // additional action after dashing this turn.
    const path = map.trail(edge, pathToTop);
    const cost = map.distance(grid, path, queue.length);
    if (cost > turn.left) {
      if (u.clock.turn.main || cost > turn.left + w.a.p.speed) return false;
      u.clock.turn.main = true;
      turn.left += w.a.p.speed;
      emit("dash", turn.left);
    }
    assert.ok(turn.left >= cost);
    turn.left -= cost;
    emit("west", w.id, path, cost, queue.length, turn.left);
    w.pos = pathToTop;
    queue.push(w.id);
    return true;
  }
  function fallCheck(w) {
    const a = w.a;
    if (a.hp || a.dead || a.stable) return;
    const d = labelled(u.day.rd[w.i], "western", rd, w.id, "death");
    const natural = d.die(20),
      boost = bonus(w) ? d.die(4) : 0;
    if (natural === 20) {
      a.hp = 1;
      a.failures = 0;
      a.successes = 0;
    } else {
      if (natural === 1) a.failures += 2;
      else if (natural + boost >= 10) a.successes++;
      else a.failures++;
      a.dead = a.failures >= 3;
      if (a.successes >= 3) {
        a.stable = true;
        a.failures = 0;
        a.successes = 0;
      }
    }
    emit(
      "death",
      natural,
      boost,
      a.hp,
      a.failures,
      a.successes,
      a.stable,
      a.dead,
    );
  }
  function returnLow(w) {
    const dest = all[order.indexOf(w)];
    const path = map.trail(w.pos, dest);
    const price = map.distance(grid, path);
    if (p.some((v) => v !== w && !reached(v) && eq(v.pos, dest))) return false;
    // Continue a long walk one legal leg at a time, without
    // spending more movement than remains on this turn.
    if (price <= turn.left + w.a.p.speed) return walk(w, dest);
    for (let i = path.length - 2; i >= 1; i--) {
      const tile = path[i];
      if (map.distance(grid, path.slice(0, i + 1)) > turn.left + w.a.p.speed)
        continue;
      if (p.some((z) => z !== w && !reached(z) && eq(z.pos, tile))) continue;
      if (walk(w, tile)) return true;
    }
    return false;
  }
  function hero(w) {
    const a = w.a;
    w.shield = false;
    w.dodge = false;
    if (a.dead) return;
    fallCheck(w);
    if (!live(a)) return;
    u.next(w);
    turn = { left: a.p.speed };
    if (w.prone) {
      turn.left -= Math.ceil(a.p.speed / 2);
      w.prone = false;
      emit("stand", turn.left);
    }
    if (washed(w)) {
      returnLow(w);
      return;
    }
    if (allowRestore && !source.active() && source.restore(u, w, turn)) {
      const item = source.report().events.at(-1);
      if (item[4] !== "Torch")
        emit("cast", item[4], w.id, a.slots.slice(), a.slots.slice());
      emit("relit", item[4]);
      return;
    }
    if (help(w)) return;
    if (reached(w)) return;
    if (!lit(w.pos)) {
      emit("no-light");
      return;
    }
    cover(w);
    if (snake.hp && lit(snake.point)) {
      visibleFight = true;
      if (attack(w, snake)) return;
      if (
        !eq(w.pos, edge) &&
        !p.some((t) => eq(t.pos, edge)) &&
        walk(w, edge) &&
        !u.clock.turn.main &&
        attack(w, snake)
      )
        return;
      w.dodge = true;
      emit("dodge");
      return;
    }
    if (snake.hp) {
      emit("unseen-serpent");
      return;
    }
    if (
      !water &&
      spent < 2 &&
      visibleFight &&
      visibleGuard(w) &&
      attack(w, watch)
    )
      return;
    if (!standing().every((z) => live(z.a))) return;
    advance(w);
  }
  function finish(key) {
    const outcome = {
      seed,
      start: entered,
      prior: before,
      lead: leader.id,
      pace,
      began,
      initiative,
      key,
      at: now(),
      rd,
      lamp: source.report(),
      moves: log,
      draws,
      tape: receipt().slice(fromTape),
      fees: u.receipts.slice(fromBill),
      queue,
      final: p.map(assets),
      fallen: p.filter((w) => w.a.dead).map(id),
      snake: snake.hp,
      watch: watch.hp,
      spent,
      alarm,
      water,
      disrupted,
    };
    if (key === "upper") {
      assert.ok(
        queue.length === 4 &&
          new Set(queue).size === 4 &&
          !water &&
          !snake.hp &&
          p.every((w) => live(w.a)),
      );
    }
    if (continueWith)
      continueWith({
        outcome,
        u,
        r,
        pass,
        now,
        source,
        watch,
        snake,
        order,
        clock,
        queue,
        grid,
        map,
        distance,
        visibleFight,
      });
    return outcome;
  }
  for (rd = 1; rd <= 36; rd++) {
    const prior = log.length;
    for (const [k, name] of seats.entries()) {
      by = name;
      clock.now =
        r.arrival + began + 6 * (rd - 1) + Math.floor((6 * k) / seats.length);
      u.clock.turn = null;
      for (const w of p) {
        if (w.a.con === "Bless" && now() >= w.blessUntil) w.a.con = "";
        if (w.h.armorUntil && w.h.armorUntil <= clock.now) {
          w.h.ac = w.kit.baseAC;
          w.h.armorUntil = 0;
        }
      }
      if (name === "serpent") snakeTurn();
      else if (name === "bridge") report();
      else if (name === "pool") floodTurn();
      else hero(who(name));
      u.clock.turn = null;
      if (queue.length === 4 && !water) return finish("upper");
      if (now() >= 259200) return finish("observation");
      if (!alive().length && standing().every((w) => w.a.stable))
        return finish("no-action");
    }
    if (
      !water &&
      !source.active() &&
      standing().every((w) => w.a.hp > 0 || w.a.stable) &&
      (allowRestore
        ? !log
            .slice(prior)
            .some((v) => !["no-light", "unseen-serpent"].includes(v[3]))
        : !snake.hp)
    )
      return finish("dark");
    if (log.length === prior && !water) {
      if (p.some((v) => v.a.dead)) return finish("loss");
      if (!lit(edge)) return finish("dark");
      if (standing().some((v) => !v.a.hp)) return finish("stable");
      return finish("path-open");
    }
  }
  return finish("round-limit");
}
export function replay(j, sources, continueWith = null) {
  const expected = upstream(j);
  const rows = prepare(j, (u, r, pass, seed) => {
    assert.equal(stamp(pass), stamp(expected[pass.key[1]]));
    return play(u, r, pass, seed, sources, continueWith);
  });
  for (const [i, z] of rows.entries()) {
    const { battle, choosing, ...rest } = z;
    assert.equal(stamp(rest), stamp(expected[i]));
    assert.equal(!!battle, rest.stop === "western-window");
  }
  return rows;
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [folder, begin, end] = process.argv.slice(2);
  const sources = JSON.parse(
    readFileSync(resolve(folder, "..", "sources.json")),
  );
  for (let j = +begin; j < +end; j++) {
    const rows = replay(j, sources);
    writeFileSync(
      resolve(folder, j + ".gz"),
      gzipSync(JSON.stringify(rows), { level: 1 }),
      { flag: "wx" },
    );
  }
}
