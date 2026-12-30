// Bounded cost of accepting the printed exchange. The agreement does not
// make the hostage safe, create allies, promise a loan, or pay a ransom.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { readFileSync, writeFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { assets } from "./west_arrival.mjs";
import { link } from "./company.mjs";
import { recovery } from "./den_aid.mjs";
import { stamp, fetch } from "./den_entry.mjs";
import { room, feet } from "./den_board.mjs";
import { respite } from "./west_wait.mjs";
const { face } = await link("outpost_gate");
const id = (q) => q.id,
  up = (w) => !w.a.dead && w.a.hp > 0;
const exact = (p) => p.map(assets);
function stabilizations(b, a) {
  const last = new Map();
  for (const [, at, k, event, ...z] of b.events) {
    if (event === "foe-attack" && !z[15]) last.delete(z[1]);
    if (event === "death" && z[6]) last.set(k, at);
    if (event === "heal") last.delete(z[0]);
    if (event === "aid" && z[2]) last.set(z[0], at);
  }
  for (const [, , t, k, event, ...z] of a.rows) {
    if (event === "dying" && z[6]) last.set(k, t);
    if (event === "aid" && z[3]) last.set(z[0], t);
    if (event === "restore") last.delete(z[0]);
  }
  return last;
}
export function restOfParty(ctx, record, den, b, earlier, next) {
  const { u, r, now, clock } = ctx,
    p = u.persons;
  const before = exact(p),
    start = now(),
    fees = u.receipts.length;
  const still = p.filter((w) => !w.a.dead);
  const who = still
    .filter(up)
    .sort((x, y) => y.a.p.mod.Persuasion - x.a.p.mod.Persuasion)[0];
  const state = {
    key: record.key,
    eligible: false,
    source: stamp(earlier),
    start,
    before,
    origin: b.reason,
    captive: "bound",
    speaker: who?.id ?? null,
    chief: b.ranks.find((q) => q[0] === "Yeemik")[1],
    accepted: false,
    stock: 1,
    plan: [],
    urgent: [],
    wakes: [],
  };
  const end = (reason) => ({
    ...state,
    at: now(),
    reason,
    after: exact(p),
    paid: u.receipts.slice(fees),
  });
  assert.ok(
    b.prisoner.bound &&
      b.prisoner.hp === 1 &&
      now() === earlier.at &&
      b.at <= now(),
  );
  if (!who || !state.chief || earlier.pending.length) return end("cannot-hear");
  // Common to both responses, conditional on Yeemik discussing a swap.
  // The ordinary language is sufficient. No free turn while saves are pending.
  state.plan.push([who.id, now(), "listen"]);
  clock.now += 6;
  state.plan.push([who.id, now(), "undertake"]);
  clock.now += 6;
  state.accepted = true;
  state.termsAt = now();
  if (still.length !== 4) return end("depleted");
  const board = room(den, r.ruler);
  let ground = earlier.ground;
  const reach = (x, y) => feet(r.ruler, x.pos, y.pos);
  const visible = (v) => {
    if (
      v.pos[0] <= 5 &&
      board.visible([3, 6, 0], v.pos) &&
      feet(r.ruler, [3, 6, 0], v.pos) <= 20
    )
      return true;
    const light = record.source;
    if (now() >= light.until) return false;
    const owner = p.find((w) => w.id === light.keeper);
    if (light.name === "Dancing Lights")
      return (
        owner.a.con === light.name &&
        record.movedLights[2].some(
          (z) => board.visible(z, v.pos) && feet(r.ruler, z, v.pos) <= 10,
        )
      );
    const lamp = ground ?? owner.pos;
    return (
      board.visible(lamp, v.pos) &&
      feet(r.ruler, lamp, v.pos) <=
        {
          Light: 40,
          Lamp: 45,
          Torch: 40,
          "Produce Flame": 40,
          "Hooded Lantern": 60,
        }[light.name]
    );
  };
  // At peace there is time for touch healing. Do not force a long wait
  // if someone can restore a patient with a remaining, usable resource.
  for (const target of p.filter((w) => !up(w))) {
    const a = target.a;
    assert.ok(a.stable && !a.hp);
    if (!visible(target)) continue;
    const plans = [];
    for (const helper of p.filter(up)) {
      const own = helper.a;
      u.next(helper);
      if (!board.visible(helper.pos, target.pos)) continue;
      const speed = own.p.speed;
      const rise = helper.prone ? Math.ceil(speed / 2) : 0;
      const path = board.walk({
        start: helper.pos,
        remain: speed - rise,
        allies: p.filter((q) => q !== helper).map((q) => q.pos),
        enemy: b.ranks.filter((q) => q[1]).map((q) => q[2]),
        forbidden: [b.prisoner.pos],
        goal: (q) => feet(r.ruler, q, target.pos),
      });
      const adjacent = board.adjacent(path.p, target.pos);
      const way =
        adjacent && own.lay > 0
          ? "Lay on Hands"
          : adjacent && u.offer(helper, "Cure Wounds")
            ? "Cure Wounds"
            : reach(helper, target) <= 60 && u.offer(helper, "Healing Word")
              ? "Healing Word"
              : null;
      if (way)
        plans.push({
          helper,
          way,
          path: way === "Healing Word" ? null : path,
          rise,
        });
    }
    if (!plans.length) continue;
    plans.sort(
      (x, y) =>
        Number(x.way !== "Lay on Hands") - Number(y.way !== "Lay on Hands") ||
        Number(x.way === "Healing Word") - Number(y.way === "Healing Word") ||
        (x.path?.paid ?? 0) - (y.path?.paid ?? 0),
    );
    const { helper, way, path, rise } = plans[0],
      act = helper.a;
    u.next(helper);
    if (path) helper.pos = path.p;
    helper.prone = false;
    if (
      way !== "Healing Word" &&
      !ground &&
      record.source.object &&
      helper.id === record.source.keeper &&
      helper.h.held("Shield")
    )
      ground = helper.pos.slice();
    let raw;
    const dice = [];
    const prior = [act.lay, act.slots.slice()];
    if (way === "Lay on Hands") {
      raw = Math.min(act.lay, 5);
      act.lay -= raw;
      act.bonus = false;
      clock.turn.bonus = true;
    } else {
      assert.ok(u.act(helper, way, target.id));
      for (let i = 0; i < 2; i++)
        dice.push(
          face(
            record.seed,
            way === "Healing Word" ? 4 : 8,
            "den-late",
            helper.id,
            way,
            target.id,
            i,
          ),
        );
      raw = dice[0] + dice[1] + act.p.prime;
    }
    a.hp = Math.min(a.p.hp, raw);
    a.stable = false;
    a.failures = a.successes = 0;
    state.urgent.push({
      at: now(),
      by: helper.id,
      patient: target.id,
      rise,
      path,
      way,
      dice,
      prior,
      after: [act.lay, act.slots.slice()],
      amount: raw,
      hp: a.hp,
      feet: reach(helper, target),
    });
    clock.turn = null;
    clock.now += 6;
  }
  clock.turn = null;
  state.direct = exact(p);
  state.immediate = now();
  const last = stabilizations(b, earlier);
  for (const w of p.filter((v) => !up(v))) {
    const stable = last.get(w.id);
    assert.ok(w.a.stable && stable !== undefined && stable <= start);
    const hours = face(record.seed, 4, "den-wake", w.id, stable);
    state.wakes.push([w.id, stable, hours, stable + 3600 * hours]);
  }
  state.wakes.sort((a, b) => a[3] - b[3]);
  for (const [key, , , due] of state.wakes) {
    if (due >= 259200) return end("observation");
    assert.ok(now() <= due);
    clock.now = r.arrival + due;
    const a = p.find((w) => w.id === key).a;
    assert.ok(a.stable && !a.dead && !a.hp);
    a.hp = 1;
    a.failures = a.successes = 0;
    a.stable = false;
  }
  state.awake = now();
  state.onFeet = exact(p);
  // A stop in fighting is not a free short rest. This section explicitly
  // assumes guarded downtime; no XP, equipment or ally appears.
  const proof = {
    at: now(),
    accepted: true,
    captive: "bound",
    supported: true,
  };
  state.pause = respite(u, r, now, proof, "den");
  if (now() >= 259200) return end("observation");
  for (const w of p) {
    if (w.a.con === "Bless" && w.blessUntil <= now()) w.a.con = "";
    if (w.a.con === "Dancing Lights" && record.source.until <= now())
      w.a.con = "";
    if (w.h.armorUntil && clock.now >= w.h.armorUntil) {
      w.h.ac = w.kit.baseAC;
      w.h.armorUntil = 0;
    }
    if (w.prone) state.plan.push([w.id, now(), "rise"]);
    w.prone = false;
    w.a.rageOn = false;
    w.shield = false;
  }
  clock.now += 6;
  state.lightLeft = Math.max(0, record.source.until - now());
  state.ground = ground;
  // A request for aid may be made without knowing the contents of the
  // chief's pouch. Refusal and a real loan are separate conditions.
  const hurt = p
    .filter((v) => v.a.hp < v.a.p.hp)
    .sort((x, y) => x.a.hp / x.a.p.hp - y.a.hp / y.a.p.hp);
  if (hurt.length && hurt[0].a.hp * 2 <= hurt[0].a.p.hp) {
    const target = hurt[0];
    state.request = {
      at: now(),
      by: who.id,
      patient: target.id,
      before: target.a.hp,
    };
    clock.now += 6;
    const hp = target.a.hp;
    const dice = [1, 2].map((i) =>
      face(record.seed, 4, "den-loan", target.id, i),
    );
    const gained = Math.min(target.a.p.hp - hp, dice[0] + dice[1] + 2);
    state.loan = {
      requestedAt: now(),
      at: now() + 12,
      dice,
      recipient: target.id,
      owner: "Yeemik",
      remaining: 0,
      hp: hp + gained,
      gained,
    };
    // The optional branch is not charged to the decline route.
  }
  state.lightLeft = Math.max(0, record.source.until - now());
  const result = end("can-continue");
  if (next) next({ ctx, record, den, b, earlier, result });
  return result;
}
export function terms(j, sources, next = null) {
  const scenario =
    process.env.H6_POLICY === "request" ? "den-rescue-talk" : "den-rescue";
  const prior = fetch(scenario, j),
    newer = new Map();
  const replay = recovery(j, sources, (ctx, record, den, foot, proof) => {
    const i = record.key[1];
    assert.equal(stamp(prior[i].care), stamp(proof));
    newer.set(i, restOfParty(ctx, record, den, foot, proof, next));
  });
  assert.equal(stamp(replay), stamp(prior));
  return prior.map(
    (q, i) =>
      newer.get(i) ?? {
        key: q.key,
        eligible: false,
        reason: "earlier-stop",
        prior: stamp(q),
      },
  );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [folder, lo, hi] = process.argv.slice(2);
  const sources = JSON.parse(
    readFileSync(resolve(folder, "..", "sources.json")),
  );
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(folder, j + ".gz"),
      gzipSync(JSON.stringify(terms(j, sources)), { level: 1 }),
      { flag: "wx" },
    );
}
