// Approach the post on the original board. Enroll only actors on this side.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve, basename } from "node:path";
import { createHash } from "node:crypto";
import { gunzipSync, gzipSync } from "node:zlib";
import { link, root, data } from "./company.mjs";
import { continueAt } from "./crossing.mjs";
import { journey } from "./trail.mjs";
const prefix = resolve(process.env.MTH);
assert.equal(basename(prefix), data.reference);
const checked = JSON.parse(readFileSync(resolve(prefix, "manifest.json")));
for (const f of ["scout_rules", "picket_board", "responder_paths"]) {
  const p = "adventure/" + f + ".mjs";
  assert.equal(
    createHash("sha256")
      .update(readFileSync(resolve(prefix, p)))
      .digest("hex"),
    checked[p],
  );
}
const { face } = await link("outpost_gate");
export const board = await import(
  pathToFileURL(resolve(prefix, "adventure/picket_board.mjs"))
);
const scout = await import(
  pathToFileURL(resolve(prefix, "adventure/scout_rules.mjs"))
);
const read = (dir, i) =>
  JSON.parse(gunzipSync(readFileSync(resolve(root, "..", dir, i + ".gz"))));
const printed = (filename) =>
  JSON.parse(
    readFileSync(resolve(process.env.W, "5etools-src/data", filename)),
  );
const packs = printed("items.json")
  .item.filter((x) => x.source === "XPHB" && x.name.endsWith("'s Pack"))
  .map((x) => [x.name, JSON.stringify(x.entries)]);
const sentries = printed("adventure/adventure-pabtso.json").adventureData[0]
  .data[1].entries[7].entries[4].entries;
