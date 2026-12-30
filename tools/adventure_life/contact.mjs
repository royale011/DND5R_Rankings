// H2 on contact, including a witnessed outward or return movement.
// The older approach decision is a diagnostic, not a second opportunity.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync, gunzipSync } from "node:zlib";
import { pathToFileURL } from "node:url";
import { root, data, link } from "./company.mjs";
import { partyArrival, board } from "./approach.mjs";
import { guardSpell } from "./road.mjs";
const { face } = await link("outpost_gate");
const { during, peer } = await link("field_picker");
const { labelled, receipt } = await link("well_dice");
const from = (name, i) =>
  JSON.parse(gunzipSync(readFileSync(resolve(root, "..", name, i + ".gz"))));
const vitals = (p) =>
  p.map((w) => [
    w.id,
    w.a.hp,
    w.a.dead,
    w.a.stable,
    w.a.failures,
    w.a.successes,
    [...w.a.slots],
    w.a.lay,
    w.pos,
    !!w.dodge,
    !!w.prone,
  ]);
export function opening(u, x, s, handoff = null, watch = null) {
  if (s.earlier || s.origin === "unseen")
    return { stop: s.earlier ?? "back-with-report" };
  const { seed, ruler: grid, edition } = x;
  const { clock } = u;
  const when = clock.now;
  assert.equal(when, x.arrival + s.at);
  const beginBill = u.receipts.length,
    fromRoll = receipt().length;
  const order = s.members
    .filter((m) => m.id !== s.lead)
    .sort((a, b) => b.stealth - a.stealth);
  const points = new Map(
    order.map((w, j) => [
      w.id,
      [
        [9, 12],
        [9, 13],
        [8, 13],
      ][j],
    ]),
  );
  points.set(s.lead, s.origin === "inbound" ? [10, 12] : [11, 13]);
  const group = u.persons.filter((w) => points.has(w.id));
  const checks = s.origin === "inbound" ? s.incoming : s.outgoing;
  const ids = ["watch-a", "watch-b", "watch-chief"];
  const enemies = s.report.map(({ id: key, at, weapon }, offset) => {
    const i = watch ? ids.indexOf(key) : offset;
    const boss = i === 2;
    const previous = watch?.find((r) => r[0] === ids[i]);
    if (watch) assert.ok(previous && previous[1] > 0);
    assert.ok(i >= 0);
    const table = data.enemies[boss ? "Goblin Boss" : "Goblin"][edition];
    const id = ids[i],
      look = checks.watch.find((w) => w.id === id);
    assert.ok(look);
    return {
      id,
      boss,
      enemy: true,
      i: 16 + i,
      pos: at,
      weapon,
      stat: table,
      previous,
      penalty: !look.alert,
    };
  });
  const players = () => group.filter((w) => w.a.hp > 0 && !w.a.dead);
  const distance = (w, b) => board.range(grid, w.pos, b.pos);
  const logs = [],
    sequence = [];
  const roll = (n, ...keys) => face(seed, n, "post-entry", ...keys);
  const selected = new Map();
  for (const w of group) {
    w.pos = points.get(w.id);
    if (watch) {
      w.out = false;
      w.runner = null;
      w.dodge = false;
      w.prone = false;
      w.attacked = false;
    }
    w.shield = false;
    w.a.react = true;
  }
  const before = vitals(group);
  for (const entity of [...group, ...enemies]) {
    const share = entity.enemy
      ? entity.stat.name + "/" + entity.penalty
      : entity.id;
    if (!selected.has(share))
      selected.set(share, [
        roll(20, "initiative", entity.id, 0),
        ...(entity.penalty ? [roll(20, "initiative", entity.id, 1)] : []),
      ]);
    const rolls = selected.get(share);
    const mod = entity.enemy
      ? Math.floor((entity.stat.dex - 10) / 2)
      : entity.a.p.stat[1];
    sequence.push({ entity, rolls, init: Math.min(...rolls) + mod });
  }
  sequence.sort((a, b) => b.init - a.init || a.entity.i - b.entity.i);
  const entry = sequence.map((v) => [v.entity.id, v.rolls, v.init]);
  const event = (who, what, d) =>
    logs.push([clock.now - x.arrival, who.id, what, d]);
  const nearest = (w, all, k) =>
    peer(
      w.id,
      1,
      k,
      all,
      (q) => q.id,
      (q) => distance(q, w),
    );
  function targeted(g, j) {
    const possibles = players().filter((w) =>
      board.line(g.pos, w.pos, false, true),
    );
    if (!possibles.length) return;
    const a = nearest(g, possibles, j ? "H2-second-target" : "H2-first-target");
    const range = distance(g, a);
    const close = range <= 5;
    const bow = g.weapon === "bow";
    if (!close && g.previous && g.previous[3] === 0) return;
    const weapon = close ? "Scimitar" : bow ? "Shortbow" : "Javelin";
    assert.ok(g.stat.attacks.includes(weapon));
    assert.ok(range <= (bow ? 320 : 120));
    const disadvantaged =
      a.dodge ||
      (!close &&
        (range > (bow ? 80 : 30) ||
          a.prone ||
          players().some((w) => distance(g, w) <= 5)));
    const edge = Number(close && a.prone) - Number(!!disadvantaged);
    const hitRoll = (k) => roll(20, j ? "hit2" : "hit", g.id, a.id, k);
    const pair = [hitRoll(0), ...(edge ? [hitRoll(1)] : [])];
    const value = edge > 0 ? Math.max(...pair) : Math.min(...pair);
    const attack = value + (!close && !bow ? 2 : 4);
    const base = a.h.ac;
    const crit = value === 20;
    const landed = () =>
      crit || (value !== 1 && attack >= base + Number(!!a.shield) * 5);
    const original = landed();
    guardSpell(u, a, original, value);
    let amount = 0;
    if (landed()) {
      for (let die = 0; die < (crit ? 2 : 1); die++) {
        amount += roll(6, j ? "harm2" : "harm", g.id, a.id, die);
        if (edition === "XMM" && edge > 0)
          amount += roll(4, j ? "bonus-harm2" : "bonus-harm", g.id, a.id, die);
      }
      amount += !close && !bow ? 0 : 2;
    }
    const old = a.a.hp;
    if (amount) {
      a.a.hit(amount, u.day.rd[a.i]);
      if (!a.a.hp) {
        a.prone = true;
        a.dodge = false;
      }
    }
    event(g, "attack", [
      a.id,
      weapon,
      range,
      pair,
      attack,
      base,
      original,
      landed(),
      amount,
      old,
      a.a.hp,
      a.a.dead,
    ]);
  }
  function aid(w) {
    // Shield ends at the start of this actor's next turn, even on a death save.
    w.shield = false;
    const a = w.a;
    if (!a.hp) {
      if (!a.dead && !a.stable) {
        const state = [a.successes, a.failures];
        a.deathSave(labelled(u.day.rd[w.i], "threshold", 1, w.id, "death"));
        event(w, "save", [
          state,
          a.successes,
          a.failures,
          a.hp,
          a.dead,
          a.stable,
        ]);
      }
      if (!a.hp) return;
    }
    u.next(w);
    const lost = group.filter((z) => z !== w && !z.a.dead && !z.a.hp);
    let left = a.p.speed;
    if (w.prone) {
      w.prone = false;
      left -= Math.ceil(a.p.speed / 2);
      event(w, "stand", left);
    }
    const eligible = [];
    for (const z of lost) {
      const available = (name, path, fee) =>
        eligible.push({
          id: z.id,
          patient: z,
          name,
          path,
          fee,
          dist: distance(w, z),
        });
      if (
        distance(w, z) <= 60 &&
        board.line(w.pos, z.pos, false, true) &&
        u.offer(w, "Healing Word")
      ) {
        available("Healing Word", null, 1);
        continue;
      }
      const others = group.filter((b) => b !== w).map((b) => b.pos);
      const to = board.walk({
        grid,
        start: w.pos,
        budget: left,
        occupied: others,
        blocked: enemies.map((g) => g.pos),
        goal: (p) => board.touch(p, z.pos) && board.range(grid, p, z.pos) <= 5,
        allowed: (p) =>
          board.inside(p) === "bank" &&
          enemies.every((g) => board.range(grid, p, g.pos) > 5),
      });
      if (to.need === null || to.paid !== to.need) continue;
      if (a.lay > 0 && a.bonus)
        available("Lay on Hands", to, Math.min(a.lay, 5));
      else if (u.offer(w, "Cure Wounds")) available("Cure Wounds", to, 1);
      else if (!z.a.stable) available("Help", to, null);
    }
    const best = eligible.filter((k) => k.name !== "Help");
    const option = peer(
      w.id,
      1,
      "H2-aid",
      best.length ? best : eligible,
      (k) => k.id,
      (k) => k.dist,
    );
    if (option) {
      const { name, path, patient, fee } = option;
      if (path) {
        left -= path.paid;
        assert.ok(left >= 0);
        w.pos = path.end;
        assert.ok(board.touch(w.pos, patient.pos) && distance(w, patient) <= 5);
        event(w, "approach", [patient.id, path]);
      }
      const target = patient.a;
      if (name === "Help") {
        const check =
          roll(20, "stabilize", w.id, patient.id) + w.a.p.mod.Medicine;
        if (check >= 10) {
          target.stable = true;
          target.failures = 0;
          target.successes = 0;
        }
        clock.turn.main = true;
        event(w, name, [patient.id, check, target.stable]);
        // Do not inspect unrevealed initiatives. A visible team member can
        // reasonably make room for a known touch healer, even after a successful stabilization.
        const follow = group.find(
          (other) =>
            other !== w &&
            other !== patient &&
            other.a.hp > 0 &&
            s.members.some((m) => m.id === other.id && m.touch) &&
            (other.a.lay > 0 ||
              (other.a.prepared.has("Cure Wounds") &&
                other.a.slots.some(Boolean))),
        );
        if (follow && left > 0 && enemies.every((e) => distance(w, e) > 5)) {
          let diag = 0,
            pos = path.start;
          for (const step of path.path) {
            diag += Number(
              pos[0] !== step.point[0] && pos[1] !== step.point[1],
            );
            pos = step.point;
          }
          const occupied = group.filter((g) => g !== w).map((g) => g.pos);
          const move = board.walk({
            grid,
            start: w.pos,
            budget: left,
            occupied,
            blocked: enemies.map((g) => g.pos),
            phase: diag % 2,
            goal: (p) => board.range(grid, p, patient.pos) > 5,
            allowed: (p) =>
              board.inside(p) === "bank" &&
              enemies.every((g) => board.range(grid, p, g.pos) > 5),
          });
          if (
            move.need !== null &&
            move.need === move.paid &&
            move.paid <= left
          ) {
            const ownCost = path.paid + move.paid;
            assert.ok(ownCost <= a.p.speed);
            event(w, "vacate", [patient.id, follow.id, move, diag % 2, left]);
            w.pos = move.end;
            left -= move.paid;
          }
        }
      } else {
        let amount;
        if (name === "Lay on Hands") {
          assert.ok(a.lay >= fee && a.bonus);
          a.lay -= fee;
          a.bonus = false;
          clock.turn.bonus = true;
          amount = fee;
        } else {
          assert.ok(u.act(w, name, patient.id));
          const size = name === "Cure Wounds" ? 8 : 4;
          amount =
            roll(size, "restore", w.id, patient.id, 0) +
            roll(size, "restore", w.id, patient.id, 1) +
            a.p.prime;
        }
        assert.ok(target.hp === 0 && !target.dead);
        target.hp = Math.min(target.p.hp, amount);
        target.failures = 0;
        target.successes = 0;
        target.stable = false;
        event(w, "healed", [patient.id, name, fee, amount, target.hp]);
      }
    }
    if (!clock.turn.main) {
      w.dodge = true;
      event(w, "dodge", left);
    }
    clock.turn = null;
  }
  for (const [idx, { entity: w }] of sequence.entries()) {
    clock.now = when + Math.floor((6 * idx) / sequence.length);
    if (w.enemy) {
      targeted(w, 0);
      if (edition === "XMM" && w.boss) targeted(w, 1);
    } else aid(w);
  }
  clock.now = when + 6;
  if (handoff) handoff({ group, enemies, sequence });
  return {
    stop: "turn-two",
    at: s.at + 6,
    entry,
    logs,
    before,
    after: vitals(group),
    bills: u.receipts.slice(beginBill),
    deaths: receipt().slice(fromRoll),
  };
}
export function followup(i) {
  const road = from("road-2", i).rows,
    cross = from("crossing-2", i),
    trips = from("intake-2", i),
    trail = from("to-entrance-3", i),
    look = from("scouting-2", i);
  return road.map((x, j) => {
    try {
      const { u, view } = partyArrival(i, j, x, trail[j], cross[j], trips[j]);
      assert.equal(JSON.stringify(view), JSON.stringify(look[j]));
      return during(x.seed, "H2", () => opening(u, x, view));
    } catch (e) {
      console.error(i, j);
      throw e;
    }
  });
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [out, start, end] = process.argv.slice(2);
  for (let i = +start; i < +end; i++)
    writeFileSync(
      resolve(out, i + ".gz"),
      gzipSync(JSON.stringify(followup(i))),
      { flag: "wx" },
    );
}
