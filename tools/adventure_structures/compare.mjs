import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { strict as assert } from "node:assert";
const raw = readFileSync(process.argv[2]),
  proof = process.argv[3],
  size = raw.length / 16;
const bytes = Array.from({ length: 16 }, (_, i) =>
  raw.subarray(i * size, (i + 1) * size),
);
const ref = Buffer.from(bytes[0]);
const results = { sha: [], match: [] };
for (let trial = 0; trial < 6; ++trial) {
  const start = performance.now();
  for (const a of bytes)
    assert.equal(createHash("sha256").update(a).digest("hex"), proof);
  const t = performance.now();
  for (const a of bytes) assert(a.equals(ref));
  const end = performance.now();
  if (trial) {
    results.sha.push(t - start);
    results.match.push(end - t);
  }
}
console.log(JSON.stringify(results));
