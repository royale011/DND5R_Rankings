// Build actual selected actors for a rotation. No simulated results are awarded.
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
const dir = process.env.LC;
const read = (file) => JSON.parse(readFileSync(file));
const life = process.env.LKEY;
const level = Number(process.argv[2]);
const src = read(resolve(dir, "bound.json"))[level - 1];
const base = resolve(dir, "bound", src.version);
const load = (n) =>
  import(pathToFileURL(resolve(base, "adventure", n + ".mjs")));
const plan = read(resolve(base, "adventure/lineup.json"));
const { openParty } = await load("party_source");
const { createInformationState, createInformationResolver } =
  await load("information");
const { Dice } = await load("native");
const packet = read(resolve(base, "packet.json"));
const picks = packet.selections;
const inventory = () => ({
  read: () => ({ revision: 0, freeHand: true, canSpeak: true }),
  allows: (_, x) => !x.materials.length,
});
const str = (x) => JSON.stringify(x);
const sha = (x) => createHash("sha256").update(str(x)).digest("hex");
const ref = plan.picks.Ref[0][0];
const sheet = (k) => (k === ref ? packet.control : picks[k]);
const witness = [],
  unseen = new Set([...Object.keys(picks), ref]);
const liveTeams = [];
for (const [j, [seed, slot, friends]] of plan.companions.entries()) {
  assert.equal(friends[slot], null);
  for (const [who, rows] of Object.entries(plan.picks))
    for (const [pick, h, weight, source] of rows) {
      const keys = friends.slice();
      keys[slot] = pick;
      assert.equal(sheet(pick).sourceId, source);
      const trio = keys
        .filter((k, i) => i !== slot)
        .map((k) => sheet(k).identity);
      assert.equal(new Set(trio).size, 3);
      for (const k of keys) assert.equal(sheet(k).level, level);
      const key = [seed, slot, keys];
      liveTeams.push([j, who, h, weight, sha(key)]);
      if (
        !keys.some((k) => unseen.has(k)) &&
        !(j === 0 || j === 286 || (level === 1 && trio.includes("Cleric")))
      )
        continue;
      for (const k of keys) unseen.delete(k);
      const members = keys.map((k, i) => {
        const sel = sheet(k);
        const history =
          sel.profile.cls === "Cleric" && level >= 20
            ? {
                interventionHistory: {
                  remainingLongRests: 0,
                  evidence: "fresh independent opening",
                },
              }
            : {};
        const pact = sel.warlockCunning
          ? {
              cunningHistory: {
                usedSinceLastLongRest: false,
                sourceRef: sel.sourceId,
              },
            }
          : {};
        return {
          id: "seat" + i,
          pick: k,
          lastLongRestFinished: null,
          inventory: inventory(),
          ...history,
          ...pact,
        };
      });
      const party = openParty({
        members,
        clock: () => 0,
        dice: new Dice(seed),
        createInformationState,
        bindInformation: (state) =>
          createInformationResolver({ state, adapters: { now: () => 0 } }),
      });
      assert.equal(party.attestSources().rankEligible, false);
      const hand = [];
      for (const [i, m] of party.actors.entries()) {
        const a = m.actor,
          k = keys[i],
          s = sheet(k),
          q = s.profile;
        assert.equal(m.id, "seat" + i);
        assert.equal(m.identity, s.identity);
        assert.equal(m.selection, s.sourceId);
        assert.equal(a.p.adventureActorId, m.id);
        assert.equal(a.hp, q.hp);
        assert.equal(a.hd, q.hitDieCount);
        assert.equal(a.p.hitDieFaces, q.hitDieFaces);
        assert.deepEqual(a.slots, q.slots);
        const prepared = m.access().prepared;
        if (k === ref) {
          assert.equal(m.sourceInventory.length, 0);
          assert.equal(a.p.cls, "Ref");
          assert.equal(a.hd, level);
          assert.equal(a.p.hitDieFaces, 8);
        }
        if (q.cls === "Cleric")
          assert.deepEqual([...prepared].sort(), [...q.known].sort());
        for (const g of m.sourceInventory)
          if (g.grantId) {
            const [actor, auth] = JSON.parse(g.grantId);
            assert.equal(actor, m.id);
            assert.equal(auth, s.sourceId);
          }
        hand.push([
          k,
          m.id,
          m.selection,
          a.p.cls,
          a.hp,
          a.hd,
          a.p.hitDieFaces,
          a.slots,
          sha(prepared),
        ]);
      }
      const actors = party.actors.filter((m) => m.actor.p.cls === "Cleric");
      if (actors.length === 2) {
        const [a, b] = actors;
        const grant = a.sourceInventory.find(
          (x) => x.resource === "Healing Word" && x.families?.includes("slot"),
        );
        assert.ok(grant);
        const get = (x, id) =>
          x.io.enumerate(
            {
              actorId: x.id,
              claim: { grantId: id, spell: "Healing Word", route: "slot" },
            },
            x.io.snapshot(),
          );
        const wrong = get(b, grant.grantId);
        assert.equal(wrong.length, 0);
        if (a.actor.prepared.has("Healing Word"))
          assert.ok(get(a, grant.grantId).length > 0);
        const before = b.io.snapshot();
        assert.notEqual(a.actor, b.actor);
        assert.notEqual(a.actor.slots, b.actor.slots);
        assert.deepEqual(before, b.io.snapshot());
      }
      witness.push([j, who, slot, hand]);
    }
}
const out = {
  level,
  version: src.version,
  witnesses: witness.length,
  unseen: [...unseen],
  joined: liveTeams.length,
  input: sha(liveTeams),
  witness,
};
writeFileSync(resolve(dir, "seated", level + ".json"), str(out));
console.log(level, liveTeams.length, witness.length, unseen.size);
