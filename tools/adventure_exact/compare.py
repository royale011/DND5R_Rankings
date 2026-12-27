"""The branch schedule is fixed before seeing results."""

import base64
import gzip
import json
import sys
import time
from pathlib import Path

import pair
from refine import improve

from strength.adventure import light_road, light_witness, road_prune, road_reuse
from strength.adventure.chain_catalog import require
from strength.adventure.review_budget import PUBLIC
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT


def load(folder):
    refs = road_reuse.receipts(folder)
    for i in range(0, len(refs), 2):
        a, b = [q["spec"] for q in refs[i : i + 2]]
        copy = json.loads(encode(a))
        copy["q"]["window"] = copy["q"]["scenario"]["variant"] = "split"
        require(
            copy == b
            and not a["q"]["scenario"]["localWatch"]
            and a["q"]["window"] == a["q"]["scenario"]["variant"] == "default"
            and a["role"] == "field",
            "non-equivalent requests",
        )
    approved = json.loads((PUBLIC / "events.json").read_bytes())["thin"]["rows"]
    require(
        len(refs) == len(approved) == 16
        and all(
            i == row[0] and digest([r]) == row[2]
            for i, (r, row) in enumerate(zip(refs, approved, strict=True))
        ),
        "unreviewed branch inputs",
    )
    return refs


def run(refs, prog, driver, kind, flip, detail, cores):
    together = kind == "pair"
    cases = list(range(int(flip), 16, 2)) if together and cores == 8 else list(range(16))
    expected = json.loads((PUBLIC / "events.json").read_bytes())["thin"]["rows"]
    verify_bundle(prog, prog.name)
    jobs = [
        Job(
            str(n),
            ["node", "--v8-pool-size=1", str(driver), str(prog), json.dumps(refs[n]["spec"])],
            env={"CONTACT_CONTROL": "continue"},
            timeout=300,
        )
        for n in cases
    ]
    start = time.perf_counter()
    results = run_jobs(jobs, cores)
    seconds = time.perf_counter() - start
    out = []
    for n, q in zip(cases, results, strict=True):
        require(
            q.exitcode == 0 and not q.timed_out and not q.stdout_truncated and not q.error,
            (n, q.stderr.decode(errors="replace")[-780:]),
        )
        items = [
            json.loads(gzip.decompress(base64.b64decode(t, validate=True)))
            for t in q.stdout.splitlines()
        ]
        elapsed = items.pop() if together else None
        stamps = []
        for k in [n, n ^ 1] if together else [n]:
            item = items.pop(0)
            left = expected[k]
            require(
                encode(item) == encode(refs[k]) and digest([item]) == left[2],
                (
                    "changed outcome",
                    n,
                    k,
                    [key for key in refs[k] if item.get(key) != refs[k][key]],
                ),
            )
            if detail:
                require(items.pop(0) == left[3][0], ("changed audit", n, k))
            stamps.append([k, left[2], left[3][0] if detail else None])
        require(not items, "unexpected result stream")
        out.append([n, round(q.elapsed, 6), stamps, elapsed])
    result = {
        "kind": kind,
        "edition": prog.name,
        "driver": digest(driver.read_text()),
        "flip": flip,
        "detail": detail,
        "cores": cores,
        "seconds": round(seconds, 6),
        "sum": round(sum(r.elapsed for r in results), 6),
        "rows": out,
    }
    print(kind, prog.name[:7], flip, detail, cores, result["seconds"], result["sum"], flush=True)
    return result


def play(guided, work, base=None):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT.resolve()), "new external data"
    )
    work.mkdir(parents=True)
    if base is None:
        raw = road_reuse.build(guided / "units" / road_reuse.parent.posts.PACKS["XMM"], work)
        base = road_prune.build(light_road.build(raw, work), work)
    paired = improve(pair.prepare(base, work), work)
    refs = load(guided)
    (work / "cases.json").write_bytes(encode(refs))
    for detail in (True, False):
        (work / ("two" + str(int(detail)) + ".mjs")).write_text(pair.driver(detail))
        (work / ("one" + str(int(detail)) + ".mjs")).write_text(
            road_reuse.parent.posts.road_drivers.driver("field")
            + ("\n" + light_witness.TAIL.read_text() if detail else "")
        )
    for path in work.glob("*.mjs"):
        path.write_text(
            """import {gzipSync} from 'node:zlib';
const emit=text=>console.log(gzipSync(text).toString('base64'));
"""
            + path.read_text().replace("console.log(JSON.stringify(", "emit(JSON.stringify(")
        )
    rows = []
    for d, reverse, kind, n in (
        (True, False, "pair", 8),
        (True, True, "pair", 8),
        (False, False, "solo", 8),
        (False, False, "pair", 8),
        (False, True, "pair", 8),
        (False, False, "solo", 8),
        (False, False, "solo", 16),
        (False, False, "pair", 16),
        (False, False, "solo", 16),
    ):
        yes = kind == "pair"
        script = work / (("two" if yes else "one") + str(int(d)) + ".mjs")
        rows.append(run(refs, paired if yes else base, script, kind, reverse, d, n))
        (work / "comparison.json").write_bytes(encode({"rows": rows, "rankEligible": False}))


if __name__ == "__main__":
    play(*map(Path, sys.argv[1:]))
