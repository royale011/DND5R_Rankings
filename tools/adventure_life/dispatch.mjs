import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { gunzipSync, gzipSync } from "node:zlib";
import { readFileSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";
import { link, root, edition, data } from "./company.mjs";
import { continueAt } from "./crossing.mjs";
const project = (k) =>
  import(
    pathToFileURL(resolve(process.env.W, "strength/adventure", k + ".mjs"))
  );
const { shop, weigh, LOAD, H } = await link("wagon_rules");
const { AdventureSession } = await project("session");
const { evaluateObjectives } = await project("objectives");
const { reviewGoal } = await project("review_goals");
const contract = reviewGoal("1A", 1).monitor;
const sourceRef = contract.chapterRef;
const sum = (b) => createHash("sha256").update(b).digest("hex");
const value = (obj) => JSON.stringify(obj);
const named = (k) => ({ id: k, sourceRef });
const a = "junction",
  b = "cart-road",
  c = "village";
const cart = "supply-wagon",
  shopkeeper = "barthen",
  oxen = ["ox-a", "ox-b"];
const goods = [cart, ...oxen];
export function delivery(
  u,
  obs,
  proposal,
  { accept = true, whole = true, receiver = c, recovered = null } = {},
) {
  assert.ok(obs.won);
  if (recovered) {
    assert.ok(["pursue", "regroup"].includes(proposal.mode));
    assert.equal(recovered.at, u.clock.now - recovered.origin);
    assert.equal(recovered.where, "junction");
    assert.ok(
      recovered.walked + 4 * H <= 8 * H &&
        recovered.oxen === 2 &&
        recovered.tethered,
    );
    assert.ok(
      recovered.travellers.length > 0 &&
        new Set(recovered.travellers).size === recovered.travellers.length,
    );
    assert.deepEqual(
      u.persons.filter((w) => !w.a.dead).map((w) => w.id),
      recovered.travellers,
    );
  } else assert.ok(["deliver", "split"].includes(proposal.mode));
  const split = proposal.mode === "split";
  const crew = u.persons.filter((m) =>
    recovered
      ? recovered.travellers.includes(m.id)
      : !split || m.id === proposal.driver,
  );
  assert.equal(
    crew.length,
    recovered ? recovered.travellers.length : split ? 1 : 4,
  );
  if (recovered)
    assert.ok(crew.every((w) => w.a.hp > 0 && !w.a.incapacitated && !w.ko));
  const driver = crew[0];
  assert.ok(
    driver.a.hp && !driver.a.dead && !driver.ko && !driver.a.incapacitated,
  );
  const depart = recovered?.at ?? obs.end;
  if (!recovered) assert.ok(depart < H * 2);
  const carried = weigh(2000);
  assert.ok(carried.legal);
  const team = crew.map((w) => w.id);
  const moving = [...team, ...goods];
  const loads = moving.concat("provisions").map((id) => ({
    id,
    units: id === cart ? carried.wagon : id === "provisions" ? carried.lb : 0,
  }));
  const transfer = (from, to) => ({
    kind: "transfer",
    mode: "movement",
    from,
    to,
    edgeId: from + ">" + to,
    ids: moving,
    loads,
    capacity: carried.draft,
  });
  const enters = depart + 60,
    arrival = depart + 4 * H,
    intake = shop(arrival),
    finish = intake + LOAD;
  // After this end point the driver's return and any party still in the hills are pending.
  const deadline = finish + 1;
  const pos = (id, zone = a) => ({ id, kind: "passenger", zone });
  const actors = u.party.actors.map((m) => ({
    id: m.id,
    identity: m.identity,
    zone: recovered && !team.includes(m.id) ? "outside" : a,
    io: m.io,
  }));
  const entities = [
    ...goods.map((k) => pos(k)),
    pos(shopkeeper, receiver),
    { id: "provisions", kind: "item", holder: cart },
  ];
  const roadReady = () =>
    moving.every((k) => s.position(k).at === a) &&
    s.position("provisions").holder === cart;
  const wholeAt = (place) =>
    s.position("provisions").at === place &&
    s.position("provisions").holder === cart &&
    moving.every((k) => s.position(k).at === place);
  let s,
    signatures = 0;
  const healthy = () =>
    !driver.a.dead && driver.a.hp > 0 && !driver.a.incapacitated;
  const stages = [
    [
      "drive",
      enters,
      () => {
        assert.ok(roadReady() && healthy());
        return [transfer(a, b)];
      },
    ],
    [
      "arrival",
      arrival,
      () => {
        assert.ok(wholeAt(b) && healthy());
        return [transfer(b, c)];
      },
    ],
    [
      "intake",
      intake,
      () => {
        assert.ok(wholeAt(c) && shop(intake) === intake);
        return [];
      },
    ],
    [
      "accept",
      finish,
      () => {
        const condition = {
          kind: "observed",
          subject: cart,
          field: "cargo",
          value: whole ? "intact" : "missing",
        };
        if (
          !accept ||
          s.position(shopkeeper).at !== c ||
          !whole ||
          !wholeAt(c) ||
          !healthy()
        )
          return [condition];
        assert.equal(signatures++, 0);
        return [
          condition,
          ...goods.map((entityId) => ({
            kind: "custody",
            entityId,
            fromHolder: null,
            toHolder: shopkeeper,
            at: c,
          })),
        ];
      },
    ],
  ];
  const adapters = stages.map(([id, when, fn]) => ({
    id,
    sourceRef,
    edition,
    observes: ["cargo"],
    testRefs: ["tests/adventure-objectives.test.mjs"],
    propose: () => [],
    world(ctx) {
      assert.equal(ctx.now, when);
      return { ok: true, effects: fn() };
    },
  }));
  s = new AdventureSession({
    actors,
    entities,
    zones: (recovered ? [a, b, c, "outside"] : [a, b, c]).map(named),
    adapters,
    edges: [
      [a, b],
      [b, c],
    ].map(([from, to]) => ({ from, to, ...named(from + ">" + to) })),
    verification: { sourceRef, times: {}, groups: {} },
    sourceSnapshot: u.party.sourceSnapshot,
    deadline: { at: deadline, sourceRef },
    knowledgeView: () => [],
    geometry: { sense: () => [] },
  });
  for (const [adapterId, at] of stages)
    s.schedule({ adapterId, at, sourceRef });
  s.advanceTo(deadline);
  const verdict = evaluateObjectives(s, contract, {
    missing: [
      {
        part: "guide",
        sourceRef,
        reason: "only the freight journey is being observed",
      },
    ],
  });
  assert.deepEqual(verdict.executionFaults, []);
  const part = verdict.parts.find((x) => x.id === "cargo");
  assert.equal(verdict.value, null);
  assert.equal(verdict.ranking_eligible, false);
  assert.equal(part.value, !!signatures);
  assert.equal(s.position(cart).holder === shopkeeper, !!signatures);
  assert.equal(s.position("provisions").holder, cart);
  for (const w of u.persons)
    assert.equal(
      s.position(w.id).at,
      team.includes(w.id) ? c : recovered ? "outside" : a,
    );
  return {
    signatures,
    driver: driver.id,
    team,
    depart,
    enters,
    arrival,
    intake,
    finish,
    confirmed: part.value,
    witness: part.witness,
    stamp: sum(value(s.audit())),
    site: s.position(cart),
    goods: s.position("provisions"),
  };
}
const rootDir = resolve(root, "..");
const read = (dir, i) =>
  JSON.parse(gunzipSync(readFileSync(resolve(rootDir, dir, i + ".gz"))));
export function batch(i, negative = false) {
  const open = read("road-2", i).rows,
    second = read("crossing-2", i);
  const choices = JSON.parse(
    readFileSync(resolve(rootDir, "crossing-2-plans", i + ".json")),
  );
  return choices.map((q, n) => {
    const x = open[n];
    assert.deepEqual(
      [q.index, q.grid, q.book, q.role],
      [x.index, x.ruler, x.edition, x.role],
    );
    if (!["deliver", "split"].includes(q.mode)) return { q, actual: null };
    const { u, after } = continueAt(x);
    assert.equal(value(after), value(second[n]));
    const actual = delivery(u, after, q);
    assert.ok(actual.confirmed);
    if (negative)
      for (const m of [{ whole: false }, { receiver: a }, { accept: false }])
        assert.equal(delivery(u, after, q, m).confirmed, false);
    return { q, actual };
  });
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [out, start, end] = process.argv.slice(2);
  for (let i = +start; i < +end; i++) {
    const checked = batch(i, i === 0 || i === 286);
    writeFileSync(resolve(out, i + ".gz"), gzipSync(value(checked)), {
      flag: "wx",
    });
  }
}
