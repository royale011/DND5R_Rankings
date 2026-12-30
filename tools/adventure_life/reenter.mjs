// One bounded follow-up for the original four, without rerolling lost supplies.
import assert from "node:assert/strict";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { readFileSync, writeFileSync } from "node:fs";
import { gunzipSync, gzipSync } from "node:zlib";
import { createHash } from "node:crypto";
import { outgoing } from "./meet_at_fork.mjs";
import { data, link } from "./company.mjs";
import { opening } from "./contact.mjs";
import { exchange } from "./post_turns.mjs";
import { scoutAt, board } from "./approach.mjs";
const { face } = await link("outpost_gate");
const { during } = await link("field_picker");
const { begin, register } = await link("well_dice");
const prefix = resolve(process.env.MTH);
const rule = "adventure/duty_rules.mjs";
const hash = (b) => createHash("sha256").update(b).digest("hex");
const stamp = (v) => hash(JSON.stringify(v));
assert.equal(
  hash(readFileSync(resolve(prefix, rule))),
  JSON.parse(readFileSync(resolve(prefix, "manifest.json")))[rule],
);
const { accept, basis, canGo, dutyOrder } = await import(
  pathToFileURL(resolve(prefix, rule))
);
const mode = process.env.LIFE_FORK;
const ids = ["watch-a", "watch-b", "watch-chief"];
const whole = (p) => [
  p.id,
  p.a.hp,
  p.a.slots.slice(),
  p.h.ammo,
  [...p.h.have],
  p.a.lay,
  p.a.hd,
  p.a.p.cls,
];
const key = (p) => p.join(",");
const out = process.env.WATCH_WORK;
function presence(r, meet, result, opening) {
  const squares = [
    [12, 14],
    [13, 15],
    [16, 16],
  ];
  const post = meet.post;
  const report = meet.alert === null ? null : meet.alert - r.arrival;
  const seen = post === "out-of-sight";
  const roster = (
    result.guard ??
    ids.map((name, i) => {
      const card = data.enemies[i === 2 ? "Goblin Boss" : "Goblin"][r.edition];
      return [
        name,
        card.hp,
        squares[i],
        r.edition === "XMM" ? null : i === 2 ? 2 : 20,
        false,
        true,
        0,
      ];
    })
  )
    .filter((row) => row[1] > 0)
    .map((row) => structuredClone(row));
  const log = {
    roster,
    post,
    earlierReport: report,
    alert: report,
    actions: [],
    paths: [],
  };
  if (!seen || !roster.length) return log;
  // Do not reset a runner who was headed toward H3 to release the wolves.
  if (roster.some((x) => x[4])) return { ...log, hold: "kennel-out-of-view" };
  const witness =
    opening.logs.some((x) => x[1] === "watch-chief" && x[2] === "attack") ||
    result.history.some((x) => x[2] === "watch-chief" && x[3] === "incoming");
  const count = meet.start + 120;
  assert.ok(count < meet.at);
  log.reformed = count;
  board.reset();
  board.exitLane(true);
  for (const g of roster) {
    const dest = squares[ids.indexOf(g[0])];
    if (key(g[2]) === key(dest)) continue;
    const occupied = roster.filter((t) => t !== g).map((t) => t[2]);
    const walk = board.walk({
      grid: r.ruler,
      start: g[2],
      budget: 600,
      occupied,
      blocked: [],
      goal: (p) => key(p) === key(dest),
    });
    if (walk.need === null || walk.need !== walk.paid)
      return { ...log, hold: "return-blocked" };
    log.paths.push([g[0], walk]);
    g[2] = dest;
  }
  if (
    witness &&
    roster.some((g) => g[0] === "watch-chief") &&
    roster.length > 1
  ) {
    const by = roster.find((g) => g[0] !== "watch-chief")[0];
    const order = dutyOrder(
      null,
      "order",
      "return-message",
      by,
      "h8",
      null,
      0,
      count,
    );
    const reason = basis({
      now: count,
      observer: by,
      assignment: order,
      signals: [
        { at: count, to: by, post: "h8", kind: "order", actionable: true },
      ],
    });
    assert.ok(
      canGo(reason, {
        actor: by,
        alive: true,
        here: "threshold",
        from: "threshold",
        free: true,
        route: true,
        now: count,
      }),
    );
    const path = [
      ["h7", 60],
      ["h8", 12],
      ["h8", 6],
      ["h7", 12],
      ["threshold", 60],
    ];
    let at = count,
      from = "threshold";
    for (const [to, seconds] of path) {
      log.actions.push([by, from, to, at, at + seconds]);
      if (from === to) {
        const received = accept({
          visible: true,
          confirmed: true,
          reported: true,
          firstAt: log.alert,
          at: at + seconds,
        });
        assert.notEqual(received.status, "unconfirmed");
        log.alert = received.firstAt;
      }
      from = to;
      at += seconds;
    }
    assert.ok(at <= meet.at && from === "threshold");
  }
  return log;
}
export function travel(
  expected,
  meet,
  u,
  r,
  t,
  s,
  openingProof,
  result,
  kennel = null,
) {
  assert.equal(stamp(meet), stamp(expected));
  const key = meet.key;
  const entry = { key, prior: stamp(meet), from: meet.post, eligible: false };
  if (
    !["whole-reunion", "four-returned", "village-return"].includes(meet.status)
  )
    return { ...entry, stop: "no-full-meeting" };
  const watch = presence(r, meet, result, openingProof);
  entry.watch = watch;
  if (watch.hold) return { ...entry, stop: watch.hold };
  assert.ok(u.persons.every((w) => w.a.hp > 0 && !w.a.dead && w.a.hd === 1));
  const { clock } = u;
  const at = () => clock.now - r.arrival;
  assert.equal(at(), meet.at);
  const paid = u.receipts.length;
  entry.before = u.persons.map(whole);
  for (const w of u.persons) {
    w.shield = w.dodge = w.prone = w.out = w.attacked = false;
    w.runner = null;
    w.bless = w.inspiration = w.flame = w.agathys = null;
    w.a.con = "";
    w.a.rageOn = false;
    if (
      w.a.prepared.has("Mage Armor") &&
      !w.kit.armor &&
      w.h.held("Spellbook")
    ) {
      u.next(w);
      if (u.offer(w, "Mage Armor")) {
        assert.ok(u.act(w, "Mage Armor", w.id));
        clock.now += 6;
        w.h.ac = 13 + w.a.p.stat[1];
        w.h.armorUntil = clock.now + 28800;
      }
    }
  }
  u.clock.turn = null;
  const crew = u.persons.map((w) => w.id);
  entry.armor = u.receipts.slice(paid);
  entry.depart = at();
  // Known physical obstacles, traversed earlier with these same companions.
  // Nobody assumes the first guide is still there or knows a replacement path.
  assert.equal(t.legs.at(-1)[1], "threshold");
  assert.ok(t.legs.every((v) => !v[4].includes(t.driver)));
  clock.now += 6000;
  entry.arrive = at();
  entry.arrived = u.persons.map(whole);
  assert.ok(entry.arrive === entry.depart + 6000 && 4 * 3600 + 6000 < 8 * 3600);
  if (!watch.roster.length) return { ...entry, stop: "cleared-return" };
  const seed = face(r.seed, 1073741823, "post-visit", 2);
  entry.seed = seed;
  begin(seed, "event");
  register(u.day, crew);
  const second = { ...r, seed };
  const view = scoutAt(
    u,
    second,
    { stop: "mouth", crew, at: at(), mode: "reunion" },
    watch.roster,
  );
  let captured;
  const contact = during(seed, "second-H2", () =>
    opening(
      u,
      second,
      view,
      (state) => {
        captured = state;
      },
      watch.roster,
    ),
  );
  if (!captured) return { ...entry, view, contact, stop: contact.result.stop };
  const episode = during(seed, "second-H2", () =>
    exchange(u, second, view, captured, contact.result, kennel),
  );
  return {
    ...entry,
    view,
    contact,
    next: {
      key: [r.index, key[1], seed, r.role, r.ruler, r.edition, stamp(contact)],
      ...episode.result,
      peers: episode.rolls,
    },
    stop: episode.result.stop,
  };
}
export function again(j) {
  const expected = JSON.parse(
    gunzipSync(readFileSync(resolve(out, "return-one", mode, j + ".gz"))),
  );
  return outgoing(j, (meet, ...args) =>
    travel(expected[meet.key[1]], meet, ...args),
  );
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dest, lo, hi] = process.argv.slice(2);
  for (let j = +lo; j < +hi; j++)
    writeFileSync(
      resolve(dest, j + ".gz"),
      gzipSync(JSON.stringify(again(j)), { level: 1 }),
      { flag: "wx" },
    );
}
