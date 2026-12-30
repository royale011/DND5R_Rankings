// The first declared stop in hostilities is conditional. Yeemik has not
// yet freed Sildar. Count only aid delivered by members of this party.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { assets } from "./west_arrival.mjs";
import { fetch, reachDen, stamp } from "./den_entry.mjs";
import { clash } from "./den_clash.mjs";
import { room, feet } from "./den_board.mjs";
import { link } from "./company.mjs";
const { face } = await link("outpost_gate");
const { during, peer } = await link("field_picker");
const id = (w) => w.id;
const awake = (w) => !w.a.dead && w.a.hp > 0;
const need = (w) => !w.a.dead && !w.a.hp && !w.a.stable;
function condition(w) {
  return {
    ...assets(w),
    prone: w.prone,
    failed: w.a.failures,
    passed: w.a.successes,
  };
}
function drive(ctx, gate, den, b) {
  const { u, r, now, clock } = ctx;
  const p = u.persons,
    grid = r.ruler;
  const before = p.map(condition),
    paid = u.receipts.length;
  assert.deepEqual(p.map(assets), b.final);
  assert.equal(now(), b.at);
  const board = room(den, grid);
  const phase = b.init.map((row) => row[0]);
  const label = b.reason === "parley" ? b.signal.response : "Yeemik";
  const ordinal = phase.indexOf(label);
  assert.ok(ordinal >= 0);
  let rd = b.round,
    by = label,
    step = ordinal;
  const rows = [],
    rolls = [],
    used = new Set();
  const emit = (event, ...detail) =>
    rows.push([rd, step, now(), by, event, ...detail]);
  const roll = (n, tag, to = "", index = 0) => {
    const key = [rd, by, tag, to, index];
    assert.ok(!used.has(JSON.stringify(key)));
    used.add(JSON.stringify(key));
    const value = face(gate.seed, n, "den-care", ...key);
    rolls.push([...key, n, value]);
    return value;
  };
  const source = gate.source;
  const pc = (name) => p.find((y) => y.id === name);
  let ground = b.lastLight;
  const object = (w) => !ground && source.object && source.keeper === w.id;
  function available(q) {
    if (
      q[0] <= 5 &&
      board.visible([3, 6, 0], q) &&
      feet(grid, [3, 6, 0], q) <= 20
    )
      return true;
    if (source.until <= now()) return false;
    const carrier = pc(source.keeper);
    if (source.name === "Dancing Lights")
      return (
        carrier.a.con === source.name &&
        gate.movedLights[2].some(
          (s) => board.visible(s, q) && feet(grid, s, q) <= 10,
        )
      );
    const centre = ground ?? carrier.pos;
    return (
      board.visible(centre, q) &&
      feet(grid, centre, q) <=
        {
          Torch: 40,
          Lamp: 45,
          "Hooded Lantern": 60,
          "Produce Flame": 40,
          Light: 40,
        }[source.name]
    );
  }
  function tend(w) {
    const a = w.a;
    const speed = a.p.speed;
    const rising = w.prone ? Math.ceil(speed / 2) : 0;
    const seen = p.filter(
      (t) => need(t) && board.visible(w.pos, t.pos) && available(t.pos),
    );
    if (!seen.length) return;
    const adjacent = (tile, t) => board.adjacent(tile, t.pos);
    const plans = [];
    for (const t of seen) {
      const path = board.walk({
        start: w.pos,
        remain: speed - rising,
        allies: p.filter((other) => other !== w).map((other) => other.pos),
        enemy: b.ranks.filter((q) => q[1] > 0).map((q) => q[2]),
        forbidden: [b.prisoner.pos],
        goal: (point) => feet(grid, point, t.pos),
      });
      const near = path && adjacent(path.p, t);
      const remote =
        a.bonus && feet(grid, w.pos, t.pos) <= 60 && u.offer(w, "Healing Word");
      const spell =
        near && a.lay > 0 && a.bonus
          ? "Lay on Hands"
          : near && u.offer(w, "Cure Wounds")
            ? "Cure Wounds"
            : remote
              ? "Healing Word"
              : near
                ? "Help"
                : null;
      if (!spell) continue;
      // We have observed the sequence after one complete round. The
      // chooser cannot look up the next death-save face or the roll tally.
      const gap =
        rd > 1 ? (phase.indexOf(t.id) - step + phase.length) % phase.length : 0;
      plans.push({
        id: t.id,
        spell,
        path: spell === "Healing Word" ? null : path,
        gap,
      });
    }
    const pick = peer(
      w.id,
      rd,
      "triage",
      plans,
      id,
      (x) =>
        1000 * Number(x.spell === "Help") + 10 * x.gap + (x.path?.paid ?? 0),
    );
    if (!pick) return;
    const v = pc(pick.id),
      target = v.a;
    if (w.prone) {
      w.prone = false;
      emit("rise", rising);
    }
    if (pick.path?.paid) {
      assert.ok(pick.path.paid <= speed - rising);
      emit("walk", pick.path.path, pick.path.paid);
      w.pos = pick.path.p;
    }
    const name = pick.spell;
    if (name !== "Healing Word") {
      assert.ok(board.adjacent(w.pos, v.pos));
      if (object(w) && w.h.held("Shield")) {
        ground = w.pos.slice();
        emit("set", ground);
      }
    }
    const reach = feet(grid, w.pos, v.pos);
    if (name === "Help") {
      const natural = roll(20, "medicine", v.id);
      const extra = a.p.mod.Medicine;
      const ok = natural + extra >= 10;
      if (ok) {
        target.failures = target.successes = 0;
        target.stable = true;
      }
      clock.turn.main = true;
      emit("aid", v.id, natural, extra, ok, reach);
      return;
    }
    let gain = 0;
    if (name === "Lay on Hands") {
      gain = Math.min(5, a.lay);
      a.lay -= gain;
      a.bonus = false;
      clock.turn.bonus = true;
    } else {
      assert.ok(u.act(w, name, v.id));
      const sides = name === "Healing Word" ? 4 : 8;
      gain =
        roll(sides, "care", v.id) + roll(sides, "care", v.id, 1) + a.p.prime;
    }
    target.hp = Math.min(target.p.hp, gain);
    target.stable = false;
    target.failures = target.successes = 0;
    emit("restore", v.id, name, gain, target.hp, reach, a.lay);
  }
  function done(reason) {
    clock.turn = null;
    return {
      eligible: false,
      prior: stamp(b),
      at: now(),
      reason,
      before,
      after: p.map(condition),
      rows,
      rolls,
      ground,
      paid: u.receipts.slice(paid),
      awake: p.filter(awake).map(id),
      dead: p.filter((w) => w.a.dead).map(id),
      stable: p.filter((w) => !w.a.hp && w.a.stable && !w.a.dead).map(id),
      pending: p.filter(need).map(id),
    };
  }
  if (!p.some(need)) return done("settled-before-reply");
  // The hero who merely answered verbally may still use their action,
  // without getting a new turn or making the same death save twice.
  for (let n = ordinal; n < ordinal + phase.length * 6; n++) {
    rd = b.round + Math.floor(n / phase.length);
    step = n % phase.length;
    by = phase[step];
    const w = pc(by);
    if (!w) continue;
    const same = n === ordinal;
    clock.now =
      r.arrival +
      gate.now +
      6 * (rd - 1) +
      Math.floor((6 * step) / phase.length);
    if (now() >= 259200) return done("time");
    if (w.a.dead) continue;
    if (same) assert.ok(b.reason === "parley" && awake(w));
    const a = w.a;
    if (need(w)) {
      const value = roll(20, "death");
      const add =
        w.bless?.a.con === "Bless" && now() < w.bless.blessUntil
          ? roll(4, "bless")
          : 0;
      if (value === 20) {
        a.hp = 1;
        a.failures = a.successes = 0;
      } else {
        if (value === 1) a.failures += 2;
        else if (value + add >= 10) a.successes++;
        else a.failures++;
        if (a.failures >= 3) a.dead = true;
        if (a.successes >= 3) {
          a.stable = true;
          a.failures = a.successes = 0;
        }
      }
      emit(
        "dying",
        value,
        add,
        a.hp,
        a.failures,
        a.successes,
        a.dead,
        a.stable,
      );
    }
    if (!p.some(need)) return done("settled");
    if (!awake(w)) continue;
    if (same) clock.turn = { a, main: false, bonus: false };
    else u.next(w);
    tend(w);
    clock.turn = null;
    if (!p.some(need)) return done("settled");
  }
  return done("unresolved");
}
export function aid(ctx, record, den, all, after = null) {
  const foot = clash(ctx, record, den);
  assert.equal(stamp(foot), stamp(all[record.key[1]].fight));
  return afterClash(ctx, record, den, foot, after);
}
export function afterClash(ctx, record, den, foot, after = null) {
  if (!["parley", "hearing"].includes(foot.reason))
    return { reason: "not-halted", prior: stamp(foot), eligible: false };
  const f = during(record.seed, "H6-help", () => drive(ctx, record, den, foot));
  const proof = { ...f.result, ties: f.rolls };
  if (after) after(ctx, record, den, foot, proof);
  return proof;
}
export function recovery(j, sources, after = null) {
  const label = process.env.H6_POLICY === "request" ? "den-talk" : "den-view";
  const original = fetch(label, j);
  if (
    !original.some(
      (k) => k.fight && ["parley", "hearing"].includes(k.fight.reason),
    )
  )
    return original.map((v) => ({
      key: v.key,
      eligible: false,
      reason: "before-aid",
      prior: stamp(v),
    }));
  const actual = reachDen(j, sources, (ctx, record, floor) =>
    aid(ctx, record, floor, original, after),
  );
  return actual.map((x, i) => ({
    key: x.key,
    eligible: false,
    prior: stamp(original[i]),
    reason: x.fight?.reason ?? "before-aid",
    ...(x.fight ? { care: x.fight } : {}),
  }));
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [folder, lo, hi] = process.argv.slice(2),
    sources = JSON.parse(readFileSync(resolve(folder, "..", "sources.json")));
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(folder, j + ".gz"),
      gzipSync(JSON.stringify(recovery(j, sources)), { level: 1 }),
      { flag: "wx" },
    );
}
