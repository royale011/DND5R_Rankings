// Immediate route, only after *actual* release from the H7 fight.
// No safe long wait is inferred from the waterfall itself.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { assets, lighting } from "./west_arrival.mjs";
import { share } from "./west_share.mjs";
import { link, data } from "./company.mjs";
import { room, feet, at } from "./den_board.mjs";
import { stamp, fetch } from "./den_entry.mjs";
import { pools } from "./den_pools.mjs";
import { clash } from "./den_clash.mjs";
const { face } = await link("outpost_gate");
const ids = (w) => w.id;
const alive = (w) => w.a.hp > 0 && !w.a.dead;
const load = (w) => [w.id, [...(w.spentLight ?? [])]];
const paid = (w) => [w.a.lay, w.a.slots.slice()];
function garrison(ed, site, relay) {
  const out = [];
  for (const [id, point] of Object.entries(site.ranks)) {
    if (id === "courier" && !relay) continue;
    const type =
      id === "Klarg" ? "Bugbear" : id === "Ripper" ? "Wolf" : "Goblin";
    const creature =
      type === "Bugbear" ? site.bear[ed] : data.enemies[type][ed];
    const bow = type === "Goblin";
    out.push({
      id: id === "courier" ? relay.by : id,
      point,
      label: type,
      hp: id === "courier" ? relay.hp : creature.hp,
      armor:
        type === "Bugbear"
          ? creature.armor
          : (creature.ac.ac ?? creature.ac) - 2 * Number(bow),
      bow,
      budget:
        id === "courier"
          ? relay.budget
          : type === "Bugbear"
            ? creature.hammers
            : !bow
              ? 0
              : ed === "XMM"
                ? null
                : 20,
      band: type === "Bugbear" ? "chief" : bow ? "guards" : "pack",
    });
  }
  return out;
}
export function go(input, past, cfg, next) {
  const { path, ctx, witness } = input;
  const { u, r, clock, now } = ctx;
  const p = u.persons,
    h7 = path.action;
  const scene = cfg.lair;
  const corridor = room(cfg.bridge, r.ruler);
  const row = {
    eligible: false,
    key: past.key,
    from: stamp(past),
    start: now(),
    stock: p.map(load),
    aid: [],
    afterContact: p.map(assets),
    wake: [],
    travel: [],
  };
  const prior = u.receipts.length;
  const stop = (reason) => ({
    ...row,
    reason,
    at: now(),
    after: p.map(assets),
    inventory: p.map(load),
    fees: u.receipts.slice(prior),
  });
  assert.equal(stamp(path), row.from);
  assert.deepEqual(row.afterContact, h7.final);
  assert.equal(now(), h7.at);
  assert.equal(h7.reason, "cleared");
  if (p.some((w) => w.a.dead)) return stop("smaller-party");
  const lamp = { ...path.light, keeper: h7.keeper };
  let ground = h7.lastLight;
  // Patients who are already stable don't receive a second death save.
  // Pay for one new turn before moving or using another action.
  clock.now += 6;
  clock.turn = null;
  const leg = (w, target, adjacent = false) =>
    corridor.walk({
      start: w.pos,
      remain: 240,
      allies: adjacent ? p.filter((z) => z !== w).map((z) => z.pos) : [],
      enemy: [],
      forbidden: [],
      goal: (q) => feet(r.ruler, q, target),
    });
  for (const hurt of p.filter((w) => !alive(w))) {
    assert.ok(hurt.a.stable);
    // Adjacent or clearly seen partners only. The team does not know
    // where someone in an unlit passage fell from this state alone.
    const keeper = p.find((w) => w.id === lamp.keeper);
    const origin = ground ?? keeper.pos;
    const bright =
      lamp.until > now() &&
      lamp.name !== "Dancing Lights" &&
      corridor.visible(origin, hurt.pos) &&
      feet(r.ruler, origin, hurt.pos) <=
        {
          Light: 40,
          Torch: 40,
          Lamp: 45,
          "Hooded Lantern": 60,
          "Produce Flame": 40,
        }[lamp.name];
    const options = [];
    for (const w of p.filter(alive)) {
      const dist = feet(r.ruler, w.pos, hurt.pos);
      if (!corridor.visible(w.pos, hurt.pos) || !bright) continue;
      const q = leg(w, hurt.pos, true);
      const touch = corridor.adjacent(q.p, hurt.pos);
      u.next(w);
      const way =
        touch && w.a.lay > 0
          ? "Lay on Hands"
          : touch && u.offer(w, "Cure Wounds")
            ? "Cure Wounds"
            : dist <= 60 && u.offer(w, "Healing Word")
              ? "Healing Word"
              : null;
      if (way) options.push({ w, way, q: way === "Healing Word" ? null : q });
    }
    clock.turn = null;
    if (!options.length) continue;
    const { w, way, q } = options.sort(
      (a, b) =>
        Number(b.way === "Lay on Hands") - Number(a.way === "Lay on Hands") ||
        Number(a.way === "Healing Word") - Number(b.way === "Healing Word") ||
        (a.q?.paid ?? 0) - (b.q?.paid ?? 0),
    )[0];
    const rise = w.prone ? Math.ceil(w.a.p.speed / 2) : 0;
    const elapsed =
      Math.max(1, Math.ceil(((q?.paid ?? 0) + rise) / w.a.p.speed)) * 6;
    if (now() + elapsed >= lamp.until) continue;
    const begin = now();
    w.prone = false;
    if (q) w.pos = q.p;
    if (
      q &&
      lamp.object &&
      lamp.keeper === w.id &&
      !ground &&
      w.h.held("Shield")
    )
      ground = w.pos.slice();
    clock.now += elapsed - 6;
    u.next(w);
    const before = paid(w),
      rolls = [];
    let amount;
    if (way === "Lay on Hands") {
      amount = Math.min(5, w.a.lay);
      w.a.lay -= amount;
      w.a.bonus = false;
      clock.turn.bonus = true;
    } else {
      assert.ok(u.act(w, way, hurt.id));
      for (let j = 0; j < 2; j++)
        rolls.push(
          face(
            path.scene.seed,
            way === "Cure Wounds" ? 8 : 4,
            "pools-after",
            w.id,
            way,
            hurt.id,
            j,
          ),
        );
      amount = rolls[0] + rolls[1] + w.a.p.prime;
    }
    const a = hurt.a;
    a.hp = Math.min(a.p.hp, amount);
    a.stable = false;
    a.failures = a.successes = 0;
    row.aid.push({
      from: begin,
      at: now(),
      by: w.id,
      to: hurt.id,
      way,
      before,
      after: paid(w),
      rolls,
      path: q,
      rise,
      amount,
      hp: a.hp,
    });
    clock.turn = null;
    clock.now += 6;
  }
  row.tended = now();
  row.afterAid = p.map(assets);
  // Only the separate defended-wait condition pays for an undisturbed
  // stay. It grants neither a free rest nor knowledge of the length.
  if (!p.every(alive) && cfg.waitForPatients) {
    const times = new Map();
    for (const [, t, k, what, ...a] of h7.events) {
      if (what === "foe-attack" && !a[15]) times.delete(a[1]);
      if (what === "death" && a[6]) times.set(k, t);
      if (what === "heal") times.delete(a[0]);
      if (what === "aid" && a[2]) times.set(a[0], t);
    }
    const watch = p.filter(alive).map(ids);
    if (!watch.length) return stop("unattended");
    const due = [];
    for (const w of p.filter((q) => !alive(q))) {
      const since = times.get(w.id);
      assert.ok(w.a.stable && since <= row.start);
      const span = face(path.scene.seed, 4, "H7-wake", w.id, since);
      due.push([w.id, since, span, since + 3600 * span]);
    }
    row.wait = { watch, due, from: now() };
    const last = Math.max(now(), ...due.map((d) => d[3]));
    if (last >= 259200) return stop("observation-limit");
    clock.now = r.arrival + last;
    for (const w of p) {
      if (!alive(w)) {
        w.a.hp = 1;
        w.a.stable = false;
        w.a.failures = w.a.successes = 0;
      }
      if (w.a.con === "Bless" || w.a.con === "Dancing Lights") w.a.con = "";
      w.a.temp = 0;
      w.agathys = w.flame = w.inspiration = w.bless = null;
    }
    row.wait.end = now();
  }
  if (!p.every(alive)) return stop("stable-awaits-help");
  if (p.some((w) => w.prone)) {
    row.wake = p.filter((w) => w.prone).map(ids);
    clock.now += 6;
  }
  for (const w of p) {
    w.prone = w.shield = w.dodge = w.attackSeen = false;
  }
  if (ground && lamp.until > now()) {
    const choices = p
      .map((w) => [w, leg(w, ground, true)])
      .filter(
        ([, l]) =>
          feet(r.ruler, l.p, ground) <= 5 && corridor.visible(l.p, ground),
      )
      .sort((a, b) => a[1].paid - b[1].paid);
    if (choices.length) {
      const [w, q] = choices[0];
      const cost = Math.max(1, Math.ceil(q.paid / w.a.p.speed)) * 6;
      row.pickup = { by: w.id, ground, from: now(), path: q, cost };
      w.pos = q.p;
      lamp.keeper = w.id;
      ground = null;
      clock.now += cost;
    }
  }
  const ready = p
    .slice()
    .sort((a, b) => 2 * b.h.ac + b.a.hp - (2 * a.h.ac + a.a.hp) || a.i - b.i);
  const ladder = cfg.bridge.stairs;
  for (const w of ready) {
    const q = leg(w, ladder);
    if (!at(q.p, ladder)) return stop("no-steps");
    row.travel.push([w.id, q, 6 * Math.ceil(q.paid / w.a.p.speed)]);
  }
  // Charge each leg including the last member and allow another round
  // to form up. No extra free opening move inside the boss's cavern.
  const travel = row.travel.reduce((n, f) => n + f[2], 0) + 12;
  row.beforeMarch = now();
  if (
    ground ||
    lamp.until <= now() + travel + 30 ||
    lamp.name === "Dancing Lights"
  ) {
    const wet = new Set(witness.wet);
    const v = lighting(u, p.map(ids), now, wet) ?? share(p, wet, now);
    if (!v) return stop("needs-light");
    row.newLight = v;
    lamp.name = v.method;
    lamp.keeper = v.id;
    lamp.until = v.until;
    lamp.object = ["Torch", "Lamp", "Hooded Lantern"].includes(v.method);
    clock.now = r.arrival + v.from;
  }
  clock.now += travel;
  if (now() >= 259200) return stop("observation-limit");
  if (now() >= lamp.until) return stop("needs-light");
  for (const [i, w] of ready.entries()) {
    w.pos = scene.deploy[i].slice();
    if (w.h.armorUntil && clock.now >= w.h.armorUntil) {
      w.h.ac = w.kit.baseAC;
      w.h.armorUntil = 0;
    }
    if (w.a.con === "Bless" && now() >= w.blessUntil) w.a.con = "";
    if (w.a.con === "Dancing Lights") w.a.con = "";
    if (w.a.rageOn && w.rageUntil && now() > w.rageUntil) w.a.rageOn = false;
  }
  const relay = h7.relay.run;
  assert.ok(!relay || now() >= relay.due);
  const alarms = [path.forewarned, relay?.due ?? null];
  const foreseen = alarms.some((n) => n !== null && n <= now());
  const start = {
    key: row.key,
    arrival: r.arrival,
    now: now(),
    line: p.map(assets),
    roster: garrison(r.edition, scene, relay),
    source: lamp,
    alarms,
    foreseen,
    seed: face(r.seed, 1073741823, "1A-chief-room", 1),
  };
  row.scene = start;
  row.ready = now();
  row.beforeFire = u.receipts.slice(prior);
  const action = clash(ctx, start, scene);
  row.action = action;
  const record = stop(action.reason);
  if (next) next({ ...input, lair: record });
  return record;
}
export function stairs(j, cfg, next = null) {
  const label = cfg.emissary
    ? "pools-far"
    : cfg.awaitClash
      ? "pools-late"
      : process.env.H6_POLICY === "request"
        ? "pools-talk"
        : "pools-standard";
  const earlier = fetch(label, j),
    done = new Map();
  if (earlier.some((v) => v.reason === "cleared")) {
    const resumed = pools(j, cfg, (input) => {
      const i = input.path.key[1];
      if (input.path.reason === "cleared")
        done.set(i, go(input, earlier[i], cfg, next));
    });
    assert.equal(stamp(resumed), stamp(earlier));
  }
  return earlier.map(
    (v, i) =>
      done.get(i) ?? {
        key: v.key,
        from: stamp(v),
        reason: "previous-stop",
        eligible: false,
      },
  );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [folder, lo, hi] = process.argv.slice(2),
    cfg = JSON.parse(readFileSync(resolve(folder, "..", "sources.json")));
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(folder, j + ".gz"),
      gzipSync(JSON.stringify(stairs(j, cfg)), { level: 1 }),
      { flag: "wx" },
    );
}
