// An investigation connects to the existing fight only after the prescribed
// two rounds. Preserving original initiative is important for shield expiry,
// death saves and teams with a missing driver.
import assert from "node:assert/strict";
import { board } from "./approach.mjs";
import { data, link } from "./company.mjs";
const { face } = await link("outpost_gate");
const same = (p, q) => p[0] === q[0] && p[1] === q[1];
export function clockSeat(seed, sequence, count) {
  const value = face(seed, 20, "post-kennel", count);
  const index = sequence.filter((q) => q.init >= value + 2).length;
  return {
    face: value,
    index,
    second: Math.max(0, Math.floor((6 * (index - 1)) / sequence.length)),
  };
}

export function relief(scene, paths) {
  const {
    seed,
    grid,
    edition,
    active,
    group,
    round,
    time,
    turn,
    log,
    route,
    travel,
    enemyAttack,
    visible,
    near,
    adjacent,
  } = scene;
  const stat = data.enemies.Goblin[edition],
    plan = [];
  const waves = {
    band: scene.relayBand,
    wanted: null,
    called: null,
    marches: [],
    joined: [],
    observed: [],
    diverted: [],
  };
  const field = () => plan.filter((q) => q.joined && q.hp);
  function send(at) {
    assert.ok(!waves.called);
    waves.called = at;
    waves.wanted = face(seed, 4, "post-kennel", "responders");
    const available = paths.priority.reserve.slice();
    const dispatch = paths.dispatch({
      policy: "reserve",
      wanted: waves.wanted,
      grid,
      available,
      heard: available,
    });
    assert.ok(dispatch.length <= waves.wanted);
    for (const [i, v] of dispatch.entries()) {
      const id = v.id;
      const g = {
        id,
        enemy: true,
        boss: false,
        stat,
        pos: v.path[0],
        i: 22 + i,
        weapon: "bow",
        hp: stat.hp,
        armor: (stat.ac.ac ?? stat.ac) - 2,
        guard: false,
        mock: false,
        hurt: false,
        running: false,
        slow: new Set(),
        noReact: new Set(),
        left: edition === "XMM" ? null : 20,
        shots: 0,
        reaction: true,
        journey: v.path,
        mark: 1,
        arrived: false,
        joined: false,
        delay: null,
        prone: false,
        turns: 0,
      };
      plan.push(g);
      waves.diverted.push([id, paths.home(id), v.path[0], g.hp, g.left]);
    }
  }
  function arrival(g) {
    if (g.joined || !g.arrived || !g.hp) return;
    assert.ok(!scene.peopleHere().some((w) => same(w.pos, g.pos)));
    g.joined = true;
    waves.joined.push([g.id, round(), time(), g.pos, g.hp, g.prone]);
    log("on-scene", g.id, g.pos, g.hp, g.prone);
  }
  function enter() {
    assert.ok(waves.called + 12 === time());
    waves.opened = time();
    board.activate();
    for (const g of plan) {
      assert.equal(g.turns, 2);
      arrival(g);
    }
  }
  function march(g) {
    const cost = g.prone ? 15 : 0;
    const row = {
      id: g.id,
      rd: round(),
      at: time(),
      start: g.pos,
      path: [],
      spent: cost,
      condition: "moving",
      hp: g.hp,
    };
    if (g.prone) {
      row.stand = cost;
      g.prone = false;
    }
    let phase = 0;
    const busy = plan
      .filter((w) => w !== g && w.hp && w.turns && !w.delay)
      .map((w) => w.pos);
    const all = scene.peopleHere();
    const invited = group.filter((w) => !w.out && !w.a.dead);
    const occupied = (q) =>
      busy.some((p) => same(p, q)) || all.some((w) => same(w.pos, q));
    const hostile = (q) => invited.some((w) => same(w.pos, q));
    const die = (s, tag) => face(seed, s, "post-entry", "relay", tag, g.id, 0);
    while (g.mark < g.journey.length) {
      const to = g.journey[g.mark];
      if (hostile(to)) break;
      const charge = paths.cost(grid, g.pos, to, phase);
      if (row.spent + charge.feet > 60) break;
      if (occupied(to)) {
        let k = g.mark,
          remaining = 60 - row.spent - charge.feet,
          p = charge.phase;
        while (k + 1 < g.journey.length && occupied(g.journey[k])) {
          const step = paths.cost(grid, g.journey[k], g.journey[k + 1], p);
          p = step.phase;
          k++;
          remaining -= step.feet;
          if (hostile(g.journey[k])) remaining = -1;
        }
        if (remaining < 0 || occupied(g.journey[k])) break;
      }
      phase = charge.phase;
      row.spent += charge.feet;
      row.path.push({ ...charge, to });
      g.mark++;
      if (charge.kind === "shaft") {
        const raw = die(20, "shaft"),
          v = raw - 1;
        row.shaft = { roll: raw, total: v };
        if (v >= 6 && v < 10) {
          row.condition = "climbing";
          row.shaft.until = time() + 600;
          g.delay = row.shaft.until;
          break;
        }
        if (v < 6) {
          row.fall = die(6, "fall");
          g.hp = Math.max(0, g.hp - row.fall);
          row.prone = g.prone = true;
        }
      }
      g.pos = to;
    }
    row.end = g.pos;
    assert.ok(!occupied(g.pos));
    row.dash = row.spent > 30;
    row.after = g.hp;
    if (g.mark === g.journey.length && !g.delay && g.hp) {
      g.arrived = true;
      row.condition = "arrived";
    }
    waves.marches.push(row);
    if (waves.opened) arrival(g);
  }
  function act(g) {
    g.turns++;
    if (!g.joined) {
      if (!g.arrived && !g.delay && g.hp && g.turns <= 5) march(g);
      return;
    }
    if (!g.hp || !active().length) return;
    g.reaction = true;
    g.noReact.clear();
    const pace = 30 - 10 * Number(!!g.slow.size);
    turn().left = pace;
    if (g.prone) {
      g.prone = false;
      turn().left -= Math.ceil(pace / 2);
      log("recover-stance", turn().left);
    }
    const observe = () =>
      active().filter(
        (w) => visible(g, w) && board.range(grid, g.pos, w.pos) <= 60,
      );
    let seen = observe();
    if (!seen.length) {
      // A responder descending the fissure starts *inside* the kennel.
      // It must be allowed to follow the steps out. A patrol from the
      // stream does not detour into the kennel on the way to the bank.
      const leaving = board.inside(g.pos) === "kennel";
      const v = route(
        g,
        (q) =>
          same(q, [10, 11]) || board.rally(q) || (board.mouth(q) && leaving),
        turn().left,
        (q) => (leaving || board.inside(q) !== "kennel") && !same(q, [15, 10]),
      );
      if (v.paid) {
        turn().bonus = true;
        turn().free = true;
        travel(v, "investigate-entrance");
      }
      seen = observe();
    }
    if (seen.length && !g.saw) {
      g.saw = true;
      const row = [g.id, round(), time(), g.pos, seen.map((w) => w.id)];
      waves.observed.push(row);
      log("locate", ...row);
    }
    const target = near(seen, "relief-step");
    if (target) {
      if (!g.left && g.left !== null && !adjacent(g, target)) {
        const go = route(g, (q) => board.touch(q, target.pos), turn().left);
        if (go.paid) {
          turn().bonus = true;
          turn().free = true;
          travel(go, "pursue");
        }
      }
      enemyAttack(g, 0);
    }
    g.mock = false;
  }
  function close() {
    return {
      ...waves,
      remaining: plan.map((g) => [
        g.id,
        g.hp,
        g.pos,
        g.left,
        g.shots,
        g.delay,
        g.joined,
        g.prone,
      ]),
    };
  }
  return { send, enter, plan, act, field, close };
}
