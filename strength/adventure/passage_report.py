"""Run-level receipts and matched differences for an explicit, conditional capability."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import exit_report as prior
from . import passage_audit as audit
from . import passage_evidence as bank
from . import passage_futures as futures
from . import passage_score as score
from . import survival_score as life
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode

HEAD = ("arm", "cohort", "layout", "care", "seat", "plan")
FIELDS = (
    "runs",
    "stopped",
    "mage",
    "crossed",
    "immediate",
    "next-turn",
    "last-attempt",
    "unproved",
    "eligible",
    "together",
    "triple",
    "incompatible",
    "allSafe",
    "deaths",
    "changedLife",
    "changedPayment",
    "extra",
    "extraAlly",
    "preReturn",
    "afterReturn",
    "shellStillActive",
)
CHANGE = (
    "stopRollChanged",
    "gainedStop",
    "lostStop",
    "gainedExit",
    "lostExit",
    "gainedProof",
    "lostProof",
    "gainedMage",
    "lostMage",
    "gainedAllSafe",
    "lostAllSafe",
)
FILES = (
    "passage_trials.py",
    "passage_orders.mjs",
    "passage_score.py",
    "passage_audit.py",
    "passage_matched.py",
    "passage_edition.py",
    "passage_programs.json",
    "passage_windows.mjs",
    "passage_rogue.mjs",
    "passage_evidence.py",
    "passage_report.py",
    "card_contracts.mjs",
    "passage_targets.json",
    "passage_futures.py",
    "passage_futures.mjs",
)


def stats(arm, q, name, branches, original, continuation):
    b = branches[name]
    a = b["observation"]
    audit.check_scope(q, name, b, continuation)
    side, features, withAlly = audit.vessel(q, arm, a)
    award = score.evaluate(q, name, branches, continuation)
    record, codes, alive = original
    require(award.history == digest(a), "replaced the party")
    w = continuation["observation"] if continuation else None
    possible = bool(w and w["withdrawal"]["all"])
    conflict = (
        possible
        and not record["crossed"]
        and record["mageStopped"]
        and w["objective"]["mageFree"]
    )
    proved = bool(award.proof)
    earned = record["crossed"] or proved
    require(
        not proved
        or (
            not record["crossed"]
            and not q["blocked"]
            and award.verified == award.actual + score.DOOR
        ),
        "duplicate or blocked award",
    )
    deltaLife = deltaPaid = False
    if proved:
        witness = (
            score.wait(name, b, branches)["observation"]
            if award.source == "next-turn"
            else w
        )
        require(
            award.proof == digest(witness) and witness["withdrawal"]["all"],
            "unbound witness",
        )
        deltaLife = any(
            m[3] != n[3] for m, n in zip(a["end"], witness["end"], strict=True)
        )
        deltaPaid = any(
            m[7] != n[7] for m, n in zip(a["end"], witness["end"], strict=True)
        )
    both = earned and record["disabled"]
    triple = both and record["mageStopped"]
    require(
        award.verified
        == score.DOOR * (earned + record["disabled"]) + 15 * record["mageStopped"],
        "wrong score",
    )
    metrics = (
        1,
        record["disabled"],
        record["mageStopped"],
        record["crossed"],
        *[
            award.source == x
            for x in ("immediate", "next-turn", "last-attempt", "unproved")
        ],
        earned,
        both,
        triple,
        conflict,
        record["allSafe"],
        record["deaths"],
        deltaLife,
        deltaPaid,
        features,
        withAlly,
        side == "shell",
        side == "body",
        side == "shell" and not record["disabled"],
    )
    anchor = score.trials.anchor(name, b)
    at = 6 * anchor["t"] if anchor else None
    data = [
        q["seed"],
        at,
        award.source,
        int(record["disabled"]),
        int(record["mageStopped"]),
        int(record["crossed"]),
        int(conflict),
        float(award.actual),
        float(award.verified),
        codes,
        record["deaths"],
        int(deltaLife),
        int(deltaPaid),
        side,
        features,
    ]
    return (
        dict(zip(FIELDS, metrics, strict=True)),
        (award.actual, award.verified, *alive),
        data,
    )


def difference(u, v):
    return [u[0] - v[0], u[1] - v[1], *life.compare(u[2:], v[2:])]


def render(pairs, extras):
    selected = {}
    archive = bank.Writer()
    signatures = defaultdict(list)
    totals = defaultdict(Counter)
    measures = defaultdict(list)
    impacts = defaultdict(Counter)
    effects = defaultdict(list)
    deltas = defaultdict(list)
    counts = Counter()
    mates = {}
    cases = [
        [
            *HEAD,
            "seed",
            "forkSeconds",
            "source",
            "stopped",
            "mage",
            "crossed",
            "incompatible",
            "observed",
            "verified",
            "terminal",
            "deaths",
            "changedLife",
            "changedPayment",
            "vessel",
            "featureUses",
        ]
    ]
    for q, pair in pairs:
        cohort = q["cohort"]
        layout = q["layout"]
        care = q["plan"]
        seat = "Ref" if q["control"] else "Cleric"
        archive.add(q, pair)
        for label in futures.CASES:
            if (
                q["seed"] == futures.CASES[label][0]
                and q == futures.case(label)[0]
                and "plain" in pair
            ):
                selected[label] = pair
        current = {}
        for arm, item in pair.items():
            signatures[arm].append(bank.signature(q, arm, item))
            main = item["main"]
            actual = prior.compare(q, main)
            _, refs = score.trials.select(main)
            for probe in item["result"].values():
                audit.vessel(q, arm, probe["observation"])
            counts[arm + "Replays"] += len(item["result"])
            counts[arm + "Routes"] += len(main)
            for name, b in main.items():
                tag = arm, cohort, layout, care, seat, name
                pick = item["result"].get(refs.get(name))
                m, s, data = stats(arm, q, name, main, actual[name], pick)
                current[arm, name] = m, s
                totals[tag].update(m)
                measures[tag].append(s)
                cases.append([*tag, *data])
                key = (arm, cohort, layout, care, name, q["seed"])
                if q["control"]:
                    original, points = mates.pop(key)
                    deltas[key[:-1]].append(
                        [
                            *difference(points, s),
                            *[
                                100 * (original[n] - m[n])
                                for n in (
                                    "stopped",
                                    "mage",
                                    "crossed",
                                    "eligible",
                                    "allSafe",
                                )
                            ],
                        ]
                    )
                else:
                    require(key not in mates, "duplicate original")
                    mates[key] = m, s
        left, right = pair
        matched = left == "without"
        for name in bank.PLANS:
            a = pair[left]["main"][name]["observation"]
            b = pair[right]["main"][name]["observation"]
            audit.compare(a, b, matched)
            m, u = current[left, name]
            n, v = current[right, name]
            k = ("window" if matched else "shared", cohort, layout, care, seat, name)
            different = [audit.before_stop(a) != audit.before_stop(b)]
            for key in ("stopped", "crossed", "eligible", "mage", "allSafe"):
                different.extend([not m[key] and n[key], m[key] and not n[key]])
            impacts[k].update(dict(zip(CHANGE, different, strict=True)))
            effects[k].append(difference(v, u))
    require(not mates, "unpaired conditions")
    for n, expected in [
        ("plain", 1568),
        ("vessel", 1568),
        ("without", 800),
        ("with", 800),
    ]:
        require(len(signatures[n]) == expected, "missing cohort")
    groups = [
        [*HEAD, *FIELDS, "observedMean", "verifiedMean", "survivalLow", "survivalHigh"]
    ]
    for tag, m in sorted(totals.items()):
        require(
            m["runs"] == m["eligible"] + m["unproved"]
            and m["eligible"]
            == sum(m[n] for n in ("crossed", "immediate", "last-attempt", "next-turn")),
            "missing claims",
        )
        groups.append([*tag, *[int(m[k]) for k in FIELDS], *prior.mean(measures[tag])])
    net = [
        [
            "arm",
            "cohort",
            "layout",
            "care",
            "plan",
            "pairs",
            "observedNet",
            "verifiedNet",
            "survivalLow",
            "survivalHigh",
            "stopPP",
            "magePP",
            "crossedPP",
            "eligiblePP",
            "allSafePP",
        ]
    ]
    for k, v in sorted(deltas.items()):
        net.append([*k, len(v), *prior.mean(v)])
    paired = [
        [
            "streams",
            *HEAD[1:],
            "pairs",
            *CHANGE,
            "observedDelta",
            "verifiedDelta",
            "survivalLow",
            "survivalHigh",
        ]
    ]
    for k, m in sorted(impacts.items()):
        paired.append(
            [*k, len(effects[k]), *[int(m[n]) for n in CHANGE], *prior.mean(effects[k])]
        )
    meta = {
        "rankEligible": False,
        "formalScore": None,
        "counts": dict(counts),
        "routes": len(cases) - 1,
        "receipts": {k: digest(v) for k, v in signatures.items()},
        "sources": {k: sha((HERE / k).read_bytes()) for k in FILES + prior.FILES},
    }
    timecourse = futures.report(archive, selected, extras)
    data = {
        **timecourse,
        **archive.files(),
        "groups.csv": table(groups),
        "net.csv": table(net),
        "pairs.csv": table(paired),
        "cases.csv": table(cases),
        "inputs.json": encode(bank.header()),
    }
    meta["files"] = {n: sha(v) for n, v in data.items()}
    data["summary.json"] = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode()
    return data


def verify(where=bank.PUBLIC):
    files = render(bank.restore(where), futures.restore(where))
    require(
        {p.name for p in where.iterdir()} == set(files)
        and all((where / n).read_bytes() == v for n, v in files.items()),
        "changed passage evidence",
    )
    return json.loads(files["summary.json"])


def generate(work, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "fresh external destination required",
    )
    files = render(bank.raw(work), futures.raw(work))
    for n, v in files.items():
        write(out / n, v)
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", type=Path, nargs=2, metavar=("ARCHIVE", "REPORT"))
    parser.add_argument("--verify", type=Path, default=bank.PUBLIC)
    args = parser.parse_args()
    meta = generate(*args.generate) if args.generate else verify(args.verify)
    print(meta["routes"], meta["counts"])
