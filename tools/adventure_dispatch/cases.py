"""Shared geometry and verified continuation using the signed street and vault batches."""

import gzip
import json
import sys
import time
from collections import Counter, defaultdict
from itertools import batched
from pathlib import Path

import branch
import ledger
import library
import play
import resolve
import review

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, physical_cpus, run_jobs

HERE = Path(__file__).resolve().parent
edit = branch.edit
DAYS = ("2A", "2E", "doors")


def restrict(folder):
    ledger.check_space(folder, 1 << 30)
    require(folder.resolve().is_relative_to(Path("/tmp")), "outside synchronized roots")


def setup_town(old, root):
    data = opened(old)
    target = "adventure/giants_turns.mjs"
    text = data[target].decode()
    text = edit(
        text,
        "=>sight(shape(a),shape(b),buildings.filter(b=>b.hp>0));",
        "=>panelMemo.visible(a,b,buildings,()=>sight(shape(a),shape(b),buildings.filter(b=>b.hp>0)));",
    )
    text = edit(
        text,
        "  planWalk(r,known,streetPlan(r,known,budget),hostile,way,budget,prior,goal,desired,distanceAt);",
        (HERE / "plan.inc").read_text(),
    )
    data[target] = ("import * as panelMemo from './terrain.mjs';\n" + text).encode()
    data["adventure/terrain.mjs"] = (HERE / "terrain.mjs").read_bytes()
    return seal(root, data)


def setup_dungeon(old, root):
    data = opened(old)
    src = old.parent / json.loads(data["doomvault.json"])["native"]
    dest = root / src.name
    if not dest.exists():
        require(seal(root, opened(src)) == dest, "changed native files")
    data["terrain.mjs"] = (HERE / "terrain.mjs").read_bytes()
    s = data["grid_geometry.mjs"].decode()
    s = edit(
        s,
        "const distance = (a, b) => cost(a, b).feet;",
        "const distance = (a,b) => lengthOf(mode,a,b,()=>cost(a,b).feet);",
    )
    data["grid_geometry.mjs"] = (
        "import {lengthOf} from './terrain.mjs';\n" + s
    ).encode()
    return seal(root, data)


def prepare(cache, folder):
    restrict(folder)
    folder.mkdir()
    programs = folder / "programs"
    programs.mkdir()
    setup = {}
    for day in DAYS:
        table, _ = library.validate(cache, day, branch.CACHE)
        for unit in sorted({r["unit"] for r in table if r["day"] == day}):
            old = cache / unit
            if day == "2A":
                out = setup_town(old, programs)
                entry = "adventure/terrain"
            else:
                out = branch.prepare(setup_dungeon(old, programs), programs)
                entry = "terrain"
            setup[unit] = out.name
        for name in ["s1", "s5"] if day == "2A" else [day]:
            driver = (
                (cache / "observers" / (name + ".mjs")).read_text()
                if day == "2A"
                else branch.script(cache, name)
            )
            driver += (
                "\nconsole.log(JSON.stringify({queries:(await load('"
                + entry
                + "')).totals()}));\n"
            )
            (folder / (name + ".mjs")).write_text(driver)
    (folder / "index.json").write_bytes(encode(setup))
    return setup


def build_jobs(cache, work, root, subset, method):
    ref = play.read(cache / "catalog.json")
    programs = play.read(work / "index.json")
    parts = defaultdict(list)
    lanes = defaultdict(set)
    for i in subset:
        row = ref[i]
        day = row["day"]
        require(day in DAYS, "wrong trial")
        cases = (
            ["team", "parent"]
            if method in ("verify", "reverse")
            else ["parent", "team"]
        )
        if method in ("read", "single", "solo"):
            cases = ["team"]
        site = root / str(i)
        site.mkdir()
        src = row["unit"]
        q = row["request"]
        old = method in ("original", "single")
        path = cache / src if old else work / "programs" / programs[src]
        lane = play.lane(row)
        script = (cache / "observers" if old else work) / (lane + ".mjs")
        if day == "2A" or old:
            job = [{"mode": m, "q": q, "file": str(site / (m + ".gz"))} for m in cases]
        else:
            job = [
                {"modes": cases, "q": q, "folder": str(site), "resume": method != "map"}
            ]
        parts[path, script, day].append((i, job))
        p = q["mode" if day == "2A" else "lane"]
        lanes[day].add(p)
    jobs = []
    for (path, script, day), batch in parts.items():
        verify_bundle(path, path.name)
        if day != "2A":
            native = play.read(path / "doomvault.json")["native"]
            verify_bundle(path.parent / native, native)
        size = 2 if day == "2A" else 1
        for group in batched(batch, size):
            args = encode([x for i, rows in group for x in rows]).decode()
            cmd = ["node", "--v8-pool-size=1", str(script), str(path)]
            if day == "2A":
                cmd.append(day)
            env = {
                "DRAW_RULE": "separate",
                "DRAW_CHECK": "clean",
                "UV_THREADPOOL_SIZE": "1",
                "VERIFY_TERRAIN": "yes" if method == "verify" else "no",
            }
            jobs.append(
                Job(
                    "-".join(str(i) for i, _ in group),
                    [*cmd, args],
                    env=env,
                    timeout=320,
                )
            )
    return jobs, lanes


