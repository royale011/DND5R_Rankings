// Resupply only when all four were defeated on the original road.
// A change in money, load or custody can first affect actions in town.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync, gunzipSync } from "node:zlib";
import { link } from "./company.mjs";
import { continueAt as junction } from "./crossing.mjs";
import { returningBand } from "./town_load.mjs";
import { journey } from "./trail.mjs";
import { board, scoutAt } from "./approach.mjs";
import { opening } from "./contact.mjs";
import { exchange } from "./post_turns.mjs";
import { kennelClock, packScene, clockSeat } from "./pack_scene.mjs";
import { resumeRoute } from "./pack_resume.mjs";
import { travel } from "./reenter.mjs";
import { resume } from "./meet_at_fork.mjs";
import { continueAt } from "./west_arrival.mjs";
import { play } from "./western_crossing.mjs";
import { chain } from "./road_to_village.mjs";
import { stamp } from "./den_entry.mjs";
const { during } = await link("field_picker");
const [directory, indices] = process.argv.slice(2);
const conf = JSON.parse(readFileSync(resolve(directory, "sites.json")));
const packet = (folder, j) =>
  JSON.parse(
    gunzipSync(readFileSync(resolve(process.env.LC, folder, j + ".gz"))),
  );
const defend = {
  rule: "defend",
  kennelClock,
  packScene,
  clockSeat,
  march: true,
};
function portion(fight, ref) {
  const { key, peers, earlier, ...ending } = fight;
  assert.deepEqual(
    JSON.parse(
      JSON.stringify({
        key,
        ...earlier,
        peers: peers.slice(0, ref.peers.length),
      }),
    ),
    JSON.parse(JSON.stringify(ref)),
  );
  return { key, eligible: false, rule: "defend", ...ending, peers };
}
function appoint(r, c, v, i, policy, prior = null) {
  const j = r.index;
  assert.ok(r.result === "robbed" && v.q.mode === "robbed" && !v.actual);
  const { u, after } = junction(r);
  assert.deepEqual(after, c);
  const t = journey(u, r, after, v, policy.policy === "empty" ? null : policy);
  const band = returningBand(r);
  assert.ok(band.back <= r.arrival + t.at);
  const look = scoutAt(u, r, t);
  let seat = null;
  const first = during(r.seed, "H2", () =>
    opening(u, r, look, (q) => {
      seat = q;
    }),
  );
  const key = [j, i, r.seed, r.role, r.ruler, r.edition, stamp(first)];
  let post;
  if (!seat) post = { key, stop: first.result.stop };
  else {
    const next = during(r.seed, "H2", () =>
      exchange(
        u,
        r,
        look,
        seat,
        first.result,
        prior?.post.stop === "wolf-released" ? defend : null,
      ),
    );
    post = { key, ...next.result, peers: next.rolls };
  }
  const start = structuredClone(post);
  if (prior) {
    assert.equal(
      stamp([prior.trail, prior.scout, prior.contact]),
      stamp([t, look, first]),
    );
    if (prior.post.stop === "wolf-released") {
      const result = portion(post, prior.post);
      const wave = post.reinforcements;
      result.meeting = result.beyond = null;
      if (
        !["tending", "post-held"].includes(post.stop) ||
        wave.joined.length === wave.diverted.length
      ) {
        result.meeting = resume(
          u,
          r,
          t,
          look,
          first.result,
          post,
          c,
          v,
          start,
          true,
        );
        result.beyond = resumeRoute(conf.field, result.meeting, [
          u,
          r,
          t,
          look,
          first.result,
          post,
        ]);
      }
      return { visit: 1, result };
    }
    assert.equal(stamp(prior.post), stamp(post));
  }
  const meeting = resume(u, r, t, look, first.result, post, c, v, start, true);
  if (prior) {
    assert.equal(stamp(meeting), stamp(prior.meeting));
    const z = travel(
      meeting,
      meeting,
      u,
      r,
      t,
      look,
      first.result,
      post,
      defend,
    );
    const ref = prior.outcome.west.retried;
    for (const key of [
      "view",
      "contact",
      "watch",
      "arrived",
      "depart",
      "seed",
      "arrive",
      "armor",
    ])
      assert.equal(stamp(z[key]), stamp(ref[key]));
    return { visit: 2, result: portion(z.next, ref.next) };
  }
  const initial = { key, from: stamp(start), attempt: meeting.status };
  const remainder = { key, receipt: false, mode: policy.policy };
  let state;
  const west = continueAt(
    j,
    { [i]: meeting },
    { [i]: initial },
    { [i]: remainder },
    (party, record, pass, seed) =>
      play(party, record, pass, seed, conf.field, (x) => {
        state = x;
      }),
    meeting,
    u,
    r,
    t,
    look,
    first.result,
    post,
    "after-robbery",
  );
  const outcome = chain(j, i, west, r, state, conf.field);
  assert.ok(!meeting.priorReceipt && !meeting.wagon && !outcome.home?.cargo);
  return {
    eligible: false,
    key,
    mode: policy.policy,
    band,
    trail: t,
    scout: look,
    contact: first,
    post: start,
    meeting,
    initial,
    remainder,
    outcome,
  };
}
for (const [j, slots] of JSON.parse(indices)) {
  const input = packet("road-2", j).rows,
    cost = packet("crossing-2", j),
    prior = packet("intake-2", j);
  const records = [];
  for (const i of slots) {
    for (const choice of conf.rules) {
      try {
        const a = [
          input[i],
          cost[i],
          prior[i],
          i,
          { ...choice, goods: conf.goods },
        ];
        const v = appoint(...a);
        if (
          v.post.stop === "wolf-released" ||
          v.outcome.west.retried?.stop === "wolf-released"
        ) {
          board.reset();
          v.wolves = appoint(...a, v);
        }
        records.push(v);
      } catch (error) {
        console.error(j, i, choice.policy, error);
        throw error;
      } finally {
        board.reset();
      }
    }
  }
  writeFileSync(
    resolve(directory, j + ".gz"),
    gzipSync(JSON.stringify(records), { level: 1 }),
    { flag: "wx" },
  );
}
