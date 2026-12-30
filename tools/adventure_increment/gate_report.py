"""Full 1E receipt audit. An observed equal trace is not a reusable grant."""

import json, gzip
from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction as F
from time import perf_counter_ns as now
from itertools import groupby
import lzma, sys, hashlib
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.adventure.volunteer_confirm import fresh
from totals import table, load
from field_report import guarded, compare_trace
from gate_pool import key
from door_audit import all_rows
from stage_opening import SUB
from cast_ledger import check


def compare_trials(root, labels):
    records = []
    proof = None
    for label in labels:
        path = root / (label + "-data")
        pack = load(path / "done.json")
        if proof is None:
            proof = list(all_rows(path))
        else:
            require(proof == list(all_rows(path)), ("changed opening", label))
        records.append(dict(name=label, trial=pack, clock=guarded(root, label)))
    return records


def per_trial(index, actor, ruler, branch):
    require(sum(F(q["weight"]) for q, _ in branch) == 1, "mass")
    weights = Counter()
    traces = []
    decisions = []
    cash = []
    witnesses = []
    for q, r in branch:
        require(
            q["role"] == actor and q["index"] == index and q["ruler"] == ruler,
            "assignment",
        )
        require(
            len(r["final"]) == 4
            and set(r["departed"]) <= set(r["entered"])
            and (len(r["entered"]) == 4) == bool(r["figures"][0])
            and all(z["due"] < z["end"] and z["awakened"] for z in r["resumed"]),
            "unverified end",
        )

        ledger = check(q, r)
        personal = r["personal"]
        x = F(q["weight"])
        pos = q["hero"]
        slots = tuple(
            a - b for a, b in zip(r["starts"][pos][4], r["final"][pos][4], strict=True)
        )
        require(all(n >= 0 for n in slots), "unknown refresh")
        spent = sum(slots)
        actor_id = "seat" + str(pos)
        confirmed = [v for v in ledger if v[1] == actor_id and v[-1]]
        require(sum(v[4] == "slot" for v in confirmed) == spent, "unattributed spend")
        for name in (
            "Cure Wounds",
            "Magic Missile",
            "Ray of Frost",
            "Sacred Flame",
            "Eldritch Blast",
        ):
            require(
                sum(v[3] == name for v in confirmed) == personal.get(name, 0),
                "cast not reflected in actions",
            )
        for k, value in dict(
            minimum=F(r["figures"][0], 2),
            maximum=F(r["figures"][1], 2),
            entered=len(r["entered"]) == 4,
            out=r["figures"][0] == 2,
            pending=r["figures"][0] != r["figures"][1],
            recover=len(r["resumed"]),
            dead=len(r["dead"]),
            seconds=r["clock"],
            slots=spent,
        ).items():
            weights[k] += x * value
        for k in (
            "Cure Wounds",
            "Magic Missile",
            "Preserve Life",
            "potent",
            "expanded",
            "second-wind",
            "surge-dash",
            "athlete",
            "Ray of Frost",
        ):
            weights[k] += x * personal.get(k, 0)
        weights["Healing Word"] += x * sum(
            e[1] == "seat" + str(pos) and e[3] == "Healing Word" and e[-1]
            for e in ledger
        )
        traces.append(r["steps"])
        decisions.append([s for s in r["steps"] if s[2] == "pc-decision"])
        cash.append(r["payments"])
        witnesses.append(
            [
                q["picks"][q["hero"]],
                str(x),
                digest(r),
                r["journal"],
                r["payments"],
                r["figures"],
                r["clock"],
                len(r["dead"]),
                personal,
                slots,
            ]
        )
    paths = {
        k: len(set(map(digest, v)))
        for k, v in (("decisions", decisions), ("events", traces), ("payments", cash))
    }
    paths.update(
        worlds=len(branch),
        firstDifference=compare_trace(decisions) if paths["decisions"] > 1 else None,
    )
    return weights, paths, witnesses


