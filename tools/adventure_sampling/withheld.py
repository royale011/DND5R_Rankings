"""An external subject panel. First or last eligible identity in lexical order in each frozen class."""

import json
import lzma
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import budget_score as score
import locked
import play_budget as pb

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.function import cold
from strength.function.core import tier
from strength.holdout import decisions, preparation
from strength.percentiles import approved
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def identities(final=False):
    classes = defaultdict(list)
    for p in approved()[0]["official_subclasses"]:
        k = p["identity"]
        if k not in pb.SUBJECTS and k in decisions()[0]:
            classes[p["class"]].append(k)
    result = tuple((max if final else min)(classes[k]) for k in sorted(classes))
    if final:
        require(set(result).isdisjoint(identities()), "follow-up overlap")
    require(
        len(set(result)) == 13 and set(result).isdisjoint(pb.SUBJECTS),
        "validation overlap",
    )
    return result


def create(home, i, subject, final=False):
    origin = home / f"work-{i}"
    require(identities(final)[i] == subject, "unexpected selection")
    with cold.Cold(origin) as ctx:
        for arm in locked.shares(ctx, subject):
            ctx.current_arm = arm
            for lv in range(1, 21):
                plan = preparation(subject, lv, arm)
                ctx.plans[subject, tier(lv), arm] = plan
                old, new, s, q = locked.inputs(origin, lv, subject, ctx)
                require(plan == (q or "original"), "different previous choice")
                locked.archive(home / arm, old, new, s, subject, lv, i, q)
        (origin / "shares.json").write_bytes(encode(locked.shares(ctx, subject)))


def build(home, final=False):
    locked.scratch(home)
    for arm in locked.ARMS:
        (home / arm / "packets").mkdir(exist_ok=True, parents=True)
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                "worker",
                str(home),
                str(i),
                name,
                str(int(final)),
            ],
            timeout=900,
        )
        for i, name in enumerate(identities(final))
    ]
    for r in run_jobs(jobs, 12):
        require(
            not r.exitcode and not r.error and not r.timed_out,
            r.stderr.decode(errors="replace")[-650:],
        )
    weights = {}
    for i, k in enumerate(identities(final)):
        origin = home / f"work-{i}"
        weights[k] = json.loads((origin / "shares.json").read_bytes())
        for p in (origin / "revision").iterdir():
            for arm in weights[k]:
                dest = home / arm / "revision" / p.name
                if not dest.exists():
                    shutil.copytree(p, dest)
    (home / "shares.json").write_bytes(encode(weights))


def run(home, target, final=False):
    if not (home / "shares.json").exists():
        build(home, final)
    panels = pb.data(pb.FROZEN.with_name("reference.json.xz"))["entries"]
    values = []
    for records in panels.values():
        for record in records:
            key, lv = record["key"], record["level"]
            if key not in identities(final):
                continue
            require(record["co"] == 0, "different sample family")
            i = identities(final).index(key)
            for arm, w, runner, cells in record["total"]:
                p = home / arm / "packets" / f"{i:02}-{lv:02}.gz"
                require(pb.paired.read(p)["after"] == runner, "rule change")
                rows = [
                    {
                        "day": d,
                        "team": t,
                        "seed": s,
                        "published": v,
                        "actions": [None, None, [policy, route]],
                    }
                    for d, t, s, v, policy, route in cells
                ]
                values.append(
                    {
                        "proof": {
                            "identity": key,
                            "level": lv,
                            "arm": arm,
                            "source": checksum(p),
                        },
                        "rows": rows,
                    }
                )
    pb.observed_cost(pb.public(home), range(13), {"entries": values}, target, "held")
    print("ready")


def dataset(home, bench, account, final=False):
    body = pb.data(bench / ("extra" if final else "held") / "blocks.xz")
    anchors = score.raw_index(body)
    standard = score.raw_index(pb.data(bench / "full/blocks.xz"))
    anchors.update({k: v for k, v in standard.items() if k[0] == 99})
    weights = json.loads((home / "shares.json").read_bytes())
    plans, curves = score.basis(account, identities(final), weights)
    return plans, curves, anchors, body


def report(home, bench, account, out, final=False):
    plans, curves, anchors, body = dataset(home, bench, account, final)
    fields = score.report(score.world(plans, curves, anchors), plans, curves, out)
    meta = {
        "plans": [
            [
                v.code,
                v.name,
                {a: str(w) for a, w in v.shares.items()},
                v.other,
                v.offset,
            ]
            for v in plans
        ],
        "full": body,
        "rankEligible": False,
    }
    (out / "benchmark.json.xz").write_bytes(lzma.compress(encode(meta)))
    import csv

    with pb.FROZEN.with_name("reference.csv").open(encoding="utf-8-sig") as f:
        check = {(r["身份"], int(r["阶段"])): r for r in csv.DictReader(f)}
    for r in fields:
        a = check[r["identity"], r["tier"]]
        require(
            abs(r["fullScore"] - float(a["旧分"]) - float(a["变化"])) < 1.01e-6
            and r["goal"] == a["固定界线对照"],
            "different held score",
        )
    print("sealed")


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        create(Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4], bool(int(sys.argv[5])))
    elif sys.argv[1] in ("run", "follow"):
        run(*map(Path, sys.argv[2:]), final=sys.argv[1] == "follow")
    else:
        report(*map(Path, sys.argv[2:]), final=sys.argv[1] == "check-follow")
