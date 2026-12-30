// The original patrol and those coming from H7/H8 are the same
// individuals on the next leg. The two kennel wolves at H7 are distinct.
import assert from "node:assert/strict";
import { continueAt } from "./west_arrival.mjs";
import { play } from "./western_crossing.mjs";
import { chain } from "./road_to_village.mjs";
import { stamp } from "./den_entry.mjs";
export function resumeRoute(conf, meeting, crew) {
  const [u, r, t, eye, opening, initial] = crew;
  const row = { eligible: false, proof: stamp(meeting), key: initial.key };
  const wave = initial.reinforcements;
  if (!["post-held", "tending"].includes(initial.stop))
    return { ...row, stop: "not-cleared" };
  if (initial.final.some((w) => w.dead)) return { ...row, stop: "short-party" };
  if (
    !["whole-reunion", "returned-cargo", "team-at-post"].includes(
      meeting.status,
    )
  )
    return { ...row, stop: "unavailable" };
  assert.ok(
    !wave.remaining.some((v) => v[1] > 0) &&
      !initial.guard.some((v) => v[1] > 0),
  );
  const cfg = structuredClone(conf);
  const missing = { pools: [], chief: [] };
  for (const [id, place] of wave.diverted) {
    if (place === "h7") {
      assert.ok(Object.hasOwn(cfg.bridge.ranks, id));
      missing.pools.push(id);
      delete cfg.bridge.ranks[id];
    } else {
      assert.ok(place === "h8" && id === "guard-a" && cfg.lair.ranks.panelA);
      missing.chief.push("panelA");
      delete cfg.lair.ranks.panelA;
    }
  }
  // Do not improvise a fresh flood operator if the posts are empty.
  if (!cfg.bridge.ranks.courier)
    return { ...row, stop: "no-pool-watch", missing };
  const i = initial.key[1],
    j = initial.key[0];
  const redirect = {
    key: meeting.key,
    from: stamp(initial),
    remaining: wave.remaining,
    clearedAt: initial.at,
  };
  const chosen = {
    key: meeting.key,
    same: true,
    from: stamp(redirect),
    missing,
  };
  let state;
  const playWest = (a, b, pass, seed) =>
    play(a, b, pass, seed, cfg, (ctx) => {
      state = ctx;
    });
  const first = continueAt(
    j,
    { [i]: meeting },
    { [i]: redirect },
    { [i]: chosen },
    playWest,
    meeting,
    ...crew,
    true,
  );
  const real = chain(j, i, first, r, state, cfg);
  return { ...row, redirect, chosen, missing, stop: "continued", result: real };
}
