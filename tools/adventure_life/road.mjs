// 1A road. Scope: from the morning departure until the wagon is out of immediate danger
// or the Cragmaws win. No inference about the subsequent disposition of the hostage.
import assert from "node:assert/strict";
import { corners } from "./acid.mjs";
import { eligible, priority } from "./road_medicine.mjs";
import { company, link, data } from "./company.mjs";
const { reach, plan, validatePosition } = await link("well_floor");
const { peer, during } = await link("field_picker");
const { register, labelled, begin, receipt } = await link("well_dice");
const { healingWordTarget } = await link("ambush_policy");
const { weigh } = await link("wagon_rules");
const { earlyEnd } = await link("knockout_period");
export const firstAid = process.env.LIFE_ROAD_AID ?? "historical";
assert.ok(["historical", "next", "nearby", "reach"].includes(firstAid));
const plain = (w) => !w.enemy;
const alive = (w) =>
  w.enemy ? w.hp > 0 && !w.out : !w.a.dead && w.a.hp > 0 && !w.ko;
const ac = (w) =>
  w.enemy ? (w.stat.ac.ac ?? w.stat.ac) : w.h.ac + 5 * Number(!!w.shield);
const snapshot = (p) =>
  p.map((w) => [
    w.id,
    w.a.hp,
    w.a.temp,
    w.ko,
    w.a.slots.slice(),
    w.a.hd,
    w.h.ammo,
    w.a.wind,
    w.a.lay,
    w.a.rages,
    w.a.con,
    w.pos,
    w.a.inspire,
  ]);
