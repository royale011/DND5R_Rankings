// Independent, small in-memory T5 implementation for the language control.
// Only the registered no-spell transfer policy. The generic Session stays authoritative.
import {
  Worker,
  isMainThread,
  workerData,
  parentPort,
} from "node:worker_threads";
import {
  readFileSync,
  writeFileSync,
  openSync,
  writeSync,
  closeSync,
} from "node:fs";
import { join } from "node:path";
import { strict as assert } from "node:assert";
const actors = ["wizard", "cleric", "warlock", "rogue"];
const passengers = Array.from(
  { length: 1000 },
  (_, i) => "column-" + String(i + 1).padStart(4, "0"),
);
const ids = [
  ...passengers,
  ...["vanguard", "rearguard"].flatMap((name) =>
    [1, 2, 3, 4].map((i) => name + "-" + i),
  ),
  ...actors,
];
const zones = [
  "bridge-abutment",
  "offering-ranks",
  "consumed",
  "reception",
  "alternate-reception",
  "safe-destination",
  ...[1, 2].flatMap((i) =>
    [
      "descending",
      "rest-landing",
      "sill",
      "over",
      "landing",
      "line",
      "detour-shelf",
    ].map((s) => "track-" + i + ":" + s),
  ),
];
const [
  bank,
  pen,
  dead,
  camp,
  alt,
  safe,
  down,
  rest,
  sill,
  over,
  land,
  line,
  shelf,
] = zones.map((_, i) => i);
const name = (i) => ids[i],
  seq = (a) => (a?.length ? a.map(name).join(",") : "-"),
  z = (i, k) => i * 7 + k;
const trip = (feet, speed = 30) =>
  6 * Math.ceil(feet / (5 * Math.floor(Math.min(30, speed) / 5)));
