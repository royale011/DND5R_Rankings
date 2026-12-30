// A real lamp can be filled from someone else's supply. Neither wet
// tinder nor a bullseye cone is interchangeable with a working lamp.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const items = JSON.parse(
  readFileSync(resolve(process.env.W, "5etools-src/data/items.json")),
).item;
const packs = new Map(
  items
    .filter((k) => k.source === "XPHB" && k.name.endsWith("'s Pack"))
    .map((k) => [k.name, k.entries.join(" ")]),
);
const supply = [];
for (const [key, text] of packs) {
  const amount = Number(text.match(/(\d+) flasks of \{@item Oil\|/)?.[1]);
  if (amount && text.includes("{@item Tinderbox|")) supply.push([key, amount]);
}
assert.ok(supply.some((v) => v[0] === "Entertainer's Pack" && v[1] === 8));
export function share(p, wet, now) {
  for (const owner of p) {
    if (owner.a.dead || owner.a.hp <= 0) continue;
    const item = [...packs].find(
      ([k, raw]) => owner.h.held(k) && raw.includes("{@item Lamp|"),
    );
    if (!item) continue;
    for (const donor of p) {
      if (
        wet.has(donor.id) ||
        donor.a.dead ||
        donor.a.hp <= 0 ||
        owner.id === donor.id
      )
        continue;
      for (const [pack, n] of supply) {
        if (!donor.h.held(pack)) continue;
        donor.spentLight ??= new Map();
        const used = donor.spentLight.get("Oil") ?? 0;
        if (used >= n) continue;
        // Together in safety. Six seconds each to retrieve a lamp,
        // supply oil, then fill and light it using the donor's tinderbox.
        const steps = [
          [now(), owner.id, "prepare"],
          [now() + 6, donor.id, "fuel"],
          [now() + 12, donor.id, "kindle"],
        ];
        donor.spentLight.set("Oil", used + 1);
        donor.h.revision++;
        owner.h.revision++;
        const from = now() + 18;
        return {
          id: owner.id,
          carried: item[0],
          method: "Lamp",
          fuel: ["Oil", n - used, n - used - 1],
          from,
          until: from + 21600,
          bright: 15,
          dim: 45,
          help: { donor: donor.id, pack, n, steps },
        };
      }
    }
  }
  return null;
}
