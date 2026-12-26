"""Whole matching trios compared against both old parties, without scoring an unfinished day."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import margin_review
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import mine_rotation as trial
else:
    import mine_rotation as trial

PUBLIC = ROOT / "docs/work-notes/mine-groups-20261226"
FORMER = PUBLIC.parent / "volunteers-20261225" / "mine.csv.gz"
PARTIES = (*trial.FIXED, trial.ROTATION)
TOTAL = 286
CUES = (
    "noticed",
    "take",
    "pass",
    "verified",
    "direct",
    "early",
    "returned",
    "follow",
    "late",
    "mixed",
)
PANEL = "projections.json"
FIELDS = CUES[1:]
CLASSIFY = margin_review.classify


def value(a, b):
    return CLASSIFY((a, a), (b, b))


def aggregate(groups):
    tests, decision = trial.board()
    pairs = tuple(trial.supports(groups))
    require(
        len(pairs) == TOTAL + 2 and len({t for t, _ in pairs}) == len(pairs),
        "cohort",
    )
    seen = set()
    piles = list(dict.fromkeys((groups[trial.BASE], *groups.values())))
    index = {p: i for i, p in enumerate(piles)}

    @lru_cache(None)
    def team(combo, scene, feet):
        weighted = [F() for _ in CUES]
        for cards, mass in trial.weighted(combo):
            vector = trial.evidence(cards, scene, feet)
            key = (scene, feet, vector)
            if key not in seen:
                trial.crosscheck(cards, scene, feet)
                seen.add(key)
            for i, y in enumerate(vector):
                weighted[i] += mass * y
        return tuple(weighted)

    @lru_cache(None)
    def district(scene, feet):
        table = {}
        totals = {}
        details = []
        for i, choices in enumerate(piles):
            active = []
            for j, (_, firm) in enumerate(pairs):
                v = team((choices, *firm), scene, feet)
                table[i, j] = v
                if j < 2:
                    totals[i, PARTIES[j]] = dict(zip(CUES, v, strict=True))
                else:
                    active.append(v)
            require(len(active) == TOTAL, "whole denominator")
            totals[i, trial.ROTATION] = dict(
                zip(
                    CUES,
                    [sum(col) / TOTAL for col in zip(*active, strict=True)],
                    strict=True,
                )
            )
            gains = Counter()
            for j in range(2, 2 + TOTAL):
                x = table[i, j]
                ref = table[0, j]
                for q, label in enumerate(CUES):
                    gains[label + "Plus"] += int(x[q] > ref[q])
                    gains[label + "Minus"] += int(x[q] < ref[q])
                gains["recovered"] += int(x[1] < ref[1] and x[2] >= ref[2])
                gains["lostDespiteNotice"] += int(x[0] > ref[0] and x[1] < ref[1])
                gains["pickupAndProof"] += int(x[1] > ref[1] and x[3] == ref[3])
                gains["roleChange"] += int(x[2] > x[1])
                gains["reverse"] += int(x[2] > x[1] and x[2] - x[1] < ref[2] - ref[1])
            details.append(gains)
        return totals, details

    old = {
        (v["identity"], v["role"], v["variant"], v["mode"], v["case"], v["anchor"]): v
        for v in data(FORMER)
    }
    ref_scales = []
    captured = []
    output = []
    summaries = []
    for mode, test, scene, feet in tests:
        totals, details = district(scene, feet)
        for i, cell in enumerate(details):
            captured.append(
                dict(
                    mode=mode,
                    case=test,
                    profile=i,
                    trios=TOTAL,
                    **cell,
                    rankEligible=False,
                )
            )
        summary = Counter()
        for identity, choices in groups.items():
            name, role, variant = identity
            i = index[choices]
            if (mode, test) == tests[0][:2]:
                ref_scales.append(
                    {"identity": name, "role": role, "variant": variant, "profile": i}
                )
            nets = {}
            for tag in PARTIES:
                t, s = totals[i, tag], totals[0, tag]
                if tag != trial.ROTATION:
                    prev = old.pop((*identity, mode, test, tag))
                    require(
                        int(prev["feet"]) == feet
                        and all(
                            trial.previous.old.percent(x) == prev["mobile" + col]
                            for col, x in (
                                ("Pick", t["take"]),
                                ("Verified", t["verified"]),
                                ("Paper", t["direct"]),
                                ("Wait", 34 * (t["verified"] - t["direct"]) / 100),
                            )
                        ),
                        "prior mismatch",
                    )
                nets[tag] = {k: t[k] - s[k] for k in CUES}
                change = t["pass"] - t["take"]
                other = s["pass"] - s["take"]
                require(
                    change >= 0
                    and other >= 0
                    and t["direct"] <= t["early"] <= t["verified"]
                    and 0 <= t["take"] <= t["pass"] <= t["follow"] <= t["noticed"] <= 1
                    and t["returned"] <= t["follow"]
                    and t["mixed"] <= t["verified"],
                    "invented pickup",
                )
                output.append(
                    dict(
                        identity=name,
                        role=role,
                        variant=variant,
                        profile=i,
                        team=tag,
                        mode=mode,
                        case=test,
                        feet=feet,
                        **t,
                        **{k + "Net": v for k, v in nets[tag].items()},
                        delay=34 * (t["verified"] - t["direct"]),
                        withHelp=34 * (t["verified"] - t["early"]),
                        change=value(change, other),
                        recoveredPage=value(
                            t["follow"] - t["pass"], s["follow"] - s["pass"]
                        ),
                        support=value(
                            t["verified"] - t["early"], s["verified"] - s["early"]
                        ),
                        proofChange=value(
                            t["early"] - t["direct"], s["early"] - s["direct"]
                        ),
                        rankEligible=False,
                    )
                )
            if identity == trial.BASE:
                continue
            rot = nets[trial.ROTATION]
            for k in FIELDS:
                fixed = (nets["Ref"][k] + nets["Bard"][k]) / 2
                summary[k + "Silent"] += rot[k] == 0
                summary[k + "Negative"] += rot[k] < 0
                summary[k + "Sign"] += fixed * rot[k] < 0
                summary[k + "Lost"] += int(fixed != 0 and rot[k] == 0)
                summary[k + "Found"] += int(fixed == 0 and rot[k] != 0)
            summary["pickupOnly"] += rot["take"] > 0 and not rot["verified"]
            summary["pickupNetDown"] += output[-1]["change"] == "opposite-up"
            summary["meanDown"] += output[-1]["proofChange"] == "opposite-up"
            summary["recoveryDown"] += output[-1]["recoveredPage"] == "opposite-up"
            summary["verificationDown"] += output[-1]["support"] == "opposite-up"
            summary["routes"] += 1
        summaries.append(
            dict(mode=mode, case=test, feet=feet, **dict(summary), rankEligible=False)
        )
    require(
        len(old) == (2 * len(trial.previous.TESTS) - len(tests)) * len(groups) * 2
        and len(ref_scales) == len(groups),
        "missing comparison",
    )
    return {
        "roster": ref_scales,
        "routes": output,
        "trios": captured,
        "summary": summaries,
    }, {
        "geometry": decision,
        "cohorts": len(piles),
        "witnesses": len(seen),
        "groups": len(groups),
        "trios": TOTAL,
        "matched": len(output) * 2 // 3,
    }


def inputs(folder):
    trial.previous.old.sources()
    files = [
        Path(__file__),
        Path(trial.__file__),
        trial.previous.old.PINS,
        Path(trial.previous.__file__),
        FORMER,
        folder / PANEL,
    ]
    return {
        "files": {p.name: sha(p.read_bytes()) for p in files},
        "trios": [list(v) for v in trial.TRIOS],
        "rankEligible": False,
    }


def publish(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "outside checkout",
    )
    out.mkdir()
    raw = trial.read(src)
    (out / PANEL).write_bytes(raw)
    tables, checks = aggregate(trial.decode(raw))
    info = inputs(out) | {
        "checks": checks,
        "tables": [
            save(out, k, v, compress=k in ("routes", "trios"))
            for k, v in tables.items()
        ],
    }
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    print(checks)


def verify(folder=PUBLIC, src=None):
    doc = json.loads((folder / "evidence.json").read_bytes())
    counts = doc.pop("checks")
    receipts = doc.pop("tables")
    require(doc == inputs(folder), "different study")
    raw = (folder / PANEL).read_bytes()
    if src is not None:
        require(raw == trial.read(src), "unmatched opening inputs")
    tables, checks = aggregate(trial.decode(raw))
    require(counts == checks, "wrong population")
    for (name, n, h), (key, rows) in zip(receipts, tables.items(), strict=True):
        require(
            name == key + (".csv.gz" if key in ("routes", "trios") else ".csv")
            and sha((folder / name).read_bytes()) == h
            and n == len(rows)
            and data(folder / name)
            == [{k: str(v) for k, v in row.items()} for row in rows],
            "changed table",
        )
    return checks


if __name__ == "__main__":
    if sys.argv[1:2] == ["--write"]:
        publish(*map(Path, sys.argv[2:]))
    else:
        print(verify(*map(Path, sys.argv[1:])))
