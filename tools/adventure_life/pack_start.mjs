import assert from "node:assert/strict";
import { gzipSync, gunzipSync } from "node:zlib";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { series } from "./after_post.mjs";
import { resume } from "./meet_at_fork.mjs";
import { resumeRoute } from "./pack_resume.mjs";
import { kennelClock, packScene, clockSeat } from "./pack_scene.mjs";
const [directory, rule, indices] = process.argv.slice(2);
assert.ok(["defend", "calm", "food"].includes(rule));
const config = JSON.parse(readFileSync(resolve(directory, "..", "field.json")));
const prior = (j) =>
  JSON.parse(
    gunzipSync(
      readFileSync(
        resolve(
          process.env.WATCH_WORK,
          "travel",
          process.env.LIFE_FORK,
          j + ".gz",
        ),
      ),
    ),
  );
for (const j of JSON.parse(indices)) {
  const baseline = prior(j);
  const returns = new Map(),
    beyond = new Map();
  const march = process.env.PACK_ADVANCE === "on";
  const latest = series(
    j,
    (...args) => {
      const v = args[5];
      const i = v.key[1];
      if (!march || baseline[i].stop !== "wolf-released") return v;
      // Attach a possible handoff only after a real withdrawal or
      // a cleared post. No victory is inferred from a check on a wolf.
      const preserved = structuredClone(v);
      const alert = v.reinforcements;
      const incomplete = alert.diverted.length !== alert.joined.length;
      const front = v.stop === "tending" || v.stop === "post-held";
      if (!incomplete || !front) {
        const ticket = resume(...args, preserved);
        returns.set(i, ticket);
        beyond.set(i, resumeRoute(config, ticket, args.slice(0, 6)));
      }
      return preserved;
    },
    { rule, kennelClock, packScene, clockSeat, march },
  );
  const out = [];
  for (const [i, v] of latest.entries()) {
    const old = baseline[i];
    if (old.stop !== "wolf-released") {
      assert.deepEqual(JSON.parse(JSON.stringify(v)), old);
      continue;
    }
    const { key, peers, earlier, ...newPhase } = v;
    assert.deepEqual(
      JSON.parse(
        JSON.stringify({
          key,
          ...earlier,
          peers: peers.slice(0, old.peers.length),
        }),
      ),
      old,
    );
    out.push({
      key,
      eligible: false,
      rule,
      ...newPhase,
      peers,
      ...(march
        ? { meeting: returns.get(i) ?? null, beyond: beyond.get(i) ?? null }
        : {}),
    });
  }
  assert.ok(out.length);
  writeFileSync(resolve(directory, j + ".gz"), gzipSync(JSON.stringify(out)), {
    flag: "wx",
  });
}