const band = (i, n) => Array.from({ length: n }, (_, k) => i + k);
const rem = (value) => (value < 0 ? "-" : value);
function die(s) {
  let x = Math.imul(s ^ (s >>> 16), 0x85ebca6b);
  x = Math.imul(x ^ (x >>> 13), 0xc2b2ae35);
  x = x ^ (x >>> 16) || 1;
  return () => {
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    return 1 + Math.floor(((x >>> 0) * 20) / 4294967296);
  };
}
function play(input, stats) {
  const [
    id,
    old,
    seed,
    speaker,
    bargain,
    feet,
    capacity,
    alternate,
    span,
    door,
    delay,
    track,
    attack,
    release,
    block,
    hobbled,
    suppress,
    poll,
  ] = input;
  assert(
    input.length === 18 &&
      old >= 0 &&
      old < 2 &&
      speaker >= 0 &&
      speaker < 4 &&
      poll >= 6 &&
      poll <= 120 &&
      span >= 6 &&
      span <= 70000,
  );
  const party = stats.slice(old * 4, old * 4 + 4);
  const p = new Uint8Array(1012);
  p.fill(pen, 8, 1000);
  const busy = new Int32Array(4);
  const lanes = [0, 1].map(() => ({
    crew: -1,
    interruption: -1,
    wave: [],
    pending: false,
    protectedTo: 0,
    previous: -1,
    denied: [],
  }));
  const trace = [
    "T5 " + input.join(" "),
    ...party.map((r) => "A " + r.join(" ")),
  ];
  const admissions = [],
    crossed = [],
    refused = new Set(),
    d20 = die(seed);
  let clock = 0,
    aw = 0,
    aa = 0,
    hot = false,
    open = false,
    price = -1,
    tried = false,
    debt = false,
    when = -1,
    until = -1,
    phase = "unasked",
    paid = 0,
    primary = 0,
    extra = 0;
  const events = [];
  function schedule(
    time,
    type,
    kind,
    who = -1,
    i = -1,
    quote = -1,
    asked = [],
  ) {
    if (time >= 88000) return;
    const serial = type === 0 ? ++aw : type === 1 ? ++aa : who;
    const value = {
      time,
      type,
      kind,
      who,
      i,
      quote,
      asked,
      from: clock,
      serial,
    };
    let slot = events.length;
    while (slot > 0) {
      const e = events[slot - 1];
      if (
        e.time > time ||
        (e.time === time &&
          (e.type > type || (e.type === type && e.serial > serial)))
      )
        break;
      slot--;
    }
    events.splice(slot, 0, value);
    return value;
  }
  const world = (t, k, i) => schedule(t, 0, k, -1, i);
  function emit(kind, who = -1, e = null, moves = "-", info = "-") {
    const actor = actors[who] ?? "-";
    trace.push(
      [
        clock,
        kind,
        actor,
        e?.kind ?? "-",
        e ? (e.type ? "a" : "w") + e.serial : "-",
        rem(e?.i ?? -1),
        e?.time ?? "-",
        rem(e?.quote ?? -1),
        seq(e?.asked),
        moves,
        info,
      ].join(" "),
    );
  }
  const all = (start, s) =>
    p[start] === s &&
    p[start + 1] === s &&
    p[start + 2] === s &&
    p[start + 3] === s;
  const clash = (i) =>
    hot && track === i && !(clock < lanes[i].protectedTo && all(1004, bank));
  const available = (i) =>
    !clash(i) &&
    !lanes[i].wave.some((v) => p[v] >= down && p[v] !== z(i, rest));
  const group = (i, k) => lanes[i].wave.filter((v) => p[v] === z(i, k));
  function waiting() {
    const v = [];
    for (let i = 0; i < 1000 && v.length < 24; i++)
      if (p[i] === bank || p[i] === pen) v.push(i);
    return v;
  }
  const settled = () => ["settled", "responded", "performed"].includes(phase);
  const accessible = () => phase === "performed" && open && clock < until;
  const ready = (i) =>
    lanes[i].crew >= 0 &&
    p[1008 + lanes[i].crew] === z(i, line) &&
    group(i, sill).length &&
    ![over, land, shelf].some((s) => group(i, s).length);
  function kick(i, t) {
    if (!lanes[i].pending && accessible() && !clash(i) && ready(i)) {
      lanes[i].pending = true;
      world(t + 6, "column-cross", i);
    }
  }
  function propose(who) {
    if (clock < busy[who]) return;
    const i = who === 0 || who === 3 ? 0 : 1,
      h = lanes[i],
      at = p[1008 + who];
    const duration = (n) => trip(n, party[who][8] - party[who][7] * 5);
    if (at === bank) {
      if (who === speaker) {
        if (phase === "unasked") return ["hail", 6];
        if (phase === "quoted")
          return [
            bargain ? (tried ? "accept-price" : "bargain") : "promise-dragon",
            6,
            -1,
            price,
          ];
      }
      if (track >= 0 && clash(track) && all(1004, bank))
        return ["screen-approach", 6, track];
      if (who === 0 || who === 2)
        return h.crew < 0 && !clash(i)
          ? ["deploy-exit", duration(1020), i]
          : undefined;
      if (!settled() || !available(i)) return;
      if (all(1000, bank)) return !i ? ["dispatch-vanguard", 6, i] : undefined;
      if (waiting().length) return ["dispatch-main", 6, i];
      if (all(1004, bank)) return ["dispatch-rearguard", 6, i];
    } else if (h.crew === who) {
      if (at === z(i, sill) && open && suppress && !clash(i))
        return ["cross-crew", 6, i];
      if (at === z(i, land)) return ["walk-exit", duration(30), i];
      if (at !== z(i, line)) return;
      if (alternate && group(i, shelf).length)
        return ["detour-shelf", duration(120), i];
      for (const d of [safe, camp, alt]) {
        if (d === alt && !alternate) continue;
        const ns = request(i, d);
        if (
          !ns.length ||
          (d === h.previous && ns.every((x) => h.denied.includes(x)))
        )
          continue;
        return [
          d === safe
            ? "request-guard-safety"
            : d === camp
              ? "request-entry"
              : "request-alternate",
          d === alt ? 24 : 6,
          i,
          -1,
          ns,
        ];
      }
    }
  }
  function request(i, d) {
    const n = group(i, line).filter((v) =>
      d === safe ? v >= 1000 : v < 1000 && (d !== camp || v !== block - 1),
    );
    if (d === alt)
      n.sort((a, b) => Number(b === block - 1) - Number(a === block - 1));
    return n;
  }
  function fire(e) {
    clock = e.time;
    const { kind: k, i, who } = e,
      h = lanes[i],
      x = 1008 + who;
    if (e.type === 2) {
      emit("own-turn-end", who);
      return;
    }
    let mutation = true,
      ok = true,
      detail = "-";
    const changes = [];
    function move(v, a, b) {
      if (p[v] !== a || a === b) throw Error("illegal transfer");
      changes.push(ids[v] + "@" + zones[a] + ">" + zones[b]);
      p[v] = b;
    }
    switch (k) {
      case "order":
        break;
      case "hail":
        phase = "hailed";
        world(clock + 1, "demand");
        break;
      case "demand":
        phase = "quoted";
        price = 500;
        break;
      case "bargain": {
        const card = party[who],
          faces = [d20()];
        if (card[6]) faces.push(d20());
        const total = Math.max(...faces, card[5]) + card[4] - 2 * card[7];
        tried = true;
        if (total >= 20) price = 250;
        detail = [
          faces.join(","),
          card[4],
          card[5],
          card[7],
          total,
          Number(total >= 20),
        ].join("/");
        break;
      }
      case "promise-dragon":
      case "accept-price":
        phase = "considering";
        world(clock + 1, "god-reply");
        break;
      case "god-reply":
        debt = !bargain;
        phase = debt ? "settled" : "feeding";
        world(clock + (debt ? delay : 6), debt ? "god-acts" : "feed");
        break;
      case "feed":
        for (let j = 0; j < 25; j++) move(8 + paid++, pen, dead);
        if (paid === price) {
          phase = "settled";
          world(clock + delay, "god-acts");
        } else world(clock + 6, "feed");
        break;
      case "god-acts":
        open = door > 0;
        until = clock + door;
        phase = open && suppress ? "performed" : "responded";
        if (open) {
          when = clock;
          world(until, "close");
        }
        kick(0, clock + 1);
        kick(1, clock + 1);
        break;
      case "close":
        open = false;
        break;
      case "pursuit-start":
        hot = true;
        lanes[track].interruption = clock;
        break;
      case "pursuit-end":
        hot = false;
        kick(track, clock + 1);
        break;
      case "screen-expires":
        if (hot) h.interruption = clock;
        break;
      case "screen-approach":
        if (!clash(i) || !all(1004, bank)) {
          ok = false;
          break;
        }
        h.protectedTo = clock + 300;
        world(clock + 300, "screen-expires", i);
        kick(i, clock + 1);
        break;
      case "deploy-exit":
        if (clash(i) || h.interruption > e.from || h.crew !== -1) {
          ok = false;
          break;
        }
        h.crew = who;
        move(x, bank, z(i, sill));
        break;
      case "cross-crew":
        if (
          !accessible() ||
          clash(i) ||
          when > e.from ||
          h.interruption > e.from
        ) {
          ok = false;
          break;
        }
        move(x, z(i, sill), z(i, over));
        world(clock + 1, "crew-landing", i);
        break;
      case "crew-landing":
        move(1008 + h.crew, z(i, over), z(i, land));
        mutation = false;
        break;
      case "walk-exit":
        move(x, z(i, land), z(i, line));
        world(clock + 1, "resume-lane", i);
        break;
      case "dispatch-main":
      case "dispatch-vanguard":
      case "dispatch-rearguard": {
        const ns =
          k === "dispatch-main"
            ? waiting()
            : band(k === "dispatch-vanguard" ? 1000 : 1004, 4);
        if (
          !ns.length ||
          !available(i) ||
          h.interruption > e.from ||
          !ns.every((v) => p[v] === bank || p[v] === pen)
        ) {
          ok = false;
          break;
        }
        h.wave = ns;
        for (const v of ns) move(v, p[v], z(i, down));
        if (ns.includes(hobbled - 1))
          world(clock + trip(520), "column-rest", i);
        world(
          clock + trip(1020 + 5 * (Math.ceil(ns.length / 4) - 1)),
          "column-sill",
          i,
        );
        break;
      }
      case "column-rest":
        move(hobbled - 1, z(i, down), z(i, rest));
        mutation = false;
        break;
      case "column-sill":
        for (const v of group(i, down)) move(v, z(i, down), z(i, sill));
        world(clock + 1, "resume-lane", i);
        break;
      case "resume-lane":
        kick(i, clock);
        break;
      case "column-cross":
        h.pending = false;
        if (
          accessible() &&
          when <= e.from &&
          !clash(i) &&
          h.interruption <= e.from &&
          ready(i)
        ) {
          for (const v of group(i, sill).slice(0, 4)) {
            move(v, z(i, sill), z(i, over));
            if (v < 1000) crossed.push(v);
          }
          world(clock + 1, "column-landing", i);
        } else kick(i, clock + 1);
        break;
      case "column-landing":
        for (const v of group(i, over))
          move(v, z(i, over), z(i, v === block - 1 ? shelf : land));
        if (group(i, land).length) world(clock + 6, "column-line", i);
        break;
      case "column-line":
        for (const v of group(i, land)) move(v, z(i, land), z(i, line));
        world(clock + 1, "resume-lane", i);
        break;
      case "detour-shelf":
        for (const v of group(i, shelf)) move(v, z(i, shelf), z(i, line));
        world(clock + 1, "resume-lane", i);
        break;
      case "request-guard-safety":
      case "request-entry":
      case "request-alternate": {
        const d =
          k === "request-entry" ? camp : k === "request-alternate" ? alt : safe;
        const present = request(i, d),
          ns = e.asked.filter((v) => present.includes(v));
        if (!ns.length) {
          ok = false;
          break;
        }
        const room =
          d === camp
            ? capacity - primary
            : d === alt
              ? alternate - extra
              : ns.length;
        const yes = ns.slice(0, room),
          no = ns.slice(room);
        if (d === camp) primary += yes.length;
        if (d === alt) extra += yes.length;
        h.denied = no;
        h.previous = d;
        detail = ["speech", zones[d], seq(yes), seq(no)].join("/");
        for (const v of yes.sort((a, b) => a - b)) {
          move(v, z(i, line), d);
          if (d !== safe) admissions.push(ids[v] + "@" + clock);
        }
        for (const v of no) refused.add(v);
        break;
      }
      default:
        throw Error(k);
    }
    if (mutation && ok) emit("mutation", who, e);
    emit(
      !e.type ? "world" : ok ? "completion" : "failure",
      who,
      e,
      changes.join(",") || "-",
      detail,
    );
  }
  function advance(t) {
    while (events.length && events.at(-1).time <= t) fire(events.pop());
    clock = t;
  }
  function window() {
    for (let i = 0; i < 4; i++) {
      if (busy[i] > clock) {
        emit("own-turn-skipped", i);
        continue;
      }
      emit("own-turn-start", i);
      schedule(clock + 6, 2, "", i);
    }
  }
  if (track >= 0) {
    world(attack, "pursuit-start");
    world(release, "pursuit-end");
  }
  world(0, "order");
  advance(0);
  window();
  let t = Math.ceil(feet / 20) * 6;
  const stop = t + span;
  while (t < stop) {
    advance(t);
    let began = false;
    for (const who of [3, 1, 0, 2]) {
      const x = propose(who);
      if (!x) continue;
      if (!began) {
        window();
        began = true;
      }
      const [kind, seconds, i, quote, asked] = x;
      busy[who] = clock + seconds;
      const e = schedule(busy[who], 1, kind, who, i, quote, asked);
      emit("start", who, e);
      emit("begin", who, e);
    }
    const wake = began
      ? clock + poll
      : Math.min(stop, events.at(-1)?.time ?? stop);
    t += Math.max(1, Math.ceil((wake - clock) / poll)) * poll;
  }
  advance(stop);
  advance(88000);
  emit("deadline");
  const n = admissions.length,
    v = Number(all(1000, safe)),
    r = Number(all(1004, safe));
  assert(n === primary + extra);
  trace.push(
    "P " + Array.from(p.subarray(0, 1000), (v) => zones[v]).join(","),
    "G " + Array.from(p.subarray(1000, 1008), (v) => zones[v]).join(","),
    "I " + (admissions.join(",") || "-"),
    "X " + seq(crossed),
    "F " + seq([...refused]),
    "E " + seq(band(8, paid)),
    [
      "Z",
      clock,
      phase,
      rem(price),
      +tried,
      rem(when),
      rem(until),
      paid,
      +debt,
      v + "," + r,
      n,
      (v + r) * 27500 + 45 * n,
    ].join(" "),
  );
  return trace.join("\n") + "\n";
}

