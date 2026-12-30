// Continue from a signed H8 end. The jade price is a declared trial.
// A rich demand with a refusal remains a separate negotiation.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { pathToFileURL } from "node:url";
import { stairs } from "./den_stairs.mjs";
import { fetch, stamp } from "./den_entry.mjs";
import { room, feet } from "./den_board.mjs";
import { assets, lighting } from "./west_arrival.mjs";
import { share } from "./west_share.mjs";
import { atCamp } from "./meet_at_fork.mjs";
import { link } from "./company.mjs";
const { face } = await link("outpost_gate");
const { camp, H } = await link("wagon_rules");
const id = (w) => w.id;
const active = (w) => !w.a.dead && w.a.hp > 0;
const needProof = (r) =>
  r.reason === "cleared" &&
  r.action.ranks.some(([k, h]) => k === "Klarg" && !h) &&
  r.after.some((z) => z.hp > 0 && !z.dead);
const cap = 72 * H;
const passage = [
  [6, 5],
  [7, 5],
  [8, 6],
  [9, 6],
  [10, 6],
  [11, 6],
  [11, 7],
  [11, 8],
  [11, 9],
  [11, 10],
  [11, 11],
  [10, 12],
];
export function escort(input, previous, cfg) {
  const { ctx, record, lair, b, result } = input;
  const { u, r, clock, now, outcome } = ctx;
  const p = u.persons;
  assert.equal(stamp(previous), stamp(lair));
  assert.deepEqual(p.map(assets), lair.after);
  assert.ok(
    needProof(lair) &&
      lair.at === now() &&
      result.accepted &&
      result.chief > 0 &&
      b.prisoner.bound &&
      b.prisoner.hp === 1,
  );
  const here = room(cfg.lair, r.ruler),
    crew = p.filter((w) => !w.a.dead);
  const rank = lair.action.ranks;
  const seed = lair.scene.seed;
  const events = [],
    ownership = new Map(),
    slots = new Map();
  const y = {
    eligible: false,
    key: lair.key,
    from: stamp(lair),
    deal: stamp(result),
    cargo: record.cargo,
    start: now(),
    party: crew.map(id),
    events,
    guide: { hp: b.prisoner.hp, bound: true, location: "H6", dead: false },
    casualties: p.filter((w) => w.a.dead).map(id),
  };
  const stop = (reason) => ({
    ...y,
    reason,
    at: now(),
    after: p.map(assets),
    ownership: [...ownership],
    carried: [...slots],
  });
  const fee = (name, n, detail = {}) => {
    assert.ok(Number.isSafeInteger(n) && n >= 0);
    const from = now();
    clock.now += n;
    // Combat callbacks no longer run here, but their time limits do.
    for (const w of crew) {
      if (w.a.rageOn && w.rageUntil && now() > w.rageUntil) w.a.rageOn = false;
      if (w.a.con === "Bless" && now() >= w.blessUntil) w.a.con = "";
      if (w.a.con === "Dancing Lights" && now() >= source.until) w.a.con = "";
      if (w.h.armorUntil && clock.now >= w.h.armorUntil) {
        w.h.ac = w.kit.baseAC;
        w.h.armorUntil = 0;
      }
    }
    events.push({ from, at: now(), name, ...detail });
  };
  const rolls = (n, tag, ...args) => face(seed, n, "H8-return", tag, ...args);
  if (!outcome || outcome.snake || outcome.water) return stop("western-hazard");
  // Keep at least seven pounds free for the heaviest acquired cutter.
  // Use the complete original equipment mass even after ammunition is spent.
  const burden = crew.map((w) => [
    w.id,
    w.kit.load100,
    w.kit.normal100,
    w.kit.normal100 - w.kit.load100 - 700,
  ]);
  y.carry = burden;
  for (const [k, , , free] of burden) slots.set(k, free);
  const candidates = () =>
    crew
      .filter(active)
      .sort((x, z) => slots.get(z.id) - slots.get(x.id) || x.i - z.i);
  const take = (w, key, mass) => {
    assert.ok(!ownership.has(key) && active(w) && slots.get(w.id) >= mass);
    ownership.set(key, w.id);
    slots.set(w.id, slots.get(w.id) - mass);
  };
  const way = (w, q) =>
    here.walk({
      start: w.pos,
      remain: 150,
      allies: crew.filter((z) => z !== w).map((z) => z.pos),
      enemy: [],
      forbidden: [cfg.lair.pit],
      goal: (t) => feet(r.ruler, t, q),
    });
  const approach = (w, target, name, time, detail = {}) => {
    const walk = way(w, target);
    if (feet(r.ruler, walk.p, target) > 5 || !here.visible(walk.p, target))
      return false;
    fee(name, time + 6 * Math.ceil(walk.paid / w.a.p.speed), {
      by: w.id,
      walk,
      target,
      ...detail,
    });
    w.pos = walk.p;
    return true;
  };
  clock.turn = null;
  const source = { ...lair.scene.source };
  y.effects = crew.map((w) => [
    w.id,
    !!w.a.rageOn,
    w.rageUntil ?? null,
    w.a.con,
    w.blessUntil ?? null,
  ]);
  fee("stand", 6, { able: crew.filter(active).map(id) });
  let lamp = lair.action.keeper;
  const dropped = lair.action.lastLight;
  if (dropped) {
    const hand = candidates().find(
      (w) => feet(r.ruler, way(w, dropped).p, dropped) <= 5,
    );
    if (!hand || !approach(hand, dropped, "recover-light", 6))
      return stop("light-left-behind");
    lamp = hand.id;
  }
  if (!crew.some((w) => active(w) && w.id === lamp)) {
    // A carried light on a fallen ally is still available if reached.

    const prev = p.find((w) => w.id === lamp);
    const hand = candidates()[0];
    if (
      !source.object &&
      source.name === "Light" &&
      !prev.a.dead &&
      prev.a.stable
    ) {
      // The bearer will move only if actually revived below.
    } else if (source.object && approach(hand, prev.pos, "recover-light", 6))
      lamp = hand.id;
    else {
      const wet = new Set(input.witness.wet),
        before = u.receipts.length;
      const choice =
        lighting(u, crew.filter(active).map(id), now, wet) ??
        share(crew, wet, now);
      if (!choice) return stop("light-carrier");
      fee("relight", choice.from - now(), {
        by: choice.id,
        choice,
        fees: u.receipts.slice(before),
        prior: lamp,
      });
      lamp = choice.id;
      source.name = choice.method;
      source.until = choice.until;
    }
  }
  if (now() >= source.until) return stop("dark");
  const owner = candidates().find((w) => slots.get(w.id) >= 300);
  if (!owner || !approach(owner, [25, 15, 0], "search", 60))
    return stop("no-search");
  const coins = candidates().find(
    (w) => slots.get(w.id) >= (w === owner ? 4000 : 3700),
  );
  for (const item of ["jade", "bottle-a", "bottle-b"]) take(owner, item, 100);
  if (coins) {
    if (coins !== owner && !approach(coins, owner.pos, "handover", 6))
      return stop("uncarried");
    take(coins, "coins", 3700);
  }
  const potion = (target) => {
    const item = ["bottle-a", "bottle-b"].find(
      (q) => ownership.get(q) === owner.id,
    );
    if (!item || !active(owner)) return false;
    const guide = target.id === "Sildar";
    const a = guide ? y.guide : target.a;
    if (a.dead) return false;
    const { hp } = a;
    const dice = [1, 2].map((j) => rolls(4, item, j));
    const detail = {
      item,
      to: target.id,
      hp,
      dice,
      toHP: Math.min(guide ? 27 : a.p.hp, hp + dice[0] + dice[1] + 2),
    };
    if (!guide) {
      if (!approach(owner, target.pos, "potion", 12, detail)) return false;
      a.stable = false;
      a.failures = a.successes = 0;
    } else fee("potion", 12, { by: owner.id, ...detail });
    a.hp = detail.toHP;
    ownership.set(item, null);
    slots.set(owner.id, slots.get(owner.id) + 100);
    return true;
  };
  // If the two doses do not cover all patients, start with the allies
  // able to take over. Never spend their resources while they are down.
  const patients = crew.filter((w) => !active(w));
  const support = (w) =>
    Number(
      w.a.lay > 0 ||
        (w.a.slots[0] > 0 &&
          ["Healing Word", "Cure Wounds"].some((t) => w.a.prepared.has(t))),
    );
  if (patients.length > 2) patients.sort((a, b) => support(b) - support(a));
  function relief(w, field = false) {
    for (const h of crew.filter(active)) {
      u.next(h);
      const a = h.a;
      const name =
        a.lay > 0
          ? "Lay on Hands"
          : u.offer(h, "Cure Wounds")
            ? "Cure Wounds"
            : u.offer(h, "Healing Word")
              ? "Healing Word"
              : null;
      clock.turn = null;
      if (!name) continue;
      if (!field && !approach(h, w.pos, "assist", 6)) continue;
      if (field && (order.indexOf(h) < order.indexOf(w) || h.a.p.speed < 20))
        continue;
      const from = u.receipts.length;
      const before = [a.lay, a.slots.slice()],
        dice = [];
      let amount;
      u.next(h);
      if (name === "Lay on Hands") {
        amount = Math.min(a.lay, 5);
        a.lay -= amount;
        clock.turn.bonus = true;
        a.bonus = false;
      } else {
        assert.ok(u.act(h, name, w.id));
        for (let i = 0; i < 2; i++)
          dice.push(
            rolls(
              name === "Cure Wounds" ? 8 : 4,
              "relief",
              field ? "slope" : "lair",
              h.id,
              w.id,
              i,
            ),
          );
        amount = dice[0] + dice[1] + a.p.prime;
      }
      w.a.hp = Math.min(amount, w.a.p.hp);
      w.a.stable = false;
      w.a.failures = w.a.successes = 0;
      clock.turn = null;
      fee("relief", 6, {
        by: h.id,
        to: w.id,
        field,
        method: name,
        before,
        balance: [a.lay, a.slots.slice()],
        dice,
        amount,
        hp: w.a.hp,
        commits: u.receipts.slice(from),
      });
      return true;
    }
    return false;
  }
  for (const w of patients) {
    assert.ok(w.a.stable);
    if (!potion(w) && !relief(w)) return stop("needs-patient-transfer");
  }
  if (!crew.every(active)) return stop("not-mobile");
  const blade = rank.find(([who, h]) => who.startsWith("panel") && !h);
  const remains = rank.find(([who]) => who === "Klarg")[2];
  const carrier = candidates().find((w) => slots.get(w.id) >= 1200);
  if (
    !carrier ||
    !blade ||
    !approach(carrier, blade[2], "blade", 6, { source: blade[0] }) ||
    !approach(carrier, remains, "evidence", 60, { source: "Klarg" })
  )
    return stop("needs-proof");
  take(carrier, "evidence", 1200);
  y.loot = [...ownership];
  y.beforeReturn = [...slots];
  if (now() >= source.until) return stop("dark");
  // Follow the actual route back. H7's courier must either be present in
  // the H8 roster, or have been stopped. Never fight a duplicate.
  for (const w of crew) {
    const q = here.walk({
      start: w.pos,
      remain: 160,
      allies: [],
      enemy: [],
      forbidden: [cfg.lair.pit],
      goal: (z) => feet(r.ruler, z, cfg.bridge.stairs),
    });
    if (feet(r.ruler, q.p, cfg.bridge.stairs)) return stop("stair-obstruction");
    fee("regroup", 6 * Math.ceil(q.paid / w.a.p.speed), { by: w.id, walk: q });
    w.pos = q.p;
  }
  y.lamp = lamp;
  const map = room(cfg.bridge, r.ruler);
  const q = map.walk({
    start: cfg.bridge.stairs,
    remain: 240,
    allies: [],
    enemy: [],
    forbidden: [],
    goal: (z) => feet(r.ruler, z, [6, 5, 0]),
  });
  if (feet(r.ruler, q.p, [6, 5, 0])) return stop("no-bridge");
  const rate = Math.min(...crew.map((w) => w.a.p.speed));
  fee("return", 12 + 6 * Math.ceil((q.paid + 5 * (crew.length - 1)) / rate), {
    team: crew.map(id),
    walk: q,
  });
  if (now() >= source.until || now() >= cap) return stop("return-unobserved");
  // Existing agreement, living leader and uninjured captive, hand to hand.
  fee("present", 6, { by: carrier.id, to: "Yeemik" });
  ownership.set("evidence", "Yeemik");
  slots.set(carrier.id, slots.get(carrier.id) + 1200);
  y.presented = now();
  assert.equal(ownership.get("jade"), owner.id);
  const speaker = crew
    .slice()
    .sort((a, z) => z.a.p.mod.Persuasion - a.a.p.mod.Persuasion)[0];
  const offer = [0, 1].map((i) => rolls(20, "counter", speaker.id, i));
  y.demands = {
    available: 4000 + (coins ? 3200 : 0),
    speaker: speaker.id,
    mod: speaker.a.p.mod.Persuasion,
    offer,
  };
  fee("jade", 6, { by: owner.id, to: "Yeemik", gp: 40 });
  ownership.set("jade", "Yeemik");
  slots.set(owner.id, slots.get(owner.id) + 100);
  fee("untie", 12, { by: carrier.id, hp: y.guide.hp });
  y.guide.bound = false;
  y.released = now();
  potion({ id: "Sildar" });
  fee("escort", 12, { members: [...crew.map(id), "Sildar"], hp: y.guide.hp });
  if (now() >= cap) return stop("released-only");
  if (now() >= source.until) return stop("exit-unlit");
  const pass = passage.map((pt) => [...pt, 0]);
  let turn = !!outcome.disrupted;
  // Each traveler waits out the hazard before the next steps onto the ledge.
  // Use the original upper formation. The hostage goes between two escorts.
  const order = crew.filter((w) => w.id !== lamp);
  order.unshift(crew.find((w) => w.id === lamp));
  order.splice(Math.max(1, order.length - 1), 0, { id: "Sildar", guide: true });
  let distance = 0,
    diag = 0;
  for (const [i, q] of pass.entries())
    if (i) {
      const last = pass[i - 1];
      distance += feet(r.ruler, last, q, diag);
      if (q[0] !== last[0] && q[1] !== last[1]) diag++;
      if ((q[0] === 8 || q[0] === 10) && q[1] === 6) distance += 5;
    }
  for (const w of order) {
    const pace = w.guide ? 30 : w.a.p.speed;
    const z = { by: w.id, distance, prior: turn };
    if (!turn) {
      const mod = w.guide ? 0 : (w.a.p.mod.Acrobatics ?? w.a.p.stat[1]);
      const d20 = rolls(20, "balance", w.id);
      z.check = [d20, mod];
      if (d20 + mod < 10) {
        turn = true;
        const save = rolls(20, "save", w.id);
        const resist = w.guide ? 0 : w.a.p.save[1];
        const dice = [0, 1].map((i) => rolls(6, "collapse", w.id, i));
        const n = dice[0] + dice[1],
          harm = save + resist >= 10 ? Math.floor(n / 2) : n;
        const a = w.guide ? y.guide : w.a;
        const hp = a.hp,
          tmp = a.temp ?? 0;
        if (w.guide) a.hp = Math.max(0, hp - harm);
        else {
          assert.ok(!w.a.con && !w.a.rageOn);
          w.a.hit(harm, { die: (sides) => rolls(sides, "damage", w.id) }, true);
        }
        z.rock = {
          save,
          resist,
          dice,
          harm,
          hp,
          tmp,
          after: a.hp,
          left: a.temp ?? 0,
        };
      }
    }
    if (z.rock && !z.rock.after) {
      // Reaching the lip is only the first part of the return leg. The
      // next escort is still at the upper end, 20 ft from the casualty.
      const approachCost = 20;
      fee("ledge", 6, { ...z, stopped: approachCost });
      if (w.guide || w.a.dead) return stop("rubble-care");
      const dying = rolls(20, "death-at-ledge", w.id);
      fee("death-save", 0, { patient: w.id, dying });
      if (dying === 20) {
        w.a.hp = 1;
        w.a.stable = false;
        w.a.failures = w.a.successes = 0;
      } else {
        if (dying === 1) w.a.failures += 2;
        else if (dying < 10) w.a.failures++;
        else w.a.successes++;
        const vial = ["bottle-a", "bottle-b"].find(
          (q) => ownership.get(q) === owner.id,
        );
        if (
          vial &&
          active(owner) &&
          owner.a.p.speed >= 20 &&
          order.indexOf(owner) > order.indexOf(w)
        ) {
          const dice = [1, 2].map((j) => rolls(4, vial, j));
          const gain = Math.min(w.a.p.hp, dice[0] + dice[1] + 2);
          fee("slope-dose", 6, {
            by: owner.id,
            to: w.id,
            item: vial,
            dice,
            toHP: gain,
          });
          w.a.hp = gain;
          w.a.stable = false;
          w.a.failures = w.a.successes = 0;
          ownership.set(vial, null);
          slots.set(owner.id, slots.get(owner.id) + 100);
        } else if (!relief(w, true)) return stop("rubble-care");
      }
      fee(
        "walk-on",
        6 * Math.ceil((distance - approachCost + Math.ceil(pace / 2)) / pace),
        { by: w.id },
      );
    } else
      fee(
        "ledge",
        6 *
          Math.ceil(
            (distance +
              (z.rock && z.rock.save + z.rock.resist < 10
                ? Math.ceil(pace / 2)
                : 0)) /
              pace,
          ),
        z,
      );
    if (now() >= source.until) return stop("exit-unlit");
  }
  fee("backtrack", 6000, { miles: 5, knownTraps: 2, guide: y.guide.hp });
  y.guide.location = "junction";
  if (now() >= cap) return stop("junction-limit");
  // The 12-mile village leg follows a guarded camp. Do not silently
  // exceed eight hours of travel, restore spent items, or spawn bearers.
  if (crew.length < 2) return stop("no-watch");
  const rest = u.party.rests;
  assert.ok(
    crew.every((w) => !w.a.rageOn && !w.a.con),
    "ongoing effect at camp",
  );
  const prev = crew.map((w) => [w.id, rest.state(w.id).lastLongRestFinished]);
  const last = Math.max(
    ...prev.map(([, v]) => (v === null ? -4 * H : v - r.arrival)),
  );
  const t0 = camp(now(), last);
  const { begin, guard } = atCamp(crew.length);
  const end = t0 + guard.length * 2 * H;
  y.lodging = { prev, begin, guard, t0, end };
  if (end > cap) return stop("camp-limit");
  clock.turn = null;
  fee("wait", t0 - now());
  for (let k = 0; k <= guard.length; k++) {
    for (const [i, w] of crew.entries()) {
      if (k === begin[i] + 4) {
        const a = assets(w),
          v = rest.finish(w.id);
        assert.equal(v.status, "finished");
        const confirmed = rest.apply(v.recovery);
        assert.ok(
          confirmed.status === "applied" &&
            confirmed.event.actorId === w.id &&
            confirmed.event.kind === "long-rest" &&
            confirmed.event.completed,
        );
        w.h.ac = w.kit.baseAC;
        w.h.armorUntil = 0;
        w.a.con = "";
        w.a.rageOn = false;
        w.a.temp = 0;
        fee("long", 0, {
          by: w.id,
          proof: confirmed.event.id,
          before: a,
          after: assets(w),
        });
      }
      if (k === begin[i]) rest.begin(w.id, "long", { site: "junction" });
    }
    if (k === guard.length) break;
    const watcher = crew[guard[k]];
    for (const [i, w] of crew.entries())
      if (k >= begin[i] && k < begin[i] + 4)
        rest.activity(w.id, w === watcher ? "light" : "sleep");
    fee("watch", 2 * H, { by: watcher.id });
  }
  if (now() + 4 * H > cap) return stop("village-limit");
  assert.ok(
    crew.every(active) &&
      !y.guide.bound &&
      y.guide.hp > 0 &&
      y.guide.location === "junction",
  );
  fee("home", 4 * H, { miles: 12, crew: crew.map(id), guide: y.guide.hp });
  y.guide.location = "village";
  return stop("escorted");
}
export function complete(j, cfg, tag) {
  const before = fetch(tag, j),
    finished = new Map();
  if (before.some(needProof)) {
    const again = stairs(j, cfg, (info) => {
      const i = info.lair.key[1];
      if (needProof(before[i])) finished.set(i, escort(info, before[i], cfg));
    });
    assert.equal(stamp(before), stamp(again));
  }
  return before.map(
    (v, i) =>
      finished.get(i) ?? {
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
      gzipSync(JSON.stringify(complete(j, cfg, process.env.RETURN_SOURCE)), {
        level: 1,
      }),
      { flag: "wx" },
    );
}
