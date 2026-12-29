// Independent Node implementation of the level 7 mine, including the queue.
// The public input builder and the fraction verifier never run in this process.
import { Worker, isMainThread, workerData } from "node:worker_threads";
import fs from "node:fs";
import assert from "node:assert/strict";
const R = 566,
  S = 12,
  K = 10,
  MASS = 5000;
function parse(input) {
  const lines = fs.readFileSync(input, "ascii").trimEnd().split(/\r?\n/);
  const nums = (i) => lines[i].split(" ").map(Number);
  const [n, s, ref, bard] = nums(0),
    base = nums(1);
  assert(
    n === R + 2 && s === S && base.length === 13 && lines.length === n + S + 2,
  );
  const cases = [];
  for (let i = 0; i < S; ++i) {
    const [feet, bonus, spare, down] = nums(i + 2);
    assert(
      feet >= 0 &&
        feet <= 100 &&
        [bonus, spare, down].every((x) => x === 1 || x === 0),
    );
    cases.push({ feet, bonus, spare, down });
  }
  const roster = [],
    ids = [],
    registered = new Map();
  for (const row of lines.slice(S + 2)) {
    if (registered.has(row)) {
      ids.push(registered.get(row));
      continue;
    }
    registered.set(row, roster.length);
    ids.push(roster.length);
    const values = row.split(" "),
      count = Number(values[0]),
      den = BigInt(values[1]),
      cards = [];
    assert(
      count >= 1 &&
        count <= 9 &&
        values.length === 2 + count * 16 &&
        den > 0n &&
        den < 2n ** 60n,
    );
    let idx = 2,
      left = den;
    function skill(dc) {
      const mod = Number(values[idx++]),
        floor = Number(values[idx++]);
      idx++;
      assert(mod >= -40 && mod <= 80 && (floor === 1 || floor === 10));
      const t = dc - mod - 1;
      return {
        rank: (40 * mod + floor * (floor - 1)) * 160 + mod + floor,
        bad: t < floor ? 0 : Math.min(t, 20),
      };
    }
    for (let i = 0; i < count; ++i) {
      const weight = BigInt(values[idx++]);
      assert(weight > 0n && weight <= left);
      left -= weight;
      const eye = skill(12),
        a = skill(14),
        b = skill(14),
        late = 20 - skill(14).bad;
      const reply = a.rank >= b.rank ? a : b;
      const speed = Number(values[idx++]),
        quick = Number(values[idx++]),
        dex = Number(values[idx++]);
      assert(
        speed > 0 &&
          speed <= 200 &&
          (quick === 0 || quick === 1) &&
          dex >= -40 &&
          dex <= 80,
      );
      cards.push({
        weight,
        lead: eye.rank,
        hits: 14 * (20 - eye.bad),
        talk: reply.rank,
        proof: 400 - reply.bad * reply.bad,
        late,
        speed,
        quick,
        dex,
      });
    }
    assert(left === 0n);
    roster.push({ den, cards });
  }
  const back = [],
    cuts = [];
  function party(a, b, c) {
    const x = roster[ids[a]],
      y = roster[ids[b]],
      z = roster[ids[c]];
    const d = x.den * y.den * z.den;
    assert(BigInt(MASS) % d === 0n);
    for (const i of x.cards)
      for (const j of y.cards)
        for (const k of z.cards)
          back.push({
            one: i,
            two: j,
            three: k,
            weight: Number((BigInt(MASS) / d) * i.weight * j.weight * k.weight),
          });
  }
  party(R, R + 1, ref);
  cuts.push(back.length);
  party(R, R + 1, bard);
  cuts.push(back.length);
  for (let a = 0; a < 13; ++a)
    for (let b = a + 1; b < 13; ++b)
      for (let c = b + 1; c < 13; ++c) party(base[a], base[b], base[c]);
  cuts.push(back.length);
  // Exact double integers up to the multiplication by the subject's weight.
  assert(Number.isSafeInteger(back.length * MASS * 768000000));
  return { cases, roster, ids, back, cuts };
}
function mobility(a, s) {
  return (
    (a.speed * (1 + (a.quick && s.bonus)) * 256 + a.speed) * 256 +
    (s.down ? a.dex : 0)
  );
}
function reaches(c, s, fell) {
  return (
    s.feet + (fell ? c.speed >> 1 : 0) <=
    c.speed * (1 + (c.quick && s.bonus) + s.spare)
  );
}
const members = Array(4),
  mob = new Int32Array(4);