function work({ rows, stats, index, folder }) {
  const pending = [];
  while (true) {
    const i = Atomics.add(index, 0, 1);
    if (i >= rows.length) break;
    const block = Buffer.from(play(rows[i], stats), "ascii");
    if (folder)
      writeFileSync(join(folder, rows[i][0] + ".trace"), block, { flag: "wx" });
    else pending.push([i, block]);
  }
  return pending;
}
if (!isMainThread) {
  const batch = work(workerData);
  if (batch.length) parentPort.postMessage(batch);
} else {
  const [cores, file, deck, dest, method] = process.argv.slice(2),
    n = Number(cores);
  const parse = (f) =>
    readFileSync(f, "ascii")
      .trim()
      .split(/\r?\n/)
      .map((x) => x.split(" ").map(Number));
  const rows = parse(file),
    stats = parse(deck);
  assert(
    n >= 1 &&
      n <= 16 &&
      rows.length > 0 &&
      stats.length === 8 &&
      new Set(rows.map((q) => q[0])).size === rows.length,
  );
  const data = {
    rows,
    stats,
    index: new Int32Array(new SharedArrayBuffer(4)),
    folder: method === "bundle" ? null : dest,
  };
  const out = new Array(rows.length);
  function accept(entries) {
    for (const [i, block] of entries) out[i] = block;
  }
  const jobs = Array.from(
    { length: n - 1 },
    () =>
      new Promise((ok, fail) => {
        const worker = new Worker(new URL(import.meta.url), {
          workerData: data,
        });
        worker.once("message", accept);
        worker.once("error", fail);
        worker.once("exit", (status) =>
          status ? fail(Error("worker failed")) : ok(),
        );
      }),
  );
  accept(work(data));
  await Promise.all(jobs);
  if (!data.folder) {
    const fd = openSync(join(dest, "run.bin"), "wx");
    function write(b) {
      let i = 0;
      while (i < b.length) {
        const n = writeSync(fd, b, i, b.length - i);
        assert(n > 0);
        i += n;
      }
    }
    try {
      for (const v of out) {
        const header = Buffer.alloc(4);
        header.writeUInt32LE(v.length);
        write(header);
        write(v);
      }
    } finally {
      closeSync(fd);
    }
  }
}
