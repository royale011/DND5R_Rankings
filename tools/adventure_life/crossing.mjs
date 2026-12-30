// Continue the original actor lifetime, including inventory and the rest clock.
import assert from "node:assert/strict";
import { link, root } from "./company.mjs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { gzipSync, gunzipSync } from "node:zlib";
import { readFileSync, writeFileSync } from "node:fs";
import { play } from "./road.mjs";
const { decide } = await import(
  pathToFileURL(resolve(process.env.W, "strength/adventure/junction.mjs"))
);
const { reach, plan } = await link("well_floor"),
  { ask } = await link("captive_rules");
const { face } = await link("outpost_gate"),
  { labelled, receipt } = await link("well_dice");
const closeSupport = process.env.LIFE_FORK === "close";
const visible = (w) => !w.ko && !w.a.incapacitated && w.a.hp > 0 && !w.a.dead;
const best = (options, skill) =>
  options.slice().sort((x, y) => y.a.p.mod[skill] - x.a.p.mod[skill])[0];
const koExit = await link("knockout_period");
function after(u, first) {
  const { persons: p, seed, clock, day } = u;
  const events = [];
  const at = () => clock.now - first.arrival;
  const step = (action, n, details) => {
    clock.now += n;
    events.push([at(), action, details]);
  };
  const restData = [];
  const original = receipt().length,
    paid = u.receipts.length;
  const audit = {
    events,
    restData,
    immobile: [],
    won: first.result === "road-clear",
    at: at(),
    bills: [],
    dice: [],
  };
  function shortRest(group, kind, stolen) {
    assert.ok(group.length && group.every((w) => w.a.hp > 0 && !w.a.dead));
    clock.turn = null;
    const h = u.party.rests,
      start = clock.now;
    for (const w of group) {
      w.a.con = "";
      w.a.rageOn = false;
      w.a.roadBookPresent = !stolen && w.h.held("Spellbook");
      h.begin(w.id, "short");
    }
    step(
      kind === "chosen" ? "short" : "short-" + kind,
      3600,
      group.map((w) => w.id),
    );
    for (const w of group) {
      const { a, id } = w;
      const pre = [a.hp, a.hd, a.slots.slice()];
      const originalDie = day.r.die;
      const dice = labelled(
        day.r,
        kind === "chosen" ? "rest" : "rest/" + kind,
        0,
        id,
        "short",
      );
      const diceLog = [];
      const draw = (n) => {
        assert.equal(n, a.p.hitDieFaces);
        const v = dice.die(n);
        diceLog.push(v);
        return v;
      };
      const thisRoll = function (n) {
        day.r.die = originalDie;
        try {
          return draw(n);
        } finally {
          day.r.die = thisRoll;
        }
      };
      day.r.die = thisRoll;
      try {
        if (w.ko) {
          const prior = w.ko - 3600;
          assert.ok(prior <= start && pre[0] === 1 && a.incapacitated);
          const wake = koExit.complete(h, id, start, () => ({
            hp: a.hp,
            hd: a.hd,
            dead: a.dead,
          }));
          assert.ok(wake && wake.event.completed);
          assert.ok(clock.now >= prior + 3600);
          audit.immobile.push([
            id,
            prior,
            start,
            clock.now,
            wake.reason,
            wake.event.id,
          ]);
          w.ko = 0;
          a.incapacitated = false;
        } else {
          const ticket = h.finish(id);
          assert.equal(ticket.status, "finished");
          const spent = h.apply(ticket.recovery);
          assert.equal(spent.status, "applied");
        }
      } finally {
        day.r.die = originalDie;
      }
      assert.equal(pre[1] - a.hd, diceLog.length);
      assert.equal(diceLog.length, Number(pre[1] > 0 && pre[0] + 2 < a.p.hp));
      assert.equal(
        a.hp,
        diceLog.reduce(
          (v, f) => Math.min(a.p.hp, v + Math.max(1, f + a.p.stat[2])),
          pre[0],
        ),
      );
      if (w.cls === "Wizard" && !a.roadBookPresent)
        assert.deepEqual(a.slots, pre[2]);
      a.temp = 0;
      w.agathys = false;
      const row = [
        id,
        a.p.hitDieFaces,
        a.p.stat[2],
        pre,
        diceLog,
        [a.hp, a.hd, a.slots.slice()],
      ];
      if (kind === "chosen") restData.push(row);
      else (audit.recovery ??= []).push(row);
    }
  }
  if (!audit.won) {
    assert.ok(p.every((w) => w.ko));
    step(
      "robbed",
      0,
      p.map((w) => w.ko),
    );
    // No recovery during the ongoing engagement. All four begin their
    // completed periods after the robbers leave the intersection.
    step("route clear after looting", 6, null);
    shortRest(p, "robbery", true);
    assert.ok(p.every(visible));
    audit.dice = receipt().slice(original);
    audit.end = at();
    return audit;
  }
  const wake = first.foes.find((x) => x[2] === "unconscious");
  const captive = wake && { id: wake[0], pos: wake[4] };
  const roll = (s, ...keys) => face(seed, s, "1A-road", ...keys);
  const dist = (x, y) => reach(first.ruler, x.pos, y.pos);
  let serial = 0;
  const approach = (w, v) => {
    if (w.id === v.id) return true;
    for (let n = 0; n < 4 && dist(w, v) > 5; n++) {
      const others = [...p, ...(captive ? [captive] : [])]
        .filter((z) => z !== w)
        .map((z) => ({ id: z.id, xy: z.pos, rough: z === captive }));
      const m = plan(
        "road",
        first.ruler,
        w.pos,
        v.pos,
        others,
        w.a.p.speed - (w.prone ? Math.ceil(w.a.p.speed / 2) : 0),
        5,
        false,
        seed,
        ++serial,
        w.id,
      );
      if (!m.feet) return false;
      w.prone = false;
      w.pos = m.point;
      step("approach", 6, [w.id, v.id, m.path, m.feet]);
    }
    return dist(w, v) <= 5;
  };
  step("after last exchange", 6, null);
  let guard = null;
  if (captive) {
    for (const w of p
      .filter(visible)
      .sort((a, b) => dist(a, captive) - dist(b, captive))) {
      if (!approach(w, captive)) continue;
      step("watch", 6, w.id);
      if (clock.now < wake[3]) guard = w;
      break;
    }
  }
  for (const w of p) {
    if (w.a.rageOn) {
      w.a.rageOn = false;
      step("end-rage", 6, w.id);
    }
    w.a.con = "";
    w.shield = false;
  }
  for (const w of p.filter((w) => w.ko)) {
    let trials = 0;
    while (w.ko) {
      assert.ok(trials < 600, "medical care exhausted window");
      const assistants = p.filter(
        (x) => visible(x) && (x !== guard || dist(w, x) <= 5),
      );
      const medic = best(assistants, "Medicine");
      if (!medic || !approach(medic, w)) {
        const able = p.filter(visible);
        let called = false;
        for (const caster of able) {
          u.next(caster);
          if (dist(caster, w) > 60 || !u.act(caster, "Healing Word", w.id))
            continue;
          const gain =
            labelled(
              day.rd[caster.i],
              "junction",
              0,
              caster.id,
              "Healing Word",
              w.id,
            ).sum(2, 4) + caster.a.p.prime;
          const before = w.a.hp;
          w.a.hp = Math.min(w.a.hp + gain, w.a.p.hp);
          assert.equal(
            koExit.earlyEnd({
              hp: w.a.hp,
              dead: w.a.dead,
              restored: w.a.hp - before,
            }),
            "regained-hit-points",
          );
          step("word-after", 6, [caster.id, w.id, before, w.a.hp]);
          w.ko = 0;
          w.a.incapacitated = false;
          called = true;
          break;
        }
        if (called) break;
        // If the only rescuer is the guard, cover the prisoner only if someone can take over.
        if (guard && able.length === 1) {
          step("leave-prisoner", 0, guard.id);
          guard = null;
          continue;
        }
        shortRest(
          p.filter((z) => z.ko),
          "in-place",
          false,
        );
        break;
      }
      const mod = medic.a.p.mod.Medicine;
      assert.ok(Number.isInteger(mod));
      const raw = labelled(
        day.rd[medic.i],
        "junction",
        0,
        medic.id,
        "first-aid",
        w.id,
      ).die(20);
      step("first-aid", 6, [medic.id, w.id, raw, mod]);
      if (
        koExit.earlyEnd({
          hp: w.a.hp,
          dead: w.a.dead,
          medicine: {
            reached: dist(medic, w) <= 5,
            paid: true,
            total: raw + mod,
          },
        })
      ) {
        w.ko = 0;
        w.a.incapacitated = false;
      }
      assert.ok(++trials <= 600);
    }
  }
  assert.ok(p.every(visible));
  for (const w of p) {
    if (w.prone) {
      step("stand", 3, w.id);
      w.prone = false;
    }
  }
  const tracker = best(
    p.filter((v) => v !== guard),
    "Survival",
  );
  const t = roll(20, "tracks"),
    mod = tracker.a.p.mod.Survival;
  const tracks = t + mod >= 10;
  step("tracks", 6, [tracker.id, mod, t, tracks]);
  const heard = {};
  if (guard) {
    while (clock.now < wake[3]) step("observe prisoner", 6, guard.id);
    const speaker = best(p, "Persuasion");
    if (approach(speaker, captive)) {
      const can = p.filter(
        (w) => w !== speaker && w.a.p.trained.has("Persuasion"),
      );
      const helper = can.find((w) => w !== guard) ?? can[0];
      const assist = helper && approach(helper, captive) ? helper.id : null;
      let spell = null;
      for (const w of p) {
        if (w === guard && dist(w, speaker) > 5) continue;
        if (!w.a.p.known.has("Guidance") || !approach(w, speaker)) continue;
        u.next(w);
        if (u.act(w, "Guidance", speaker.id)) {
          step("Guidance", 6, [w.id, speaker.id]);
          spell = { at: clock.now, until: clock.now + 60 };
          break;
        }
      }
      assert.ok(dist(guard, captive) <= 5);
      for (const request of ["location", "escort"]) {
        const outcome = ask({
          request,
          at: clock.now,
          expires: clock.now + 6,
          neutral: false,
          spell,
          helper: assist,
          mod: speaker.a.p.mod.Persuasion,
          roll,
        });
        step("ask", 6, [speaker.id, request, assist, outcome]);
        heard[request] = outcome.passed;
      }
    }
  }
  for (const w of p) {
    u.next(w);
    w.a.con = "";
  }
  clock.turn = null;
  function support(w) {
    // One proof is enough. No slot or pool is spent merely by planning.
    if (!visible(w) || w.a.p.speed < 5) return null;
    if (w.a.lay > 0 && w.a.bonus) return ["Lay on Hands", w.a.lay, w.id];
    const offer = u.offer(w, "Cure Wounds");
    if (!offer) return null;
    const { cost } = offer.token;
    assert.equal(cost.channel, "main");
    assert.equal(cost.slotRank, 1);
    return ["Cure Wounds", cost.slotRank, cost.grantId];
  }
  function travel(v) {
    const old = decide(v, "unknown", "regular");
    if (
      !closeSupport ||
      v.members.some((m) => m.word) ||
      !v.members.some((m) => m.support)
    )
      return old;
    if (v.phase === "road") return "short";
    return v.members.some((m) => m.hp * 2 <= m.max) ? "regroup" : "pursue";
  }
  const view = (phase) => ({
    phase,
    at: at(),
    location: !!heard.location,
    dragged: tracks,
    volunteer: !!heard.escort,
    members: p.map((w) => ({
      id: w.id,
      able: visible(w),
      hp: w.a.hp,
      max: w.a.p.hp,
      hd: w.a.hd,
      slots: [...w.a.slots],
      kit: 0,
      ...(closeSupport ? { support: support(w) } : {}),
      word: u.offer(w, "Healing Word")?.token.cost.rank ?? null,
    })),
  });
  audit.pre = view("road");
  const initial = (audit.initial = travel(audit.pre));
  if (initial === "short") {
    shortRest(p, "chosen", false);
    audit.rested = view("rested");
    audit.route = travel(audit.rested);
  }
  audit.sheet = Object.fromEntries(
    p.map((w) => [
      w.id,
      {
        hp: w.a.p.hp,
        armor: w.h.ac,
        missile: !!u.offer(w, "Magic Missile"),
        persuasion: w.a.p.mod.Persuasion,
        perception: w.a.p.mod.Perception,
        stealth: w.a.p.mod.Stealth,
      },
    ]),
  );
  audit.bills = u.receipts.slice(paid);
  audit.dice = receipt().slice(original);
  audit.end = at();
  return audit;
}
export function continueAt(x) {
  const { u, state } = play(x.index, x.role, x.ruler, x.edition);
  // Early records wrote "dead" for *every* actor without an exit marker.
  // Only accept the full old rendering of this freshly replayed victory
  // by the robbers. No other column or combat result may differ.
  let compared = state;
  if (
    state.result === "robbed" &&
    x.foes.some((f) => f[2] === "dead" && f[1] > 0)
  ) {
    compared = {
      ...state,
      foes: state.foes.map((f) =>
        f[2] === "standing" ? f.with(2, "dead") : f,
      ),
    };
  }
  assert.equal(JSON.stringify(x), JSON.stringify(compared));
  return { u, after: after(u, state) };
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [out, start, end] = process.argv.slice(2);
  for (let i = +start; i < +end; i++) {
    const q = JSON.parse(
      gunzipSync(readFileSync(resolve(root, "../road-2", i + ".gz"))),
    );
    const rows = q.rows.map((x) => {
      try {
        return continueAt(x).after;
      } catch (e) {
        console.error(i, x.role, x.ruler, x.edition);
        throw e;
      }
    });
    writeFileSync(resolve(out, i + ".gz"), gzipSync(JSON.stringify(rows)), {
      flag: "wx",
    });
  }
}
