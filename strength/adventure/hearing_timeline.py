"""Evaluate testimony on the same hands that found the note, without multiplying population averages."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import mine_rotation as earlier
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import hearing_chain as live
    from . import hearing_report as reference
else:
    import hearing_chain as live
    import hearing_report as reference

PUBLIC = ROOT / "docs/work-notes/testimony-20261226"
TIMING = ("one", "two", "four", "note")
WINDOWS = ("take", "pass", "returned", "follow")
NUMBERS = (1, 2, 6, 7)
METRICS = live.METRICS
SIZE = 286


def pocket(raw):
    roster = earlier.decode((reference.base.PUBLIC / reference.base.PANEL).read_bytes())
    rules = reference.stock.prepare(raw)
    payments = {}
    for name, choices in rules.items():
        [payments[name]] = {p.supply for p, _ in choices}
    keys = {k: (v, payments[k]) for k, v in roster.items()}
    ordering = list(dict.fromkeys([keys[earlier.BASE], *keys.values()]))
    profiles = {key: ordering.index(s) for key, s in keys.items()}
    return ordering, profiles, keys


def bundle(people, alive, proof):
    return tuple(
        sorted(
            reference.stock.Person(max((h.speak, h.press), key=earlier.priority), s)
            for h, s in zip(people, alive, strict=True)
        )
    ), proof


def families(pack, crews, scene, feet):
    key = Counter()
    for members in crews:
        all_hands = (pack, *members)
        plays, assignments = zip(*all_hands, strict=True)
        for crew, w in earlier.weighted(plays):
            proof = earlier.evidence(crew, scene, feet)
            group, values = bundle(crew, assignments, tuple(proof[j] for j in NUMBERS))
            key[group, values] += w
    require(sum(key.values()) == SIZE, "lost positions")
    return key


def combine(pairs, simbon, active):
    # Three one-check windows at most: an initial statement, a different
    # question and a separate defense. Four is a stress control instead.
    one = Counter()
    saved = []
    for (team, values), mass in pairs.items():
        sessions = [
            live.conversation(team, k, simbon, active) for k in live.rules.BREADTH
        ]
        for style, stats in zip(TIMING[:3], sessions, strict=True):
            for m, x in zip(METRICS, stats, strict=True):
                one[style, m] += mass * x
        saved.append((sessions[0], sessions[1], values, mass))
    out = {k: tuple(one[k, v] / SIZE for v in METRICS) for k in TIMING[:3]}
    # Only the preannounced physical-evidence control can add a second
    # opportunity. No knowledge of a failed die is required to sign up.
    for col, d in enumerate(WINDOWS):
        record = Counter()
        for a, b, have, mass in saved:
            [(i, x), (j, y)] = live.timeline("note", have[col])
            require((i, j) == (1, 2) and x + y == 1, "branches")
            for k, (m, n) in enumerate(zip(a, b, strict=True)):
                record[k] += mass * (m * x + n * y)
        out[d] = tuple(record[k] / SIZE for k in range(len(METRICS)))
        require(out["one"][1] <= out[d][1] <= out["two"][1], "different first attempt")
    return out


def compute(from_):
    raw = (from_ / reference.BUDGET).read_bytes()
    templates, identity, key = pocket(raw)
    names = {}
    for who, i in identity.items():
        names.setdefault(i, who)
    prior = {
        (
            z["identity"],
            z["role"],
            z["variant"],
            int(z["voices"]),
            z["method"] == "ready",
        ): F(z["success"])
        for z in data(from_ / "cases.csv.gz")
        if z["method"] in ("checks", "ready")
    }
    parties = [tuple(key[x, "base", ""] for x in trio) for trio in earlier.TRIOS]
    panel, decision = earlier.board()
    scenes = list(dict.fromkeys((n, sc) for _, _, sc, n in panel))
    geography = {(g, loc): (n, 1 + scenes.index((n, sc))) for g, loc, sc, n in panel}
    details = []
    keys = []
    summaries = []
    for who, i in identity.items():
        keys.append(
            {
                "identity": who[0],
                "role": who[1],
                "variant": who[2],
                "profile": i,
                "rankEligible": False,
            }
        )
    for phase, (feet, scene) in enumerate(scenes, 1):
        observed = {}
        for i, pack in enumerate(templates):
            groups = families(pack, parties, scene, feet)
            for simbon, ready in product((True, False), repeat=2):
                scenarios = combine(groups, simbon, ready)
                for plan, stats in scenarios.items():
                    if phase != 1 and plan in TIMING[:3]:
                        continue
                    if simbon and plan in TIMING[:3]:
                        n = live.rules.BREADTH[TIMING.index(plan)]
                        require(
                            stats[1] == prior[*names[i], n, ready],
                            "lost independent control",
                        )
                    selected = feet if plan not in TIMING[:3] else 0
                    observed[i, simbon, ready, plan] = stats
                    ref = observed[0, simbon, ready, plan]
                    require(0 <= stats[1] <= stats[0] <= 1, "invalid conclusion")
                    details.append(
                        dict(
                            profile=i,
                            simbon=int(simbon),
                            stock=int(ready),
                            feet=selected,
                            stage=phase if selected else 0,
                            plan=plan,
                            **dict(zip(METRICS, stats, strict=True)),
                            ref=ref[1],
                            net=stats[1] - ref[1],
                            rankEligible=False,
                        )
                    )
        for simbon, plan in product(
            (True, False), WINDOWS if phase != 1 else (*TIMING[:3], *WINDOWS)
        ):
            rows = Counter()
            ref = observed[0, simbon, True, plan][1]
            earlier_ref = observed[0, simbon, False, plan][1]
            for person, i in identity.items():
                if person == earlier.BASE:
                    continue
                p = observed[i, simbon, True, plan][1]
                old = observed[i, simbon, False, plan][1]
                rows["higher"] += int(p > ref)
                rows["negative"] += int(p < ref)
                rows["upFromLoss"] += int(p > ref and old < earlier_ref)
                rows["nearlyCertain"] += int(p >= F(99, 100))
                rows["certain"] += int(p == 1)
                rows["reverse"] += int((p - old) * (p - old - ref + earlier_ref) < 0)
                rows["worse"] += p < old
            summaries.append(
                dict(
                    feet=feet if plan in WINDOWS else 0,
                    stage=phase if plan in WINDOWS else 0,
                    simbon=int(simbon),
                    plan=plan,
                    old=earlier_ref,
                    ref=ref,
                    **rows,
                    rankEligible=False,
                )
            )
    return {
        "profiles": keys,
        "results": details,
        "summary": summaries,
        "paths": [
            {
                "mode": k[0],
                "location": k[1],
                "cost": v[0],
                "stage": v[1],
                "primary": int(k[0] == decision["primary"]),
                "rankEligible": False,
            }
            for k, v in geography.items()
        ],
    }


def metadata(from_):
    return {
        "inputs": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(live.__file__),
                Path(earlier.__file__),
                from_ / "evidence.json",
                from_ / reference.BUDGET,
                from_ / "cases.csv.gz",
            )
        },
        "rankEligible": False,
    }


def publish(from_, folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    folder.mkdir()
    tables = compute(from_)
    mark = metadata(from_) | {
        "tables": [
            save(folder, k, v, compress=k == "results") for k, v in tables.items()
        ]
    }
    (folder / "evidence.json").write_bytes(encode(mark) + b"\n")
    print({k: len(t) for k, t in tables.items()})


def verify(folder=PUBLIC, from_=reference.PUBLIC):
    doc = json.loads((folder / "evidence.json").read_bytes())
    tables = doc.pop("tables")
    require(doc == metadata(from_), "wrong support")
    outcomes = compute(from_)
    for (k, rows), (name, n, h) in zip(outcomes.items(), tables, strict=True):
        require(
            name == k + (".csv.gz" if k == "results" else ".csv")
            and n == len(rows)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{key: str(y) for key, y in x.items()} for x in rows],
            "wrong timeline",
        )
    return {k: len(s) for k, s in outcomes.items()}


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
