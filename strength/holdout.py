"""Frozen, out-of-sample confirmation jobs for the public same-book subclass cohort."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path

from .function.cold import (
    CONFIRMS,
    PILOTS,
    TRAIN,
    Cold,
    coordinates,
    execute,
    one_packet,
    requested,
)
from .function.core import CORE, FIXED, PAID, REF, packed, tier
from .reproduction.observations import FIELDS, days, key, read, verify_bundle
from .storage import PUBLIC, atomic_bytes, checksum, write_json

EDITION = "v2.41.4-strength-602518e4ec911ddb"
INPUT = PUBLIC / "inputs/physical-v1"
PAIR = PUBLIC / "repeatability" / EDITION
# Retain the paired design: shared first day stream across sample-size families,
# separate second streams, and common field streams. No A/B or pilot seeds.
SEEDS = {
    "official": (248711603, 519382649),
    "publisher": (248711603, 782950117),
    "field": (1046653817, 1473862519),
}
PROTOCOL = "holdout-cd-v1"


def digest(value):
    return hashlib.sha256(packed(value).encode()).hexdigest()


@lru_cache(3)
def physical(level):
    return read(INPUT / f"function-{level:02}.gz")


def roster():
    with (PAIR / "两批复算.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["类型"] == "subclass" and r["书目"] == "same"]
    index = {(r["身份"], int(r["Tier"])): r for r in rows}
    if len(index) != len(rows) or Counter(t for _, t in index) != {1: 524, 2: 524, 3: 509, 4: 509}:
        raise ValueError("Incomplete or duplicate published stages")
    return index


def design():
    """Only paid contexts that contribute to the adopted career. All weights checked against signed A/B."""
    verify_bundle(INPUT)
    source = read(INPUT / "scope.json")
    stages = roster()
    site = {(k, l): (cls, area, share) for k, s, l, cls, _, area, share in source["shelves"] if s == "same"}
    levels = {}
    peers = {}
    work = set()
    for name, lv in sorted(site, key=lambda z: (z[1], z[0])):
        t = tier(lv)
        if (name, t) not in stages:
            continue
        cls, zone, fraction = site[name, lv]
        env = stages[name, t]["采用环境"]
        if env not in ("standard", "setting"):
            raise ValueError(env)
        share = fraction if env == "setting" else 0
        corpus = physical(lv)
        co = int(key(0, name, "standard") not in corpus or bool(share and zone != "standard"))
        recipe = [(co, name, "standard", 1 - share)]
        if share:
            recipe.append((co, name, zone, share))
        if co and cls in CORE:
            paid = corpus.get(key(co, cls + PAID, "standard"))
            parent = cls + PAID if paid and paid[2] else cls
            recipe.extend([(co, parent, "standard", -1), (0, cls, "standard", 1)])
        levels[name, lv] = recipe
        for c, k, z, _ in recipe:
            if not corpus[key(c, k, z)][0]:
                raise ValueError(("No baseline", k, lv, z))
            work.add((c, k, lv, z, False))
            peers.setdefault((c, lv, z), []).append(k)
    for (c, lv, z), names in peers.items():
        # An ordinary context supplies the common empty and fixed seats. A/B
        # replay checks both of them against the physical reference records.
        k = min(names, key=lambda n: (n not in CORE, n.endswith(PAID), n))
        work.add((c, k, lv, z, True))
    if len(levels) != sum(int(r["实测等级数"]) for r in stages.values()):
        raise ValueError("Missing levels")
    return levels, sorted(work)


def coords(lv):
    return [v for v in coordinates(lv) if not v[3]]


def baseline(co, k, lv, zone, role):
    name = {"reference": REF, "bard": FIXED, "candidate": k}[role]
    d, f, _ = physical(lv)[key(co, name, zone)]
    day = {x: y[0] for x, y in zip(days(lv), d, strict=True)} if role != "bard" else {}
    field = {x: y for x, y in zip(FIELDS, f, strict=True)}
    return [
        day[i, int(team == "bard"), r] if kind == "day" else field[i, b, 0][r]
        for kind, i, b, _, team, r in coords(lv)
        if kind != "day" or role != "bard"
    ]


DECISIONS = Path(__file__).parent / "function/model/holdout-decisions.json"


@lru_cache(1)
def decisions():
    doc = read(DECISIONS)
    if doc["edition"] != EDITION or len(doc["arms"]) != 198 or len(doc["early"]) != 208:
        raise ValueError("Unmatched precommitted preparation choices")
    return doc["arms"], {(k, l, z): parent for k, l, z, parent in doc["early"]}


def preparation(who, lv, arm):
    tag = who + ("@paid-drops" if arm == "paid" else "")
    return {"O": "original", "F": "off", "R": "reserve"}[decisions()[0][tag][lv - 1]]


DREAD = "Pugilist/Hand of Dread/Pugilist2024"


class ConfirmationContext(Cold):
    """Reapply the earlier signed parent choice in its original 512-sample context."""

    inherited = None
    original_route = False

    def prepared(self, k, l, w, s, *, cohort):
        if self.original_route and k == DREAD:
            from .resources.cold_cards import options

            return [
                {"profiles": p, "weight": weight} for weight, p in options(k, l, w, s, before_residual=True)
            ]
        if self.inherited and k == self.inherited:
            cohort = 0
        return super().prepared(k, l, w, s, cohort=cohort)


def packets(ctx, job):
    co, k, lv, zone, peer = job
    ctx.publisher = bool(co)
    ctx.inherited = decisions()[1].get((k, lv, zone)) if co and not peer else None
    if ctx.inherited:
        k = ctx.inherited
    req = requested(ctx, k, lv, zone, {})
    if bool(req["co"]) != bool(co):
        raise ValueError(("Wrong cohort", job, req["co"]))
    share = (
        ctx.paid.SHARES.get(ctx.names[k]["class_name"], 0.0)
        if (not co or ctx.inherited) and not peer
        else 0.0
    )
    arms = [("base", 1 - share), ("paid", share)] if share else [("base", 1.0)]
    for arm, w in arms:
        ctx.current_arm = arm
        # Do not re-select an alternative on the confirmation data. The paid
        # body and the ordinary rear have their own frozen preparations.
        if not co:
            ctx.plans[k, tier(lv), arm] = preparation(REF if peer else k, lv, arm)
        choices = []
        for kind in ("day", "field"):
            subset = [q for q in coords(lv) if q[0] == kind]
            program, payload = one_packet(ctx, req, subset)
            if kind == "day":
                label, spec = program, payload
            if program != label:
                raise ValueError("Day and field programs differ")
            for q, base in zip(subset, payload["jobs"], strict=True):
                source = "field" if kind == "field" else "publisher" if co else "official"
                seats = (
                    (["reference", "bard"] if kind == "field" else ["reference"]) if peer else ["candidate"]
                )
                if base["seed"] != CONFIRMS[source][q[-1]]:
                    raise ValueError("Wrong old confirmation")
                for sd in (base["seed"], SEEDS[source][q[-1]]):
                    choices.append(dict(base, seats=seats, seed=sd, screen=payload["screen"]))
        spec["jobs"] = choices
        yield arm, w, label, spec


def confirm(ctx, job, label, spec, *, frozen=True):
    # The signed route update used the original parent sheet for a specific
    # single-person post. The later corrected loadout is a separate delta.
    _, k, lv, zone, peer = job
    if not (frozen and k == DREAD and lv >= 6 and not peer):
        return execute(ctx, (label, spec)), digest(spec)
    target = [
        i
        for i, j in enumerate(spec["jobs"])
        if j["kind"] == "field" and j["task"] == 10 and j["branch"] == 0
    ]
    ctx.original_route = True
    try:
        case = requested(ctx, k, lv, zone, {})
        _, prior = one_packet(ctx, case, [q for q in coords(lv) if q[:3] == ("field", 10, 0)])
        ctx.ensure_program("standard")
    finally:
        ctx.original_route = False
    prior["jobs"] = [spec["jobs"][i] for i in target]
    before = execute(ctx, ("standard", prior))
    rest = {**spec, "jobs": [j for i, j in enumerate(spec["jobs"]) if i not in target]}
    other = iter(execute(ctx, (label, rest)))
    return [
        before[target.index(i)] if i in target else next(other) for i in range(len(spec["jobs"]))
    ], digest([prior, rest])


def measure(ctx, job, *, frozen=True):
    outputs = {}
    traces = []
    for arm, w, label, spec in packets(ctx, job):
        choices = spec["jobs"]
        response, request_hash = confirm(ctx, job, label, spec, frozen=frozen)
        policies = []
        for i, (jobdata, out) in enumerate(zip(choices, response, strict=True)):
            if (out["seed"], out["training_seed"], out["samples"], out["screen"]) != (
                jobdata["seed"],
                jobdata["train"],
                spec["samples"],
                jobdata["screen"],
            ):
                raise ValueError("Unexpected trial dimensions")
            for role in jobdata["seats"]:
                result = out["seats"][role]
                if i % 2 and result["policy"] != response[i - 1]["seats"][role]["policy"]:
                    raise ValueError("Confirmation leaked into policy screening")
                if not i % 2:
                    policies.append(result["policy"])
                values = outputs.setdefault(role, [[], []])[i % 2]
                x = result["mean"][0]
                if not math.isfinite(x) or not -1e-9 <= x <= 1 + 1e-9:
                    raise ValueError("Bad absolute rate")
                if arm == "base":
                    values.append(w * x)
                else:
                    values[i // 2] += w * x
        traces.append([arm, w, label, ctx.programs[label.split(":")[0]], request_hash, digest(policies)])
    return outputs, traces


def old_error(job, outputs):
    return max(
        abs(a - b)
        for role, (old, _) in outputs.items()
        for a, b in zip(old, baseline(*job[:4], role), strict=True)
    )


def plan(work):
    forbidden = {*PILOTS, TRAIN, 913991, 492713, *(v for pair in CONFIRMS.values() for v in pair)}
    fresh = {v for pair in SEEDS.values() for v in pair}
    if fresh & forbidden or len(fresh) != 5:
        raise ValueError("Non-independent confirmation seeds")
    levels, jobs = design()
    spec = dict(
        protocol=PROTOCOL,
        edition=EDITION,
        observations=checksum(INPUT / "observations.json"),
        baseline=checksum(PAIR / "batches.json.gz"),
        seeds=SEEDS,
        decisions=checksum(DECISIONS),
        stages=len(roster()),
        levels=len(levels),
        jobs=jobs,
    )
    spec = json.loads(packed(spec))
    spec["id"] = digest(
        [PROTOCOL, EDITION, spec["observations"], spec["baseline"], spec["decisions"], SEEDS, jobs]
    )
    dest = work / "plan.json"
    if dest.exists() and read(dest) != spec:
        raise ValueError("Incompatible work directory")
    if not dest.exists():
        write_json(dest, spec)
    return spec


def result_path(work, job):
    code = digest(job)
    return work / "rows" / code[:2] / (code + ".json.gz")


def worker_init(work, plan_id):
    global CTX, OUT, PLAN
    OUT = work
    PLAN = plan_id
    CTX = ConfirmationContext(work / "runtime" / str(os.getpid()))


def run_group(group):
    done = failed = 0
    for job in group:
        destination = result_path(OUT, job)
        try:
            values, proof = measure(CTX, job)
            gap = old_error(job, values)
            record = {"plan": PLAN, "job": job, "observations": values, "arms": proof, "gap": gap}
            if gap > 1e-8:
                failed += 1
            else:
                done += 1
            record["sha256"] = digest(record)
            atomic_bytes(destination, gzip.compress(packed(record).encode(), mtime=0))
        except Exception as error:  # noqa: BLE001 - persist each failed job and fail the dispatch
            failed += 1
            write_json(OUT / "errors" / (digest(job) + ".json"), {"job": job, "error": repr(error)[-1200:]})
    return done, failed


def validate(record, job, plan_id):
    if (
        record["job"] != list(job)
        or record["plan"] != plan_id
        or record["sha256"] != digest({k: v for k, v in record.items() if k != "sha256"})
    ):
        raise ValueError(("Mismatched receipt", job))
    arms = record.get("arms")
    if not isinstance(arms, list) or not 1 <= len(arms) <= 2:
        raise ValueError("Missing or duplicated trial arms")
    for trace, name in zip(arms, ("base", "paid")):
        if (
            not isinstance(trace, list)
            or len(trace) != 6
            or trace[0] != name
            or not 0 < trace[1] <= 1
            or not isinstance(trace[2], str)
            or not trace[2]
            or not all(isinstance(x, str) and re.fullmatch("[0-9a-f]{64}", x) for x in trace[3:])
        ):
            raise ValueError(("Invalid program, request or policy record", job))
    if not math.isclose(math.fsum(a[1] for a in arms), 1, abs_tol=1e-12, rel_tol=0):
        raise ValueError("Incorrect trial shares")
    expected = {"reference": 88, "bard": 68} if job[-1] else {"candidate": 88}
    if set(record["observations"]) != set(expected):
        raise ValueError("Incomplete roles")
    for role, n in expected.items():
        values = record["observations"][role]
        if len(values) != 2 or any(
            len(q) != n or not all(math.isfinite(x) and -1e-9 <= x <= 1 + 1e-9 for x in q) for q in values
        ):
            raise ValueError(("Incomplete task battery", job))
    if not 0 <= record["gap"] <= 1e-8:
        raise ValueError(("Historical replay did not match", job, record["gap"]))


def run(work, workers, partitions, parts, limit=None):
    if workers < 1 or parts < 1 or not partitions or any(p < 0 or p >= parts for p in partitions):
        raise ValueError("Invalid worker count or partition")
    spec = plan(work)
    groups = {}
    for job in spec["jobs"]:
        co, k, lv, _, peer = job
        group = (co, k, tier(lv), peer)
        if int(digest(group), 16) % parts not in partitions:
            continue
        path = result_path(work, job)
        if path.exists():
            validate(read(path), job, spec["id"])
            continue
        groups.setdefault(group, []).append(job)
    queue = sorted(groups.values(), key=lambda g: (not g[0][-1], digest(g[0])))
    if limit:
        queue = queue[:limit]
    print("plan", spec["id"], "total", len(spec["jobs"]), "to run", sum(map(len, queue)), flush=True)
    if not queue:
        return
    ok = bad = 0
    with ProcessPoolExecutor(workers, initializer=worker_init, initargs=(work, spec["id"])) as pool:
        for f in as_completed([pool.submit(run_group, g) for g in queue]):
            a, b = f.result()
            ok += a
            bad += b
            print("completed", ok, "failed", bad, flush=True)
    if bad:
        raise ValueError("Unmatched or missing work. Inspect receipts before publication.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--partitions", default="0")
    parser.add_argument("--parts", type=int, default=1)
    parser.add_argument("--limit-groups", type=int)
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve()
    if work.is_relative_to(PUBLIC.resolve()) or work.is_relative_to(
        (PUBLIC.parents[1] / "homebrews").resolve()
    ):
        raise ValueError("Use an isolated public work directory")
    if args.plan:
        doc = plan(work)
        print(doc["id"], len(doc["jobs"]))
        return
    run(work, args.workers, {int(p) for p in args.partitions.split(",")}, args.parts, args.limit_groups)


if __name__ == "__main__":
    main()
