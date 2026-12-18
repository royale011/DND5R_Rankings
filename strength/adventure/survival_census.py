"""Condense original-day terminal observations without calling them verified evacuations."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

from . import survival_score as score
from . import survival_trials as trials
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write
from .stone_days import lines
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/survival-screen-20261214"
N = trials.SAMPLES
ORIGINAL = "2ee810dc54c51d2399ade481a6b6ab59c3d666156f18c29c458325562f3c34f2"
PARTS = ("task", "survival", "uniform10", "uniform20", "protected10", "protected20")
PROGRAMS = ("survival_census.py", "survival_score.py", "survival_trials.py")


@cache
def ratio(x):
    require(type(x) in (int, float) and 0 <= x <= 1 + 1e-9, "invalid task result")
    exact = F(x).limit_denominator(10**6)
    require(
        abs(float(exact) - x) < 1e-10 and 0 <= exact <= 1, "unknown scoring denominator"
    )
    return exact


def reduce_side(side):
    policy, route, rows = side
    require(
        len(rows) == N
        and policy in (0, 1, 2, 3)
        and len(route) == 3
        and route[0] == 0
        and all(isinstance(v, bool) for v in route[1:]),
        "missing decision",
    )
    flags = Counter()
    outcomes = Counter()
    for value, state in rows:
        require(len(state) == 4 and set(state) <= set("ADSU?"), "invalid condition")
        flags.update(state)
        outcomes[value] += 1
    m = sum(ratio(v) * n for v, n in outcomes.items()) * 100 / N
    heroes = Counter(s[0] for _, s in rows)
    return (
        policy + 4 * int(route[1]) + 8 * int(route[2]),
        m.numerator,
        m.denominator,
        *(flags[k] for k in "ADSU?"),
        heroes["A"],
        heroes["D"],
        sum(s == "AAAA" for _, s in rows),
        sum("D" in s for _, s in rows),
        sum("A" not in s and "?" not in s for _, s in rows),
        sum(s == "DDDD" for _, s in rows),
    )


def read_plan(root):
    path = root / "plan.json"
    plan = json.loads(path.read_bytes())
    require(
        plan["pilot"] is False
        and plan["rankEligible"] is False
        and plan["samples"] == N
        and plan["screen"] == trials.SCREEN
        and plan["runner"] == sha((HERE / "survival_trials.py").read_bytes()),
        "pilot or outdated execution",
    )
    return plan


def verify_programs(root, examples):
    from strength.function.cold_context import Cold

    with TemporaryDirectory() as tmp, Cold(Path(tmp)) as ctx:
        ctx.root = root / "cards"
        runs = {}
        for target in examples:
            r = trials.observe_one(ctx, target["entry"], runs, True)
            require(
                r.pop("control") and digest(r) == digest(target),
                "replayed observation differs",
            )


def pack(root):
    plan = read_plan(root)
    run = digest(plan)
    coords = []
    programs = {}
    refs = {}
    editions = {}
    for entry in plan["entries"]:
        f = root / "observations" / (digest(entry) + ".json.gz")
        raw = json.loads(gzip.decompress(f.read_bytes()))
        r = raw["result"]
        require(
            raw["run"] == run
            and digest(r) == raw["proof"]
            and r["entry"] == entry
            and r["rankEligible"] is False,
            "incorrect raw observation",
        )
        program = (r["kind"], r["program"], r["driver"])
        ix = editions.setdefault(program, len(editions))
        selected = ix not in programs
        # Worker-local caches affect only which additional checks ran in
        # parallel. Retain one fixed, independently repeated control per
        # executable, so changing the worker count cannot change a table.
        r.pop("control")
        if selected:
            programs[ix] = r
        lv = entry[2]
        first = 5 * ((lv >= 5) + (lv >= 11) + (lv >= 17))
        ids = []
        for n, (i, team, seed, train, *arms) in enumerate(r["observations"]):
            require(
                (i, team) == (first + n // 4, ("mixed", "bard")[n // 2 % 2])
                and len(arms) == 2
                and train != seed
                and (
                    (n % 2 == 0 and seed == 870251)
                    or (n % 2 == 1 and seed in (1208749, 431887))
                ),
                "unmatched day",
            )
            ids.extend(refs.setdefault(reduce_side(q), len(refs)) for q in arms)
        require(len(ids) == 40, "truncated observation")
        coords.append([*entry, ix, selected, r["packet"], digest(r), ids])
    verify_programs(root, programs.values())
    return {
        "editions": list(editions),
        "plan": run,
        "entries": coords,
        "states": list(refs),
    }


def checked_side(item):
    require(
        len(item) == 14 and all(type(x) is int and x >= 0 for x in item),
        "invalid status totals",
    )
    (
        policy,
        num,
        den,
        active,
        dead,
        stable,
        uncertain,
        missing,
        first,
        firstDead,
        allUp,
        anyDead,
        noneUp,
        allDead,
    ) = item
    require(
        policy < 16
        and den > 0
        and 0 <= num <= 100 * den
        and active + dead + stable + uncertain + missing == 4 * N
        and first <= active
        and firstDead <= dead
        and first + firstDead <= N
        and allUp <= first
        and 4 * allUp <= active
        and firstDead <= anyDead <= dead <= 4 * anyDead
        and allUp + anyDead <= N
        and allDead <= noneUp <= N - allUp
        and allDead <= anyDead
        and 4 * noneUp <= 4 * N - active - missing
        and 4 * allDead <= dead
        and active - first + dead - firstDead <= 3 * N,
        "unbalanced roster",
    )
    return F(num, den), score.bounds(active, 4 * N - active - dead, 4 * N)


def rounded(x):
    return round(float(x), 6)


def pair(left, right):
    a, s = left
    b, t = right
    return a - b, *score.compare(s, t)


def summarize(raw, *, source_report=None):
    states = raw["states"]
    require(len(set(map(tuple, states))) == len(states), "duplicated state rows")
    values = list(map(checked_side, states))
    coords = raw["entries"]
    published = set(trials.subjects())
    identities = defaultdict(set)
    levels = defaultdict(list)
    cards = defaultdict(list)
    check = Counter()
    counts = Counter()
    used = set()
    plan = []
    for who, variant, lv, source, ix, control, packet, receipt, keys in coords:
        require(
            who in published
            and bool(variant) == bool(source) == who.startswith("build:")
            and type(lv) is int
            and 1 <= lv <= 20
            and lv not in identities[who, variant],
            "unpublished or repeated identity",
        )
        require(
            len(keys) == 40
            and all(type(k) is int and 0 <= k < len(values) for k in keys)
            and all(len(v) == 64 for v in (packet, receipt))
            and 0 <= ix < len(raw["editions"])
            and type(control) is bool,
            "unknown reference",
        )
        used.update(keys)
        identities[who, variant].add(lv)
        plan.append([who, variant, lv, source])
        require(
            type(ix) is int
            and all(len(k) == 64 for k in raw["editions"][ix][1:])
            and control == (ix not in check),
            "control must use the first run of each program",
        )
        check[ix] += control
        tier = 1 + (lv >= 5) + (lv >= 11) + (lv >= 17)
        for n in range(20):
            day = score.CARDS[5 * (tier - 1) + n // 4]
            a, b = keys[2 * n : 2 * n + 2]
            result = pair(values[a], values[b])
            cards[day, ("mixed", "bard")[n // 2 % 2], n % 2].append((a, b, *result))
            levels[who, variant, tier].append((day, *result))
    require(
        {k[0] for k in identities} == published
        and len(identities) == 575
        and len(coords) == 11260
        and all(lvs == set(range(1, max(lvs) + 1)) for lvs in identities.values()),
        "missing stage",
    )
    require(
        used == set(range(len(states)))
        and set(check) == set(range(len(raw["editions"])))
        and min(check.values()) > 0,
        "unused state or untested edition",
    )
    runner = {k: sha((HERE / k).read_bytes()) for k in PROGRAMS}
    if source_report is not None:
        # Old observations are bound to the exact producer used at collection.
        # Authenticate the entire archived report and the current readers first.
        from .study_sources import verify_programs
        require(verify_programs(source_report, "programs") == runner, "wrong survival readers")
        runner = source_report["programs"]
    require(
        digest(
            {
                "entries": plan,
                "runner": runner["survival_trials.py"],
                "samples": N,
                "screen": trials.SCREEN,
                "rankEligible": False,
                "pilot": False,
            }
        )
        == raw["plan"],
        "unverified plan",
    )
    require(
        sha((ROOT / "docs/work-notes/tier-adventure-days/cards.md").read_bytes())
        == ORIGINAL,
        "review overlapping goals again",
    )
    by_day = [
        [
            "day",
            "party",
            "batch",
            "identityLevels",
            "pairs",
            "seat",
            "taskMean",
            "active",
            "dead",
            "stable",
            "down",
            "invalid",
            "subjectActive",
            "subjectDead",
            "allActive",
            "anyDead",
            "noneActive",
            "allDead",
            "observedLow",
            "observedHigh",
            "taskNet",
            "survivalNetLow",
            "survivalNetHigh",
            "protectExit",
        ]
    ]
    for (day, team, batch), xs in sorted(cards.items()):
        m = len(xs)
        total = m * N
        avg = [sum(z[j] for z in xs) / m for j in (2, 3, 4)]
        for side, name in enumerate(trials.SEATS):
            ids = [z[side] for z in xs]
            totals = [sum(states[i][j] for i in ids) for j in range(3, 14)]
            lo, hi = score.bounds(totals[0], total * 4 - sum(totals[:2]), total * 4)
            by_day.append(
                [
                    day,
                    team,
                    batch + 1,
                    m,
                    total,
                    name,
                    rounded(sum(values[i][0] for i in ids) / m),
                    *totals,
                    *map(rounded, (lo, hi, *avg)),
                    day in score.EXIT_INCLUDED,
                ]
            )
    by_level = [
        [
            "identity",
            "variant",
            "tier",
            "levels",
            "pairs",
            *[n + s for n in PARTS for s in ("Low", "High")],
            "comparedWithTask10",
            "comparedWithTask20",
        ]
    ]
    for (who, variant, tier), rows in sorted(levels.items()):
        m = len(rows)
        require(m % 20 == 0, "incomplete benchmark")
        # Keep all days in the denominator. Within one day the weight is fixed,
        # so taking the mean before applying that day's rule is equivalent.
        totals = {k: [F(), F()] for k in PARTS}
        per_day = defaultdict(list)
        for d, x, l, h in rows:
            per_day[d].append((x, l, h))
        for d, v in per_day.items():
            task, lo, hi = [sum(z[i] for z in v) / m for i in range(3)]
            for k, pair0 in score.trial(d, (task, task), (lo, hi)).items():
                for j, z in enumerate(pair0):
                    totals[k][j] += z
        t = totals["task"][0]
        changes = []
        for k in ("protected10", "protected20"):
            result = score.sign([v - t for v in totals[k]])
            counts[k, result] += 1
            changes.append(result)
        by_level.append(
            [
                who,
                variant,
                tier,
                m // 20,
                m * N,
                *[rounded(v) for k in PARTS for v in totals[k]],
                *changes,
            ]
        )
    header = {
        "programs": runner,
        "rankEligible": False,
        "plan": raw["plan"],
        "controls": sum(check.values()),
        "editions": raw["editions"],
        "pairs": len(coords) * 20 * N,
        "samples": N,
        "screen": trials.SCREEN,
        "identityLevels": len(coords),
        "identities": len(published),
        "paths": len(identities),
        "stages": len(levels),
        "cases": digest(coords),
        "states": digest(states),
        "protected10": {k: n for (w, k), n in counts.items() if w == "protected10"},
    }
    return {
        "summary.json": encode(header),
        "profiles.jsonl": lines(coords),
        "terminal.jsonl": lines(states),
        "stages.csv": table(by_level),
        "days.csv": table(by_day),
    }


def verify(folder=PUBLIC):
    summary = json.loads((folder / "summary.json").read_bytes())
    read = lambda name: [
        json.loads(s) for s in (folder / name).read_bytes().splitlines()
    ]
    raw = {
        "editions": summary["editions"],
        "plan": summary["plan"],
        "entries": read("profiles.jsonl"),
        "states": read("terminal.jsonl"),
    }
    result = summarize(raw, source_report=summary)
    require(
        {f.name for f in folder.iterdir()} == set(result)
        and all((folder / k).read_bytes() == v for k, v in result.items()),
        "changed terminal report",
    )
    return summary


def generate(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "new external destination",
    )
    for k, v in summarize(pack(root)).items():
        write(out / k, v)
    return verify(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2, metavar=("RUN", "OUT"))
    args = p.parse_args()
    report = generate(*args.generate) if args.generate else verify()
    print(report["pairs"], report["stages"], report["protected10"])
