import assert from "node:assert/strict";
import { company, roster, root } from "./company.mjs";
import { writeFileSync } from "node:fs";
const j = roster.companions.findIndex(
  (x) =>
    x[2].some((k) => k?.startsWith("Cleric:")) &&
    x[2].some((k) => k?.startsWith("Paladin:")),
);
assert.ok(j >= 0);
const p = company(j, "Cleric");
const people = p.persons.filter((w) => w.h.symbol);
assert.equal(people.length, 3);
const records = [];
for (const [i, w] of people.entries()) {
  const other = people[(i + 1) % 3];
  const value = w.h.symbol;
  const copies = p.persons.map((x) => x.a.slots.slice());
  p.next(w);
  assert.ok(p.offer(w, "Bless"));
  for (const invalid of [
    null,
    { ...value, cp: 499 },
    { ...value, owner: other.id },
    { ...value, inHand: false },
    other.h.symbol,
    { ...value, print: "unverified" },
  ]) {
    w.h.symbol = invalid;
    w.h.revision++;
    assert.equal(p.offer(w, "Bless"), null);
    assert.deepEqual(
      p.persons.map((x) => x.a.slots),
      copies,
    );
  }
  w.h.symbol = value;
  w.h.revision++;
  const q = p.offer(w, "Bless");
  assert.ok(q);
  w.h.symbol = null;
  w.h.revision++;
  assert.equal(w.m.io.commit(q.request, q.token), false);
  w.h.symbol = value;
  w.h.revision++;
  assert.equal(w.m.io.commit(q.request, q.token), false);
  assert.ok(
    p.act(
      w,
      "Bless",
      people.map((r) => r.id),
    ),
  );
  assert.equal(w.a.slots[0], 1);
  assert.equal(w.a.con, "Bless");
  assert.equal(w.h.symbol, value);
  for (const x of p.persons)
    if (x !== w) assert.deepEqual(x.a.slots, copies[x.i]);
  records.push([w.id, w.cls, w.h.symbol.cp]);
  p.clock.now += 6;
}
writeFileSync(
  root + "/symbol.json",
  JSON.stringify({ j, records, receipts: p.receipts }),
);
console.log(j, records);
