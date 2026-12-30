// Follow a single observed release. The first alarm leads to a
// *request* for responders two rounds later. It does not summon a squad.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { link, data } from "./company.mjs";
import { board } from "./approach.mjs";
import { clockSeat, relief } from "./pack_relay.mjs";
export { clockSeat };
const { face } = await link("outpost_gate");
const prefix = process.env.MTH;
async function sealed(name) {
  const file = "adventure/" + name + ".mjs",
    path = resolve(prefix, file);
  assert.equal(
    createHash("sha256").update(readFileSync(path)).digest("hex"),
    JSON.parse(readFileSync(resolve(prefix, "manifest.json")))[file],
  );
  return import(pathToFileURL(path));
}
const paths = await sealed("responder_paths");
const kennel = await sealed("kennel_rules");
const ties = [
  [15, 11],
  [15, 9],
  [16, 10],
];
const packs = JSON.parse(
  readFileSync(resolve(process.env.W, "5etools-src/data/items.json")),
)
  .item.filter((v) => v.source === "XPHB" && v.name.endsWith("'s Pack"))
  .map((v) => [
    v.name,
    Number(
      String(v.entries).match(/(\d+) days of \{@item Rations\|/)?.[1] ?? 0,
    ),
  ]);
function portions(w) {
  return packs.reduce((a, [k, n]) => a + (w.h.held(k) ? n : 0), 0);
}
export function kennelClock(seed, sequence) {
  const n = face(seed, 20, "post-kennel", "order");
  const i = sequence.filter((q) => q.init >= n + 2).length;
  return {
    face: n,
    index: i,
    second: Math.max(0, Math.floor((6 * (i - 1)) / sequence.length)),
  };
}
export function packScene(scene) {
  const {
    seed,
    edition,
    rule,
    enemies,
    group,
    actor,
    time,
    round,
    log,
    roll,
    travel,
    route,
    active,
    visible,
    adjacent,
    turn,
    used,
    enemyAttack,
    near,
    initiative,
  } = scene;
  const stat = data.enemies.Wolf[edition];
  assert.ok(
    stat.hp === 11 &&
      stat.speed === 40 &&
      !group.some((w) => w.a.p.trained?.has?.("Animal Handling")),
  );
  const dogs = ties.map((point, i) => ({
    i: 19 + i,
    id: "hound-" + (i + 1),
    enemy: true,
    boss: false,
    wolf: true,
    stat,
    armor: stat.ac.ac ?? stat.ac,
    hp: stat.hp,
    pos: point.slice(),
    freed: false,
    noReact: new Set(),
    slow: new Set(),
    left: 0,
    reaction: true,
    shots: 0,
    guard: false,
  }));
  const rescue = scene.relayBand
    ? relief(
        {
          ...scene,
          peopleHere: () => [
            ...group.filter((w) => !w.out && !w.a.dead),
            ...enemies.filter((g) => g.hp > 0),
            ...dogs.filter((w) => w.hp > 0),
          ],
        },
        paths,
      )
    : null;
  const crew = () =>
    enemies
      .filter((w) => w.hp > 0)
      .concat(
        dogs.filter((g) => g.freed && g.hp > 0 && !ledger.calm),
        rescue?.field() ?? [],
      );
  const locked = () => dogs.filter((g) => !g.freed && g.hp > 0);
  const ledger = {
    initiative,
    rule,
    releases: [],
    fight: null,
    due: null,
    calm: null,
    attempt: null,
    chain: false,
    pulled: null,
  };
  function release(g) {
    assert.ok(
      locked().length &&
        board.inside(g.pos) === "kennel" &&
        board.touch(g.pos, [15, 10]) &&
        !turn().main,
    );
    const w = locked()[0];
    turn().main = true;
    w.freed = true;
    w.released = round();
    const item = [time(), round(), g.id, w.id, g.pos, w.pos];
    ledger.releases.push(item);
    log("free", ...item);
  }
  function fight(by, target) {
    if (!by.startsWith("hound-") && scene.exposedToLocked())
      ledger.provoked = true;
    if (ledger.fight) return;
    const rd = round(),
      n = time();
    ledger.fight = { by, target, rd, at: n };
    ledger.due = n + 12;
    rescue?.send(n);
    log("wolf-fight", by, target, n + 12);
  }
  function due() {
    if (
      !ledger.fight ||
      round() !== ledger.fight.rd + 2 ||
      actor().id !== ledger.fight.by
    )
      return false;
    assert.equal(time(), ledger.due);
    const n = face(seed, 4, "post-kennel", "responders");
    const available = paths.priority.reserve.slice();
    // Only existing, distinct volunteers from H7/H8. This is the
    // potential march. Locations must be checked before committing it.
    const plan = paths.dispatch({
      policy: "reserve",
      wanted: n,
      grid: scene.grid,
      available,
      heard: available,
    });
    ledger.respond = { at: time(), rd: round(), count: n, plan };
    log("investigate", ledger.respond);
    return true;
  }
  function bite(w) {
    if (!w.freed || !w.hp || ledger.calm || !active().length) return;
    w.reaction = true;
    w.noReact.clear();
    turn().left = stat.speed - (w.slow.size ? 10 : 0);
    const can = (p) =>
      !(p[0] === 15 && p[1] === 10) &&
      !locked().some((t) => t.pos[0] === p[0] && t.pos[1] === p[1]);
    const displace = (goal, label) => {
      const p = route(w, goal, turn().left, can, turn().phase);
      if (!p.paid) return;
      let from = p.start;
      for (const { point } of p.path) {
        if (
          active().some(
            (q) =>
              board.touch(q.pos, from) &&
              !board.touch(q.pos, point) &&
              board.line(q.pos, from, false, true),
          )
        ) {
          turn().main = true;
          log("depart-threat");
          break;
        }
        from = point;
      }
      travel(p, label);
    };
    const prey = (tag) =>
      near(
        active().filter((t) => visible(w, t)),
        tag,
      );
    let t = prey("hunt");
    if (!t && board.inside(w.pos) === "kennel") {
      displace((q) => board.stairs(q) || board.mouth(q), "follow-steps");
      t = prey("corner");
    }
    if (t && !active().some((q) => adjacent(w, q)) && turn().left >= 5)
      displace(
        (q) => board.touch(q, t.pos) && board.line(q, t.pos, false, true),
        "follow-target",
      );
    if (turn().main) return;
    if (active().some((v) => adjacent(w, v) && visible(w, v))) {
      turn().main = true;
      enemyAttack(w, 0, true);
    }
  }
  function soothe(w) {
    if (rule === "defend" || ledger.attempt || ledger.calm || turn().main)
      return false;
    const pack = dogs.filter((z) => z.freed && z.hp > 0 && visible(w, z));
    if (!pack.length) return false;
    const target = near(pack, "handle");
    const ration = portions(w);
    const days = 5 + Math.ceil((scene.arrival + time()) / 86400);
    const food =
      rule === "food" && ration > days && adjacent(w, target) && !w.h.inHand;
    const dc = food ? 10 : 15;
    const score = w.a.p.stat[4];
    // The printed condition is checked once. Food uses one proven
    // personal ration, not cargo, future supplies or an unverified pack.
    used();
    if (food) {
      assert.equal(w.rationsOffered ?? 0, 0);
      w.rationsOffered = 1;
      w.h.revision++;
    }
    const faces = [roll(20, "calm", target.id), roll(20, "calm", target.id, 1)];
    const passed = Math.min(...faces) + score >= dc;
    ledger.attempt = {
      who: w.id,
      at: time(),
      rd: round(),
      target: target.id,
      food,
      ration,
      days,
      spent: Number(food),
      remaining: ration - Number(food),
      score,
      faces,
      dc,
      passed,
    };
    log("handle", ledger.attempt);
    if (passed) ledger.calm = time();
    return true;
  }
  function trouble() {
    if (
      !ledger.provoked ||
      ledger.calm ||
      !locked().length ||
      ledger.pulled === round()
    )
      return;
    if (
      !group.some(
        (w) => !w.out && w.a.hp > 0 && locked().some((g) => visible(g, w)),
      )
    )
      return;
    ledger.pulled = round();
    const die = roll(20, "chains");
    const state = kennel.chain({ loose: ledger.chain, roll: die });
    ledger.chain = state.loose;
    log("chain-test", die, state);
    if (state.free) {
      for (const w of locked()) {
        w.freed = true;
        ledger.releases.push([time(), round(), "stake", w.id, null, w.pos]);
        log("pulled", w.id);
      }
    }
  }
  return {
    ledger,
    dogs,
    crew,
    locked,
    release,
    fight,
    due,
    bite,
    soothe,
    trouble,
    rescue,
  };
}