assert.ok(
  sentries[2].name.startsWith("H1:") && sentries[3].name.startsWith("H2:"),
);
assert.ok(
  JSON.stringify(sentries[3]).includes(
    "Two {@creature Goblin||goblins} and one {@creature goblin boss}",
  ),
);
const cantrip = (m, name) => {
  for (const g of m.sourceInventory)
    if (
      g.resource === name &&
      g.basis === "class-cantrip" &&
      g.families?.includes("cantrip")
    ) {
      const r = {
        actorId: m.id,
        claim: { grantId: g.grantId, spell: name, route: "cantrip", rank: 0 },
      };
      if (m.io.enumerate(r, m.io.snapshot()).length) return true;
    }
  return false;
};
const readyLamp = (w, u) => {
  if (w.h.held("Torch") && w.h.held("Tinderbox")) return "equipment";
  for (const [n, s] of packs)
    if (
      w.h.held(n) &&
      s.includes("Tinderbox") &&
      (s.includes("Torch") ||
        (s.includes("Oil") && (s.includes("Lamp") || s.includes("Lantern"))))
    )
      return "equipment";
  if (cantrip(w.m, "Light") && w.h.have.size) return "Light";
  // The flame can be called for light even when all items have been taken.
  if (cantrip(w.m, "Produce Flame")) return "Produce Flame";
  return null;
};
export function scoutAt(u, x, t, watch = null) {
  if (t.stop !== "mouth") return { earlier: t.stop };
  board.reset();
  const team = t.crew.map((id) => u.persons.find((w) => w.id === id));
  const grid = x.ruler;
  assert.equal(u.clock.now, x.arrival + t.at);
  const sun = (t.at + 7 * 3600) % 86400 < 13 * 3600;
  assert.ok(sun, "needs an actual light survey before night crossing");
  const arms = [
    "Sacred Flame",
    "Vicious Mockery",
    "Eldritch Blast",
    "Ray of Frost",
    "Acid Splash",
    "Produce Flame",
    "Sorcerous Burst",
  ];
  const members = team.map((w) => {
    u.next(w);
    const { a, h } = w;
    const atArm = arms.filter((n) => cantrip(w.m, n));
    const ranged = !!(
      (h.ammo > 0 && (h.held("Shortbow") || h.held("Longbow"))) ||
      atArm.length ||
      u.offer(w, "Magic Missile")
    );
    const mail = !!(h.held("Scale Mail") || h.held("Chain Mail"));
    return {
      id: w.id,
      stealth: a.p.mod.Stealth,
      ac: h.ac,
      speed: a.p.speed,
      hp: a.hp,
      max: a.p.hp,
      ranged,
      mail,
      word: !!u.offer(w, "Healing Word"),
      touch: !!((a.lay && a.bonus) || u.offer(w, "Cure Wounds")),
      light: readyLamp(w, u),
      atArm,
    };
  });
  u.clock.turn = null;
  const front = scout.leader(members);
  if (t.mode === "robbed" && !t.town) {
    assert.ok(
      members.every(
        (m) => !m.mail && m.light !== "equipment" && m.light !== "Light",
      ),
    );
    for (const w of team)
      if (w.cls === "Artificer") assert.ok(!u.offer(w, "Cure Wounds"));
  }
  const blockers = scout.behind.slice(0, team.length - 1);
  const start = t.at,
    steps = [];
  function move(leg, from, to) {
    const k = board.walk({
      grid,
      start: from,
      budget: front.speed,
      occupied: blockers,
      blocked: [],
      goal: (p) => p[0] === to[0] && p[1] === to[1],
      allowed: (p) => board.inside(p) !== "kennel",
    });
    assert.ok(
      k.need === k.paid && k.paid <= front.speed && k.path.length === 1,
    );
    u.clock.now += 6;
    steps.push({ leg, from, to, cost: k.paid, at: u.clock.now - x.arrival });
  }
  move("out", scout.crossing, scout.corner);
  const units = [
    ["watch-a", "Goblin", [12, 14]],
    ["watch-b", "Goblin", [13, 15]],
    ["watch-chief", "Goblin Boss", [16, 16]],
  ];
  const guards = units
    .filter(([id]) => !watch || watch.some((r) => r[0] === id && r[1] > 0))
    .filter(([id, n, pos]) => board.line(scout.corner, pos, false, sun))
    .map(([id, n, pos]) => {
      const stat = data.enemies[n][x.edition];
      return {
        id,
        at: pos,
        weapon: stat.attacks.includes("Shortbow") ? "bow" : "javelin",
        mod: Math.floor((stat.wis - 10) / 2),
      };
    });
  assert.equal(guards.length, watch ? watch.filter((r) => r[1] > 0).length : 3);
  assert.ok(guards.length > 0);
  const shot = (s, ...args) => face(x.seed, s, "post-entry", ...args);
  const outgoing = scout.chance(guards, front, "out", shot);
  const report = guards.map(({ id, at, weapon }) =>
    watch ? { id, at, weapon } : { at, weapon },
  );
  const light = members.some((m) => m.light);
  // Only a second, still present rescuer can answer if the scout goes down.
  const support = members
    .filter((m) => m.id !== front.id)
    .sort((l, r) => r.stealth - l.stealth);
  const promises = [];
  for (const [slot, m] of support.entries()) {
    const pos = blockers[slot];
    const actor = team.find((w) => w.id === m.id);
    const reach = board.range(grid, pos, scout.corner);
    const sight = board.line(pos, scout.corner, false, sun);
    if (m.word && sight && reach <= 60) {
      const q = u.offer(actor, "Healing Word");
      assert.equal(q.token.cost.channel, "bonus");
      promises.push({
        by: m.id,
        spell: "Healing Word",
        range: reach,
        fee: q.token.cost.slotRank,
        path: [],
        pos,
      });
    }
    if (!m.touch) continue;
    const walk = board.walk({
      grid,
      start: pos,
      budget: m.speed,
      occupied: blockers.filter((z) => z !== pos).concat([scout.corner]),
      blocked: [],
      goal: (r) =>
        board.range(grid, r, scout.corner) <= 5 && board.touch(r, scout.corner),
      allowed: (r) => board.inside(r) === "bank",
    });
    if (walk.need === null || walk.need !== walk.paid || walk.need > m.speed)
      continue;
    const cure = u.offer(actor, "Cure Wounds");
    if (cure) {
      assert.equal(cure.token.cost.channel, "main");
      promises.push({
        by: m.id,
        spell: "Cure Wounds",
        range: reach,
        fee: cure.token.cost.slotRank,
        path: walk.path,
        pos,
      });
    }
    if (actor.a.lay > 0 && actor.a.bonus)
      promises.push({
        by: m.id,
        spell: "Lay on Hands",
        range: reach,
        fee: 1,
        path: walk.path,
        pos,
      });
  }
  const atDistance = promises.some((r) => r.spell === "Healing Word");
  const previous = scout.decide({
    members,
    report,
    light,
    help: atDistance,
    escape: true,
    immediate: false,
  });
  const help = promises.length > 0;
  const request = scout.decide({
    members,
    report,
    light,
    help,
    escape: true,
    immediate: false,
  });
  let incoming, origin;
  if (outgoing.seen) origin = "outbound";
  else if (request === "commit") origin = "chosen";
  else {
    move("back", scout.corner, scout.crossing);
    incoming = scout.chance(guards, front, "back", shot);
    origin = incoming.seen ? "inbound" : "unseen";
  }
  return {
    members,
    lead: front.id,
    light,
    help,
    promises,
    atDistance,
    previous,
    outgoing,
    incoming,
    report,
    request,
    steps,
    origin,
    at: u.clock.now - x.arrival,
    start,
  };
}
export function partyArrival(i, j, x, t, y, r) {
  const { u, after } = continueAt(x);
  assert.deepEqual(after, y);
  const track = journey(u, x, after, r);
  assert.equal(JSON.stringify(t), JSON.stringify(track));
  const view = scoutAt(u, x, track);
  return { u, track, view };
}
function evaluate(i) {
  const openings = read("road-2", i).rows,
    cross = read("crossing-2", i),
    trips = read("intake-2", i),
    trail = read("to-entrance-3", i);
  return openings.map((x, j) => {
    try {
      return partyArrival(i, j, x, trail[j], cross[j], trips[j]).view;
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
      gzipSync(JSON.stringify(evaluate(i))),
      { flag: "wx" },
    );
}
