// Current JS engine. The trace contains state transitions, not precomputed decisions.
import { Worker, isMainThread, workerData } from "node:worker_threads";
import { readFileSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";
import { join, dirname } from "node:path";
import { pathToFileURL, fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
const dir = dirname(fileURLToPath(import.meta.url));
const actors = ["wizard", "cleric", "warlock", "rogue"];
const programs = JSON.parse(readFileSync(join(dir, "index.json")));
const P = new Map();
async function load(i) {
  if (!P.has(i)) {
    const f = (key) =>
      import(pathToFileURL(join(dir, programs[i][0], key + ".mjs")));
    P.set(i, {
      open: (await f("evacuation_column")).openColumn,
      drive: (await f("evacuation_column_policy")).driveColumn,
    });
  }
  return P.get(i);
}
const hash = (x) =>
  createHash("sha256").update(JSON.stringify(x)).digest("hex");
const fmt = (id) => "column-" + String(id).padStart(4, "0");
const list = (v) => (v?.length ? v.join(",") : "-");
const data = (p) =>
  p.actors.map(({ id, actor: a }) => [
    actors.indexOf(id),
    a.hp,
    a.p.hp,
    a.hd,
    a.p.mod.Persuasion,
    a.p.floor.Persuasion,
    Number(!!a.p.adv.Persuasion),
    a.exhaust,
    a.p.speed,
    ...a.slots,
  ]);
const opening = (p) =>
  Object.fromEntries(
    p.actors.map((m) => [
      m.id,
      [
        m.actor.hp,
        m.actor.p.hp,
        m.actor.hd,
        m.actor.slots.slice(),
        m.actor.di,
        !!m.actor.used.has("recovery"),
        m.id === "warlock" ? m.magicalCunning.view().usage : null,
      ],
    ]),
  );
function project(e) {
  const d = e.declaration || {},
    r = e.information?.[0] || {};
  assert(!e.payment);
  const time = e.due ?? "-";
  const occupant = e.type.startsWith("own-turn")
    ? e.actorId
    : (e.actorId ?? "-");
  const a = [
    e.at,
    e.type,
    occupant,
    e.adapterId ?? "-",
    e.actionId ?? "-",
    d.track ?? "-",
    time,
    d.price ?? "-",
    list(d.applicants),
  ];
  if (e.changes?.length)
    a.push(e.changes.map((c) => c.id + "@" + c.from + ">" + c.at).join(","));
  else a.push("-");
  if (e.type === "completion" && e.adapterId === "bargain")
    a.push(
      [
        list(r.faces),
        r.modifier,
        r.minimum,
        r.exhaustion,
        r.total,
        Number(r.success),
      ].join("/"),
    );
  else if (e.type === "completion" && d.applicants)
    a.push([d.method, r.receiver, list(r.admitted), list(r.denied)].join("/"));
  else a.push("-");
  return a.join(" ");
}
async function play(q) {
  const [
    id,
    old,
    seed,
    who,
    bargain,
    feet,
    capacity,
    alternateCapacity,
    seconds,
    doorSeconds,
    responseDelay,
    track,
    at,
    until,
    block,
    rest,
    suppress,
    poll,
  ] = q;
  const { open, drive } = await load(old);
  const spokesperson = actors[who],
    term = bargain ? "bargain" : "promise-dragon";
  const day = open({
    seed,
    authorizer: spokesperson,
    mealPolicy: bargain ? "none" : "dragon",
    capacity,
    alternateCapacity,
    doorSeconds,
    responseDelay,
    pursuit: track < 0 ? null : { track, at, until },
    blockedLandings: block ? [fmt(block)] : [],
    restAtHalf: rest ? [fmt(rest)] : [],
    suppresses: !!suppress,
  });
  const a = day.authority;
  const start = opening(a.party),
    original = data(a.party);
  const order = a.session
    .audit()
    .find((r) => r.adapterId === "order" && r.type === "world").at;
  const t = order + Math.ceil(feet / 20) * 6;
  a.advance(t);
  drive(day, { terms: term, until: t + seconds, poll });
  a.advance(a.session.verificationHeader().deadline.at);
  const r = a.inspect(),
    history = a.session.audit(),
    contract = a.contract();
  assert(
    a.session.assessment().scorable &&
      contract.scorable &&
      r.closed &&
      r.spellPassengers.length === 0,
  );
  assert.deepEqual(data(a.party), original);
  assert.deepEqual(opening(a.party), start);
  const termRows = history.filter(
    (v) =>
      v.type === "completion" &&
      ["hail", "bargain", "accept-price", "promise-dragon"].includes(
        v.adapterId,
      ),
  );
  const price = termRows.find((v) => v.adapterId === "bargain")?.information[0];
  const paid = r.eaten.length,
    guards = r.guards.filter((g) => g.safe).length,
    delivered = r.accepted.delivered.length;
  const units = guards * 27500 + 45 * delivered;
  assert(Math.abs(contract.value - units / 100000) < 1e-10);
  const lines = [
    ["T5", id, ...q.slice(1)].join(" "),
    ...original.map((r) => "A " + r.join(" ")),
    ...history.map(project),
  ];
  const pos = r.position.map((v) => v.at);
  const guard = r.guards.flatMap((g) => g.members.map((h) => h.at));
  lines.push(
    "P " + list(pos),
    "G " + list(guard),
    "I " + list(r.firstAdmissions.map(([n, v]) => n + "@" + v)),
    "X " + list(r.crossedT5),
    "F " + list(r.refused),
    "E " + list(r.eaten),
    [
      "Z",
      r.now,
      r.phase,
      r.price ?? "-",
      Number(r.tried),
      r.openedAt ?? "-",
      r.until ?? "-",
      paid,
      Number(!!r.debt?.outstanding),
      r.guards.map((g) => Number(g.safe)).join(","),
      delivered,
      units,
    ].join(" "),
  );
  const receipt = {
    q: { seed, spokesperson, feet, term },
    order,
    t,
    price,
    paid,
    delivered,
    guards,
    debt: !!r.debt?.outstanding,
    score: contract.value,
    start,
    end: Math.max(0, ...r.firstAdmissions.map((x) => x[1])),
    spellPassengers: r.spellPassengers.length,
    opened: r.openedAt,
    rolls: termRows.map((x) => [x.adapterId, x.at]),
    receipt: hash([r.firstAdmissions, r.guards, r.eaten]),
    rankEligible: false,
  };
  return { lines: lines.join("\n") + "\n", receipt };
}

async function work({ tasks, cursor, folder }) {
  while (true) {
    const i = Atomics.add(cursor, 0, 1);
    if (i >= tasks.length) break;
    const { lines, receipt } = await play(tasks[i]);
    writeFileSync(join(folder, tasks[i][0] + ".trace"), lines, { flag: "wx" });
    if (process.env.ORACLE === "save")
      writeFileSync(
        join(folder, tasks[i][0] + ".json"),
        JSON.stringify(receipt),
        { flag: "wx" },
      );
  }
}
if (!isMainThread) await work(workerData);
else if (process.argv[2] === "actors") {
  const rows = [];
  for (const i of [0, 1]) {
    const { open } = await load(i);
    const e = open({ seed: 1 });
    const party = e.authority.party;
    assert.deepEqual(party.actors.map(v => v.id), actors);
    const helper = party.actors.find(v => v.id === "cleric").actor;
    assert(helper.p.trained.has("Persuasion"));
    const stats = data(party);
    rows.push(...stats.map((v) => v.join(" ")));
  }
  writeFileSync(process.argv[3], rows.join("\n") + "\n", { flag: "wx" });
} else {
  const [w, path, folder] = process.argv.slice(2),
    n = Number(w);
  const tasks = readFileSync(path, "ascii")
    .trim()
    .split(/\r?\n/)
    .map((x) => x.split(" ").map(Number));
  assert(
    Number.isSafeInteger(n) &&
      n > 0 &&
      n <= 16 &&
      new Set(tasks.map((t) => t[0])).size === tasks.length,
  );
  const bundle = {
    tasks,
    folder,
    cursor: new Int32Array(new SharedArrayBuffer(4)),
  };
  const jobs = Array.from(
    { length: n - 1 },
    () =>
      new Promise((ok, fail) => {
        const worker = new Worker(new URL(import.meta.url), {
          workerData: bundle,
        });
        worker.once("error", fail);
        worker.once("exit", (status) =>
          status ? fail(Error("worker failed")) : ok(),
        );
      }),
  );
  await Promise.all([work(bundle), ...jobs]);
}
