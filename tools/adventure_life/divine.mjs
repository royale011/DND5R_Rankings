// Isolated eligibility checks. No target was actually saved in these payment tests.
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import assert from "node:assert/strict";
const root = process.env.LC,
  sub = process.env.LKEY;
const book = JSON.parse(readFileSync(resolve(root, "amended.json")));
const base = resolve(root, "amended", book.amended);
const load = (k) =>
  import(pathToFileURL(resolve(base, "adventure", k + ".mjs")));
const { openParty } = await load("party_source");
const { createInformationState, createInformationResolver } =
  await load("information");
const { Dice } = await load("native");
const data = JSON.parse(readFileSync(resolve(base, "packet.json")));
const source = Object.entries(data.selections).filter(
  ([k, x]) => x.level >= 19 && [sub, "Cleric"].includes(x.identity),
);
function party(picks, count) {
  const time = { now: 0 };
  const members = picks.map((pick, k) => ({
    id: "p" + k,
    pick,
    inventory: {
      read: () => ({ revision: 0, canSpeak: true, freeHand: true }),
      allows: (n, c) => c.materials.length === 0,
    },
    lastLongRestFinished: null,
    ...(count === null
      ? {}
      : {
          interventionHistory: {
            remainingLongRests: count,
            evidence: "controlled resource check at the chosen opening",
          },
        }),
  }));
  const options = {
    members,
    clock: () => time.now,
    dice: new Dice(3620410000),
    createInformationState,
    bindInformation: (state) =>
      createInformationResolver({ state, adapters: { now: () => time.now } }),
  };
  return { holder: openParty(options), time };
}
function find(m, route, spell) {
  const g = m.sourceInventory.find(
    (x) => x.resource === spell && x.families?.includes(route),
  );
  if (!g) return null;
  const r = { actorId: m.id, claim: { spell, route, grantId: g.grantId } };
  const v = m.io.snapshot();
  const [ans] = m.io.enumerate(r, v);
  if (!ans) return null;
  assert.equal(ans.cost.duration, 6);
  assert.equal(ans.cost.cast.components.materials.length, 0);
  return { r, token: { ...ans, expectedVersion: v.version } };
}
const perform = (m, choice) => {
  const before = m.io.snapshot().state;
  assert.ok(m.io.commit(choice.r, choice.token));
  const after = m.io.snapshot().state;
  assert.deepEqual(after.slots, before.slots);
  assert.equal(after.di, false);
  assert.ok(!m.io.commit(choice.r, choice.token));
  assert.equal(find(m, "intervention", "Revivify"), null);
  assert.equal(find(m, "grand", "Heal"), null);
  return after.diLongRests;
};
const fail = source.find(([, v]) => v.level === 20)[0];
assert.throws(() => party([fail], null), /intervention history/);
const rows = [];
for (const delay of [0, 1, 4]) {
  const group = source.filter(([, x]) => delay <= 1 || x.level === 20);
  const { holder, time } = party(
    group.map((z) => z[0]),
    delay,
  );
  const waiting = new Map();
  for (const [i, [k, v]] of group.entries()) {
    const m = holder.actors[i],
      a = m.actor;
    const rev = find(m, "intervention", "Revivify"),
      heal = find(m, "grand", "Heal");
    assert.equal(!!rev, delay === 0);
    assert.equal(!!heal, v.level >= 20 && !delay);
    assert.equal(a.greater, v.level >= 20);
    assert.equal(m.io.snapshot().state.diLongRests, delay);
    const consume = heal || rev;
    const left = consume ? perform(m, consume) : delay;
    if (heal) assert.ok(left >= 2 && left <= 8);
    if (rev && !heal) assert.equal(left, 1);
    waiting.set(m.id, left);
    rows.push([
      k,
      v.profile.readyDI,
      v.profile.greater,
      v.familyWeight,
      delay,
      !!rev,
      !!heal,
      left,
    ]);
  }
  time.now += 6;
  for (const m of holder.actors) holder.rests.begin(m.id, "short");
  time.now += 3600;
  for (const m of holder.actors) {
    const h = holder.rests.finish(m.id);
    assert.equal(holder.rests.apply(h.recovery).status, "applied");
    assert.equal(m.io.snapshot().state.diLongRests, waiting.get(m.id));
  }
  for (let n = 1; n <= Math.max(...waiting.values()); n++) {
    if (n > 1) time.now += 16 * 3600;
    for (const m of holder.actors) holder.rests.begin(m.id, "long");
    time.now += 8 * 3600;
    for (const m of holder.actors) {
      const h = holder.rests.finish(m.id);
      assert.equal(holder.rests.apply(h.recovery).status, "applied");
      const remaining = Math.max(0, waiting.get(m.id) - n);
      assert.equal(m.io.snapshot().state.diLongRests, remaining);
      assert.equal(!!find(m, "intervention", "Revivify"), remaining === 0);
      assert.equal(
        !!find(m, "grand", "Heal"),
        remaining === 0 && m.actor.p.level === 20,
      );
    }
  }
}
writeFileSync(
  resolve(root, "divine.json"),
  JSON.stringify({ edition: book.amended, rows, rankEligible: false }),
);
console.log(source.length, rows.length);
