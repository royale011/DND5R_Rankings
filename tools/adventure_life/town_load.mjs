// Strictly conditional market after a *loss*. No balance is a reward,
// and neither the stolen cargo nor a future ransom can pay for this basket.
import assert from "node:assert/strict";
import { data, link } from "./company.mjs";
const { shop, LOAD } = await link("wagon_rules");
export const cases = ["empty", "worn", "bulky", "small", "advance", "mixed"];
const retained = (w, name, grams, kind) => {
  if (kind === "strip") return false;
  if ([w.kit.armor, "Shield", "Traveler's Clothes", "Robe"].includes(name))
    return true;
  if (kind === "worn") return false;
  return (
    name.endsWith("'s Pack") ||
    ([
      "Greataxe",
      "Longbow",
      "Quarterstaff",
      "Longsword",
      "Spear",
      "Shortbow",
      "Quiver",
      "Arrows (20)",
    ].includes(name) &&
      grams >= 100)
  );
};
const inventory = (w) => [
  w.id,
  [...w.h.have],
  w.h.ammo,
  w.h.ac,
  w.h.symbol?.owner ?? null,
  w.h.inHand,
];
const unarmored = (w) =>
  10 +
  w.a.p.stat[1] +
  (w.cls === "Monk"
    ? w.a.p.stat[4]
    : w.cls === "Barbarian"
      ? w.a.p.stat[2]
      : 0);
