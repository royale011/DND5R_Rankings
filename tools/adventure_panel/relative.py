"""Sensitivity within the original calendar. Reprice the full frozen reference, preserving both original batches."""

import gzip
import json
import math
import sys
import time
from functools import cache
from pathlib import Path

from locked import FROZEN, SUBJECTS, scratch, shares

from strength import holdout as h
from strength.adventure import companion_days as cc
from strength.adventure import revision
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.contracts import tier
from strength.function import official_plans
from strength.function.cold import coordinates, one_packet, requested
from strength.percentiles import approved
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def levels(stage):
    require(stage in (1, 2, 3, 4), "bad stage")
    return [i for i in range(1, 21) if tier(i) == stage]


@cache
def plan(stage):
    require(checksum(h.DECISIONS) == FROZEN, "changed pilot design")
    people = {v["identity"]: v["class"] for v in approved()[0]["official_subclasses"]}
    require(
        len(people) == 143 and set(SUBJECTS) <= people.keys(), "unsupported reference"
    )
    recipe = {}
    actors = set()
    for lv in levels(stage):
        raw = h.physical(lv)
        for k, cls in sorted(people.items()):
            co = int(h.key(0, k, "standard") not in raw)
            body = [(co, k, 1)]
            if co:
                require(
                    cls in ("Cleric", "Sorcerer")
                    and h.key(1, cls + h.PAID, "standard") not in raw,
                    "different inherited form",
                )
                body.extend([(1, cls, -1), (0, cls, 1)])
            for c, who, weight in body:
                require(h.key(c, who, "standard") in raw, "missing source")
                if c or who not in (*SUBJECTS, "Cleric"):
                    actors.add((c, who, lv))
            recipe[k, lv] = body
    return recipe, sorted(actors)


def build(root, stage):
    root = scratch(root)
    root.mkdir(exist_ok=True)
    folder = root / "specs"
    folder.mkdir(exist_ok=True)
    with h.ConfirmationContext(root) as ctx:
        info = []
        for ix, (co, who, lv) in enumerate(plan(stage)[1]):
            ctx.publisher = bool(co)
            ctx.inherited = h.decisions()[1].get((who, lv, "standard")) if co else None
            body = ctx.inherited or who
            req = requested(ctx, body, lv, "standard", {})
            require(
                req["co"] == co and req["samples"] == (512 if co else 2048),
                "sampling family",
            )
            payloads = []
            for arm, wt in ({"base": 1} if co else shares(ctx, who)).items():
                ctx.current_arm = arm
                if not co:
                    ctx.plans[who, stage, arm] = h.preparation(who, lv, arm)
                coords = [c for c in coordinates(lv) if c[0] == "day"]
                key, reqs = one_packet(ctx, req, coords)
                p = reqs.pop("official_day_preparation", None)
                if p:
                    reqs = official_plans.apply(reqs, p)
                for j in reqs["jobs"]:
                    j.update(seats=["candidate"], helperMode="declared")
                require(
                    len(reqs["jobs"]) == 20 and reqs["screen"] == (48 if co else 160),
                    "different rehearsal",
                )
                home = revision.materialize(ctx, key, root / "revision")
                payloads.append([arm, wt, home.name, reqs])
            data = encode(
                {"ordinal": ix, "who": who, "co": co, "lv": lv, "entries": payloads}
            )
            (folder / f"{ix}.gz").write_bytes(
                gzip.compress(data, compresslevel=2, mtime=0)
            )
            info.append([ix, who, co, lv, digest(json.loads(data))])
    (root / "jobs.json").write_bytes(encode(info))
    print("prepared", len(info), flush=True)


def one(root, i):
    packet = json.loads(gzip.decompress((root / f"specs/{i}.gz").read_bytes()))
    co = packet["co"]
    sign = digest(packet)
    target = root / f"out/{i}.gz"
    if target.exists():
        require(
            json.loads(gzip.decompress(target.read_bytes()))["source"] == sign,
            "changed input",
        )
        return
    total = []
    for arm, wt, address, q in packet["entries"]:
        hero = packet["who"]
        result = cc.invoke(root / "revision" / address, q)
        cells = []
        for job, r in zip(q["jobs"], result, strict=True):
            v = r["seats"]["candidate"]
            require(
                r["samples"] == q["samples"]
                and r["screen"] == q["screen"]
                and r["seed"] == job["seed"]
                and r["training_seed"] == job["train"]
                and len(v["mean"]) == 13
                and all(math.isfinite(s) for s in v["mean"])
                and 0 <= v["mean"][0] <= 1 + 1.0e-10,
                "invalid witness",
            )
            cells.append(
                [
                    job["task"],
                    job["team"],
                    job["seed"],
                    v["mean"][0],
                    v["policy"],
                    v["routePolicy"],
                ]
            )
        total.append([arm, wt, address, cells])
    part = target.with_suffix(".part")
    part.write_bytes(
        gzip.compress(
            encode(
                {
                    "co": co,
                    "key": hero,
                    "level": packet["lv"],
                    "source": sign,
                    "total": total,
                    "rankEligible": False,
                }
            ),
            mtime=0,
        )
    )
    part.replace(target)


def run(root, stage):
    root = scratch(root)
    if not (root / "jobs.json").is_file():
        build(root, stage)
    require(
        [
            (c, k, lv)
            for i, k, c, lv, stamp in json.loads((root / "jobs.json").read_bytes())
        ]
        == plan(stage)[1],
        "wrong checkpoint",
    )
    (root / "out").mkdir(exist_ok=True)
    start = time.perf_counter()
    jobs = []
    for i, k, co, lv, stamp in json.loads((root / "jobs.json").read_bytes()):
        output = root / f"out/{i}.gz"
        if output.exists():
            require(
                json.loads(gzip.decompress(output.read_bytes()))["source"] == stamp,
                "input changed",
            )
            continue
        jobs.append(
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    str(Path(__file__).resolve()),
                    str(root),
                    str(i),
                    "worker",
                ],
                timeout=600,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
        )
    for j in range(0, len(jobs), 64):
        for r in run_jobs(jobs[j : j + 64], 16):
            if r.error or r.timed_out or r.exitcode:
                raise RuntimeError((r.key, r.stderr.decode(errors="replace")[-680:]))
        print(
            "done",
            min(j + 64, len(jobs)),
            len(jobs),
            round(time.perf_counter() - start, 1),
            flush=True,
        )
    print("complete", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 4:
        one(Path(sys.argv[1]), int(sys.argv[2]))
    else:
        run(Path(sys.argv[1]), int(sys.argv[2]))