function resolve(card, h, s, v) {
  members[0] = card;
  members[1] = h.one;
  members[2] = h.two;
  members[3] = h.three;
  let speak = 0,
    lead = 0,
    tied = 1;
  for (let i = 0; i < 4; ++i) {
    const p = members[i];
    mob[i] = mobility(p, s);
    if (p.talk > members[speak].talk) speak = i;
    if (!i) continue;
    const diff = p.lead - members[lead].lead || mob[i] - mob[lead];
    if (diff > 0) {
      lead = i;
      tied = 1;
    } else if (diff === 0) ++tied;
  }
  const proof = members[speak].proof;
  for (let i = 0; i < 4; ++i) {
    const c = members[i];
    if (c.lead !== members[lead].lead || mob[i] !== mob[lead]) continue;
    let second = i === 0 ? 1 : 0;
    for (let j = 0; j < 4; ++j) if (j !== i && mob[j] > mob[second]) second = j;
    const down = s.down ? Math.min(20, Math.max(15 - c.dex, 0)) : 0;
    const move =
      (20 - down) * reaches(c, s, false) + down * reaches(c, s, true);
    const seen = c.hits * 400,
      first = c.hits * move * 20,
      pair = reaches(members[second], s, false) ? seen : first;
    const late = (seen / 20) * c.late,
      follow = pair + ((seen - pair) / 20) * c.late;
    const w = h.weight * (12 / tied);
    v[0] += w * seen * 400;
    v[1] += w * first * 400;
    v[2] += w * pair * 400;
    v[3] += w * 160000 * proof;
    v[4] += w * proof * first;
    v[5] += w * proof * pair;
    v[6] += w * late * 400;
    v[7] += w * follow * 400;
    v[8] += w * proof * late;
    v[9] += w * proof * follow;
  }
}
function run({ study, queue, bank, batch }) {
  const { cases, roster, back, cuts } = study;
  const width = roster.length * S,
    sums = new Float64Array(K),
    answers = Array(3 * K);
  while (true) {
    const i = Atomics.add(queue, 0, 1);
    if (i >= width * batch) break;
    const key = i % width;
    answers.fill(0n);
    for (const card of roster[Math.floor(key / S)].cards) {
      let pos = 0;
      for (let j = 0; j < 3; ++j) {
        sums.fill(0);
        for (; pos < cuts[j]; pos++)
          resolve(card, back[pos], cases[key % S], sums);
        for (let k = 0; k < K; ++k)
          answers[j * K + k] += BigInt(sums[k]) * card.weight;
      }
    }
    let offset = i * 6 * K;
    for (let k = 0; k < 3 * K; ++k) {
      bank[offset++] = answers[k];
      bank[offset++] = answers[k] >> 64n;
    }
  }
}
if (!isMainThread) run(workerData);
else {
  const [a, b, source, target] = process.argv.slice(2),
    workers = Number(a),
    batch = Number(b);
  assert(
    Number.isInteger(workers) &&
      workers > 0 &&
      workers <= 16 &&
      Number.isInteger(batch) &&
      batch > 0 &&
      batch <= 32,
  );
  const start = performance.now(),
    study = parse(source),
    cards = study.roster.length;
  const stride = S * 3 * K * 16;
  const bank = new BigUint64Array(
    new SharedArrayBuffer(batch * cards * stride),
  );
  const data = {
    study,
    bank,
    batch,
    queue: new Int32Array(new SharedArrayBuffer(4)),
  };
  const ready = performance.now();
  const jobs = Array.from(
    { length: workers - 1 },
    () =>
      new Promise((ok, fail) => {
        const w = new Worker(new URL(import.meta.url), { workerData: data });
        w.once("error", fail);
        w.once("exit", (code) =>
          code ? fail(new Error("worker failed")) : ok(),
        );
      }),
  );
  run(data);
  await Promise.all(jobs);
  const solved = performance.now(),
    raw = new Uint8Array(bank.buffer),
    block = Buffer.allocUnsafe(R * stride);
  const fd = fs.openSync(target, "w");
  try {
    for (let r = 0; r < batch; ++r) {
      for (let j = 0; j < R; ++j) {
        const at = (r * cards + study.ids[j]) * stride;
        block.set(raw.subarray(at, at + stride), j * stride);
      }
      let pos = 0;
      while (pos < block.length) {
        const count = fs.writeSync(fd, block, pos, block.length - pos);
        assert(count > 0);
        pos += count;
      }
    }
  } finally {
    fs.closeSync(fd);
  }
  const end = performance.now();
  console.log(
    JSON.stringify({
      cards,
      load: ready - start,
      work: solved - ready,
      save: end - solved,
      total: end - start,
    }),
  );
}
