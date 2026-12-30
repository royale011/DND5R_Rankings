// Movement to the entrance. A driver may not lend actions or gear from the village.
// No information earned on a later leg is fed back to the fork.
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { readFileSync, writeFileSync } from "node:fs";
import { gzipSync, gunzipSync } from "node:zlib";
import assert from "node:assert/strict";
import { link, root } from "./company.mjs";
import { continueAt } from "./crossing.mjs";
import { delivery } from "./dispatch.mjs";
import { loss, borrow } from "./town_load.mjs";
const { face } = await link("outpost_gate");
const { receipt, labelled } = await link("well_dice");
const objects = JSON.parse(
  readFileSync(resolve(process.env.W, "5etools-src/data/items-base.json")),
).baseitem;
const slashing = new Map(
  objects
    .filter((e) => e.source === "XPHB" && e.dmgType === "S")
    .map((v) => [v.name, v]),
);
assert.equal(slashing.get("Sickle").value, 100);
assert.equal(slashing.get("Sickle").weight, 2);
assert.equal(slashing.get("Scimitar").weight, 3);
const sharp = (w) =>
  ["Scimitar", "Sickle", "Handaxe", "Greataxe", "Longsword"].some(
    (n) => w.h.held(n) && slashing.has(n),
  );
const { camp, shop, H, LOAD } = await link("wagon_rules");

const read = (dir, i) =>
  JSON.parse(gunzipSync(readFileSync(resolve(root, "..", dir, i + ".gz"))));