function frame(index, role, ruler, edition) {
  const u = company(index, role);
  const { persons: p, seed, clock, ids, day } = u;
  assert.ok(weigh(2000).legal);
  u.leave();
  const arrival = clock.now;
  const stat = data.enemies.Goblin[edition];
  assert.ok(stat.hp === (edition === "XMM" ? 10 : 7) && stat.speed === 30);
  const foes = Array.from({ length: 4 }, (_, k) => ({
    id: "road-goblin-" + (k + 1),
    enemy: true,
    stat,
    hp: stat.hp,
    pos: [15, [-10, -5, 5, 10][k], 0],
    slowed: new Set(),
  }));
  const range = (w, v) => reach(ruler, w.pos, v.pos);
  const allies = () => p.filter(alive),
    targets = () => foes.filter(alive);
  const tape = [],
    before = snapshot(p);
  let round = 0,
    prisoner = null;
  const record = (w, what, detail) =>
    tape.push([round, clock.now, w.id, what, detail]);
  begin(seed, "event");
  register(day, ids);
  const rng = (w, why, who = "") =>
    labelled(w.enemy ? day.r : day.rd[w.i], "road", round, w.id, why, who);
  const die = (w, sides, name, target) => rng(w, name, target).die(sides);
  const order = [...p, ...foes];
  function approach(w, other, budget, flee = false, preview = false) {
    const point = flee ? [60, 0, 0] : other.pos;
    const units = order
      .filter((b) => b !== w && (plain(b) || alive(b) || b === prisoner))
      .map((b) => ({
        id: b.id,
        xy: b.pos,
        block: b.enemy !== w.enemy && alive(b),
        rough: !alive(b),
      }));
    const next = plan(
      "road",
      ruler,
      w.pos,
      point,
      units,
      budget,
      flee ? 0 : 5,
      flee,
      seed,
      round,
      w.id,
    );
    assert.ok(
      next.feet <= budget &&
        next.feet === next.steps.reduce((v, z) => v + z, 0),
    );
    if (next.feet && !preview) {
      record(w, "move", [next.path, next.feet, budget, flee]);
      w.pos = next.point;
    }
    return next;
  }
  const nearest = (w, group, reason) =>
    peer(
      w.id,
      round,
      reason,
      group,
      (v) => v.id,
      (v) => range(w, v),
    );
  function attack(w, v, mod, op, edge = 0) {
    const r = rng(w, op, v.id);
    const first = r.die(20);
    const second = edge ? r.die(20) : null;
    const high =
      edge > 0
        ? Math.max(first, second)
        : edge < 0
          ? Math.min(first, second)
          : first;
    let total = high + mod;
    if (high !== 1 && high !== 20 && plain(w) && allyBlessed(w))
      total += r.die(4);
    if (
      high !== 1 &&
      high !== 20 &&
      plain(w) &&
      total < ac(v) &&
      w.inspiration
    ) {
      total += r.die(6);
      w.inspiration = null;
    }
    const prior = ac(v),
      hitInitially = high === 20 || (high !== 1 && total >= prior);
    if (w.enemy) guardSpell(u, v, hitInitially, high);
    const hit = high === 20 || (high !== 1 && total >= ac(v));
    record(w, "attack", [
      op,
      v.id,
      first,
      second,
      mod,
      total,
      prior,
      hitInitially,
      ac(v),
      hit,
    ]);
    return hit ? (high === 20 ? 2 : 1) : 0;
  }
  const allyBlessed = (w) => w.bless?.a.con === "Bless" && alive(w.bless);
  function trim(v, w, n, what, melee = false) {
    if (!alive(v) || n === 0) return;
    assert.ok(Number.isInteger(n) && n > 0);
    const before = v.hp;
    const capture = melee && n >= v.hp && !prisoner;
    v.hp = capture ? 1 : Math.max(0, v.hp - n);
    if (capture) {
      prisoner = v;
      v.out = "unconscious";
      v.wake = clock.now + 180;
    }
    record(w, "hurt", [v.id, what, before, n, v.hp, !!capture]);
  }
  function blow(g, w, mult, edge) {
    let n = rng(g, "scimitar-harm", w.id).sum(mult, 6) + 2;
    if (edition === "XMM" && edge > 0)
      n += rng(g, "sneak-harm", w.id).sum(mult, 4);
    const a = w.a;
    const before = [a.hp, a.temp];
    const frost = w.agathys && a.temp > 0;
    if (a.rageOn) n = Math.floor(n / 2);
    const real = Math.max(0, n - a.temp);
    a.temp = Math.max(a.temp - n, 0);
    if (real >= a.hp) {
      // Printed consequence of the road encounter: the goblins subdue the party.
      if (awaiting.has(w.id)) {
        awaiting.get(w.id).hitAgain = [round, clock.now, g.id];
        awaiting.delete(w.id);
      }
      w.ko = clock.now + 3600;
      w.prone = true;
      a.hp = 1;
      w.shield = false;
      a.incapacitated = true;
      a.con = "";
      a.rageOn = false;
    } else if (real > 0) {
      a.hp -= real;
      if (a.con) {
        const check =
          die(w, 20, "concentration", g.id) +
          a.p.stat[2] +
          (allyBlessed(w) ? die(w, 4, "bless-con", g.id) : 0);
        if (check < Math.max(10, Math.floor(n / 2))) a.con = "";
      }
    }
    record(g, "harm", [w.id, before, n, a.hp, a.temp, w.ko]);
    if (frost) trim(g, w, 5, "Armor of Agathys");
  }
  function enemy(g) {
    const speed = stat.speed - 10 * Number(g.slowed.size > 0);
    if (foes.filter((x) => x.hp > 0).length === 1) {
      approach(g, null, speed * 2, true);
      if (g.pos[0] === 60 && g.pos[1] === 0) {
        g.out = "escaped";
        g.eta = clock.now + 6000;
        record(g, "report-run", [g.hp, g.eta]);
      }
      return;
    }
    const v = nearest(g, allies(), "road-strike");
    if (range(g, v) > 5) approach(g, v, speed);
    if (range(g, v) > 5) {
      record(g, "held", v.id);
      return;
    }
    const edge = Number(v.prone) - Number(!!g.mocked);
    const hit = attack(g, v, 4, "Scimitar", edge);
    if (hit) blow(g, v, hit, edge);
  }
  function restore(w, v, n, what) {
    const a = v.a,
      old = a.hp;
    a.hp = Math.min(a.p.hp, a.hp + n);
    if (a.hp > old) {
      v.ko = 0;
      a.incapacitated = false;
    }
    record(w, "rescue", [v.id, what, old, n, a.hp, !!v.ko]);
  }
  function help(w, steps) {
    const patients = p.filter((x) => x.ko);
    if (!patients.length) return false;
    const target = healingWordTarget(
      patients.map((v) => ({
        id: v.id,
        visible: true,
        alive: !v.a.dead,
        canRegainHP: v.a.hp < v.a.p.hp,
        down: false,
        knockedOut: true,
        feet: range(w, v),
      })),
    );
    let v = patients.find((x) => x.id === target);
    if (v && u.act(w, "Healing Word", v.id)) {
      restore(
        w,
        v,
        rng(w, "Healing Word", v.id).sum(2, 4) + w.a.p.prime,
        "Healing Word",
      );
      return false;
    }
    v = nearest(w, patients, "rescue");
    const useLay = w.a.lay > 0;
    if (
      (useLay || u.offer(w, "Cure Wounds")) &&
      range(w, v) <= steps.left + 5
    ) {
      if (range(w, v) > 5) steps.left -= approach(w, v, steps.left).feet;
      if (range(w, v) > 5) return false;
      if (useLay && w.a.bonus) {
        const bill = Math.min(
          w.a.lay,
          Math.max(1, Math.ceil((v.a.p.hp - v.a.hp) / 2)),
        );
        w.a.lay -= bill;
        w.a.bonus = false;
        clock.turn.bonus = true;
        restore(w, v, bill, "Lay on Hands");
        return false;
      }
      if (u.act(w, "Cure Wounds", v.id)) {
        restore(
          w,
          v,
          rng(w, "Cure Wounds", v.id).sum(2, 8) + w.a.p.prime,
          "Cure Wounds",
        );
        return true;
      }
    }
    return false;
  }
  const aidLog = [];
  const awaiting = new Map();
  function firstAidTurn(w, steps, priorMoves) {
    if (firstAid === "historical" || clock.turn.main || !w.h.freeHand)
      return false;
    const plans = [];
    for (const k of p.filter(eligible)) {
      const adjacent = range(w, k) <= 5;
      // Never restart the diagonal clock after a partial approach for a
      // previous bonus action. Already-adjacent patients can still qualify.
      if (
        !adjacent &&
        (priorMoves ||
          firstAid === "nearby" ||
          range(w, k) > steps.left + (ruler === "alternating" ? 10 : 5))
      )
        continue;
      const leg = adjacent ? null : approach(w, k, steps.left, false, true);
      if (leg && reach(ruler, leg.point, k.pos) > 5) continue;
      plans.push({
        id: k.id,
        cost: leg?.feet ?? 0,
        dist: range(w, k),
        point: k.pos.slice(),
      });
    }
    if (!plans.length) return false;
    const actors = order.map((t) => t.id),
      opponents = targets().map((t) => t.id);
    const choices = priority({
      actors,
      who: w.id,
      opponents,
      patients: plans,
      policy: firstAid,
    });
    const [option] = choices;
    const from = w.pos.slice();
    const tag = {
      rd: round,
      at: clock.now,
      by: w.id,
      actors,
      opponents,
      from,
      plans,
      budget: steps.left,
      chosen: option?.id ?? null,
    };
    aidLog.push(tag);
    if (!option) return false;
    const v = p.find((t) => t.id === option.id);
    if (option.cost) {
      const leg = approach(w, v, steps.left);
      assert.equal(leg.feet, option.cost);
      steps.left -= leg.feet;
    }
    assert.ok(eligible(v) && range(w, v) <= 5 && !clock.turn.main);
    clock.turn.main = true;
    const mod = w.a.p.mod.Medicine;
    assert.ok(Number.isSafeInteger(mod));
    const roll = die(w, 20, "road-first-aid", v.id);
    const ok =
      earlyEnd({
        hp: v.a.hp,
        dead: v.a.dead,
        medicine: { paid: clock.turn.main, reached: true, total: roll + mod },
      }) === "first-aid";
    if (ok) {
      v.ko = 0;
      v.a.incapacitated = false;
      awaiting.set(v.id, tag);
    }
    tag.roll = roll;
    tag.mod = mod;
    tag.success = ok;
    tag.readyBeforeFoe = option.first;
    record(w, "combat-first-aid", [
      v.id,
      w.pos.slice(),
      v.pos.slice(),
      roll,
      mod,
      ok,
      v.a.hp,
      v.prone,
    ]);
    return true;
  }
  const physical = {
    Barbarian: ["Greataxe", 12, 0],
    Fighter: ["Shortsword", 6, 1],
    Monk: ["Spear", 8, 1],
    Ranger: ["Shortsword", 6, 1],
    Paladin: ["Longsword", 8, 0],
    Rogue: ["Shortsword", 6, 1],
    Ref: ["Dagger", 4, 1],
    Artificer: ["Dagger", 4, 1],
  };
  function strike(w, v, steps) {
    const choice =
      physical[w.cls] ?? (w.cls === "Druid" ? ["Quarterstaff", 6, 0] : null);
    assert.ok(choice, "no verified fallback " + w.cls);
    let [name, sides, idx] = choice;
    const a = w.a;
    const ranged =
      range(w, v) > 5 &&
      w.h.ammo > 0 &&
      targets().every((x) => range(w, x) > 5);
    if (ranged) {
      name = w.h.held("Longbow") ? "Longbow" : "Shortbow";
      sides = name === "Longbow" ? 8 : 6;
      idx = 1;
    } else if (range(w, v) > 5) steps.left -= approach(w, v, steps.left).feet;
    if (!ranged && range(w, v) > 5) {
      record(w, "hold", v.id);
      return;
    }
    assert.ok(w.h.held(name), "weapon not owned " + name);
    const rogue = !!(
      w.cls === "Rogue" && allies().some((x) => x !== w && range(v, x) <= 5)
    );
    if (ranged) {
      assert.ok(w.h.ammo > 0);
      --w.h.ammo;
    }
    const roll = attack(
      w,
      v,
      a.p.stat[idx] + a.p.pb + Number(ranged && w.cls === "Fighter") * 2,
      name,
    );
    if (roll)
      trim(
        v,
        w,
        rng(w, name + "-harm", v.id).sum(roll, sides) +
          a.p.stat[idx] +
          Number(a.rageOn) * 2 +
          (rogue ? rng(w, "sneak", v.id).sum(roll, 6) : 0),
        name,
        !ranged,
      );
    if (w.cls === "Monk" && a.bonus && targets().length) {
      const b = nearest(w, targets(), "bonus-strike");
      if (range(w, b) > 5) return;
      a.bonus = false;
      clock.turn.bonus = true;
      const hit = attack(w, b, a.p.stat[1] + a.p.pb, "Unarmed Strike");
      if (hit)
        trim(
          b,
          w,
          rng(w, "unarmed-damage", b.id).sum(hit, 6) + a.p.stat[1],
          "Unarmed Strike",
          true,
        );
    }
  }
  function cast(w, v) {
    const a = w.a;
    const crowded = targets().some((b) => range(w, b) <= 5);
    if (
      !a.slotTurn &&
      (targets().length >= 2 || p.some((b) => b.ko)) &&
      u.act(w, "Magic Missile", v.id)
    ) {
      trim(v, w, 3 + rng(w, "Magic Missile", v.id).sum(3, 4), "Magic Missile");
      return true;
    }
    let name = {
      Cleric: "Sacred Flame",
      Bard: "Vicious Mockery",
      Wizard: "Ray of Frost",
      Sorcerer: range(w, v) <= 5 ? "Shocking Grasp" : "Sorcerous Burst",
      Warlock: "Eldritch Blast",
      Druid: "Produce Flame",
      Artificer: "Acid Splash",
    }[w.cls];
    if (
      name &&
      range(w, v) >
        (name === "Eldritch Blast" || name === "Sorcerous Burst" ? 120 : 60)
    ) {
      record(w, "out-of-reach", v.id);
      return true;
    }
    if (!name || (name === "Produce Flame" && !w.flame && !w.a.bonus))
      return false;
    if (name === "Acid Splash") {
      const area = corners({
        source: w,
        foes: targets(),
        protectedActors: prisoner ? [...p, prisoner] : p,
        grid: ruler,
        unit: 5,
        initial: v.id,
      });
      if (!area || !u.act(w, name, area.targets[0])) return false;
      const shared = die(w, 6, name, "pool");
      record(w, "area", [area, shared]);
      for (const key of area.targets) {
        const b = foes.find((z) => z.id === key);
        const save = die(b, 20, "acid-save", w.id) + 2;
        record(w, "save", [name, b.id, save, a.p.dc]);
        if (save < a.p.dc) trim(b, w, shared, name);
      }
      return true;
    }
    if (!w.flame || name !== "Produce Flame")
      assert.ok(u.act(w, name, v.id), w.id + " cannot cast " + name);
    if (name === "Produce Flame") {
      w.flame = true;
      clock.turn.main = true;
    }
    if (name === "Sacred Flame" || name === "Vicious Mockery") {
      const psychic = name === "Vicious Mockery";
      const save = die(v, 20, name + "-save", w.id) + (psychic ? -1 : 2);
      record(w, "save", [name, v.id, save, a.p.dc]);
      if (save < a.p.dc) {
        if (psychic) v.mocked = true;
        trim(v, w, die(w, psychic ? 6 : 8, name, v.id), name);
      }
    } else {
      const hit = attack(
        w,
        v,
        a.p.prime + a.p.pb,
        name,
        crowded && name !== "Shocking Grasp" ? -1 : 0,
      );
      if (hit) {
        let n = 0,
          added = 0;
        for (let k = 0; k < hit; k++) {
          let face;
          do {
            face = die(
              w,
              name === "Eldritch Blast" ? 10 : 8,
              name + "-harm",
              v.id,
            );
            n += face;
          } while (
            name === "Sorcerous Burst" &&
            face === 8 &&
            added++ < a.p.prime
          );
        }
        if (name === "Ray of Frost") v.slowed.add(w.id);
        trim(v, w, n, name);
      }
    }
    return true;
  }
  function hero(w) {
    u.next(w);
    const a = w.a;
    const steps = { left: a.p.speed };
    if (w.prone) {
      w.prone = false;
      steps.left -= Math.floor(a.p.speed / 2);
    }
    const startPosition = w.pos;
    if (help(w, steps)) return;
    if (firstAidTurn(w, steps, w.pos !== startPosition)) return;
    if (a.rages > 0 && a.bonus && !a.rageOn && w.cls === "Barbarian") {
      a.rages--;
      a.bonus = false;
      a.rageOn = true;
      record(w, "Rage", a.rages);
    }
    if (w.cls === "Fighter" && a.bonus && a.hp * 2 <= a.p.hp) {
      const q = w.m.martial
        .enumerate()
        .find((x) => x.resource === "Second Wind");
      if (q) {
        const dieNow = day.r.die;
        const stream = rng(w, "Second Wind", w.id);
        day.r.die = function (n) {
          day.r.die = dieNow;
          return stream.die(n);
        };
        try {
          record(w, "Second Wind", w.m.martial.commit(q));
        } finally {
          day.r.die = dieNow;
        }
      }
    }
    if (!a.temp && a.bonus && u.act(w, "Armor of Agathys", w.id))
      w.agathys = true;
    if (w.cls === "Bard" && a.bonus && a.inspire > 0) {
      const recipients = allies().filter(
        (z) => z !== w && !z.inspiration && range(w, z) <= 60,
      );
      const v = nearest(w, recipients, "inspire");
      if (v) {
        w.a.inspire--;
        w.a.bonus = false;
        v.inspiration = true;
        record(w, "inspire", [v.id, w.a.inspire]);
      }
    }
    if (
      round === 1 &&
      w.cls === "Cleric" &&
      targets().length >= 3 &&
      !a.slotTurn &&
      allies().filter((x) => !allyBlessed(x)).length >= 3
    ) {
      const buff = allies()
        .filter((x) => !allyBlessed(x) && range(w, x) <= 30)
        .sort((x, y) => Number(!physical[x.cls]) - Number(!physical[y.cls]))
        .slice(0, 3);
      if (
        buff.length === 3 &&
        buff.filter((x) => !!physical[x.cls]).length >= 2 &&
        u.act(
          w,
          "Bless",
          buff.map((x) => x.id),
        )
      ) {
        for (const b of buff) b.bless = w;
        return;
      }
    }
    const v = nearest(w, targets(), "aim");
    if (!cast(w, v)) strike(w, v, steps);
  }
  const enemyDice = die(foes[0], 20, "initiative");
  for (const w of order) {
    w.init = plain(w)
      ? Math.min(die(w, 20, "initiative"), die(w, 20, "initiative")) +
        w.a.p.stat[1]
      : enemyDice + 2;
    record(w, "initiative", w.init);
  }
  order.sort((a, b) => b.init - a.init);
  let result = null;
  for (round = 1; round <= 32 && !result; ++round) {
    for (const [k, w] of order.entries()) {
      clock.now =
        arrival + 6 * (round - 1) + Math.floor((6 * k) / order.length);
      if (plain(w)) {
        w.shield = false;
        for (const b of foes) b.slowed.delete(w.id);
      }
      if (plain(w) && awaiting.has(w.id)) {
        const slot = awaiting.get(w.id);
        slot.next = [round, clock.now, alive(w), w.a.hp];
        awaiting.delete(w.id);
      }
      if (!alive(w)) continue;
      if (!plain(w)) {
        enemy(w);
        w.mocked = false;
      } else hero(w);
      clock.turn = null;
      if (!allies().length || !targets().length) {
        result = allies().length ? "road-clear" : "robbed";
        break;
      }
    }
  }
  assert.ok(result);
  const state = {
    result,
    seed,
    slot: u.slot,
    role,
    edition,
    ruler,
    index,
    picks: u.picks,
    arrival,
    now: clock.now,
    before,
    after: snapshot(p),
    foes: foes.map((x) => [
      x.id,
      x.hp,
      x.out || (x.hp > 0 ? "standing" : "dead"),
      x.eta ?? x.wake ?? null,
      x.pos,
    ]),
    tape,
    bills: u.receipts,
    rolls: receipt(),
    ...(firstAid === "historical" ? {} : { firstAid, aidLog }),
  };
  return { u, state };
}
export function play(index, role, ruler, edition) {
  const { result, rolls } = during(rosterSeed(index), "road", () =>
    frame(index, role, ruler, edition),
  );
  result.state.ties = rolls;
  return result;
}
import { roster } from "./company.mjs";
const rosterSeed = (i) => roster.companions[i][0];