def report(root, deck, out, labels):
    started = now()
    planned = load(deck / "all.json")
    basis = digest(planned)
    require(
        len(planned) == 12584 and len({key(q) for q in planned}) == len(planned),
        "cohort",
    )
    records = []
    seen = set()
    by = defaultdict(Counter)
    paid = defaultdict(Counter)
    observations = defaultdict(Counter)
    first = {}
    timings = {}
    anchors = fresh()
    for label in labels:
        before = now()
        folder = root / (label + "-data")
        r = load(folder / "done.json")
        issued = (
            {r["group"]}
            if r["group"] != "baselines"
            else {"Ref", "Fighter", "Wizard", "Cleric"}
        )
        require(
            not issued & seen
            and (r["earlier"] == 0 or r["group"] == "baselines")
            and r["source"]
            == hashlib.sha256((deck / "run.mjs").read_bytes()).hexdigest(),
            "stale program",
        )
        planned0 = [q for q in planned if q["role"] in issued]
        interrupted = None
        if r["earlier"]:
            stale = load(root / (label + "-prior.json"))
            packets = dict(stale["packets"])
            require(
                stale["accepted"] == len(packets) == r["earlier"]
                and stale["program"] == r["program"]
                and stale["source"] == r["source"]
                and not stale["rankEligible"],
                "interrupted evidence mismatch",
            )
            batches = 0
            for i, proof in packets.items():
                part = json.loads(gzip.decompress((folder / f"{i}.gz").read_bytes()))
                original = planned0[i : i + r["batch"]]
                require(
                    i % r["batch"] == 0
                    and original
                    and [x[0] for x in part["rows"]] == original
                    and part["proof"] == proof == digest(part["rows"])
                    and digest([original, r["program"], r["source"], "no", "fixed"])
                    == part["claim"],
                    "unverified recovery",
                )
                batches += len(original)
            interrupted = dict(
                lastObservation=stale["last"],
                verifiedRows=batches,
                signature=digest(stale),
                reused=list(sorted(packets)),
                fullWallKnown=False,
            )
        expect = iter(planned0)
        seen |= issued
        action = defaultdict(list)
        for (i, role), group in groupby(
            all_rows(folder), lambda row: (row[0]["index"], row[0]["role"])
        ):
            collect = defaultdict(list)
            for q, result in group:
                require(
                    q == next(expect)
                    and q["seed"] == anchors[i][0]
                    and q["hero"] == anchors[i][1].index(0),
                    "mismatched receipt",
                )
                collect[q["ruler"]].append((q, result))
            require(set(collect) == {"square", "alternating"}, "missing ruler")
            for ruler, branch in collect.items():
                values, paths, witnesses = per_trial(i, role, ruler, branch)
                k = role, ruler, i // 286
                by[k].update(values)
                paid[k]["starts"] += 1
                for field in ("worlds", "decisions", "events", "payments"):
                    paid[k][field] += paths[field]
                if paths["firstDifference"] is not None:
                    paid[k]["different"] += 1
                    positions = paths["firstDifference"]
                    first.setdefault(k, [i, positions])
                    observations[k][positions] += 1
                for q, result in branch:
                    action[role, ruler, q["picks"][q["hero"]]].append(
                        digest([s for s in result["steps"] if s[2] == "pc-decision"])
                    )
                records.append([i, role, ruler, paths, witnesses])
        require(
            next(expect, None) is None and len(planned0) == r["size"],
            "incomplete stream",
        )
        for role in issued:
            for ruler in ("square", "alternating"):
                signatures = [
                    digest(arr)
                    for (who, mode, _), arr in action.items()
                    if who == role and mode == ruler and len(arr) == 572
                ]
                require(len(signatures) in (1, 2), "incomplete profile")
                for wave in (0, 1):
                    paid[role, ruler, wave]["totalTraceClasses"] = len(set(signatures))
        timings[label] = dict(
            recheck=now() - before,
            guard=guarded(root, label),
            signed=r,
            interrupted=interrupted,
        )
    require(
        seen == {"Fighter", "Cleric", "Wizard", "Ref", *SUB}
        and len({v["signed"]["program"] for v in timings.values()}) == 1,
        "mix",
    )
    rows = []
    for k, counts in sorted(by.items()):
        require(paid[k]["starts"] == 286, "missing opening")
        name, mode, wave = k
        row = dict(
            identity=name,
            ruler=mode,
            batch=wave,
            **{field: str(x) for field, x in counts.items()},
        )
        row.update(
            **{
                field: paid[k][field]
                for field in (
                    "worlds",
                    "decisions",
                    "events",
                    "payments",
                    "different",
                    "totalTraceClasses",
                )
            }
        )
        rows.append(row)
    proof = dict(
        schema=1,
        rankEligible=False,
        source=basis,
        summary=rows,
        opened=digest(anchors),
        timings=timings,
        ordered=records,
        first=[
            [*k, first[k], sorted(v.items())] for k, v in sorted(observations.items())
        ],
        elapsed=now() - started,
    )
    table(out / "gate.csv", rows)
    differences = []
    for actor in SUB:
        for mode in ("square", "alternating"):
            for cohort in ((0,), (1,), (0, 1)):

                def bounds(role, cohort=cohort, mode=mode):
                    return [
                        sum(by[role, mode, part][key] for part in cohort)
                        / (286 * len(cohort))
                        for key in ("minimum", "maximum")
                    ]

                a, b = bounds(actor)
                for other in (actor.partition("/")[0], "Ref"):
                    c, d = bounds(other)
                    require(
                        0 <= a <= b <= 1 and 0 <= c <= d <= 1, "bad completion interval"
                    )
                    differences.append(
                        dict(
                            actor=actor,
                            ruler=mode,
                            batch="both" if len(cohort) == 2 else str(cohort[0]),
                            comparison=other,
                            confirmedMin=str(a),
                            possibleMax=str(b),
                            controlMin=str(c),
                            controlMax=str(d),
                            deltaMinPP=float(100 * (a - d)),
                            deltaMaxPP=float(100 * (b - c)),
                            confirmedDifferencePP=float(100 * (a - c)),
                            rankEligible=False,
                        )
                    )
    table(out / "gate-bounds.csv", differences)
    (out / "gate.json.xz").write_bytes(lzma.compress(encode(proof), preset=2))
    print(len(records), seen, proof["elapsed"] / 1e9)
    for label, t in timings.items():
        print(label, t["guard"]["wall"] / 1e9, t["guard"]["active"] / 1e9)


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:4]), sys.argv[4:])