function ledger(w) {
  const a = w.a;
  return {
    id: w.id,
    cls: a.p.cls,
    life: [a.hp, a.p.hp, a.hd, !!a.dead],
    slots: [...a.slots],
    armor: w.h.ac,
    prepared: [...a.prepared],
    arrows: w.h.ammo,
    active: a.con,
    temp: a.temp,
    hands: w.h.inHand,
    symbol: w.h.symbol?.owner ?? null,
    stock: [a.wind, a.rages, a.lay, a.inspire],
  };
}
export function journey(u, x, obs, prior, market = null) {
  const { persons, clock, day, seed } = u;
  const { q, actual } = prior;
  const at = () => clock.now - x.arrival;
  const legs = [],
    memo = [],
    bills = u.receipts.length,
    roll = receipt().length;
  assert.equal(at(), obs.end);
  const robbed = q.mode === "robbed",
    goingBack = robbed || q.mode === "deliver",
    staying = q.mode === "regroup";
  const split = q.mode === "split",
    driver = split ? persons.find((w) => w.id === q.driver) : null;
  const crew = persons.filter((w) => w !== driver);
  assert.equal(crew.length, split ? 3 : 4);
  // The cart's audited future is private. Only the completed first minute is
  // visible to those at the fork. Recording the shipment never pays for a PC.
  if (actual) assert.deepEqual(delivery(u, obs, q), actual);
  const driverState = driver && ledger(driver);
  const lead = crew
    .slice()
    .sort((w, v) => v.a.p.mod.Perception - w.a.p.mod.Perception)[0];
  const v = obs.rested ?? obs.pre;
  const helper = !robbed && !goingBack && !staying && v.volunteer;
  const known = !robbed && !!v.location;
  let mileage = 4 * H,
    place = "junction",
    budget = 0;
  const tick = (seconds, what, payload) => {
    assert.ok(Number.isSafeInteger(seconds) && seconds >= 0);
    clock.now += seconds;
    memo.push([at(), what, payload]);
  };
  const move = (to, t) => {
    assert.ok(crew.every((w) => !w.ko && w.a.hp > 0 && !w.a.dead));
    mileage += t;
    assert.ok(mileage <= 8 * H, "unplanned forced march");
    legs.push([place, to, at(), at() + t, crew.map((w) => w.id), mileage]);
    clock.now += t;
    place = to;
  };
  const out = {
    mode: q.mode,
    driver: q.driver,
    crew: crew.map((w) => w.id),
    helper,
    known,
    legs,
    memo,
    before: crew.map(ledger),
    start: at(),
    guardReport: x.foes.find((f) => f[2] === "escaped")?.[3] ?? null,
  };
  function finish(where) {
    if (driver) assert.deepEqual(ledger(driver), driverState);
    const cost = u.receipts.slice(bills);
    for (const bill of cost) assert.ok(crew.some((w) => w.id === bill[1]));
    Object.assign(out, {
      at: at(),
      stop: where,
      place,
      after: crew.map(ledger),
      mileage,
      lootCp: budget,
      cost,
      rolls: receipt().slice(roll),
    });
    return out;
  }
  function sleep() {
    const h = u.party.rests;
    assert.equal(crew.length, 4);
    const start = camp(at(), -4 * H);
    tick(start - at(), "wait-until-rest", place);
    const ammo = crew.map((w) => w.h.ammo);
    clock.turn = null;
    for (const w of crew) {
      w.a.rageOn = false;
      w.a.con = "";
      h.begin(w.id, "long");
    }
    for (let n = 0; n < 4; n++) {
      const watch = place === "village" ? null : crew[n].id;
      if (watch) h.activity(watch, "light");
      tick(2 * H, "rest", watch);
      if (watch) h.activity(watch, "sleep");
    }
    for (const w of crew) {
      const t = h.finish(w.id);
      assert.equal(t.status, "finished");
      const paid = h.apply(t.recovery);
      assert.equal(paid.status, "applied");
      assert.ok(paid.event.completed && paid.event.kind === "long-rest");
      assert.equal(w.a.hd, 1);
      assert.equal(w.a.hp, w.a.p.hp);
      w.flame = false;
      w.inspiration = null;
      w.shield = false;
      w.agathys = false;
      w.h.armorUntil = 0;
      if (!robbed || market) w.h.ac = w.kit.baseAC;
      else if (w.cls === "Wizard") w.h.ac = 10 + w.a.p.stat[1];
    }
    assert.deepEqual(
      ammo,
      crew.map((w) => w.h.ammo),
    );
    mileage = 0;
    if (!robbed)
      for (const w of crew)
        if (w.a.prepared.has("Mage Armor") && !w.kit.armor) {
          u.next(w);
          assert.ok(w.h.held("Spellbook") && u.act(w, "Mage Armor", w.id));
          w.h.ac = 13 + w.a.p.stat[1];
          w.h.armorUntil = clock.now + 28800;
          tick(6, "reapply armor", w.id);
        }
    clock.turn = null;
  }
  if (split) {
    tick(60, "watched departure", q.driver);
    assert.equal(at(), actual.enters);
  }
  if (robbed) {
    assert.equal(obs.immobile.length, 4);
    if (market) {
      out.town = loss(crew, market);
      for (const w of crew) {
        w.prone = false;
        if (w.h.armorUntil > clock.now)
          w.h.ac = Math.max(w.h.ac, 13 + w.a.p.stat[1]);
      }
    } else
      for (const w of crew) {
        w.h.symbol = null;
        w.h.have.clear();
        w.h.revision++;
        w.h.ammo = 0;
        w.h.inHand = null;
        w.h.ac =
          10 +
          w.a.p.stat[1] +
          (w.cls === "Monk"
            ? w.a.p.stat[4]
            : w.cls === "Barbarian"
              ? w.a.p.stat[2]
              : 0);
        if (w.h.armorUntil > clock.now)
          w.h.ac = Math.max(w.h.ac, 13 + w.a.p.stat[1]);
        w.prone = false;
      }
    tick(
      3,
      "stand",
      crew.map((w) => w.id),
    );
  }
  if (goingBack) {
    move("village", 4 * H);
    if (!robbed) {
      assert.ok(actual && actual.confirmed && actual.arrival === at());
      tick(actual.finish - at(), "acceptance", actual.witness);
      budget = 4000;
      tick(60, "ask merchant", null);
      const buyers = crew.filter(
        (w) => w.h.held("Quiver") && w.h.held("Arrows (20)") && w.h.ammo < 20,
      );
      if (buyers.length) {
        tick(shop(at()) - at(), "store", null);
        for (const w of buyers) {
          const before = w.h.ammo;
          assert.ok(budget >= 100);
          budget -= 100;
          w.h.ammo = 20;
          w.h.revision++;
          memo.push([at(), "purchase", [w.id, before, 20, before, 100]]);
        }
        tick(LOAD, "stock-paid", buyers.length);
      }
      // Buy an ordinary cutting implement for the team before seeing the trail.
      // No previous evidence of a trap and no access to future check outcomes.
      if (!crew.some(sharp)) {
        const carrier = crew
          .filter((w) => w !== lead && w.kit.load100 + 200 <= w.kit.normal100)
          .sort((a, b) => b.a.p.stat[0] - a.a.p.stat[0])[0];
        if (carrier && budget >= 100) {
          tick(300, "to-linene", carrier.id);
          tick(shop(at()) - at(), "counter", null);
          budget -= 100;
          carrier.h.have.set("Sickle", 1);
          carrier.h.revision++;
          tick(LOAD, "Sickle", [carrier.id, 100, 200]);
          tick(300, "leave-shop", null);
        }
      }
    } else {
      // Lower inventory condition only. Do not issue a cash reward for lost goods.
      tick(shop(at()) - at(), "store", null);
      tick(60, "news", null);
      if (market)
        borrow(
          crew,
          lead,
          out.town,
          { ...market, arrival: x.arrival },
          at,
          tick,
        );
    }
    sleep();
    move("junction", 4 * H);
  } else if (staying) sleep();
  if (!goingBack && !split) tick(120, "tether", "original two oxen");
  const road = (n, ...parts) => face(seed, n, "1A-road", ...parts);

  out.lead = lead.id;
  // Inspect available tools before revealing either trap. A party can use
  // an abandoned scimitar only if its owner was killed and the blade was collected.
  let edged = null;
  const carriers = crew.filter((w) => w !== lead);
  for (const w of carriers) {
    for (const [weapon, sides, stat] of [
      ["Scimitar", 6, 1],
      ["Sickle", 4, 0],
      ["Handaxe", 6, 0],
      ["Greataxe", 12, 0],
      ["Longsword", 8, 0],
    ]) {
      if (w.h.held(weapon) && slashing.has(weapon)) {
        const g = {
          who: w.id,
          weapon,
          sides,
          mod: w.a.p.stat[stat],
          own: true,
        };
        if (!edged || g.mod > edged.mod) edged = g;
      }
    }
  }
  // If the only cutting tool is on the lead, transfer it on the road.
  if (!edged && sharp(lead)) {
    const item = [
      "Sickle",
      "Handaxe",
      "Scimitar",
      "Longsword",
      "Greataxe",
    ].find((n) => lead.h.held(n));
    const stat = slashing.get(item);
    const another = carriers.find(
      (w) => w.kit.load100 + 100 * stat.weight <= w.kit.normal100,
    );
    if (another) {
      lead.h.have.set(item, lead.h.have.get(item) - 1);
      lead.h.revision++;
      another.h.have.set(item, 1);
      another.h.revision++;
      tick(6, "transfer", [item, lead.id, another.id]);
      edged = {
        who: another.id,
        weapon: item,
        sides: {
          Handaxe: 6,
          Scimitar: 6,
          Sickle: 4,
          Greataxe: 12,
          Longsword: 8,
        }[item],
        mod: another.a.p.stat[item === "Scimitar" ? 1 : 0],
        own: false,
        borrowed: true,
      };
    }
  }
  if (!edged && !goingBack && !robbed) {
    const dead = x.foes.find((v) => v[1] === 0);
    const cutter = carriers
      .filter((w) => w.kit.load100 + 300 <= w.kit.normal100)
      .sort((w, v) => v.a.p.stat[1] - w.a.p.stat[1])[0];
    if (dead && cutter) {
      // Clear road, conservative round trip to a known dropped item, not an extra combat weapon.
      const reach = Math.max(
        ...dead[4].map((n, i) => Math.abs(cutter.pos[i] - n)),
      );
      const distance = reach;
      const seconds = 6 * (1 + 2 * Math.ceil(distance / cutter.a.p.speed));
      tick(seconds, "collect-field-tool", [dead[0], cutter.id, 300]);
      edged = {
        who: cutter.id,
        weapon: "Scimitar",
        sides: 6,
        mod: cutter.a.p.stat[1],
        own: false,
      };
    }
  }
  out.blade = edged;
  function investigate(z) {
    const check = { id: lead.id };
    if (helper) {
      check.result = "guided";
      tick(6, z, check);
      return check.result;
    }
    check.perception = lead.a.p.mod.Perception;
    check.roll = road(20, z, "notice");
    if (check.roll + check.perception >= 15) check.result = "seen";
    else {
      check.save = road(20, z, "save");
      check.dex = lead.a.p.save[1];
      check.result =
        check.dex + check.save >= 10
          ? "saved"
          : z === "snare"
            ? "caught"
            : "fall";
    }
    tick(6, z, check);
    return check.result;
  }
  move("snare", 600);
  if (investigate("snare") === "caught") {
    if (!edged) return finish("cord-not-certified");
    // Two companions keep tension while the cutter works. The escort is not a porter.
    const assistants = crew.filter((w) => w !== lead && w.id !== edged.who);
    const lower = assistants.length >= 2;
    // The height, the injury, and who is still on the path are all known
    // before anyone cuts. Restrained is not Incapacitated. Keep the spell
    // if someone else could still pick the lead up on the ground.
    if (
      !lower &&
      lead.a.hp <= 6 &&
      !crew.some(
        (q) =>
          q !== lead &&
          q.a.hp &&
          (q.a.lay > 0 ||
            u.offer(q, "Healing Word") ||
            u.offer(q, "Cure Wounds")),
      )
    ) {
      u.next(lead);
      for (const name of ["Cure Wounds", "Healing Word"]) {
        const slots = lead.a.slots.slice(),
          before = lead.a.hp;
        if (!u.act(lead, name, lead.id)) continue;
        const n = name === "Cure Wounds" ? 8 : 4;
        const dice = [0, 1].map((i) =>
          road(n, "snare", "prevent", lead.id, name, i),
        );
        const payment = u.receipts.at(-1);
        const raw = dice[0] + dice[1] + lead.a.p.prime;
        lead.a.hp = Math.min(lead.a.p.hp, before + raw);
        tick(6, "before-cut", [
          lead.id,
          name,
          before,
          slots,
          dice,
          lead.a.p.prime,
          raw,
          lead.a.hp,
          lead.a.slots.slice(),
          payment[8],
        ]);
        break;
      }
      clock.turn = null;
    }
    let freed = false;
    for (let i = 1; i <= 10 && !freed; i++) {
      const d = road(20, "snare", "slash", i);
      const w = crew.find((w) => w.id === edged.who);
      const prof =
        edged.own ||
        ["Sickle", "Handaxe"].includes(edged.weapon) ||
        ["Paladin", "Fighter", "Barbarian", "Ranger"].includes(w.cls);
      const hit =
        d === 20 || (d !== 1 && d + edged.mod + 2 * Number(prof) >= 11);
      const amount = hit
        ? edged.mod +
          road(edged.sides, "snare", "cut", i) +
          (d === 20 ? road(edged.sides, "snare", "crit", i) : 0)
        : 0;
      tick(6, "slice", [edged.who, i, d, edged.mod, prof, amount]);
      freed = amount >= 1;
    }
    if (!freed) return finish("cord-still-taut");
    if (lower)
      tick(
        12,
        "lower safely",
        assistants.map((w) => w.id),
      );
    else {
      const damage = road(6, "snare", "drop"),
        a = lead.a,
        was = a.hp;
      a.hit(damage, day.rd[lead.i]);
      tick(0, "land", [lead.id, was, damage, a.hp]);
      if (!a.hp && !rescue("snare")) return finish("after-drop");
      tick(3, "stand", lead.id);
    }
  }
  function rescue(site) {
    const a = lead.a;
    if (a.dead) return false;
    const range = site === "pit" ? 25 : 5;
    for (const w of crew) {
      if (w === lead || w.a.hp <= 0) continue;
      u.next(w);
      for (const [name, size] of [
        ["Healing Word", 4],
        ["Cure Wounds", 8],
      ]) {
        if (name === "Cure Wounds" && range > w.a.p.speed) continue;
        if (!u.act(w, name, lead.id)) continue;
        const n =
          labelled(day.rd[w.i], site, 0, w.id, name, lead.id).sum(2, size) +
          w.a.p.prime;
        a.hp = Math.min(a.p.hp, n);
        a.stable = false;
        a.failures = 0;
        a.successes = 0;
        tick(6, "aid", [w.id, name, lead.id, n, a.hp]);
        if (range > 5 && name === "Cure Wounds") tick(6, "climb-helper", w.id);
        return true;
      }
      if (w.a.lay > 0 && range <= w.a.p.speed && w.a.bonus) {
        const pay = Math.min(5, w.a.lay);
        w.a.bonus = false;
        w.a.lay -= pay;
        a.hp = pay;
        a.stable = false;
        a.failures = 0;
        a.successes = 0;
        tick(6, "aid", [w.id, "Lay on Hands", lead.id, pay, a.hp]);
        if (range > 5) tick(6, "climb-helper", w.id);
        return true;
      }
    }
    return false;
  }
  move("pit", 600);
  if (investigate("pit") === "fall") {
    const a = lead.a,
      amount = road(6, "pit", "damage"),
      before = a.hp;
    assert.ok(!a.con);
    a.hit(amount, day.rd[lead.i]);
    tick(0, "fall", [lead.id, before, amount, a.hp, !!a.dead]);
    if (a.dead) return finish("pit-death");
    if (!a.hp && !rescue("pit")) return finish("needs-pit-care");
    tick(6 * Math.ceil(0.5 + 20 / a.p.speed), "climb", lead.id);
  }
  move("threshold", 4800);
  if (edged?.borrowed) {
    const from = crew.find((w) => w.id === edged.who);
    from.h.have.delete(edged.weapon);
    from.h.revision++;
    lead.h.have.set(edged.weapon, (lead.h.have.get(edged.weapon) ?? 0) + 1);
    lead.h.revision++;
    tick(6, "restore-equipment", [edged.weapon, edged.who, lead.id]);
  }
  if (edged && !edged.own && !edged.borrowed)
    tick(6, "leave-field-tool", edged.who);
  return finish("mouth");
}
export function advance(i) {
  const open = read("road-2", i).rows,
    cross = read("crossing-2", i),
    ships = read("intake-2", i);
  return open.map((x, j) => {
    try {
      const { u, after } = continueAt(x);
      assert.equal(JSON.stringify(after), JSON.stringify(cross[j]));
      return journey(u, x, after, ships[j]);
    } catch (e) {
      console.error(i, j, x.role, x.ruler, x.edition);
      throw e;
    }
  });
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [out, start, end] = process.argv.slice(2);
  for (let i = +start; i < +end; i++) {
    const checked = advance(i);
    writeFileSync(resolve(out, i + ".gz"), gzipSync(JSON.stringify(checked)), {
      flag: "wx",
    });
  }
}
