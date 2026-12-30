// Bounded open contact at H6. No claim to have negotiated, recovered the
// captive or got him home merely by reaching the hostage threat.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { run, stamp } from "./den_entry.mjs";
import { room, feet } from "./den_board.mjs";
import { corners } from "./acid.mjs";
import { assets } from "./west_arrival.mjs";
import { link, data } from "./company.mjs";
import { guardSpell } from "./road.mjs";
import { caughtOffGuard, chiefTurns, kitFor, inCover } from "./lair_rules.mjs";
import { poolTurns } from "./pool_tactics.mjs";
const { face } = await link("outpost_gate");
const { begin, register, receipt, labelled } = await link("well_dice");
const { during, peer } = await link("field_picker");
const id = (x) => x.id;

function play(ctx, start, floor) {
  const { u, r, clock, now } = ctx;
  const { persons: p } = u,
    grid = r.ruler,
    ed = r.edition,
    modern = ed === "XMM";
  const chief = floor.area === "chief",
    pool = floor.area === "pool" || chief;
  const zone = chief ? "H8" : pool ? "H7" : "H6";
  const rule = pool ? "corners" : (process.env.H6_POLICY ?? "corners");
  assert.ok(["center", "corners", "request"].includes(rule));
  const optics = room(floor, grid);
  const board =
    rule === "center" ? { ...optics, visible: optics.center } : optics;
  const enemies = start.roster.map((v) => ({
    ...v,
    pos: v.point.slice(),
    boss: v.label === "Goblin Boss",
    hiding: chief && start.foreseen,
    reaction: true,
  }));
  const prisoner = pool
    ? null
    : { ...start.captive, pos: start.captive.point.slice() };
  const light = { ...start.source };
  let lightAt = null;
  const fees = u.receipts.length;
  const events = [],
    draws = [],
    addresses = new Set();
  const fighter = (x) => x.a?.p.cls === "Fighter";
  const enemy = (x) => enemies.includes(x);
  const onFoot = (x) => (enemy(x) ? x.hp > 0 : x.a.hp > 0 && !x.a.dead);
  const live = () => p.filter(onFoot);
  const dying = () => p.filter((w) => !w.a.hp && !w.a.stable && !w.a.dead);
  const guards = () => enemies.filter((x) => onFoot(x) && !x.left);
  const distance = (a, b) => feet(grid, a.pos, b.pos);
  const neighbors = (a, b) => board.adjacent(a.pos, b.pos);
  const party = (k) => p.find((w) => id(w) === k);
  let who,
    round = 0,
    available,
    phase,
    order,
    signal = null,
    firstSight = null;
  let offer = null,
    reported = null;
  // An eyewitness speaks on their own turn. The request is only for a
  // pause to talk. It does not imply any deal or a change of custody.
  function request(w) {
    if (rule !== "request" || offer || signal || round > 2) return false;
    if (!reported && seen(w, prisoner)) {
      reported = { by: w.id, at: now() };
      emit("called", w.id);
    }
    if (!reported || u.clock.turn.main || !guards().some((g) => seen(w, g)))
      return false;
    const ready = live().filter((q) => guards().some((g) => seen(q, g)));
    const best = Math.max(...ready.map((q) => q.a.p.mod.Persuasion));
    if (w.a.p.mod.Persuasion !== best) return false;
    const first = roll(20, "petition", "den", 0),
      second = roll(20, "petition", "den", 1);
    const passed = Math.min(first, second) + best >= 15;
    u.clock.turn.main = true;
    offer = {
      by: w.id,
      at: now(),
      passed,
      aware: reported.by,
      round,
      faces: [first, second],
      bonus: best,
    };
    emit("petition", first, second, best, passed, ready.map(id));
    return true;
  }
  const emit = (what, ...args) =>
    events.push([round, now(), who, what, ...args]);
  const roll = (sides, why, target = "", index = 0) => {
    const key = [round, who, why, target, index],
      token = JSON.stringify(key);
    assert.ok(!addresses.has(token), "repeated event " + token);
    addresses.add(token);
    const result = face(start.seed, sides, zone, ...key);
    draws.push([...key, sides, result]);
    return result;
  };
  let held = null;
  function release(why) {
    if (held) emit("release", held.id, why);
    held = null;
  }
  const dice = (n, sides, why, target) =>
    Array.from({ length: n }, (_, k) => roll(sides, why, target, k)).reduce(
      (x, y) => x + y,
      0,
    );
  const choose = (all, tag, rank) => peer(who, round, tag, all, id, rank);
  const sourceActive = () =>
    light.until > now() &&
    (light.name !== "Dancing Lights" ||
      party(light.keeper).a.con === light.name);
  const size = {
    Torch: 40,
    "Hooded Lantern": 60,
    "Produce Flame": 40,
    Lamp: 45,
    Light: 40,
  };
  function lit(q) {
    // The chapter places a cooking fire in the chamber, without a printed
    // radius. No light outside the room is attributed to this fire.
    if (
      !pool &&
      q[0] <= 5 &&
      board.visible([3, 6, 0], q) &&
      feet(grid, [3, 6, 0], q) <= 20
    )
      return true;
    if (chief && feet(grid, floor.pit, q) <= 15 && board.visible(floor.pit, q))
      return true;
    if (!sourceActive()) return false;
    if (light.name === "Dancing Lights")
      return start.movedLights[2].some(
        (g) => feet(grid, g, q) <= 10 && board.visible(g, q),
      );
    const pos = lightAt ?? party(light.keeper).pos;
    return feet(grid, q, pos) <= size[light.name] && board.visible(pos, q);
  }
  const seen = (w, g) =>
    board.visible(w.pos, g.pos) &&
    (enemy(w)
      ? w.label !== "Wolf" || modern
        ? distance(w, g) <= 60
        : lit(g.pos)
      : lit(g.pos) &&
        (!g.hiding || !caughtOffGuard(start.foreseen, w)) &&
        (!pool ||
          g.id !== "bridge" ||
          g.revealed ||
          10 + w.a.p.mod.Perception >= 15));
  const cover = (w, g, tag) => {
    if (rule === "center") return 0;
    const actors = [
      ...live().filter((q) => !q.prone),
      ...guards(),
      ...(prisoner ? [prisoner] : []),
    ];
    const [rays, base] = board.cover(
      w.pos,
      g.pos,
      actors.map((x) => x.pos),
    );
    const mod = chief && inCover(w.pos, g.pos) ? Math.max(2, base) : base;
    emit("cover", tag, g.id, w.pos, g.pos, rays, mod, actors.map(id));
    return mod;
  };
  const atRisk = (w) => w.a.hp * 2 <= w.a.p.hp;
  const hasBoth = (w) =>
    !light.object || lightAt !== null || light.keeper !== w.id;
  const full = (w) => !hasBoth(w) && w.h.held("Shield");
  const blessed = (w) =>
    w.bless?.a.con === "Bless" && now() < w.bless.blessUntil;
  const extra = (w, why, other) =>
    blessed(w) ? roll(4, why + "-blessing", other) : 0;

  const token = (w, name) =>
    !(data.spells[name].components.s && full(w)) && u.offer(w, name);
  function use(w, name, to) {
    const pre = w.a.slots.slice();
    assert.ok(u.act(w, name, to));
    emit("cast", name, to, pre, w.a.slots.slice());
  }
  function putDown(w) {
    if (hasBoth(w)) return;
    lightAt = w.pos.slice();
    emit("placed", w.id, lightAt);
  }
  function collapse(w) {
    w.prone = true;
    if (!hasBoth(w)) putDown(w);
  }
  function move(w, goal, dash = false) {
    if (chief && (held === w || w.bound)) return false;
    const friendly = enemy(w) ? guards() : p;
    const opponents = enemy(w) ? p : guards();
    const capable = opponents.filter(onFoot);
    if (capable.some((t) => neighbors(w, t))) return false;
    const leg = board.walk({
      start: w.pos,
      remain: available + (dash ? w.a.p.speed : 0),
      phase,
      allies: friendly.filter((a) => a !== w).map((a) => a.pos),
      enemy: opponents.map((a) => a.pos),
      forbidden: prisoner ? [prisoner.pos] : chief ? [floor.pit] : [],
      goal,
    });
    if (!leg || !leg.paid) return false;
    if (dash) {
      assert.ok(!u.clock.turn.main);
      u.clock.turn.main = true;
      available += w.a.p.speed;
    }
    const into = leg.path
      .slice(1)
      .findIndex((a) => capable.some((t) => board.adjacent(a, t.pos)));
    // Do not run past a hostile creature without paying the reaction cost.
    // If its first threatened cell is occupied, reject the plan.
    if (into >= 0 && into + 2 < leg.path.length) return false;
    available -= leg.paid;
    phase = leg.phase;
    assert.ok(available >= 0);
    w.pos = leg.p;
    emit("walk", leg.path, leg.paid, leg.phase, available, dash);
    return true;
  }
  function initiative() {
    const result = [];
    for (const w of p) {
      who = id(w);
      let init = roll(20, "initiative");
      if (chief && caughtOffGuard(start.foreseen, w))
        init = Math.min(init, roll(20, "initiative-surprised"));
      result.push([who, init + w.a.p.stat[1], w.i]);
    }
    if (pool) {
      for (const band of ["sentry", "guards", "pack", "chief"]) {
        const group = enemies.filter((g) => g.band === band);
        if (!group.length) continue;
        who = band;
        let n = roll(20, "initiative") + 2;
        if (chief && start.foreseen && p.every((w) => caughtOffGuard(true, w)))
          n = Math.max(n, roll(20, "initiative-hidden") + 2);
        for (const g of group) result.push([g.id, n, 10 + enemies.indexOf(g)]);
      }
      return result.sort((a, b) => b[1] - a[1] || a[2] - b[2]);
    }
    for (const [k, key] of ["lower", "leaders"].entries()) {
      who = key;
      const n = roll(20, "initiative") + 2;
      enemies.forEach((g, i) => {
        if (g.boss === !!k) result.push([g.id, n, 10 + i]);
      });
    }
    return result.sort((a, b) => b[1] - a[1] || a[2] - b[2]);
  }
  const damage = (g, amount, tech) => {
    const pre = g.hp;
    g.hp = Math.max(0, g.hp - amount);
    emit("enemy-hp", g.id, pre, amount, g.hp, tech);
    if (chief && g.id === "Klarg" && !g.hp) release("defeated");
  };
  function foeHit(g, j) {
    const bear = chief && g.id === "Klarg";
    const t =
      bear && held && onFoot(held) && seen(g, held)
        ? held
        : choose(
            live().filter((w) => seen(g, w)),
            "strike-" + j,
            (w) =>
              100 * Number(!neighbors(w, g)) +
              distance(w, g) -
              5 * Number(!!w.attackSeen),
          );
    if (!t) return false;
    const melee = bear && modern ? distance(g, t) <= 10 : neighbors(g, t),
      bow = !melee && g.bow,
      reach = distance(g, t);
    if (!melee && g.budget === 0) return false;
    const wolf = g.label === "Wolf";
    if (wolf && !melee) return false;
    const weapon = bear
      ? kitFor(g, modern, reach, held === t, melee)
      : wolf
        ? "Bite"
        : melee
          ? "Scimitar"
          : bow
            ? "Shortbow"
            : "Javelin";
    if (!weapon) return false;
    const surprise = chief && caughtOffGuard(start.foreseen, t);
    const covered = g.hiding && surprise;
    if (chief && g.hiding) {
      g.hiding = false;
      emit("spring", g.id, t.id, covered);
    }
    const bad =
      g.mock ||
      (chief && t.prone && reach > 5) ||
      t.dodge ||
      (!modern && j > 0) ||
      (!melee &&
        (t.prone ||
          reach > (bow ? 80 : weapon === "Light Hammer" ? 20 : 30) ||
          live().some((z) => neighbors(g, z))));
    const pack = wolf && guards().some((o) => o !== g && neighbors(o, t));
    const edge =
      Number(
        !!pack ||
          covered ||
          (bear && held === t && weapon === "Light Hammer") ||
          (melee && t.prone && reach <= 5),
      ) - Number(!!bad);
    g.mock = false;
    const tag = "guard-" + j;
    const rolls = [roll(20, tag, t.id)];
    if (edge) rolls.push(roll(20, tag, t.id, 1));
    const natural = edge > 0 ? Math.max(...rolls) : Math.min(...rolls);
    if (!melee && g.budget !== null) g.budget--;
    const mod = weapon === "Javelin" && !bear ? 2 : 4;
    const bonus = melee ? 0 : cover(g, t, tag);
    const hit = () =>
      natural === 20 ||
      (natural !== 1 &&
        natural + mod >= t.h.ac + bonus + 5 * Number(!!t.shield));
    const landed = hit();
    if (!full(t)) guardSpell(u, t, landed, natural);
    const crit = natural === 20 ? 2 : 1;
    const harm = hit()
      ? bear
        ? (weapon === "Grab"
            ? dice(2 * crit, 6, tag + "-weapon", t.id)
            : weapon === "Light Hammer"
              ? dice(3 * crit, 4, tag + "-weapon", t.id)
              : weapon === "Morningstar"
                ? dice(2 * crit, 8, tag + "-weapon", t.id)
                : dice(crit, 6, tag + "-weapon", t.id)) +
          2 +
          (!modern && round === 1 && surprise
            ? dice(2 * crit, 6, tag + "-ambush", t.id)
            : 0)
        : (wolf && !modern
            ? dice(2 * crit, 4, tag + "-weapon", t.id)
            : dice(crit, 6, tag + "-weapon", t.id)) +
          (mod - 2) +
          (modern && !wolf && edge > 0
            ? dice(crit, 4, tag + "-extra", t.id)
            : 0)
      : 0;
    const a = t.a,
      pre = a.hp,
      tmp = a.temp,
      ice = melee && harm > 0 && tmp > 0 && t.agathys;
    const net = a.rageOn ? Math.floor(harm / 2) : harm;
    if (net) {
      const rng = labelled(
        u.day.rd[t.i],
        chief ? "chief" : pool ? "pools" : "den",
        round,
        t.id,
        "injury",
        g.id,
        j,
      );
      if (blessed(t))
        rng.test = (dc, bonus) => rng.die(20) + rng.die(4) + bonus >= dc;
      a.hit(net, rng, true);
      if (!a.hp) collapse(t);
      if (!a.temp) t.agathys = false;
    }
    emit(
      "foe-attack",
      j,
      t.id,
      weapon,
      reach,
      edge,
      rolls,
      mod,
      t.h.ac + bonus,
      landed,
      !!t.shield,
      hit(),
      harm,
      net,
      pre,
      tmp,
      a.hp,
      a.temp,
      a.dead,
    );
    if (weapon === "Grab" && hit()) {
      if (held && held !== t) release("switch");
      held = t;
      emit("grapple", t.id, 12);
    }
    if (wolf && hit()) {
      const face = !modern && a.hp > 0 ? roll(20, "keep-feet", t.id) : null;
      const add = face !== null ? extra(t, "grip", t.id) : 0;
      const prone = face === null || face + add + a.p.save[0] < 11;
      if (prone) t.prone = true;
      emit("bite", t.id, pack, face, add, a.p.save[0], prone);
    }
    if (ice) damage(g, 5, "Armor of Agathys");
    return melee;
  }
  function guard(g) {
    g.reaction = true;
    if (g.id === "Yeemik" && offer?.passed && !signal) {
      offer.responded = now();
      emit("hear-out", offer.by);
      return;
    }
    if (g.id === "Yeemik" && neighbors(g, prisoner) && !signal) {
      const loss = enemies.filter((t) => !t.boss && !t.hp && seen(g, t));
      if (loss.length >= 2) {
        // The guard must actually move the prisoner into view at the
        // edge. Preserve the declared staircase. Do not stack bodies.
        const old = g.pos;
        const step = [
          [4, 8, 2],
          [6, 8, 2],
        ].find(
          (pt) =>
            board.adjacent(g.pos, pt) &&
            ![...p, ...guards(), prisoner].some(
              (y) => y.pos.join() === pt.join(),
            ),
        );
        if (step && old[1] === 8 && old[0] === 5) {
          const witness = live()
            .filter((w) => seen(w, prisoner))
            .map(id);
          const before = prisoner.pos;
          g.pos = step;
          prisoner.pos = old;
          available -= 10;
          const exposed = live()
            .filter((w) => seen(w, prisoner))
            .map(id);
          emit("drag", old, step, before, prisoner.pos, 10, witness, exposed);
          if (!firstSight && exposed.length)
            firstSight = { time: now(), after: who, witnesses: exposed };
          signal = {
            by: g.id,
            at: now(),
            observed: loss.map(id),
            edge: prisoner.pos,
            visibleTo: exposed,
          };
          emit("threat", signal.at);
          return;
        }
      }
    }
    if (signal) return;
    const inSight = live().filter((w) => seen(g, w));
    const target = choose(inSight, "step", (w) => distance(g, w));
    if (!target && !g.boss) {
      move(g, (point) => feet(grid, point, [5, 5, 0]));
    }
    if (target && !g.boss && !neighbors(g, target) && distance(g, target) <= 10)
      move(g, (point) => feet(grid, point, target.pos));
    const close = foeHit(g, 0);
    if (g.hp && g.boss && (modern || close)) foeHit(g, 1);
  }
  function redirect(v, w) {
    if (!v.boss || !v.reaction || !seen(v, w)) return v;
    const other = choose(
      guards().filter((t) => t !== v && neighbors(v, t)),
      "redirect",
      (g) => g.hp,
    );
    if (!other) return v;
    [other.pos, v.pos] = [v.pos, other.pos];
    v.reaction = false;
    emit("redirect", v.id, other.id, v.pos, other.pos);
    return other;
  }
  function recover(w) {
    const t = choose(
      p.filter((v) => !v.a.dead && !v.a.hp && seen(w, v)),
      "patient",
      (x) => 100 * Number(x.a.stable) + distance(w, x),
    );
    if (!t) return false;
    const a = w.a;
    const remote = a.bonus && distance(t, w) <= 60 && token(w, "Healing Word");
    const hands = a.bonus && a.lay > 0 && !full(w);
    const touch = token(w, "Cure Wounds");
    if (!remote && !neighbors(w, t)) {
      if (!hands && !touch && t.a.stable) return false;
      if (live().length <= 1 && !hands && !touch) return false;
      move(w, (q) => feet(grid, q, t.pos));
    }
    if (!neighbors(w, t) && !remote) return false;
    let name, amount;
    if (remote || touch) {
      name = remote ? "Healing Word" : "Cure Wounds";
      use(w, name, t.id);
      amount = dice(2, remote ? 4 : 8, "restore", t.id) + a.p.prime;
    } else if (hands) {
      name = "Lay on Hands";
      amount = Math.min(a.lay, 5);
      a.lay -= amount;
      a.bonus = false;
      u.clock.turn.bonus = true;
    } else {
      if (t.a.stable || full(w)) return false;
      u.clock.turn.main = true;
      const n = roll(20, "medicine", t.id) + a.p.mod.Medicine;
      if (n >= 10) {
        t.a.successes = t.a.failures = 0;
        t.a.stable = true;
      }
      emit("aid", t.id, n, t.a.stable);
      return true;
    }
    t.a.hp = Math.min(t.a.p.hp, amount);
    t.a.failures = t.a.successes = 0;
    t.a.stable = false;
    emit("heal", t.id, name, amount, t.a.hp, distance(t, w), a.lay);
    return true;
  }

  function strike(w, v, spell, n, mod, bonus, ranged, tag, allowSneak = false) {
    const a = w.a,
      target = redirect(v, w);
    const bad =
      (ranged && guards().some((t) => neighbors(w, t))) ||
      (held === w && target.id !== "Klarg") ||
      w.prone;
    const edge = Number(!!target.bound) - Number(!!bad);
    const d = [roll(20, tag, target.id)];
    if (edge) d.push(roll(20, tag, target.id, 1));
    const natural = edge > 0 ? Math.max(...d) : Math.min(...d);
    const plus = extra(w, tag, target.id);
    const armor = target.armor + (ranged ? cover(w, target, tag) : 0);
    const hit =
      natural === 20 || (natural !== 1 && natural + mod + plus >= armor);
    const crit = natural === 20 ? 2 : 1;
    let harm = 0;
    if (hit) {
      harm = n === 1 ? 1 : dice(crit, n, tag + "-damage", target.id);
      harm += bonus;
      if (
        allowSneak &&
        !bad &&
        w.cls === "Rogue" &&
        live().some((q) => q !== w && neighbors(q, target))
      )
        harm += dice(crit, 6, tag + "-sneak", target.id);
      if (spell === "Sorcerous Burst") {
        let waiting = draws.filter(
          (i) =>
            i[0] === round &&
            i[1] === who &&
            i[2] === tag + "-damage" &&
            i[6] === 8,
        ).length;
        for (let k = 0; k < a.p.prime && waiting; k++) {
          const d = roll(8, "burst", target.id, k);
          harm += d;
          waiting += Number(d === 8) - 1;
        }
      }
    }
    emit(
      "hit",
      v.id,
      target.id,
      spell,
      tag,
      d,
      mod,
      plus,
      armor,
      hit,
      harm,
      ...(chief ? [edge] : []),
    );
    if (hit) {
      damage(target, Math.max(0, harm), spell);
      if (spell === "Ray of Frost") {
        target.slowBy = w.id;
        emit("slowed", target.id, w.id);
      }
    }
  }
  function dexSave(g) {
    const die = roll(20, "save", g.id);
    return g.bound ? Math.min(die, roll(20, "save", g.id, 1)) : die;
  }
  function cast(w, v) {
    const a = w.a;
    if (
      guards().filter((g) => seen(w, g)).length >= 2 &&
      !a.slotTurn &&
      token(w, "Magic Missile")
    ) {
      use(w, "Magic Missile", v.id);
      damage(v, 3 + dice(3, 4, "darts", v.id), "Magic Missile");
      return true;
    }
    for (const name of [
      "Sacred Flame",
      "Vicious Mockery",
      "Eldritch Blast",
      ...(neighbors(w, v) ? ["Shocking Grasp"] : []),
      "Ray of Frost",
      "Sorcerous Burst",
      "Produce Flame",
      "Acid Splash",
    ]) {
      if (
        distance(w, v) >
        (["Eldritch Blast", "Sorcerous Burst"].includes(name) ? 120 : 60)
      )
        continue;
      if (name === "Produce Flame" && !w.flame && !a.bonus) continue;
      if (name === "Acid Splash") {
        if (!token(w, name)) continue;
        const known = guards().filter((q) => seen(w, q));
        const area = corners({
          source: w,
          foes: known,
          protectedActors: prisoner ? [...p, prisoner] : p,
          grid,
          initial: v.id,
          clear: (aim, group) => board.canAim(w.pos, aim),
        });
        if (!area) continue;
        use(w, name, area.targets[0]);
        const n = roll(6, "spell-damage", "pool");
        emit("area", area, n);
        for (const g of guards().filter((q) =>
          area.footprint.some((s) => s.every((b, i) => b === q.pos[i])),
        )) {
          const natural = dexSave(g),
            ok = natural + 2 >= a.p.dc;
          emit("spell-save", g.id, name, natural, 2, a.p.dc, ok, n);
          if (!ok) damage(g, n, name);
        }
        return true;
      }
      const ongoing =
        name === "Produce Flame" &&
        w.flame &&
        light.keeper === w.id &&
        light.name === name &&
        sourceActive();
      if (!ongoing && !token(w, name)) continue;
      if (!ongoing) use(w, name, v.id);
      if (name === "Produce Flame") {
        w.flame = true;
        u.clock.turn.main = true;
      }
      if (["Sacred Flame", "Vicious Mockery"].includes(name)) {
        const recipients = [v];
        const harm = roll(
          name === "Sacred Flame" ? 8 : 6,
          "spell-damage",
          v.id,
        );
        for (const g of recipients) {
          const check =
            name === "Sacred Flame" ? dexSave(g) : roll(20, "save", g.id);
          const bonus =
            name === "Vicious Mockery"
              ? g.label === "Wolf"
                ? 1
                : g.label === "Bugbear"
                  ? 0
                  : -1
              : 2;
          const ok = check + bonus >= a.p.dc;
          emit("spell-save", g.id, name, check, bonus, a.p.dc, ok, harm);
          if (!ok) {
            if (name === "Vicious Mockery") g.mock = true;
            damage(g, harm, name);
          }
        }
      } else
        strike(
          w,
          v,
          name,
          name === "Eldritch Blast" ? 10 : 8,
          a.p.prime + a.p.pb,
          0,
          name !== "Shocking Grasp",
          "spell",
        );
      return true;
    }
    return false;
  }
  function armed(w, v) {
    const a = w.a,
      h = w.h,
      monk = w.cls === "Monk";
    const bow = h.ammo > 0 && ["Longbow", "Shortbow"].find((n) => h.held(n));
    const thrown = ["Javelin", "Handaxe", "Dagger", "Spear"].find((n) =>
      h.held(n),
    );
    if (
      !neighbors(w, v) &&
      !bow &&
      (!thrown || distance(w, v) > (thrown === "Javelin" ? 30 : 20)) &&
      !guards().some((z) => neighbors(w, z))
    ) {
      move(w, (spot) => feet(grid, spot, v.pos));
    }
    if (!seen(w, v)) return false;
    const close = neighbors(w, v);
    const weapon = close
      ? [
          "Greataxe",
          "Longsword",
          "Spear",
          "Shortsword",
          "Scimitar",
          "Quarterstaff",
          "Mace",
          "Sickle",
          "Dagger",
        ].find((n) => h.held(n)) || "Unarmed Strike"
      : bow || thrown;
    if (!weapon) return false;
    if (!close && !bow && distance(w, v) > (weapon === "Javelin" ? 30 : 20))
      return false;
    if ((!close && bow) || weapon === "Greataxe" || full(w)) putDown(w);
    const def = {
      Greataxe: 12,
      Longsword: 8,
      Spear: 6,
      Shortsword: 6,
      Scimitar: 6,
      Quarterstaff: 6,
      Mace: 6,
      Sickle: 4,
      Dagger: 4,
      Javelin: 6,
      Handaxe: 6,
      Shortbow: 6,
      Longbow: 8,
      "Unarmed Strike": 1,
    };
    const finesse = ["Dagger", "Shortsword", "Scimitar"].includes(weapon);
    const swift =
      monk || (!close && bow) || (finesse && a.p.stat[1] > a.p.stat[0]);
    const stat = a.p.stat[swift ? 1 : 0];
    if (!close) {
      if (bow) {
        h.ammo--;
        emit("fire", weapon, h.ammo);
      } else {
        const n = h.have.get(weapon);
        assert.ok(n > 0);
        h.have.set(weapon, n - 1);
        h.revision++;
        emit("throw", weapon, n, n - 1);
      }
    }
    if (
      w.cls === "Barbarian" &&
      a.rages > 0 &&
      !a.rageOn &&
      a.bonus &&
      !a.con
    ) {
      a.rages--;
      a.rageOn = true;
      a.bonus = false;
      u.clock.turn.bonus = true;
      emit("rage", a.rages);
    }
    if (a.rageOn) w.rageUntil = now() + 7;
    u.clock.turn.main = true;
    const archery = !close && bow && fighter(w) ? 2 : 0;
    strike(
      w,
      v,
      weapon,
      monk ? Math.max(6, def[weapon]) : def[weapon],
      stat + a.p.pb + archery,
      stat + 2 * Number(!!a.rageOn && !swift),
      !close,
      "weapon",
      !!(finesse || (!close && bow)),
    );
    if (monk && a.bonus) {
      const t = choose(
        guards().filter((g) => neighbors(w, g) && seen(w, g)),
        "bonus",
        (g) => Number(g.boss),
      );
      if (t) {
        a.bonus = false;
        u.clock.turn.bonus = true;
        strike(
          w,
          t,
          "Unarmed Strike",
          6,
          a.p.stat[1] + a.p.pb,
          a.p.stat[1],
          false,
          "flurry",
        );
      }
    }
    return true;
  }
  function pc(w) {
    w.shield = w.dodge = false;
    const a = w.a;
    if (a.dead) return;
    if (!a.hp && !a.stable) {
      const n = roll(20, "death"),
        add = extra(w, "death", w.id);
      if (n === 20) {
        a.hp = 1;
        a.failures = a.successes = 0;
      } else {
        if (n === 1) a.failures += 2;
        else if (n + add >= 10) a.successes++;
        else a.failures++;
        if (a.failures >= 3) a.dead = true;
        if (a.successes >= 3) {
          a.stable = true;
          a.failures = a.successes = 0;
        }
      }
      emit("death", n, add, a.hp, a.failures, a.successes, a.dead, a.stable);
    }
    if (!onFoot(w)) return;
    u.next(w);
    if (signal) {
      signal.response = who;
      signal.answered = now();
      emit("agree");
      return;
    }
    if (held === w && w.prone) {
      const check = roll(20, "escape-grab");
      const bonus = Math.max(
        a.p.mod.Athletics ?? a.p.stat[0],
        a.p.mod.Acrobatics ?? a.p.stat[1],
      );
      assert.ok(Number.isFinite(bonus));
      const ok = check + bonus >= 12;
      emit("struggle", check, bonus, ok);
      u.clock.turn.main = true;
      if (ok) release("escape");
      else return;
    }
    if (w.prone) {
      available -= Math.ceil(a.p.speed / 2);
      w.prone = false;
      emit("stand", available);
    }
    if (u.clock.turn.main) return;
    if (!guards().length) {
      recover(w);
      return;
    }
    if (fighter(w) && a.wind > 0 && atRisk(w)) {
      const opt = w.m.martial
        .enumerate()
        .find((q) => q.resource === "Second Wind");
      if (opt) {
        const prev = u.day.r.die,
          start = a.hp;
        u.day.r.die = (n) => roll(n, "wind");
        try {
          w.m.martial.commit(opt);
        } finally {
          u.day.r.die = prev;
        }
        u.clock.turn.bonus = true;
        emit("wind", start, a.hp, a.wind);
      }
    }
    if (full(w) && (!pool || dying().some((z) => seen(w, z)))) putDown(w);
    if (dying().length || p.some((z) => z.a.stable)) recover(w);
    if (u.clock.turn.main) return;
    if (request(w)) return;
    const pick = (tag) =>
      choose(
        guards().filter((g) => seen(w, g)),
        tag,
        (g) => Number(g.boss) * 100 + distance(w, g),
      );
    let v = pick("visible");
    // A visible working lantern can change hands. Make a real pickup
    // before moving out of its light, without an attack on the same turn.
    if (
      pool &&
      lightAt &&
      sourceActive() &&
      !v &&
      feet(grid, w.pos, lightAt) <= 5 &&
      board.visible(w.pos, lightAt)
    ) {
      const from = light.keeper;
      emit("picked", from, w.id, lightAt, w.pos);
      light.keeper = w.id;
      lightAt = null;
      u.clock.turn.main = true;
      move(w, (q) =>
        feet(
          grid,
          q,
          chief
            ? [22, 13, 0]
            : w.pos[0] < 13
              ? [13, 3, 0]
              : w.pos[0] < 18
                ? [18, 7, 0]
                : [22, 6, 0],
        ),
      );
      return;
    }
    if (!v) {
      const ahead = chief
        ? [22, 13, 0]
        : pool
          ? w.pos[0] < 13
            ? [13, 3, 0]
            : w.pos[0] < 18
              ? [18, 7, 0]
              : [22, 6, 0]
          : [5, 5, 0];
      move(w, (q) => feet(grid, q, ahead));
      v = pick("after-step");
    }
    if (
      pool &&
      v &&
      !hasBoth(w) &&
      !neighbors(w, v) &&
      w.pos[0] < 18 &&
      (full(w) ||
        w.h.held("Shortbow") ||
        w.h.held("Longbow") ||
        w.h.held("Greataxe"))
    ) {
      if (live().length > 1) {
        move(w, (q) => feet(grid, q, [18, 7, 0]));
        if (!neighbors(w, v)) {
          w.dodge = true;
          u.clock.turn.main = true;
          emit("shield-light");
          return;
        }
      }
    }
    if (v && (cast(w, v) || armed(w, v))) {
      w.attackSeen = true;
      if (pool && !chief) relay.startFight(v, "attack");
      return;
    }
    if (!v) emit("unseen");
    w.dodge = true;
    u.clock.turn.main = true;
    emit("dodge");
  }
  const relay = chief
    ? chiefTurns({
        guards,
        live,
        grid,
        seen,
        move,
        hit: foeHit,
        choose,
        roll,
        emit,
        floor,
        board,
        release,
        held: () => held,
        left: () => available,
        people: p,
        modern,
      })
    : pool
      ? poolTurns({
          start,
          emit,
          dice,
          roll,
          guards,
          live,
          seen,
          neighbors,
          choose,
          turn: { left: () => available },
          move,
          hit: foeHit,
          now,
          grid,
          board,
          damage,
          modern,
          clock,
          people: p,
        })
      : null;
  const init = initiative();
  order = init.map((x) => x[0]);
  const actors = new Map([...p, ...enemies].map((x) => [x.id, x]));
  const stop = (reason) => ({
    reason,
    rule,
    offer,
    reported,
    seed: start.seed,
    from: stamp(start),
    at: now(),
    round,
    init,
    events,
    draws,
    resources: u.receipts.slice(fees),
    tape: receipt().slice(),
    signal,
    firstSight,
    prisoner,
    lastLight: lightAt,
    ...(chief
      ? { exit: relay.exit, keeper: light.keeper, held: held?.id ?? null }
      : pool
        ? { relay: relay.alert, keeper: light.keeper }
        : {}),
    final: p.map(assets),
    ranks: enemies.map((v) => [v.id, v.hp, v.pos, v.budget, v.reaction]),
  });
  for (let rd = 1; rd <= 38; rd++) {
    if (rd > 32 && live().length) return stop("round-limit");
    round = rd;
    const n = events.length;
    for (const [i, k] of order.entries()) {
      who = k;
      clock.turn = null;
      clock.now =
        r.arrival +
        start.now +
        6 * (rd - 1) +
        Math.floor((6 * i) / order.length);
      if (now() >= 259200) return stop("observed");
      for (const w of p) {
        if (w.a.con === "Bless" && now() >= w.blessUntil) w.a.con = "";
        if (w.a.rageOn && w.rageUntil && now() > w.rageUntil)
          w.a.rageOn = false;
        if (w.h.armorUntil && clock.now >= w.h.armorUntil) {
          w.h.ac = w.kit.baseAC;
          w.h.armorUntil = 0;
        }
      }
      const x = actors.get(k);
      if (pool && !chief) relay.update();
      if (prisoner && !firstSight) {
        const witnesses = live()
          .filter((w) => seen(w, prisoner))
          .map(id);
        if (witnesses.length)
          firstSight = { time: now(), before: k, witnesses };
      }
      if (!enemy(x))
        for (const g of enemies) if (g.slowBy === k) g.slowBy = null;
      phase = 0;
      available = enemy(x)
        ? (x.label === "Wolf" ? 40 : 30) - 10 * Number(!!x.slowBy)
        : x.a.p.speed;
      if (enemy(x)) {
        if (x.hp && !x.left && live().length) {
          if (pool) relay.guard(x);
          else guard(x);
        }
        x.mock = false;
      } else pc(x);
      clock.turn = null;
      if (signal?.response) return stop("parley");
      if (offer?.responded) return stop("hearing");
      if (!live().length && !dying().length) return stop("no-active");
      if (!guards().length && !dying().length) return stop("cleared");
    }
    const changed = events
      .slice(n)
      .some((v) => !["dodge", "unseen"].includes(v[3]));
    if (!changed && live().length && guards().length) return stop("separated");
  }
  return stop("round-limit");
}

export function clash(ctx, record, floor) {
  const { u } = ctx;
  begin(record.seed, "event");
  register(u.day, u.ids);
  const hit = during(
    record.seed,
    floor.area === "chief" ? "H8" : floor.area === "pool" ? "H7" : "H6",
    () => play(ctx, record, floor),
  );
  return { ...hit.result, ties: hit.rolls };
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) run(clash);
