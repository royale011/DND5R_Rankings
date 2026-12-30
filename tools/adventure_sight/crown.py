"""4A stress test, both grids, both actors. Replay callbacks in order, including rejected paths."""

import gzip
import json
import lzma
import sys
import time
from collections import Counter, defaultdict
from itertools import batched
from pathlib import Path

import adapt
import batch
import bench

from strength.adventure import aftermath_audit as geom
from strength.adventure import frontier_crown as prior
from strength.adventure import grid_policy
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

ARCHIVE = "34bac084efb3fb9f9ff3e8ecf32df5278abecaaec87b050793e746ad2d4fd6d6"
PROGRAMS = "3f18f10f9b5603abe0e828273ca55ce4edbd7f41909c527b5ffcef195c70b43b"


def install(files):
    k = "adventure/aftermath_crown.mjs"
    code = bench.edit(
        files[k].decode(),
        "  function next(id, p, goal, free) {",
        """  function next(id,p,goal,free){
    return predict(p,debt.get(id)??0,rule,goal,free,(g,f)=>fresh(id,p,g,f));
  }
  function fresh(id, p, goal, free) {""",
    )
    files[k] = (
        "import {predict} from './decisions.mjs';\nimport {mode as rule} from './aftermath_config.mjs';\n"
        + code
    ).encode()
    for s in ("decisions", "pool"):
        adapt.add(files, s)


def trial(cache, out, kind, limit):
    batch.check(out)
    directory = cache / "crown"
    require(
        kind in ("direct", "reuse", "check") and limit in (2, 8, 32, 128),
        "unknown cohort",
    )
    require(
        checksum(directory / "complete.json") == ARCHIVE
        and checksum(directory / "programs.json") == PROGRAMS,
        "different previous armies",
    )
    catalog = bench.load(directory / "complete.json")
    sources = {tuple(r[:-1]): r[-1] for r in bench.load(directory / "programs.json")}
    out.mkdir()
    scripts = prior.scripts()
    for file, body in scripts.items():
        require((directory / file).read_bytes() == body, "unknown question")
        if file == "run.mjs" and kind != "direct":
            code = bench.edit(
                body.decode(),
                "  const observation = await run(input);",
                "  (await load('adventure/pool')).begin(input.seed);\n  const observation = await run(input);",
            )
            body = (code + "\n(await load('adventure/pool')).finish();\n").encode()
        (out / file).write_bytes(body)
    all_inputs = list(prior.inputs())
    require(
        len(all_inputs) == len(catalog["records"]) == 2048
        and digest(all_inputs) == bench.load(directory / "design.json")["cases"],
        "old openings changed",
    )
    batches = defaultdict(list)
    for q, receipt in zip(all_inputs, catalog["records"], strict=True):
        k = prior.address(q)
        if limit < 128 and (q["block"] == "prior" or len(batches[k]) >= limit):
            continue
        batches[k].append((q, receipt))
    tasks = []
    presentations = {}
    tickets = []
    for key, items in batches.items():
        folder = cache / "bases/icecrown_finish" / sources[key]
        files = opened(folder)
        if kind != "direct":
            install(files)
            folder = seal(out, files)
        presentations[str(key)] = folder.name
        for bundle in batched(items, 4 if limit > 2 else 2):
            req = []
            for q, receipt in bundle:
                path = out / (digest(q) + ".gz")
                tickets.append((q, receipt, path, sources[key], folder.name))
                req.append({**q, "where": str(path)})
            tasks.append(
                Job(
                    str(len(tasks)),
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(out / "run.mjs"),
                        str(folder),
                        "4A",
                        json.dumps(req),
                    ],
                    timeout=300,
                    env={
                        "DRAW_CHECK": "clean",
                        "DRAW_RULE": "separate",
                        "UV_THREADPOOL_SIZE": "1",
                        "SIGHT_CHECK": "yes" if kind == "check" else "no",
                        "SIGHT_STATS": "yes",
                    },
                )
            )
    t = time.perf_counter()
    completed = run_jobs(tasks, 16)
    elapsed = time.perf_counter() - t
    stats = Counter()
    for j in completed:
        require(
            not j.error
            and not j.exitcode
            and not j.timed_out
            and not j.stdout_truncated,
            j.stderr.decode(errors="replace")[-1025:],
        )
        for line in j.stdout.splitlines():
            if line.startswith(b"sight "):
                stats.update(json.loads(line[6:]))
    checked = []
    for q, receipt, path, original, source in tickets:
        data = json.loads(gzip.decompress(path.read_bytes()))
        require(data["edition"] == source, "different engine")
        data["edition"] = original
        require(
            prior.validate(q, data, original) == receipt
            and data
            == json.loads(
                gzip.decompress((directory / (digest(q) + ".json.gz")).read_bytes())
            ),
            "unmatched independent replay",
        )
        pair = geom.geometry("4A", q["mode"], data["observation"]["geo"])
        checked.append([q, receipt, *pair])
    result = {
        "cohort": limit,
        "method": kind,
        "jobs": [j.elapsed for j in completed],
        "versions": presentations,
        "stats": dict(stats),
        "seconds": elapsed,
        "checked": checked,
        "rankEligible": False,
    }
    verify(result)
    (out / "packet.xz").write_bytes(lzma.compress(encode(result), preset=1))
    print(
        kind,
        len(checked),
        round(elapsed, 3),
        round(sum(result["jobs"]), 2),
        stats,
        flush=True,
    )


def verify(result):
    sides = {mode: {} for mode in grid_policy.MODES}
    for q, ref, hits, steps in result["checked"]:
        side = sides[q["mode"]]
        k = digest({s: v for s, v in q.items() if s != "mode"})
        require(k not in side and len(ref) == 64, "duplicated side")
        side[k] = (hits, steps)
    verdict = grid_policy.choose(
        sides,
        lambda m, k, v: grid_policy.consistent(v[0] > 0 and v[1] >= 0, "empty trace"),
    )
    require(
        not verdict["quarantined"] and result["rankEligible"] is False,
        "replay alternate in full",
    )
    return verdict


if __name__ == "__main__":
    trial(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
