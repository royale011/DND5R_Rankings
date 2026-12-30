// Continuation of the verified H2 opening. No new actors, positions or initiative.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { gunzipSync, gzipSync } from "node:zlib";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { root, data, link } from "./company.mjs";
import { board, partyArrival } from "./approach.mjs";
import { opening } from "./contact.mjs";
import { exchange } from "./post_turns.mjs";
const { during } = await link("field_picker");
const mode = process.env.LIFE_FORK;
assert.ok(["ranged", "close"].includes(mode));
const read = (d, i) =>
  JSON.parse(gunzipSync(readFileSync(resolve(d, i + ".gz"))));
const stamp = (o) =>
  createHash("sha256").update(JSON.stringify(o)).digest("hex");
const here = resolve(root, "..");
const proof = JSON.parse(
  readFileSync(resolve(process.env.WATCH_WORK, "expiry.json")),
);
const prior = resolve(process.env.WATCH_WORK, "expiry", mode);
assert.equal(
  JSON.parse(readFileSync(resolve(prior, "complete.json"))).signature,
  proof.methods[mode],
);
export function series(i, continuation = null, investigate = null) {
  const [x, c, ship, trail, eyes] = [
    "road-2",
    "crossing-2",
    "intake-2",
    "to-entrance-3",
    "scouting-2",
  ].map((d) => read(resolve(here, d), i));
  const arrivals = read(prior, i);
  return x.rows.map((r, n) => {
    const source = arrivals[n];
    const key = [i, n, r.seed, r.role, r.ruler, r.edition, stamp(source)];
    try {
      const { u, track, view } = partyArrival(i, n, r, trail[n], c[n], ship[n]);
      assert.equal(stamp(view), stamp(eyes[n]));
      let captured = null;
      const revisit = during(r.seed, "H2", () =>
        opening(u, r, view, (state) => {
          captured = state;
        }),
      );
      assert.equal(stamp(revisit), stamp(source));
      if (!captured) {
        const result = { key, stop: source.result.stop };
        return continuation
          ? continuation(
              u,
              r,
              track,
              view,
              source.result,
              result,
              c[n],
              ship[n],
            )
          : result;
      }
      assert.ok(
        track.at >= 6000 && u.clock.now === r.arrival + source.result.at,
      );
      const driver = track.driver
        ? u.persons.find((w) => w.id === track.driver)
        : null;
      const ledger = () =>
        driver && [
          driver.id,
          driver.a.hp,
          driver.a.slots.slice(),
          driver.h.ammo,
          driver.a.lay,
          driver.a.hd,
        ];
      const initial = ledger();
      assert.ok(!driver || !captured.group.includes(driver));
      const result = during(r.seed, "H2", () =>
        exchange(u, r, view, captured, source.result, investigate),
      );
      assert.deepEqual(ledger(), initial);
      const episode = { key, ...result.result, peers: result.rolls };
      return continuation
        ? continuation(u, r, track, view, source.result, episode, c[n], ship[n])
        : episode;
    } catch (e) {
      console.error("episode", key, e.stack);
      throw e;
    } finally {
      board.reset();
    }
  });
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dest, lo, hi] = process.argv.slice(2);
  for (let i = +lo; i < +hi; i++) {
    const rows = series(i);
    writeFileSync(
      resolve(dest, i + ".gz"),
      gzipSync(JSON.stringify(rows), { level: 1 }),
      { flag: "wx" },
    );
    if (i % 10 === 0)
      console.log(
        i,
        rows.map((x) => x.stop),
      );
  }
}