export function loss(party, caseData) {
  const { policy } = caseData;
  assert.ok(cases.includes(policy));
  const result = {
    policy,
    credit: caseData.limit,
    theft: caseData.theft,
    emptyPurse: true,
    loan: 0,
    entries: [],
    vendors: [],
    supply: [],
    purchases: [],
  };
  for (const w of party) {
    const h = w.h;
    const before = inventory(w);
    assert.ok(!h.ammo || h.held("Arrows (20)"));
    let mass = 0;
    const previous = w.kit;
    const kept = [];
    const missing = [];
    for (const [name, n, weight] of previous.items) {
      assert.equal(h.have.get(name), n);
      if (retained(w, name, weight, caseData.theft)) {
        mass += weight;
        kept.push([name, n, weight]);
      } else {
        h.have.delete(name);
        missing.push([name, n, weight]);
      }
    }
    h.symbol = null;
    h.town = true;
    if (!h.held("Arrows (20)")) h.ammo = 0;
    if (!h.held("Tinker's Tools")) h.inHand = null;
    h.revision++;
    const armor =
      previous.armor && h.held(previous.armor) ? previous.armor : null;
    const shield = !!h.held("Shield");
    const normal = armor ? previous.baseAC : unarmored(w) + 2 * Number(shield);
    w.kit = { ...previous, baseAC: normal, armor, shield, load100: mass };
    h.ac = normal;
    result.entries.push({
      id: w.id,
      before,
      after: inventory(w),
      mass,
      kept,
      missing,
      lostCash: previous.coins,
    });
  }
  return result;
}
// A returned victor knows the outcome of the ambush, not a plan
// chosen later in town. Do not add a second watch or a free H6 unit.
export function returningBand(x) {
  assert.equal(x.result, "robbed");
  const crew = [],
    down = [],
    fallen = [];
  for (const [id, hp, status, eta] of x.foes) {
    if (status === "unconscious") {
      assert.equal(hp, 1);
      down.push([id, hp, eta]);
    } else if (!hp) {
      assert.equal(status, "dead");
      fallen.push(id);
    } else {
      assert.ok(
        ["dead", "standing"].includes(status) && hp > 0 && eta === null,
      );
      crew.push([id, hp]);
    }
  }
  assert.ok(crew.length > 0 && crew.length + down.length + fallen.length === 4);
  const left = x.now + 6,
    post = left + 6000;
  return {
    crew,
    down,
    fallen,
    left,
    post,
    by: crew[0][0],
    reported: post + 66,
    back: post + 126,
    news: "ambush-won",
  };
}
export function borrow(people, front, proof, cfg, at, tick) {
  // A shopping list grants no new actions. Create physical items only
  // at the right counter, after payment has been entered.
  const team = people.map((w) => {
    const have = new Map(w.h.have);
    return {
      id: w.id,
      a: w.a,
      kit: { ...w.kit },
      h: { have, held: (k) => have.has(k) },
    };
  });
  const lead = team.find((w) => w.id === front.id);
  assert.ok(lead);
  const { goods } = cfg;
  const start = at();
  let free = proof.credit;
  const buy = (w, needs) => {
    if (!w || !free) return false;
    const order = needs.map(([name, n]) => {
      const v = goods[name];
      assert.ok(v && v.cp > 0 && (v.shop !== "barthen" || v.cp <= 2500));
      return {
        name,
        count: n,
        by: w.id,
        cp: v.cp * n,
        mass: Math.round(v.lb * 100 * n),
        shop: v.shop,
      };
    });
    const paid = order.reduce((sum, t) => sum + t.cp, 0);
    const load = order.reduce((sum, t) => sum + t.mass, 0);
    if (paid > free || w.kit.load100 + load > w.kit.normal100) return false;
    free -= paid;
    for (const v of order) {
      assert.ok(!w.h.held(v.name));
      w.h.have.set(v.name, v.count);
      proof.purchases.push(v);
    }
    w.kit.load100 += load;
    return true;
  };
  const margin = (w) => w.kit.normal100 - w.kit.load100;
  const carriers = team
    .filter((w) => w !== lead)
    .sort((a, b) => b.a.p.stat[0] - a.a.p.stat[0] || margin(b) - margin(a));
  const cutting = (w) =>
    ["Sickle", "Scimitar", "Greataxe", "Longsword", "Handaxe"].some((name) =>
      w.h.held(name),
    );
  const own = (w, name) =>
    proof.entries
      .find((x) => x.id === w.id)
      .before[1].some((q) => q[0] === name);
  if (free) {
    if (!team.some(cutting)) buy(carriers[0], [["Sickle", 1]]);
    const stocked = team.some((w) =>
      ["Explorer's Pack", "Dungeoneer's Pack"].some((name) => w.h.held(name)),
    );
    if (!stocked) {
      const lamp = team
        .slice()
        .sort(
          (a, b) =>
            Number(a.h.held("Shield")) - Number(b.h.held("Shield")) ||
            margin(b) - margin(a),
        )[0];
      buy(lamp, [
        ["Tinderbox", 1],
        ["Torch", 10],
      ]);
    }
    // These are the party's own lost foci, not information about later checks.
    for (const w of team.filter(
      (w) => own(w, "Amulet") && w.a.prepared.has("Bless"),
    ))
      buy(w, [["Amulet", 1]]);
    for (const w of team) {
      if (cutting(w) || w.h.held("Spear") || w.h.held("Quarterstaff")) continue;
      buy(w, [["Quarterstaff", 1]]);
    }
    for (const w of team.filter((w) => own(w, "Amulet") && !w.h.held("Amulet")))
      buy(w, [["Amulet", 1]]);
    for (const w of team.filter((w) => own(w, "Shield") && !w.h.held("Shield")))
      buy(w, [["Shield", 1]]);
    for (const w of team.filter(
      (w) => own(w, "Shortbow") || own(w, "Longbow"),
    )) {
      if (w.h.held("Shortbow") || w.h.held("Longbow")) continue;
      if (
        buy(w, [
          ["Shortbow", 1],
          ["Quiver", 1],
          ["Arrows (20)", 1],
        ])
      )
        break;
    }
    for (const w of team.filter(
      (w) => !w.h.held("Dagger") && w.a.p.stat[1] > w.a.p.stat[0],
    ))
      buy(w, [["Dagger", 1]]);
  }
  for (const who of ["barthen", "linene"]) {
    const orders = proof.purchases.filter((t) => t.shop === who);
    if (!orders.length) continue;
    if (who === "linene") tick(300, "change-shop", who);
    tick(shop(at()) - at(), "wait-counter", who);
    const from = at();
    tick(LOAD, "issue-equipment", who);
    const cost = orders.reduce((a, v) => a + v.cp, 0);
    proof.vendors.push([who, from, at(), cost]);
    proof.loan += cost;
    assert.ok(proof.loan <= proof.credit);
    for (const v of orders) {
      const w = people.find((w) => w.id === v.by);
      assert.ok(!w.h.held(v.name) && w.kit.load100 + v.mass <= w.kit.normal100);
      w.h.have.set(v.name, v.count);
      w.h.revision++;
      w.kit.load100 += v.mass;
      v.received = at();
      if (v.name === "Amulet") {
        assert.equal(goods.Amulet.cp, data.symbol.cp);
        w.h.symbol = {
          owner: w.id,
          cp: data.symbol.cp,
          print: data.symbol.hash,
          inHand: true,
        };
      }
      if (v.name === "Arrows (20)") w.h.ammo = 20;
    }
    if (who === "linene") tick(300, "leave-vendor", who);
  }
  if (proof.purchases.some((v) => v.name === "Shield"))
    tick(
      6,
      "don-shield",
      proof.purchases.filter((v) => v.name === "Shield").map((t) => t.by),
    );
  for (const w of people) {
    const plan = team.find((v) => v.id === w.id);
    assert.deepEqual(w.h.have, plan.h.have);
    assert.equal(w.kit.load100, plan.kit.load100);
    if (w.h.held("Shield") && !w.kit.shield) {
      w.kit.baseAC += 2;
      w.kit.shield = true;
    }
    w.h.ac = w.kit.baseAC;
    if (w.h.armorUntil > at() + cfg.arrival)
      w.h.ac = Math.max(w.h.ac, 13 + w.a.p.stat[1]);
    proof.supply.push([
      inventory(w),
      w.kit.load100,
      w.kit.normal100,
      w.kit.baseAC,
    ]);
  }
  assert.equal(proof.loan, proof.credit - free);
  proof.start = start;
  proof.end = at();
  assert.ok(proof.loan >= 0 && proof.loan <= proof.credit);
}