def run(cache, home, day, method, tiny=False):
    start = time.perf_counter()
    require(
        method
        in ("original", "map", "fast", "reverse", "verify", "read", "single", "solo"),
        "unknown mode",
    )
    if method in ("single", "read", "solo"):
        require(day == "2A", "仅限街道对照")
    root = home / (day + "-" + method)
    restrict(root)
    root.mkdir()
    inputs, index = library.validate(cache, day, branch.CACHE)
    ids = [i for i, r in enumerate(inputs) if r["day"] == day]
    if tiny:
        ids = ids[:1] + ids[-1:]
    if method == "reverse":
        ids.reverse()
    pending = ids
    shared = []
    if method == "read":
        require(day == "2A" and not tiny, "read only the tested street fixture")
        tasks, shared = ledger.plan(inputs, day, "team", index, ledger.PAIR)
        pending = [k for k, _, _ in tasks]
        require(
            set(ids) == set(pending).union(v[0] for v in shared)
            and len(ids) == len(pending) + len(shared),
            "missing case",
        )
    jobs, lanes = build_jobs(cache, home, root, pending, method)
    require(len(physical_cpus()) == 16, "physical cores")
    t = time.perf_counter()
    for i, m, _, owner, _ in shared:
        directory = root / str(i)
        directory.mkdir()
        body = resolve.restore(
            cache / "saved" / day / "bank", index, inputs[i], i, m, owner, day
        )
        (directory / (m + ".gz")).write_bytes(gzip.compress(encode(body), 2))
    result = run_jobs(jobs, 1 if tiny else 16)
    wall = time.perf_counter() - t
    totals = Counter()
    stamps = []
    for r in result:
        require(
            not r.error
            and not r.timed_out
            and not r.exitcode
            and not r.stdout_truncated,
            (r.key, r.stderr.decode(errors="replace")[-1250:]),
        )
        for entry in map(json.loads, r.stdout.splitlines()):
            if "queries" in entry:
                totals.update(entry["queries"])
            elif entry.get("cut"):
                totals["segments"] += 1
                totals["prefixEvents"] += entry["cut"]["before"]
    with_checks = time.perf_counter() - start
    _, proof = review.index(review.load(review.DEST))
    for i in sorted(ids):
        for mode in (
            ("team",) if method in ("single", "read", "solo") else ("parent", "team")
        ):
            item = play.data(root / str(i) / (mode + ".gz"))
            before, j, _, raw = proof[i, mode, 0]
            signature = ledger.identify(item)
            require(
                signature == before
                and j == item["journal"]
                and raw == digest(item["record"]),
                (
                    i,
                    mode,
                    signature == before,
                    j == item["journal"],
                    raw == digest(item["record"]),
                ),
            )
            stamps.append([i, mode, signature, digest(j)])
    info = {
        "day": day,
        "method": method,
        "seconds": wall,
        "wall": with_checks,
        "after": time.perf_counter() - start - with_checks,
        "shared": len(shared),
        "queries": totals,
        "rulers": sorted(lanes[day]),
        "count": len(stamps),
        "proof": digest(stamps),
        "rankEligible": False,
    }
    print(info, flush=True)
    (root / "result.json").write_bytes(encode(info))
    return info


if __name__ == "__main__":
    cache, home = map(Path, sys.argv[1:3])
    if sys.argv[3] == "setup":
        prepare(cache, home)
    else:
        run(cache, home, sys.argv[3], sys.argv[4], bool(sys.argv[5:]))
