// A guarded continuation of the verified defense and triage opener.
// Timelines, assets and next decisions belong to this party only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { board } from "./approach.mjs";
import { corners } from "./acid.mjs";
import { link } from "./company.mjs";
import { guardSpell } from "./road.mjs";
const { peer } = await link("field_picker");
const { face } = await link("outpost_gate");
const { labelled, receipt } = await link("well_dice");
const f = "adventure/picket_policy.mjs";
const base = process.env.MTH;
const file = resolve(base, f);
assert.equal(
  createHash("sha256").update(readFileSync(file)).digest("hex"),
  JSON.parse(readFileSync(resolve(base, "manifest.json")))[f],
);
const { intention, chooseMark } = await import(pathToFileURL(file));
const saved = JSON.parse(
  readFileSync(
    resolve(process.env.W, "5etools-src/data/adventure/adventure-pabtso.json"),
  ),
).adventureData[0].data[1].entries[7].entries[4].entries;
assert.ok(
  saved[3].entries[5].entries[0].includes("release the wolves") &&
    saved[4].entries[2].includes("2 rounds"),
);
const missileRule = JSON.parse(
  readFileSync(resolve(process.env.W, "5etools-src/data/book/book-xmm.json")),
).bookData[0].data[0].entries[6].entries[16].entries[3].entries[0];
assert.ok(missileRule.includes("carries the necessary ammunition"));
const edge = 24;
const camp = (p) => p[1] >= edge;
const point = (a, b) => a[0] === b[0] && a[1] === b[1];

function snapshot({ id, pos: p, a, shield, prone, dodge, h, out, kit }) {
  return {
    id,
    cls: a.p.cls,
    hp: a.hp,
    max: a.p.hp,
    temp: a.temp,
    dead: !!a.dead,
    stable: !!a.stable,
    good: a.successes,
    bad: a.failures,
    slots: a.slots.slice(),
    lay: a.lay,
    wind: a.wind,
    inspire: a.inspire,
    rage: a.rages,
    hd: a.hd,
    active: !!a.rageOn,
    bonus: !!a.bonus,
    reaction: !!a.react,
    con: a.con,
    armor: h.ac,
    ammo: h.ammo,
    gear: [...h.have.entries()],
    prone: !!prone,
    dodge: !!dodge,
    shield: !!shield,
    point: p,
    out: !!out,
  };
}
function post(g) {
  return [g.id, g.hp, g.pos, g.left, g.running, g.reaction, g.shots];
}

