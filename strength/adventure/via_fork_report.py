"""Test a second march and a competing clock without converting an assumption into credit."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import remaining_report as before
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import via_fork as test
else:
    import via_fork as test

PUBLIC = ROOT / "docs/work-notes/second-road-20261226"
TAPE = "arrivals.jsonl.xz"
STEPS = test.intervention_trials.STEPS
OPTIONS = test.route.ARRIVAL


def siege(summary, seat, op, rule, payment, send, status, events):
    arrival, result = events
    t, health, slots, scroll, stamp = arrival
    armed, body, roll, sign, log, check = result
    require(
        armed == status[:11]
        and roll == [0, 7, 0, 0]
        and t >= payment[0] + test.FIRST_LEG
        and scroll == payment[4]
        and len(health) == len(slots) == 4
        and min(health) > 0
        and len(stamp) == 64
        and check[0] == payment[0],
        "inconsistent stage",
    )
    personal = test.play.archived.checks.terms.details(body[0])
    charges = dict(zip(test.play.RESULT, body[1], strict=True))
    saved = test.vr.base.Status.reconcile(15, personal["confirmed"], personal["loss"])
    require(
        personal["arrived"]
        and personal["patrol"] == 3
        and personal["task"] <= charges["delivery"] == int(bool(sign))
        and (not charges["woke"] or not sign or log)
        and (not personal["home"] or send),
        "unsupported outcome",
    )
    summary.update(
        trials=1,
        handoff=charges["delivery"],
        late=charges["delivery"] - personal["task"],
        heroSafe=int(bool(saved.safe & (1 << seat))),
        saved=saved.safe.bit_count(),
        dead=saved.dead.bit_count(),
        open=saved.open.bit_count(),
        returned=personal["home"],
    )
    return [t, op, rule, charges["delivery"], saved.safe, saved.dead]


def cohort(v):
    return {
        k: int(v[k])
        for k in (
            "selected",
            "reserve",
            "spentLast",
            "routed",
            "hurt",
            "wrong",
            "down",
            "entered",
            "outOfTime",
            "trials",
            "handoff",
            "late",
            "heroSafe",
            "saved",
            "dead",
            "open",
            "returned",
        )
    }


def compute(folder):
    baseline = {
        (v["grid"], int(v["index"])): v for v in data(before.PUBLIC / "stops.csv")
    }
    known = {
        (v["grid"], int(v["index"])): int(v["strong"])
        for v in data(test.aid.PUBLIC / "care.csv")
        if v["depth"] == "6"
    }
    complete = Counter()
    totals = defaultdict(Counter)
    outcomes = defaultdict(Counter)
    unique = defaultdict(set)
    paid = defaultdict(Counter)
    receipts = []
    with lzma.open(folder / TAPE) as f:
        for j, c, arms in test.cohorts():
            seed, observations = json.loads(next(f))
            require(seed == c[0], "changed opening")
            tape = {
                (i, h, g): (stamp, attempts)
                for i, h, g, stamp, attempts in observations
            }
            require(len(tape) == len(observations), "duplicate")
            for arm in arms:
                i, h, g, op, method, t, _, status, options, reserve, holder, ro = arm
                complete[g, i] += 1
                all_home = status[2] == 7
                paid[g, method].update(
                    eligible=1,
                    kept=bool(reserve),
                    withAll=all_home,
                    withAllKept=bool(all_home and reserve),
                )
                if not all_home:
                    continue
                stamp, attempts = tape.pop((i, h, g))
                require(
                    stamp == digest(arm)
                    and status[:5] == [7, 0, 7, 15, 0]
                    and status[10] == 0
                    and not (method == "scroll" and holder != op),
                    "not a joint evacuation",
                )
                for key, opt, (hp, group) in zip(
                    OPTIONS, options, attempts, strict=True
                ):
                    require(
                        opt[:3] == [t + 1, op, method]
                        and len(hp) == 4
                        and all(
                            not (p[1] and p[2]) and 0 <= p[0] <= q[3]
                            for p, q in zip(hp, ro, strict=True)
                        ),
                        "lost passenger",
                    )
                    good = opt[5] == "on"
                    require(
                        bool(group)
                        == bool(good and all(x[2] and not x[3] for x in hp)),
                        "unsourced contact",
                    )
                    probe = Counter(
                        selected=1,
                        reserve=bool(reserve),
                        spentLast=not reserve,
                        routed=good,
                        hurt=bool(opt[6]),
                        wrong=not good,
                        down=good and not group,
                        entered=bool(group),
                        outOfTime=bool(
                            group and opt[0] + test.FIRST_LEG >= test.play.book.THREAT
                        ),
                    )
                    if group:
                        require(
                            len(group) == STEPS[-1]
                            and all(a[0] == group[0][0] for a in group),
                            "rerolled approach",
                        )
                        unique[g, key, "entered"].add(seed)
                        for ix, events in enumerate(group):
                            at, _, _, success, safe, dead = siege(
                                probe,
                                c[1].index(0),
                                op,
                                key,
                                opt,
                                reserve,
                                status,
                                events,
                            )
                            if success:
                                receipts.append(
                                    {
                                        "seed": seed,
                                        "index": i,
                                        "identity": baseline[g, i]["identity"],
                                        "grid": g,
                                        "source": method,
                                        "retained": reserve,
                                        "familiarity": key,
                                        "trial": ix + 1,
                                        "clock": at,
                                        "safe": safe,
                                        "dead": dead,
                                        "rankEligible": False,
                                    }
                                )
                            if ix + 1 in STEPS:
                                outcomes[g, key, ix + 1].update(probe)
                    else:
                        for n in STEPS:
                            outcomes[g, key, n].update(probe)
                    totals[g, i, key].update(probe)
            require(not tape, "unused observations")
        require(
            not f.read(1) and all(complete[k] == v for k, v in known.items()),
            "changed roster",
        )
    lines = []
    for (g, i), earlier in baseline.items():
        for k in OPTIONS:
            v = totals[g, i, k]
            require(
                v["saved"] + v["dead"] + v["open"] == 4 * v["trials"]
                and v["trials"] == v["entered"] * STEPS[-1]
                and v["selected"] == v["entered"] + v["wrong"] + v["down"]
                and v["entered"] == v["outOfTime"]
                and v["selected"] <= complete[g, i] <= int(earlier["retreat"]),
                "wrong scope",
            )
            lines.append(
                dict(
                    grid=g,
                    index=i,
                    identity=earlier["identity"],
                    arm=k,
                    original=int(earlier["n"]),
                    withdrawn=int(earlier["retreat"]),
                    eligible=complete[g, i],
                    **cohort(v),
                    rankEligible=False,
                )
            )
    # Do not give the party that ventured back its earlier four safe
    # outcomes. Off-target transfers remain outside this observed subset.
    controls = {(v["grid"], v["arm"]): v for v in lines if v["identity"] == "Ref"}
    denominators = {}
    for x in lines:
        basis = controls[x["grid"], x["arm"]]
        require(x["original"] == basis["original"] == 572, "subgroup denominator")
        grouped = Counter(
            v["seed"]
            for v in receipts
            if (v["grid"], v["familiarity"], v["index"])
            == (x["grid"], x["arm"], x["index"])
        )
        require(
            sum(grouped.values()) == x["handoff"]
            and max(grouped.values(), default=0) <= STEPS[-1],
            "multiple handoffs",
        )
        x["successSeeds"] = len(grouped)
        x["largestSeed"] = max(grouped.values(), default=0)
        x["reference"] = basis["handoff"]
        x["change12"] = 9 * (x["handoff"] - basis["handoff"])
        x["scale"] = 12 * STEPS[-1] * x["original"]
        x["exitDelta"] = x["saved"] - 4 * x["trials"]
        x["referenceExitDelta"] = basis["saved"] - 4 * basis["trials"]
        x["netExitDelta"] = x["exitDelta"] - x["referenceExitDelta"]
        denominators[x["grid"], x["arm"]] = x["scale"]
    require(len(controls) == len(denominators) == 6, "missing comparison")
    return {
        "payments": [
            dict(grid=g, method=m, **v, rankEligible=False)
            for (g, m), v in sorted(paid.items())
        ],
        "sensitivity": [
            dict(
                grid=g,
                familiarity=k,
                repeat=n,
                **cohort(x),
                opening=len(unique[g, k, "entered"]),
                successSeeds=len(
                    {
                        q["seed"]
                        for q in receipts
                        if q["grid"] == g and q["familiarity"] == k and q["trial"] <= n
                    }
                ),
                rankEligible=False,
            )
            for (g, k, n), x in sorted(outcomes.items())
        ],
        "seats": lines,
        "deliveries": receipts,
    }


def meta(out):
    return {
        "rankEligible": False,
        "prior": sha((before.PUBLIC / "evidence.json").read_bytes()),
        "validator": sha(Path(__file__).read_bytes()),
        "sources": test.stamp(),
        "inputs": sha((out / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(test.stamp()),
        "wrong programme",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    items = compute(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in items.items()]})
        + b"\n"
    )


def verify(out=PUBLIC):
    state = json.loads((out / "evidence.json").read_bytes())
    tables = state.pop("tables")
    require(encode(state) == encode(meta(out)), "source mismatch")
    for (k, v), (name, n, pin) in zip(compute(out).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((out / name).read_bytes()) == pin
            and data(out / name) == [{s: str(q) for s, q in z.items()} for z in v],
            "changed ending",
        )
    return sum(z[1] for z in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