export function guardSpell(u, v, hitInitially, high) {
  const clock = u.clock;
  if (
    hitInitially &&
    high !== 20 &&
    v.a.react &&
    v.a.prepared.has("Shield") &&
    !v.shield &&
    !v.a.rageOn
  ) {
    const a = v.a;
    const grant = v.m.sourceInventory.find(
      (g) =>
        g.resource === "Shield" &&
        g.families?.includes("slot") &&
        g.printRef?.sourceId === data.spells.Shield.rule,
    );
    const bill = a.can("Shield", 1, {
      offTurn: true,
      adventureFamily: "slot",
    });
    const rule = data.spells.Shield;
    if (grant && bill && v.h.freeHand) {
      assert.equal(rule.time[0].unit, "reaction");
      assert.ok(rule.time[0].condition.includes("hit by an attack roll"));
      assert.deepEqual(bill, ["slot", 1]);
      assert.ok(a.slots[0] > 0);
      const before = a.slots.slice();
      assert.deepEqual(JSON.parse(grant.grantId).slice(0, 2), [
        v.id,
        v.m.selection,
      ]);
      assert.equal(!!rule.components.m, false);
      assert.ok(a.pay("Shield", bill));
      assert.equal(a.slots[0], before[0] - 1);
      v.shield = true;
      a.react = false;
      u.receipts.push([
        clock.now,
        v.id,
        v.id,
        "Shield",
        "slot",
        1,
        before,
        a.slots.slice(),
        grant.grantId,
        "reaction",
      ]);
    }
  }
}
