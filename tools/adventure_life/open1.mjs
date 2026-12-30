import assert from "node:assert/strict";
import { company, roster, data, root } from "./company.mjs";
import { writeFileSync } from "node:fs";
const seen = new Set(),
  records = [];
for (const [j] of roster.companions.entries())
  for (const role of ["Cleric", "Ref"]) {
    const u = company(j, role);
    u.leave();
    assert.equal(
      u.receipts.length,
      Number(u.persons.some((w) => w.cls === "Wizard")),
    );
    const known = u.persons.map((w) => {
      const a = w.a;
      const spells = Object.keys(data.spells).filter((n) => u.offer(w, n));
      if (a.prepared.has("Healing Word"))
        assert.ok(spells.includes("Healing Word"));
      if (a.prepared.has("Bless")) assert.ok(spells.includes("Bless"));
      if (!seen.has(u.picks[w.i]))
        console.log(w.cls, w.h.ac, a.slots[0], spells);
      seen.add(u.picks[w.i]);
      return [u.picks[w.i], w.id, w.h.ac, a.hp, a.hd, a.slots[0] ?? 0, spells];
    });
    records.push([j, role, u.slot, known, u.receipts]);
  }
assert.equal(seen.size, 17);
assert.equal(records.length, 1144);
writeFileSync(root + "/departure.json", JSON.stringify(records));
