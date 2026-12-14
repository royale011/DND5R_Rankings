"""Paired, predeclared policies. Rebuild fixed sources outside the project."""

import argparse
import gzip
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from .aftermath_edition import BASES, build
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NODE = HERE / "aftermath_probe.mjs"


def plans(day, pilot):
    if day == "2A":
        group = [
            ("usual", False),
            ("aid", False),
            ("forward", False),
            ("mundane", False),
            ("aid", True),
            ("fallBack", False),
            ("ordinaryBack", False),
            ("fallBack", True),
        ]
        for start in ([3] if pilot else [21146101, 21679201]):
            for i in range(2 if pilot else 16):
                for name, control in group:
                    for mode in ("square", "alternating"):
                        yield {
                            "day": day,
                            "mode": mode,
                            "seed": start + i,
                            "plan": name,
                            "control": control,
                            "until": 144,
                        }
    else:
        import importlib

        yield from importlib.import_module(
            ".aftermath_" + ("shop" if day == "4D" else "ice"), __package__
        ).plans(pilot)


def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def run(root, day, workers, pilot):
    require(not root.is_relative_to(ROOT), "external workspace only")
    root.mkdir(exist_ok=True, parents=True)
    out = root / (day + ("-pilot" if pilot else ""))
    out.mkdir(exist_ok=True)
    scripts = [NODE]
    if day != "2A":
        scripts.append(
            HERE
            / (
                "aftermath_shop_probe.mjs"
                if day == "4D"
                else "aftermath_crown_probe.mjs"
            )
        )
    queue = list(plans(day, pilot))
    versions = {}
    for q in queue:
        k = q["mode"], q["plan"], q["control"]
        if k not in versions:
            versions[k] = build(root / "bases", day, *k)
    label = {
        "day": day,
        "rankEligible": False,
        "parent": BASES[day][1],
        "scripts": {p.name: sha(p.read_bytes()) for p in scripts},
        "pilot": pilot,
        "programs": [[list(k), b.name] for k, b in versions.items()],
        "plan": digest(queue),
    }
    plan = out / "plan.json"
    if not plan.exists():
        write(plan, encode(label))
    require(plan.read_bytes() == encode(label), "version mismatch")
    print(day, len(queue), digest(label), flush=True)
    results = []
    for j in range(0, len(queue), 64):
        todo = []
        paths = []
        for q in queue[j : j + 64]:
            branch = versions[q["mode"], q["plan"], q["control"]]
            path = out / (digest(q) + ".json.gz")
            paths.append((q, branch, path))
            if path.exists():
                continue
            part = path.with_suffix(".part")
            if part.exists():
                raise ValueError("unfinished " + str(part))
            job = Job(
                digest(q),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(NODE),
                    str(branch),
                    day,
                    json.dumps([{**q, "where": str(part)}]),
                ],
                timeout=180,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
            todo.append(job)
        if todo:
            for r in run_jobs(todo, workers):
                require(
                    not r.error
                    and r.exitcode == 0
                    and not r.stdout_truncated
                    and not r.timed_out,
                    f"trial {r.key} " + r.stderr.decode(errors="replace")[-1200:],
                )
        for q, branch, path in paths:
            part = path.with_suffix(".part")
            item = load(part if not path.exists() else path)
            require(
                item["input"] == q
                and item["edition"] == branch.name
                and item["rankEligible"] is False,
                "wrong return",
            )
            if not path.exists():
                part.replace(path)
            results.append(digest(item))
        print("done", len(results), flush=True)
    for b in versions.values():
        verify_bundle(b, b.name)
    write(out / "results.json", encode({"manifest": digest(label), "records": results}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("day", choices=tuple(BASES))
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    j = p.parse_args()
    run(j.work.resolve(), j.day, j.workers, j.pilot)