export function exchange(u, x, s, site, initial, investigate = null) {
  const { group, enemies, sequence } = site;
  const { seed, ruler: grid, edition } = x;
  const { clock } = u;
  const observed = receipt().length,
    fees = u.receipts.length;
  const order = sequence.map((o) => o.entity);
  const start = initial.at;
  assert.deepEqual(
    order.map((w) => w.id),
    initial.entry.map((w) => w[0]),
  );
  const dist = (a, b) => board.range(grid, a, b);
  const reach = (w, v) => dist(w.pos, v.pos);
  const living = () => group.filter((w) => !w.out && !w.a.dead);
  const active = () => living().filter((w) => w.a.hp > 0);
  let dogs = null,
    previous = null;
  const present = () => (dogs ? dogs.crew() : enemies.filter((g) => g.hp > 0));
  const down = () => living().filter((w) => !w.a.hp);
  const low = (w) => 2 * w.a.hp <= w.a.p.hp;
  const visible = (w, g) => board.line(w.pos, g.pos, false, true);
  const adjacent = (w, g) => reach(w, g) <= 5 && board.touch(w.pos, g.pos);
  const seen = (id) =>
    enemies.find((g) => g.id === id) ?? dogs?.dogs.find((q) => q.id === id);
  const history = [],
    dice = [],
    places = [],
    payments = [];
  const at = () => clock.now - x.arrival;
  let rd = 2,
    who,
    turn,
    exit = false,
    call = s.origin === "inbound",
    leaderGone = false,
    release = null,
    stop = null;
  let priorSuccess = false;
  const activeGrips = new Map();
  const log = (what, ...args) =>
    history.push([rd, at(), who.id, what, ...args]);
  const roll = (n, why, target = "", index = 0) => {
    const r = face(seed, n, "post-after", rd, who.id, why, target, index);
    dice.push([rd, who.id, why, target, index, n, r]);
    return r;
  };
  const diceSum = (n, sides, why, target) =>
    Array.from({ length: n }, (_, i) => roll(sides, why, target, i)).reduce(
      (a, b) => a + b,
      0,
    );
  const phase = (name) =>
    peer(who.id, rd, name.tag, name.all, (k) => k.id, name.eval);
  const near = (all, tag) => phase({ tag, all, eval: (k) => reach(who, k) });
  const listed = (w, spell) => !!u.offer(w, spell);
  const use = (what, target) => {
    assert.ok(!who.enemy && u.act(who, what, target));
    payments.push([rd, at(), who.id, what, target]);
  };
  const used = (key = "main") => {
    assert.ok(!turn[key]);
    turn[key] = true;
    if (key === "bonus") {
      assert.ok(who.a.bonus);
      who.a.bonus = false;
    }
  };
  const actorStart = group.map(snapshot);
  for (const w of group) {
    assert.ok(
      !w.a.temp && !w.a.rageOn && !w.a.con,
      "unresolved earlier effect",
    );
    // More than 6000 seconds elapsed since the road. No new Inspire, Flame,
    // Bless or Agathys was cast on this approach.
    w.agathys = false;
    w.flame = false;
    w.inspiration = null;
    w.bless = null;
    w.out = false;
  }
  for (const g of enemies) {
    const ac = g.stat.ac.ac ?? g.stat.ac;
    const bow = g.weapon === "bow";
    g.hp = g.previous?.[1] ?? g.stat.hp;
    g.guard = false;
    g.reaction = true;
    g.mock = false;
    g.running = false;
    g.armor = ac - (bow ? 2 : 0);
    g.shots = initial.logs.filter(
      (r) => r[1] === g.id && r[2] === "attack" && r[3][1] !== "Scimitar",
    ).length;
    g.left =
      edition === "XMM" ? null : (g.previous?.[3] ?? (bow ? 20 : 2)) - g.shots;
    g.shots += g.previous?.[6] ?? 0;
    assert.ok(g.left === null || g.left >= 0);
    g.hurt = initial.logs.some(
      (r) => r[1] === g.id && r[2] === "attack" && r[3][8] > 0,
    );
    g.slow = new Set();
    g.noReact = new Set();
  }
  const fromEnemies = enemies.map(post);
  function status(reason) {
    assert.ok(
      group.every(
        (w) => w.h.ammo >= 0 && w.a.slots.every((t) => t >= 0) && w.a.lay >= 0,
      ),
    );
    return {
      stop: reason,
      ...(dogs?.rescue ? { reinforcements: dogs.rescue.close() } : {}),
      ...(dogs
        ? {
            earlier: previous,
            pack: dogs.ledger,
            animals: dogs.dogs.map((w) => [w.id, w.hp, w.freed, w.pos]),
          }
        : {}),
      initial: actorStart,
      firstGuards: fromEnemies,
      final: group.map(snapshot),
      guard: enemies.map(post),
      round: rd,
      start,
      at: at(),
      order: order.map((w) => w.id),
      history,
      dice,
      places,
      release,
      enteredExit: exit,
      bill: u.receipts.slice(fees),
      payments,
      native: receipt().slice(observed),
    };
  }
  const threat = (p) =>
    present().some((g) => dist(g.pos, p) <= 5 && board.touch(p, g.pos));
  const exitThreat = (from, to) =>
    present().some(
      (g) =>
        g.reaction &&
        !g.noReact.size &&
        board.touch(from, g.pos) &&
        !board.touch(to, g.pos),
    );
  function route(w, goal, budget, allowed = () => true, phase = 0) {
    const all = living()
      .concat(present())
      .filter((k) => k !== w);
    const hard = all.filter(
      (k) => !!k.enemy !== !!w.enemy && (k.enemy || k.a.hp > 0),
    );
    const fallen = w.enemy ? down().map((k) => k.pos) : [];
    return board.walk({
      grid,
      start: w.pos,
      allowed: dogs
        ? (q) => allowed(q) && !(q[0] === 15 && q[1] === 10)
        : allowed,
      budget,
      phase,
      goal,
      occupied: all
        .map((k) => k.pos)
        .concat(
          dogs?.dogs
            .filter((w) => w.hp > 0 && (!w.freed || dogs.ledger.calm))
            .map((k) => k.pos) ?? [],
        ),
      blocked: hard.map((k) => k.pos),
      fallen,
    });
  }
  function crosses(walk) {
    let last = walk.start;
    for (const step of walk.path) {
      if (exitThreat(last, step.point)) return true;
      last = step.point;
    }
    return false;
  }
  function travel(plan, why, { factor = 1, patient = null } = {}) {
    if (!plan.paid) return;
    assert.ok(point(plan.start, who.pos) && turn.left >= plan.paid * factor);
    assert.ok(who.enemy || turn.free || !crosses(plan));
    let last = plan.start,
      price = 0,
      phase = turn.phase;
    const occupied = living()
      .concat(present())
      .filter((k) => k !== who);
    for (const step of plan.path) {
      assert.ok(board.touch(last, step.point));
      const diag = Number(
        last[0] !== step.point[0] && last[1] !== step.point[1],
      );
      const rough = board.brush(step.point) || !!step.body;
      const c =
        5 +
        5 * Number(grid === "alternating" && diag && phase % 2 === 1) +
        5 * Number(rough);
      assert.equal(step.step, c);
      price += c;
      phase += diag;
      last = step.point;
    }
    assert.equal(price, plan.paid);
    assert.ok(!occupied.some((k) => point(k.pos, plan.end)));
    const left = turn.left;
    turn.left -= price * factor;
    const previous = who.pos;
    who.pos = last;
    if (patient) {
      assert.equal(factor, 2);
      const trail = plan.path.at(-2)?.point ?? previous;
      assert.ok(occupied.every((k) => k === patient || !point(k.pos, trail)));
      patient.pos = trail;
    }
    places.push([
      rd,
      at(),
      who.id,
      why,
      plan,
      turn.phase,
      left,
      turn.left,
      factor,
      patient?.id ?? null,
    ]);
    turn.phase = phase;
    log("move", why, who.pos, turn.left);
  }
  function adjust(walk, patient) {
    let path = walk.path.slice();
    const occupied = living()
      .concat(present())
      .filter((z) => z !== who && z !== patient);
    while (path.length) {
      const to = path.at(-1).point,
        p = path.at(-2)?.point ?? who.pos;
      if (
        occupied.every((v) => !point(v.pos, p) && !point(v.pos, to)) &&
        !point(to, patient.pos) &&
        camp(to) === camp(p)
      )
        break;
      path.pop();
    }
    return {
      ...walk,
      path,
      paid: path.reduce((n, p) => n + p.step, 0),
      end: path.at(-1)?.point ?? who.pos,
    };
  }
  function clear(w) {
    activeGrips.delete(w);
    for (const [holder, target] of activeGrips)
      if (target === w) activeGrips.delete(holder);
  }
  function leave(w) {
    assert.ok(!w.out && camp(w.pos));
    w.out = true;
    clear(w);
    log("over-edge", w.id, w.pos, w.a.hp);
  }
  function runToSafety(w) {
    const a = w.a;
    let subject = activeGrips.get(w);
    if (
      subject &&
      (!subject.a.stable ||
        subject.a.dead ||
        subject.a.hp ||
        subject.out ||
        !adjacent(w, subject))
    ) {
      activeGrips.delete(w);
      subject = null;
    }
    if (!subject && !turn.main && !threat(w.pos) && !w.h.inHand) {
      const carry = near(
        down().filter(
          (z) =>
            z.a.stable &&
            adjacent(w, z) &&
            ![...activeGrips.values()].includes(z),
        ),
        "evacuate",
      );
      if (carry) {
        used();
        activeGrips.set(w, carry);
        subject = carry;
        log("grapple", subject.id, subject.pos, w.pos);
      }
    }
    const budget = subject ? 2 : 1;
    const goal = (p) => p[1] >= edge + (subject ? 1 : 0);
    const way = () =>
      route(
        w,
        goal,
        Math.floor(turn.left / budget),
        (p) => board.inside(p) !== "kennel",
        turn.phase,
      );
    let path = way();
    if (crosses(path)) {
      if (turn.main) return;
      used();
      turn.free = true;
      log("disengage");
    } else if (!turn.main) {
      const far = route(
        w,
        goal,
        Math.floor((turn.left + a.p.speed) / budget),
        (p) => board.inside(p) !== "kennel",
        turn.phase,
      );
      if (!crosses(far) && far.paid > path.paid) {
        used();
        turn.left += a.p.speed;
        path = far;
        log("dash", turn.left);
      }
    }
    if (subject) path = adjust(path, subject);
    travel(path, "withdraw", { factor: budget, patient: subject });
    if (camp(w.pos)) {
      leave(w);
      if (subject) leave(subject);
    }
  }
  const blessed = (unit) =>
    unit.bless?.a.con === "Bless" && unit.bless.blessUntil > at();
  function breakLine(member) {
    const before = member.a.hp;
    log("fall", member.id, before);
    clear(member);
    member.prone = true;
    member.dodge = false;
  }
  function fall(g, amount, why) {
    const before = g.hp;
    g.hp = Math.max(0, g.hp - amount);
    assert.ok(before > 0 && Number.isInteger(amount) && amount >= 0);
    log("impact", g.id, why, before, amount, g.hp);
    if (!g.hp && g.boss) leaderGone = true;
  }
  function enemyAttack(g, part, closeOnly = false) {
    const legal = active().filter(
      (w) => visible(g, w) && (!closeOnly || adjacent(g, w)),
    );
    const target = phase({
      all: legal,
      tag: "picket-target-" + part,
      eval: (w) =>
        100 * Number(!adjacent(g, w)) + reach(g, w) - 5 * Number(!!w.attacked),
    });
    if (!target) return;
    const a = target.a;
    const d = reach(g, target);
    const melee = adjacent(g, target),
      bow = g.weapon === "bow";
    const kind = g.wolf
      ? "Bite"
      : melee
        ? "Scimitar"
        : bow
          ? "Shortbow"
          : "Javelin";
    if (g.wolf) {
      assert.ok(melee);
      dogs.fight(g.id, target.id);
    }
    if (!melee && (g.left === 0 || d > (bow ? 320 : 120))) return;
    const pack =
      g.wolf && present().some((z) => z !== g && adjacent(z, target));
    const want = Number(!!pack || (melee && target.prone));
    const penalty = !!(
      target.dodge ||
      g.mock ||
      (part && edition === "MM") ||
      (!melee &&
        (target.prone ||
          d > (bow ? 80 : 30) ||
          active().some((w) => adjacent(g, w))))
    );
    const edge = want - Number(penalty);
    const rolls = [roll(20, part + "-hit", target.id, 0)];
    if (edge) rolls.push(roll(20, part + "-hit", target.id, 1));
    const natural = edge > 0 ? Math.max(...rolls) : Math.min(...rolls);
    if (!melee) {
      g.shots++;
      if (g.left !== null) g.left--;
    }
    const attack = natural + (kind === "Javelin" ? 2 : 4);
    const ac = target.h.ac + (!melee ? board.cover(target.pos, g.pos) : 0);
    const hit = () =>
      natural === 20 ||
      (natural !== 1 && attack >= ac + 5 * Number(!!target.shield));
    const old = a.hp,
      temp = a.temp,
      before = hit();
    guardSpell(u, target, before, natural);
    const landed = hit(),
      n = natural === 20 ? 2 : 1;
    const raw = landed
      ? g.wolf
        ? diceSum(
            edition === "XMM" ? n : 2 * n,
            edition === "XMM" ? 6 : 4,
            part + "-damage",
            target.id,
          ) + 2
        : diceSum(n, 6, part + "-damage", target.id) +
          (kind === "Javelin" ? 0 : 2) +
          (edition === "XMM" && edge > 0
            ? diceSum(n, 4, part + "-goblin", target.id)
            : 0)
      : 0;
    const frost = target.agathys && melee && landed && a.temp;
    if (raw) {
      const resist = !!a.rageOn;
      const stream = labelled(
        u.day.rd[target.i],
        "post",
        rd,
        target.id,
        "harm",
        g.id,
        part,
      );
      if (blessed(target))
        stream.test = (dc, mod) => {
          const natural = stream.die(20),
            extra = stream.die(4);
          log("concentration", target.id, dc, mod, natural, extra);
          return natural + extra + mod >= dc;
        };
      a.hit(resist ? Math.floor(raw / 2) : raw, stream, resist);
      if (!a.hp) breakLine(target);
      if (!a.temp) target.agathys = false;
      g.hurt = true;
    }
    log(
      "incoming",
      target.id,
      part,
      kind,
      d,
      edge,
      rolls,
      attack,
      ac,
      before,
      !!target.shield,
      landed,
      raw,
      old,
      a.hp,
      temp,
      a.temp,
      !!a.dead,
    );
    if (g.wolf && landed) {
      const check =
        edition === "MM" && a.hp > 0 ? roll(20, "bite-save", target.id) : null;
      const extra =
        check !== null && blessed(target)
          ? roll(4, "bite-bless", target.id)
          : 0;
      const prone = check === null || check + a.p.save[0] + extra < 11;
      if (prone) target.prone = true;
      log("wolf-trip", target.id, pack, check, extra, a.p.save[0], prone);
    }
    if (frost) fall(g, 5, "Armor of Agathys");
    g.mock = false;
    return kind;
  }
  function guard(g) {
    if (!g.hp) return;
    g.reaction = true;
    g.noReact.clear();
    g.guard = false;
    const normal = g.stat.speed - (g.slow.size ? 10 : 0);
    turn.left = normal;
    if (
      !g.boss &&
      leaderGone &&
      (!dogs || (dogs.locked().length && !dogs.ledger.calm))
    ) {
      const gate = [15, 10];
      const stand = (p) => board.inside(p) === "kennel" && board.touch(p, gate);
      const walk = route(
        g,
        stand,
        normal * 2,
        (p) => !point(p, gate) && !board.rally(p),
      );
      if (walk.need !== null && (walk.paid || stand(g.pos))) {
        if (walk.need > normal) {
          turn.left += normal;
          turn.main = true;
          log("dash", turn.left);
        }
        if (walk.paid) {
          turn.free = true;
          turn.bonus = true;
          const viewers = active().filter(
            (w) =>
              visible(w, g) ||
              walk.path.some((k) => board.line(k.point, w.pos, false, true)),
          );
          if (viewers.length) {
            g.running = true;
            for (const v of viewers) {
              v.runner ??= new Set();
              v.runner.add(g.id);
            }
            log(
              "seen-running",
              viewers.map((v) => v.id),
            );
          }
          travel(walk, "break");
        }
        if (!turn.main && stand(g.pos)) {
          if (dogs) dogs.release(g);
          else {
            release = { who: g.id, at: at(), pos: g.pos };
            log("release", g.pos);
            stop = "wolf-released";
          }
        }
        return;
      }
    }
    const enemy = near(
      active().filter((w) => visible(w, g)),
      "intercept",
    );
    if (!enemy) return;
    if (g.left === 0 && !adjacent(g, enemy)) {
      const walk = route(
        g,
        (q) => board.touch(q, enemy.pos),
        turn.left,
        (q) => !board.stairs(q) && board.inside(q) !== "kennel",
      );
      if (
        !exit ||
        (present().some((b) => b !== g && board.atPost(b.pos)) &&
          walk.need !== null &&
          walk.need <= normal &&
          walk.path.every((s) => s.point[1] <= 18))
      ) {
        turn.free = true;
        turn.bonus = true;
        travel(walk, "reach");
      }
    }
    const first = enemyAttack(g, 0);
    if (first && g.hp && g.boss && (edition === "XMM" || first === "Scimitar"))
      enemyAttack(g, 1, edition === "MM");
    if (!first) g.guard = true;
  }
  function actNear(w, z) {
    return route(
      w,
      (p) => board.touch(p, z.pos),
      turn.left,
      (p) => !threat(p) && board.inside(p) !== "kennel",
      turn.phase,
    );
  }
  function care(w) {
    const a = w.a;
    const candidates = [];
    for (const v of down()) {
      if (
        reach(w, v) <= 60 &&
        visible(w, v) &&
        a.bonus &&
        listed(w, "Healing Word")
      ) {
        candidates.push({ id: v.id, v, kind: "Healing Word" });
        continue;
      }
      const walk = adjacent(w, v) ? null : actNear(w, v);
      if (
        walk &&
        (walk.need === null || walk.need > walk.paid || crosses(walk))
      )
        continue;
      let kind;
      if (a.bonus && a.lay > 0) kind = "Lay on Hands";
      else if (listed(w, "Cure Wounds")) kind = "Cure Wounds";
      else if (!v.a.stable) kind = "Help";
      if (kind) candidates.push({ id: v.id, v, kind, walk });
    }
    const option = phase({
      all: candidates,
      tag: "rescue",
      eval: (q) =>
        Number(q.kind === "Help") * 10000 +
        Number(q.v.a.stable) * 1000 +
        reach(w, q.v),
    });
    if (!option) return false;
    const { kind, walk, v } = option;
    if (walk) travel(walk, "release-lane");
    const patient = v.a;
    const dmg = patient.hp;
    let n = 0;
    if (kind === "Help") {
      used();
      const total = roll(20, "medicine", v.id) + a.p.mod.Medicine;
      if (total >= 10) {
        patient.stable = true;
        patient.failures = patient.successes = 0;
      }
      log("first-aid", v.id, total, !!patient.stable);
      if (
        !threat(w.pos) &&
        active().some(
          (z) =>
            w !== z &&
            (z.a.lay > 0 || (z.a.prepared.has("Cure Wounds") && z.a.slots[0])),
        )
      ) {
        const vacancy = route(
          w,
          (p) => !board.touch(p, v.pos),
          turn.left,
          (p) => !threat(p) && board.inside(p) === "bank",
          turn.phase,
        );
        if (vacancy.need === vacancy.paid && !crosses(vacancy))
          travel(vacancy, "vacate");
      }
      return true;
    }
    if (kind === "Lay on Hands") {
      used("bonus");
      n = Math.min(5, a.lay, patient.p.hp);
      a.lay -= n;
    } else {
      use(kind, v.id);
      n = diceSum(2, kind === "Cure Wounds" ? 8 : 4, "care", v.id) + a.p.prime;
    }
    assert.ok(
      !dmg &&
        n > 0 &&
        !patient.dead &&
        (kind === "Healing Word" || adjacent(w, v)),
    );
    patient.hp = Math.min(patient.p.hp, n);
    patient.stable = false;
    patient.successes = patient.failures = 0;
    clear(v);
    log("heal", v.id, kind, dmg, n, patient.hp, a.lay);
    return true;
  }
  function dodge(w) {
    if (turn.main) return;
    used();
    w.dodge = true;
    log("dodge");
  }
  function redirected(g) {
    if (!g.boss || !g.reaction) return g;
    const allies = present().filter(
      (v) => v !== g && visible(g, v) && adjacent(g, v),
    );
    const pick = phase({ tag: "redirect", all: allies, eval: (e) => e.hp });
    if (!pick) return g;
    const q = g.pos;
    g.pos = pick.pos;
    pick.pos = q;
    g.reaction = false;
    log("redirect", pick.id, g.pos, pick.pos);
    return pick;
  }
  function strike(w, target, label, kind, base, mod, faces, tag, more = 0) {
    const g = redirected(target),
      a = w.a;
    if (g.wolf) dogs.fight(w.id, g.id);
    const isRange = kind === "ranged";
    const cover = isRange ? board.cover(w.pos, g.pos) : 0;
    const armor = g.armor + cover;
    const near = present().some((o) => adjacent(w, o));
    const bad = g.guard || (isRange && (near || !!more));
    const pair = [roll(20, tag + "-swing", g.id, 0)];
    if (bad) pair.push(roll(20, tag + "-swing", g.id, 1));
    const hit = Math.min(...pair);
    const buff = blessed(w) ? roll(4, tag + "-bless", g.id) : 0;
    let total = hit + base + buff;
    let add = 0;
    if (w.inspiration && hit !== 1 && hit !== 20 && total < armor) {
      add = roll(6, tag + "-inspire", g.id);
      w.inspiration = false;
      total += add;
    }
    const connect = hit === 20 || (hit !== 1 && total >= armor);
    const n = hit === 20 ? 2 : 1;
    log(
      "swing",
      target.id,
      g.id,
      label,
      kind,
      base,
      pair,
      buff,
      add,
      total,
      armor,
      connect,
    );
    if (!connect) return;
    let amount = faces === 1 ? 1 : diceSum(n, faces, tag + "-harm", g.id);
    if (label === "Sorcerous Burst") {
      const queue = dice.filter(
        (x) =>
          x[0] === rd && x[1] === w.id && x[2] === tag + "-harm" && x[6] === 8,
      );
      for (let i = 0; i < a.p.prime && i < queue.length; i++) {
        const die = roll(8, tag + "-extra", g.id, i);
        amount += die;
        if (die === 8) queue.push(true);
      }
    }
    if (label === "Shocking Grasp") g.noReact.add(w.id);
    if (label === "Ray of Frost") g.slow.add(w.id);
    if (
      w.cls === "Rogue" &&
      !bad &&
      ["Shortbow", "Dagger", "Shortsword"].includes(label) &&
      active().some((k) => k !== w && adjacent(k, g))
    )
      amount += diceSum(1 * n, 6, tag + "-sneak", g.id);
    fall(g, Math.max(0, amount + mod), label);
  }
  function spells(w, v) {
    const a = w.a;
    const range = reach(w, v);
    const multi = present().filter((g) => visible(w, g)).length >= 2;
    if (multi && !a.slotTurn && range <= 120 && listed(w, "Magic Missile")) {
      if (v.wolf) dogs.fight(w.id, v.id);
      use("Magic Missile", v.id);
      fall(v, 3 + diceSum(3, 4, "darts", v.id), "Magic Missile");
      return true;
    }
    const names = [
      "Sacred Flame",
      "Vicious Mockery",
      "Eldritch Blast",
      ...(adjacent(w, v) ? ["Shocking Grasp"] : []),
      "Ray of Frost",
      "Sorcerous Burst",
      "Produce Flame",
      "Acid Splash",
    ];
    for (const name of names) {
      if (
        range >
          (["Sorcerous Burst", "Eldritch Blast"].includes(name) ? 120 : 60) ||
        !listed(w, name)
      )
        continue;
      if (name === "Acid Splash") {
        const area = corners({
          source: w,
          foes: present().filter((g) => visible(w, g)),
          protectedActors: living(),
          grid,
          initial: v.id,
        });
        if (!area) continue;
        use(name, area.targets[0]);
        const n = roll(6, name + "-damage", "pool");
        log("area", area, n);
        for (const g of present().filter((g) =>
          area.footprint.some((t) => t[0] === g.pos[0] && t[1] === g.pos[1]),
        )) {
          if (g.wolf) dogs.fight(w.id, g.id);
          const face = roll(20, name + "-save", g.id);
          const ok = face + 2 >= a.p.dc;
          log("enemy-save", g.id, name, face, 2, a.p.dc, n, ok);
          if (!ok) fall(g, n, name);
        }
        return true;
      }
      if (name === "Produce Flame" && !a.bonus && !w.flame) continue;
      if (name === "Produce Flame" && w.flame) used();
      else {
        use(name, v.id);
        if (name === "Produce Flame") {
          w.flame = true;
          used();
        }
      }
      if (["Sacred Flame", "Vicious Mockery"].includes(name)) {
        const recipients = [v];
        const psychic = name === "Vicious Mockery";
        const n = roll(name === "Sacred Flame" ? 8 : 6, name + "-damage", v.id);
        for (const g of recipients) {
          if (g.wolf) dogs.fight(w.id, g.id);
          const face = roll(20, name + "-save", g.id);
          const bonus = psychic
            ? g.wolf
              ? 1
              : -1
            : 2 + (name === "Sacred Flame" ? 0 : board.cover(w.pos, g.pos));
          const score = face + bonus;
          log(
            "enemy-save",
            g.id,
            name,
            face,
            bonus,
            a.p.dc,
            n,
            score >= a.p.dc,
          );
          if (score < a.p.dc) {
            if (psychic) g.mock = true;
            fall(g, n, name);
          }
        }
        return true;
      }
      strike(
        w,
        v,
        name,
        name === "Shocking Grasp" ? "melee" : "ranged",
        a.p.prime + a.p.pb,
        0,
        name === "Eldritch Blast" ? 10 : 8,
        "primary",
      );
      return true;
    }
    return false;
  }
  function arm(w, v) {
    const a = w.a,
      h = w.h;
    const pick = (...tags) => tags.find((k) => h.held(k));
    let bow = pick("Longbow", "Shortbow");
    if (!h.ammo) bow = null;
    const thrown = pick("Javelin", "Handaxe", "Dagger");
    const close = () => adjacent(w, v);
    let kind = close() ? "melee" : "ranged";
    if (
      !close() &&
      !bow &&
      (!thrown || reach(w, v) > (thrown === "Javelin" ? 30 : 20))
    ) {
      const z = route(
        w,
        (p) => board.touch(p, v.pos),
        turn.left,
        (p) => board.inside(p) !== "kennel",
        turn.phase,
      );
      if (z.paid && !crosses(z)) travel(z, "close");
      if (close()) kind = "melee";
    }
    const weapon =
      kind === "melee"
        ? (pick(
            "Greataxe",
            "Longsword",
            "Shortsword",
            "Spear",
            "Mace",
            "Quarterstaff",
            "Sickle",
            "Dagger",
          ) ?? "Unarmed Strike")
        : (bow ?? thrown);
    if (
      !weapon ||
      (kind === "ranged" &&
        !bow &&
        reach(w, v) > (weapon === "Javelin" ? 120 : 60))
    ) {
      dodge(w);
      return;
    }
    const die = {
      Greataxe: 12,
      Longsword: 8,
      Shortsword: 6,
      Spear: 6,
      Mace: 6,
      Quarterstaff: 6,
      Sickle: 4,
      Dagger: 4,
      "Unarmed Strike": 1,
      Longbow: 8,
      Shortbow: 6,
      Javelin: 6,
      Handaxe: 6,
    }[weapon];
    const finesse = ["Dagger", "Shortsword"].includes(weapon);
    const monk = w.cls === "Monk";
    const dex =
      (kind === "ranged" && !!bow) ||
      monk ||
      (finesse && a.p.stat[1] > a.p.stat[0]);
    const stat = a.p.stat[Number(dex)];
    const usesArchery = w.cls === "Fighter" && kind === "ranged" && !!bow;
    const long =
      kind === "ranged" &&
      reach(w, v) > (weapon === "Javelin" ? 30 : bow ? 80 : 20);
    if (kind === "ranged") {
      if (bow) {
        assert.ok(h.ammo > 0);
        h.ammo--;
        log("arrow", weapon, h.ammo);
      } else {
        const old = h.have.get(weapon);
        assert.ok(old);
        h.have.set(weapon, old - 1);
        h.revision++;
        log("throw", weapon, old, h.have.get(weapon));
      }
    }
    used();
    if (a.rageOn) w.rageUntil = at() + 7;
    strike(
      w,
      v,
      weapon,
      kind,
      stat + a.p.pb + 2 * Number(usesArchery),
      stat + 2 * Number(!!a.rageOn && !dex),
      monk ? Math.max(die, 6) : die,
      "weapon",
      long,
    );
    if (monk && a.bonus) {
      const other = near(
        present().filter((b) => adjacent(w, b)),
        "bonus",
      );
      if (other) {
        used("bonus");
        strike(
          w,
          other,
          "Unarmed Strike",
          "melee",
          a.p.stat[1] + a.p.pb,
          a.p.stat[1],
          6,
          "unarmed",
        );
      }
    }
  }
  function prepare(w) {
    const a = w.a;
    if (
      w.cls === "Barbarian" &&
      a.rages > 0 &&
      !a.rageOn &&
      a.bonus &&
      !a.con
    ) {
      used("bonus");
      a.rages--;
      a.rageOn = true;
      w.rageUntil = at() + 7;
      log("rage", a.rages);
    }
    if (w.cls === "Fighter" && a.bonus && low(w)) {
      const q = w.m.martial
        .enumerate()
        .find((x) => x.resource === "Second Wind");
      if (q) {
        const prev = u.day.r.die;
        const rng = labelled(u.day.r, "post", rd, w.id, "wind");
        u.day.r.die = function (n) {
          u.day.r.die = prev;
          return rng.die(n);
        };
        let change;
        try {
          change = w.m.martial.commit(q);
        } finally {
          u.day.r.die = prev;
        }
        assert.ok(!a.bonus);
        turn.bonus = true;
        log("wind", change, a.hp, a.wind);
      }
    }
    if (a.bonus && !a.temp && !a.slotTurn && listed(w, "Armor of Agathys")) {
      use("Armor of Agathys", w.id);
      w.agathys = true;
    }
    if (w.cls === "Bard" && a.bonus && a.inspire > 0) {
      const ward = near(
        active().filter((y) => y !== w && !y.inspiration && reach(w, y) <= 60),
        "inspire",
      );
      if (ward) {
        used("bonus");
        a.inspire--;
        ward.inspiration = true;
        log("inspire", ward.id, a.inspire);
      }
    }
  }
  function helpOrMove(w) {
    const a = w.a;
    if (care(w)) {
      if (exit && !turn.main) runToSafety(w);
      else dodge(w);
      return;
    }
    const patient = near(
      down().filter((z) => !z.a.stable),
      "close-up",
    );
    if (patient) {
      const plan = actNear(w, patient);
      if (!crosses(plan) && plan.paid) travel(plan, "catch");
      dodge(w);
      return;
    }
    if (down().length && active().length > 1 && !present().length) {
      const unattended = down().filter(
        (d) => !active().some((x) => adjacent(x, d)),
      );
      const next = near(unattended, "support");
      if (next) {
        const path = actNear(w, next);
        if (path.paid && !crosses(path)) travel(path, "attend");
        dodge(w);
        return;
      }
    }
    runToSafety(w);
  }
  function step(w) {
    const a = w.a;
    w.shield = false;
    w.dodge = false;
    w.attacked = false;
    for (const g of enemies) g.slow.delete(w.id);
    if (dogs)
      for (const g of [...dogs.dogs, ...(dogs.rescue?.field() ?? [])])
        g.slow.delete(w.id);
    if (a.dead || w.out) return;
    if (!a.hp && !a.stable) {
      const old = [a.successes, a.failures];
      const save = labelled(u.day.rd[w.i], "post", rd, w.id, "death");
      if (!blessed(w)) a.deathSave(save);
      else {
        const die = save.die(20),
          extra = save.die(4);
        if (die === 20) {
          a.hp = 1;
          a.successes = 0;
          a.failures = 0;
        } else if (die === 1) a.failures += 2;
        else if (die + extra >= 10) a.successes++;
        else a.failures++;
        a.dead = a.failures >= 3;
        a.stable = a.successes >= 3;
        log("blessed-save", die, extra);
      }
      log("death-check", old, a.hp, a.dead, a.stable, a.successes, a.failures);
    }
    if (!a.hp) return;
    u.next(w);
    turn = u.clock.turn;
    turn.speed = a.p.speed;
    turn.left = turn.speed;
    turn.phase = 0;
    if (w.prone) {
      w.prone = false;
      turn.left -= Math.ceil(a.p.speed / 2);
      log("stand", turn.left);
    }
    if (w.runner)
      for (const id of w.runner)
        if (!seen(id).hp && visible(w, seen(id))) w.runner.delete(id);
    const contacts = present().filter((g) => visible(w, g));
    if (dogs && !exit && down().every((v) => v.a.stable) && dogs.soothe(w))
      return;
    const runners = contacts.filter((g) => w.runner?.has(g.id));
    const steady = active().filter((z) => !low(z));
    const input = {
      style: "routine",
      ready: active().length,
      wounded: active().length - steady.length,
      alliesDown: down().length > 0,
      hostiles: contacts.length,
      threatened: !!contacts.length,
      runner: !!runners.length,
      trail: !!w.runner?.size && !runners.length,
      round: rd,
      licensed:
        priorSuccess && active().length === group.length && steady.length >= 2,
    };
    const choice = intention(input);
    if (
      (choice === "leave" || call || exit) &&
      !input.alliesDown &&
      contacts.length
    ) {
      if (!exit) {
        log("retreat-called");
        exit = true;
        board.exitLane(true);
      }
      call = true;
    }
    log("decision", input, choice, exit);
    if (exit) {
      if (input.alliesDown) helpOrMove(w);
      else runToSafety(w);
      return;
    }
    if (input.alliesDown) {
      if (care(w)) {
        dodge(w);
        return;
      }
      if (!present().length) {
        const nurse = down().some((t) => t.a.stable);
        if (nurse && active().length > 1 && down().every((z) => z.a.stable)) {
          const eligible = active().filter((k) =>
            down().every((d) => adjacent(k, d)),
          );
          const assigned = peer(
            "group",
            rd,
            "attend-patients",
            eligible,
            (k) => k.id,
            (k) => Number(board.atPost(k.pos)),
          );
          if (assigned) {
            if (w !== assigned) {
              const post = route(
                w,
                (p) => board.atPost(p) && dist(assigned.pos, p) <= 30,
                turn.left,
                (p) => board.inside(p) !== "kennel",
              );
              if (post.paid) travel(post, "occupy");
            }
            dodge(w);
            return;
          }
        }
        const unguarded = near(
          down().filter((d) => !active().some((k) => adjacent(d, k))),
          "unattended",
        );
        if (unguarded) {
          const path = actNear(w, unguarded);
          if (path.paid) travel(path, "guard-patient");
          dodge(w);
          return;
        }
        if (down().some((z) => !z.a.stable)) {
          dodge(w);
          return;
        }
        if (
          down().some(
            (d) =>
              adjacent(d, w) &&
              !active().some((k) => k !== w && adjacent(k, d)),
          )
        ) {
          dodge(w);
          return;
        }
      }
    }
    if (!contacts.length) {
      if (input.trail && choice !== "hold") {
        const walk = route(
          w,
          board.mouth,
          turn.left,
          (p) =>
            board.inside(p) !== "kennel" &&
            active().some((z) => z !== w && dist(z.pos, p) <= 15),
        );
        if (!crosses(walk)) travel(walk, "pursue-last-sighting");
      } else if (!input.trail) {
        const walk = route(
          w,
          board.atPost,
          turn.left,
          (p) => board.inside(p) !== "kennel",
        );
        if (!crosses(walk)) travel(walk, "occupy");
      }
      dodge(w);
      return;
    }
    prepare(w);
    const options = contacts.filter(
      (k) => !(choice === "hold" && w.runner?.has(k.id)),
    );
    if (!options.length) {
      dodge(w);
      return;
    }
    const best = chooseMark(
      options.map((z) => ({
        id: z.id,
        running: !!w.runner?.has(z.id),
        bloodied: z.hp * 2 <= z.stat.hp,
        officer: z.boss,
        hurtFriend: z.hurt,
        range: reach(w, z),
      })),
      false,
    );
    const victim = phase({
      all: options.filter((w) => best.includes(w.id)),
      tag: "post-target",
      eval: () => 0,
    });
    const companions = active().filter((v) => reach(w, v) <= 30 && !blessed(v));
    // A reserve for one real emergency. The traveling medic must actually
    // have an eligible holy symbol, a slot and three conscious targets.
    const attackBased = (v) =>
      !s.members
        .find((k) => k.id === v.id)
        .atArm.some((n) =>
          ["Vicious Mockery", "Sacred Flame", "Acid Splash"].includes(n),
        );
    if (
      rd === 2 &&
      contacts.length >= 2 &&
      !turn.main &&
      !a.slotTurn &&
      !a.con &&
      a.slots[0] >= 2 &&
      companions.length >= 3 &&
      companions.filter(attackBased).length >= 2 &&
      listed(w, "Bless")
    ) {
      const others = companions
        .slice()
        .sort(
          (l, r) =>
            Number(attackBased(r)) - Number(attackBased(l)) ||
            reach(w, l) - reach(w, r),
        )
        .slice(0, 3);
      use(
        "Bless",
        others.map((z) => z.id),
      );
      assert.equal(a.con, "Bless");
      w.blessUntil = at() + 60;
      for (const z of others) z.bless = w;
      log(
        "bless",
        others.map((z) => z.id),
        w.blessUntil,
      );
      return;
    }
    // Do not fire indefinitely through known cover from the west bank.
    if (board.cover(w.pos, victim.pos) && !threat(w.pos) && attackBased(w)) {
      const shot = route(
        w,
        (q) =>
          board.cover(q, victim.pos) === 0 &&
          board.line(q, victim.pos, false, true),
        turn.left,
        (q) => board.inside(q) === "bank" && !threat(q),
        turn.phase,
      );
      if (shot.need !== null && shot.paid === shot.need && !crosses(shot))
        travel(shot, "angle");
    }
    w.attacked = true;
    if (!spells(w, victim)) arm(w, victim);
    dodge(w);
  }
  const crossed = () => group.filter((w) => w.out);
  const tier = () => {
    if (!active().length && down().every((d) => d.a.stable)) {
      if (!crossed().length) return "no-actor";
      if (down().length) return "separated";
      return crossed().length === group.length
        ? "out-of-sight"
        : "survivors-out";
    }
    if (!present().length && !exit && down().every((d) => d.a.stable)) {
      const secured = active().some(
        (z) =>
          board.atPost(z.pos) &&
          down().every((d) =>
            active().some(
              (k) => k !== z && adjacent(k, d) && reach(k, z) <= 30,
            ),
          ),
      );
      if (secured) return "post-held";
      if (
        down().length &&
        (active().length === 1 ||
          (down().every((d) => active().some((k) => adjacent(k, d))) &&
            !active().some((z) =>
              down().every((d) =>
                active().some((k) => k !== z && adjacent(d, k)),
              ),
            )))
      )
        return "tending";
    }
    return null;
  };
  const clockBand = investigate
    ? investigate.kennelClock(seed, sequence)
    : null;
  const agenda = order.slice();
  if (clockBand) agenda.splice(clockBand.index, 0, 0, 1, 2);
  const relayBand = investigate?.march
    ? investigate.clockSeat(seed, sequence, "support")
    : null;
  if (relayBand) {
    const after = relayBand.face <= clockBand.face;
    agenda.splice(
      relayBand.index + (after ? 3 : 0),
      0,
      "relief-0",
      "relief-1",
      "relief-2",
      "relief-3",
    );
  }
  for (rd = 2; rd <= Math.max(36, (previous?.round ?? 0) + 12); rd++) {
    for (const candidate of agenda) {
      const animal = Number.isInteger(candidate);
      if (animal && !dogs) continue;
      const added = typeof candidate === "string";
      if (added && !dogs?.rescue?.plan[+candidate.at(-1)]) continue;
      const w = added
        ? dogs.rescue.plan[+candidate.at(-1)]
        : animal
          ? dogs.dogs[candidate]
          : candidate;
      const i = order.indexOf(w);
      who = w;
      clock.now =
        x.arrival +
        start +
        6 * (rd - 2) +
        (added
          ? relayBand.second
          : animal
            ? clockBand.second
            : Math.floor((6 * i) / order.length));
      if (dogs?.due()) {
        if (!dogs.rescue) return status("responders-due");
        dogs.rescue.enter();
      }
      for (const y of group) {
        if (y.a.con === "Bless" && at() >= y.blessUntil) y.a.con = "";
        if (y.a.rageOn && at() >= y.rageUntil) y.a.rageOn = false;
      }
      turn = { main: false, bonus: false, phase: 0, left: 0 };
      if (added) {
        dogs.rescue.act(w);
      } else if (animal) {
        if (candidate === 0) dogs.trouble();
        dogs.bite(w);
        w.mock = false;
      } else if (w.enemy) {
        guard(w);
        w.mock = false;
      } else step(w);
      u.clock.turn = null;
      if (stop === "wolf-released" && investigate && !dogs) {
        previous = structuredClone(status(stop));
        dogs = investigate.packScene({
          seed,
          edition,
          rule: investigate.rule,
          group,
          enemies,
          actor: () => who,
          time: at,
          round: () => rd,
          log,
          roll,
          travel,
          route,
          active,
          visible,
          adjacent,
          turn: () => turn,
          used,
          enemyAttack,
          near,
          initiative: clockBand,
          grid,
          relayBand,
          arrival: x.arrival,
          exposedToLocked: () => dogs.locked().some((v) => visible(v, who)),
        });
        stop = null;
        dogs.release(w);
      }
      stop ??= tier();
      if (
        dogs?.rescue &&
        dogs.ledger.fight &&
        !dogs.ledger.respond &&
        ["post-held", "tending"].includes(stop)
      )
        stop = null;
      if (stop) return status(stop);
    }
    priorSuccess = active().some((z) =>
      present().some((g) => g.hp * 2 <= g.stat.hp && visible(z, g)),
    );
  }
  rd--;
  return status("open-at-limit");
}
