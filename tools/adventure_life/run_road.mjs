// Only independent starts are divided among workers. A resume must have the same code and edition.
import { root, roster, edition } from "./company.mjs";
import { play, firstAid } from "./road.mjs";
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, renameSync, existsSync } from "node:fs";
import { gzipSync, gunzipSync } from "node:zlib";
import { createHash } from "node:crypto";
const out = process.argv[2],
  start = +process.argv[3],
  stop = +process.argv[4];
const proof = createHash("sha256").update(edition);
proof.update(firstAid);
for (const src of ["road", "company", "run_road", "acid", "road_medicine"])
  proof.update(readFileSync(new URL("./" + src + ".mjs", import.meta.url)));
const version = proof.digest("hex");
const departures = JSON.parse(readFileSync(root + "/departure.json"));
function verify(x, index, role, ruler, versionId) {
  assert.deepEqual(
    [x.seed, x.slot, x.index, x.role, x.ruler, x.edition],
    [
      roster.companions[index][0],
      roster.companions[index][1],
      index,
      role,
      ruler,
      versionId,
    ],
  );
  const before = departures[index * 2 + Number(role === "Ref")];
  assert.deepEqual(
    x.before.map(([id, hp, t, k, slots, hd], i) => [
      x.picks[i],
      id,
      hp,
      hd,
      slots[0] ?? 0,
    ]),
    before[3].map(([tag, id, ac, hp, hd, slot]) => [tag, id, hp, hd, slot]),
  );
  assert.equal(x.before.length, 4);
  const bank = x.before.map((r) => r[4].slice());
  const payments = x.bills.filter(([t]) => t >= x.arrival);
  const spent = new Set();
  assert.deepEqual(x.bills.slice(0, before[4].length), before[4]);
  for (const [
    t,
    actor,
    target,
    name,
    route,
    rank,
    prior,
    after,
    grant,
    channel,
  ] of payments) {
    assert.equal(JSON.parse(grant)[0], actor);
    assert.ok(target);
    const key = [t, actor, channel].join(":");
    // Both reaction and action channels are keyed by actor and elapsed step.
    const i = x.after.findIndex((z) => z[0] === actor);
    assert.deepEqual(prior, bank[i]);
    if (route === "slot") {
      assert.equal(rank, 1);
      assert.ok(bank[i][0] > 0);
      bank[i][0]--;
    } else assert.ok(route === "cantrip" && rank === null);
    assert.deepEqual(bank[i], after);
    assert.ok(!spent.has(key), "twice on same action channel");
    spent.add(key);
  }
  assert.deepEqual(
    x.after.map((t) => t[4]),
    bank,
  );
  assert.ok(x.rolls.length >= 9);
  assert.equal(x.result === "road-clear", !x.after.every((x) => x[3]));
  assert.ok(
    x.foes.every(([, hp, how]) =>
      hp === 0
        ? how === "dead"
        : hp > 0 && ["standing", "unconscious", "escaped"].includes(how),
    ),
  );
  assert.equal(
    x.result === "robbed",
    x.foes.some((f) => f[2] === "standing"),
  );
  assert.ok(x.foes.filter((v) => v[2] === "unconscious").length <= 1);
  assert.ok(x.after.every((r) => r[1] > 0 && r[5] === 1));
}
for (let index = start; index < stop; index++) {
  const file = out + "/" + index + ".gz";
  const rows = [];
  const prior = existsSync(file)
    ? JSON.parse(gunzipSync(readFileSync(file)))
    : null;
  if (prior) assert.equal(prior.version, version);
  for (const book of ["XMM", "MM"])
    for (const ruler of ["square", "alternating"])
      for (const role of ["Cleric", "Ref"]) {
        try {
          const x = prior
            ? prior.rows[rows.length]
            : play(index, role, ruler, book).state;
          verify(x, index, role, ruler, book);
          rows.push(x);
        } catch (e) {
          console.error(index, book, ruler, role);
          throw e;
        }
      }
  if (!prior) {
    const buf = gzipSync(JSON.stringify({ version, edition, rows }), {
      level: 3,
    });
    writeFileSync(file + ".part", buf);
    assert.deepEqual(
      JSON.parse(gunzipSync(readFileSync(file + ".part"))),
      JSON.parse(JSON.stringify({ version, edition, rows })),
    );
    renameSync(file + ".part", file);
  }
  if (index % 20 === 0) console.log(index, rows.length, version);
}
