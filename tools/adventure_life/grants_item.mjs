// Transaction test. Include exactly one personally held XPHB Amulet.
import { pricedSymbol, data } from "./company.mjs";
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";
import { resolve } from "node:path";
const root = process.env.LC;
const am = JSON.parse(readFileSync(resolve(root, "amended.json")));
const base = resolve(root, "amended", am.amended);
const load = (n) =>
  import(pathToFileURL(resolve(base, "adventure", n + ".mjs")));
const { openParty } = await load("party_source");
const { createInformationState, createInformationResolver } =
  await load("information");
const { Dice } = await load("native");
const inventory = (id) => ({
  read: () => ({ revision: 0, focus: true }),
  allows: (_, x) =>
    x.materials.every(
      (m) =>
        pricedSymbol(
          id,
          {
            owner: id,
            cp: data.symbol.cp,
            print: data.symbol.hash,
            inHand: true,
          },
          m,
        ) ||
        (m.focusOrPouchAllowed && !m.minCp && !m.consumed),
    ),
});
const members = am.history.map(([pick], i) => ({
  id: "case" + i,
  pick,
  lastLongRestFinished: null,
  inventory: inventory("case" + i),
  ...(+pick.split(":")[1] === 20 && {
    interventionHistory: {
      remainingLongRests: 0,
      evidence: "fresh opening only",
    },
  }),
}));
const party = openParty({
  members,
  clock: () => 0,
  dice: new Dice(3620410007),
  createInformationState,
  bindInformation: (state) =>
    createInformationResolver({ state, adapters: { now: () => 0 } }),
});
assert.equal(party.attestSources().rankEligible, false);
const rows = [];
for (const [i, a] of party.actors.entries()) {
  const [pick, issuer, norm, permanent, total, extra, hasNova] = am.history[i];
  const g = a.access();
  assert.equal(a.selection, issuer);
  assert.equal(g.ordinaryPrepared.length, norm);
  assert.equal(g.alwaysPrepared.length, permanent);
  assert.equal(g.prepared.length, total);
  assert.equal(a.actor.prepared.has("Holy Nova"), hasNova);
  assert.deepEqual([...a.actor.prepared].sort(), [...g.prepared].sort());
  const before = a.io.snapshot(),
    offers = [];
  for (const s of a.sourceInventory) {
    if (
      !s.grantId ||
      !s.families.includes("slot") ||
      (!g.prepared.includes(s.resource) && s.resource !== "Holy Nova")
    )
      continue;
    const request = {
      claim: { grantId: s.grantId, spell: s.resource, route: "slot" },
    };
    const ranks = a.io.enumerate(request, before).map((r) => r.cost.rank);
    if (!g.prepared.includes(s.resource)) assert.equal(ranks.length, 0);
    if (s.resource === "Holy Nova") assert.equal(ranks.length > 0, hasNova);
    if (s.basis === "evocation-adept-always") {
      assert.ok(g.alwaysPrepared.includes(s.resource));
      if (s.resource === "Chromatic Orb") assert.equal(ranks.length, 0);
      else assert.ok(ranks.length > 0, s.resource + " " + pick);
    }
    offers.push([s.resource, s.basis, ranks]);
  }
  assert.deepEqual(before, a.io.snapshot());
  const selected =
    offers.find(([n, b, r]) => n === "Bless" && r.length) ??
    offers.find(([n, b, r]) => r.length && b === "evocation-adept-always") ??
    offers.find(([n, b, r]) => n === "Holy Nova" && r.length) ??
    offers.find(([n, b, r]) => n === "Cure Wounds" && r.length);
  let audit = null;
  if (a.actor.prepared.has("Bless")) assert.equal(selected?.[0], "Bless");
  if (selected) {
    const [name, basis, ranks] = selected;
    const grant = a.sourceInventory.find(
      (x) => x.basis === basis && x.resource === name,
    );
    const claim = {
      claim: {
        grantId: grant.grantId,
        spell: name,
        route: "slot",
        rank: ranks[0],
      },
    };
    const [value] = a.io.enumerate(claim, before);
    assert.ok(value);
    const token = { ...value, expectedVersion: before.version };
    assert.equal(a.io.commit(claim, token), true);
    const after = a.io.snapshot();
    assert.deepEqual(
      after.state.slots,
      before.state.slots.map((v, j) => v - Number(j === ranks[0] - 1)),
    );
    assert.equal(a.io.commit(claim, token), false);
    assert.deepEqual(a.io.snapshot(), after);
    audit = [name, basis, ranks[0], before.state.slots, after.state.slots];
  }
  rows.push([pick, issuer, offers, audit]);
}
console.log(
  rows.length,
  rows.filter((x) => x[3]).length,
  rows.reduce((m, r) => m + r[2].length, 0),
);
writeFileSync(
  resolve(root, "symbol-quotes.json"),
  JSON.stringify({ edition: am.amended, rankEligible: false, rows }),
  { flag: "wx" },
);
