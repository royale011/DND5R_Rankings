"""Re-run costly first-contact choices only on the paths where they are actually consulted."""

import sys
import time
from pathlib import Path

import assemble
import ledger
import play
from assemble import edit

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

LATE = ("retry", "bed", "searchAfter", "aid")


def policies(work, day, cautious):
    rows = play.read(work / "catalog.json")
    sources = {r["unit"] for r in rows if r["day"] == day}
    require(len(sources) == 1 and day in ("doors", "2E"), "one version")
    src = work / sources.pop()
    return careful(src) if cautious else src


def careful(src):
    files = opened(src)
    # Never discount immediate healing to a visibly threatened healer on
    # half HP or less. Use only the actor's own condition and legal options.
    assemble.patch(
        files,
        "choice.mjs",
        [
            (
                "if (!alternative || view.own.state.slots[0] < 2) return proposed;",
                """if (!alternative || view.own.state.slots[0] < 2) return proposed;
  const me=view.own.state;
  assert(Number.isInteger(me.hp)&&Number.isInteger(me.maxHp)&&me.maxHp>0);
  if(me.hp*2<=me.maxHp&&view.visible.enemies.some(e=>!e.down))return proposed;""",
            )
        ],
        False,
    )
    src = seal(src.parent, files)
    return src


def guard(src):
    text = src.read_text()
    for field in LATE:
        text = edit(
            text,
            field + ":q." + field + ",",
            "get " + field + "(){reads.add('" + field + "');return q." + field + "},",
        )
    text = edit(
        text,
        "for(const {mode,q,file}of JSON.parse(raw)){",
        """let reads;
for(const {mode,q,file}of JSON.parse(raw)){
  reads=new Set();""",
    )
    text = edit(
        text,
        "send(file,{q,record,journal:delta.close(),changed});",
        "send(file,{q,record,journal:delta.close(),changed,read:[...reads].sort()});",
    )
    return text


def pinned(q):
    return {k: v for k, v in q.items() if k not in LATE}


def match(previous, candidate, reads):
    require(set(reads) <= set(LATE), "unknown read")
    return pinned(previous) == pinned(candidate) and all(previous[k] == candidate[k] for k in reads)


def translate(row, q):
    x = row["q"]
    require(match(x, q, row["read"]), "accessed a changed condition")
    payload = {k: v for k, v in row.items() if k != "read"}
    payload["q"] = q
    payload["record"] = dict(
        payload["record"], q={**q, **({"returnGroup": q["detail"]} if row["changed"] else {})}
    )
    return payload


def study(work, out, mode, ref, close=False, reverse=False):
    # Decide the next owners from earlier completed probes. No actor receives
    # another path's result. Retain one link for every original weight.
    start = time.perf_counter()
    ledger.check_space(out)
    out.mkdir(parents=True)
    program = policies(work, "2E", close)
    script = out / "probe.mjs"
    script.write_text(guard(work / "observers/2E.mjs"))
    rows = play.read(work / "catalog.json")
    rest = {i: r["request"] for i, r in enumerate(rows) if r["day"] == "2E"}
    require(len(rest) == 52, "ward openings")
    if reverse:
        rest = dict(reversed(list(rest.items())))
    confirmations = []
    schedule = []
    while rest:
        leaders = {}
        for i, q in rest.items():
            leaders.setdefault(digest(pinned(q)), i)
        # After first reads split by their values to expose independent jobs.
        indices = list(leaders.values())
        if schedule:
            indices = list(rest)[:16]
        tasks = []
        for i in indices:
            request = {"mode": mode, "q": rest[i], "file": str(out / f"{i}.gz")}
            tasks.append(
                Job(
                    str(i),
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(script),
                        str(program),
                        encode([request]).decode(),
                    ],
                    env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
                    timeout=210,
                )
            )
        done = run_jobs(tasks, 16)
        schedule.append(indices)
        for i, r in zip(indices, done, strict=True):
            require(
                not (r.exitcode or r.error or r.timed_out or r.stdout_truncated),
                r.stderr.decode(errors="replace")[:760],
            )
            raw = play.data(out / f"{i}.gz")
            require(raw["q"] == rest[i], "owner")
            for j, q in list(rest.items()):
                if j != i and j in indices or not match(raw["q"], q, raw["read"]):
                    continue
                restored = translate(raw, q)
                confirmations.append([j, i, raw["read"], digest(restored)])
                del rest[j]
    wall = time.perf_counter() - start
    for j, owner, reads, h in confirmations:
        require(
            digest(play.data(ledger.file(ref, j, mode, 0))) == h,
            ("changed later decision", j, owner, reads),
        )
    meta = {
        "program": program.name,
        "rankEligible": False,
        "seconds": wall,
        "reverse": reverse,
        "mode": mode,
        "cautious": close,
        "schedule": schedule,
        "rows": confirmations,
    }
    (out / "result.json").write_bytes(encode(meta))
    print("ward", mode, close, reverse, round(wall, 4), sum(map(len, schedule)), flush=True)


def direct(work, day, out, mode="team"):
    rows = play.read(work / "catalog.json")
    unit = policies(work, day, True)
    for v in rows:
        if v["day"] == day:
            v["unit"] = str(unit.relative_to(work))
    items = [(i, mode, 0) for i, r in enumerate(rows) if r["day"] == day]
    out.mkdir(parents=True)
    entries = [(*x, ledger.file(out, *x)) for x in items]
    calls = play.jobs(work, rows, entries, small=True)
    start = time.perf_counter()
    runs = run_jobs(calls, 16)
    wall = time.perf_counter() - start
    failed = [
        (i, z.stderr.decode(errors="replace")[:750])
        for i, z in enumerate(runs)
        if z.exitcode or z.error or z.timed_out or z.stdout_truncated
    ]
    require(not failed, failed[:2])
    play.read_phase(
        work,
        rows,
        out,
        entries,
        {"workers": 16, "program": unit.name, "wall": wall, "jobs": [z.elapsed for z in runs]},
    )
    print(day, len(runs), round(wall, 3), flush=True)


if __name__ == "__main__":
    work, out = map(Path, sys.argv[1:3])
    for mode in ("fixed", "team"):
        for rev in (False, True):
            study(work, out / (mode + str(int(rev))), mode, work / "shrine" / mode, reverse=rev)
    direct(work, "2E", out / "pressure")
    study(work, out / "second", "team", out / "pressure", True)
    direct(work, "doors", out / "wide")
    direct(work, "2E", out / "watchOrders", "orders")
    direct(work, "doors", out / "wideOrders", "orders")
