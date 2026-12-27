"""Independent workload budgets. No labels below grant an admission or a score."""

import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from math import ceil
from pathlib import Path
from statistics import mean, median

from strength.adventure import capacity_report as base
from strength.adventure import current_openings, watch_teams
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.contracts import tier

HERE = Path(__file__).resolve().parent
PUBLIC = ROOT / "docs/work-notes/light-20261227"
PANEL = HERE / "day_overlap.csv"
FULL = base.PUBLIC / "public.csv"
TIMES = base.PUBLIC / "rates.csv"
GOALS = base.PUBLIC.parent / "new-targets-20261226/selection.csv"
CLASSES = watch_teams.CLASSES

TWICE = ["1B@1", "3E@14", "4D@18", "4D@19", "4D@20"]
MORE = [
    "codex",
    "rhyme",
    "axe",
    "gold",
    "memories",
    "express",
    "pages",
    "mark",
    "scroll",
    "apparatus",
    "trapdoor",
    "guardians",
]
SMALL = [
    "1A",
    "1C",
    "1B@2",
    "1E",
    "hollow",
    "2A",
    "2C",
    "miners",
    "shard",
    "2E",
    "2D",
    "3A",
    "nightsea",
    "pyarados",
    "3D",
    "3E@15",
    "spire",
    "4B",
    "4C",
    "4D@18",
    "4A",
    "4E@20",
]


def menu():
    meta = data(PANEL)
    full = data(FULL)
    tasks = data(GOALS)
    multiplicity = Counter(r["day"] for r in tasks)
    bank = {}
    for row, c, source in zip(meta, full, tasks, strict=True):
        require(
            all(row[k] == c[k] == source[k] for k in ("level", "day")),
            "changed target order",
        )
        level = int(row["level"])
        day = row["day"]
        unique = day + "@" + str(level) if multiplicity[day] > 1 else day
        require(
            unique not in bank
            and int(c["tier"]) == tier(level)
            and c["rankEligible"] == "False",
            "changed exposure",
        )
        bank[unique] = {
            **row,
            **{
                k: int(c[k])
                for k in (
                    "tier",
                    "level",
                    "profiles",
                    "routes",
                    "assigned",
                    "conditions",
                )
            },
            "id": unique,
            "anchor": c["anchor"],
            "chain": source["chain"],
            "setup": source["setup"],
            "goal": source["goal"],
            "book": source["chapter"],
            "rankEligible": False,
        }
    require(
        len(bank) == 53
        and all(
            k != r["near"]
            and bank[r["near"]]["tier"] == r["tier"]
            and set(r["tests"].split()) & set(bank[r["near"]]["tests"].split())
            for k, r in bank.items()
        ),
        "unknown comparison",
    )
    return bank


def coverage(bank):
    """Minimize slots subject to specified review safeguards, without looking at timing or scores."""
    from collections import Counter

    keep = {"3A", "pyarados", "colossus", "4E@18", "4E@19", "4E@20"}
    answer = set()
    original = {
        str(item["tier"]) + item["id"]: item["tags"]
        for item in json.loads(
            (ROOT / "docs/work-notes/tier-adventure-days/cards.json").read_text(
                encoding="utf-8-sig"
            )
        )["cards"]
    }
    for stage in range(1, 5):
        group = {k: r for k, r in bank.items() if r["tier"] == stage}
        goal = {tag for r in group.values() for tag in r["tests"].split()}
        levels = {r["level"] for r in group.values()}
        fixed = set(group) & keep
        choices = sorted(set(group) - fixed - set(TWICE))
        for width in range(
            max(5, len(levels), len(fixed)), len(choices) + len(fixed) + 1
        ):
            candidates = []
            for x in combinations(choices, width - len(fixed)):
                keys = tuple(sorted(fixed.union(x)))
                items = [group[k] for k in keys]
                if (
                    len({(v["book"], v["chain"]) for v in items}) < 5
                    or {r["level"] for r in items} != levels
                ):
                    continue
                tag = Counter(t for r in items for t in r["tests"].split())
                if set(tag) != goal:
                    continue
                # Preserve opportunities to check the original prerequisites.
                # Never infer a new eligibility tag from thematic similarity.
                anchors = {r["day"] for r in items if r["day"] in original}
                if sum("双岗" in original[k] for k in anchors) < 2 or not any(
                    "控反" in original[k] for k in anchors
                ):
                    continue
                counts = Counter(r["level"] for r in items)
                candidates.append(
                    (
                        sum(n == 1 for n in tag.values()),
                        sum(n == 1 for n in counts.values()),
                        keys,
                    )
                )
            if candidates:
                answer.update(min(candidates)[-1])
                break
        else:
            raise ValueError(("no coverage", stage))
    return answer


def plans(bank):
    allrows = set(bank)
    fewer = allrows - set(TWICE)
    focused = fewer - set(MORE)
    minimum = set(SMALL)
    broad = coverage(bank)
    backed = broad | {"1B@2", "spa", "3E@15", "spire", "4A"}
    return {
        "support": backed,
        "swap": backed - {"3A"} | {"festival"},
        "full": allrows,
        "distinct": fewer,
        "focused": focused,
        "breadth": broad,
        "minimum": minimum,
        "alternate": minimum - {"3A", "3E@15"} | {"festival", "3C"},
    }


def inspect(bank, selection):
    require(
        selection <= set(bank) and (("4E@18" in selection) == ("4E@19" in selection)),
        "unbound handoff",
    )
    for t in range(1, 5):
        original = [r for r in bank.values() if r["tier"] == t]
        keep = [r for r in original if r["id"] in selection]
        counts = Counter(r["level"] for r in keep)
        chains = len({(r["book"], r["chain"]) for r in keep})
        require(
            chains >= 5 and set(counts) == {r["level"] for r in original},
            "missing level or fewer than five chains",
        )

        def tags(rows):
            return Counter(q for r in rows for q in r["tests"].split())

        old = tags(original)
        new = tags(keep)
        prior = Counter(r["level"] for r in original)
        moved = sum(F(prior[l] - counts[l], len(counts) * prior[l]) for l in prior)
        yield {
            "tier": t,
            "slots": len(keep),
            "chains": chains,
            "levels": len(counts),
            "single": sum(n == 1 for n in counts.values()),
            "kept": " ".join(r["id"] for r in keep),
            "lost": " ".join(sorted(old.keys() - new.keys())),
            "downToOne": " ".join(sorted(k for k in new if new[k] == 1 and old[k] > 1)),
            "maxDayShare": str(F(1, len(counts) * min(counts.values()))),
            "moved": str(moved),
            "rankEligible": False,
        }


def hours(row, pc, pace, rates, station_cost, probe="typical"):
    def seconds(k):
        return 1 / (rates[k, "linux16", pace] + pc * rates[k, "win8", pace])

    key = row["anchor"]
    gate = seconds("1E-cleric"), seconds("1E-reference")
    if key == "proxy":
        if probe == "long":
            return tuple(2 * q / 3600 for q in gate)
        base_cost = (seconds("3D" if probe == "short" else "2D"),) * 2
    elif key == "pyarados":
        base_cost = (station_cost,) * 2
    elif key == "1E":
        base_cost = gate
    else:
        base_cost = (seconds(key),) * 2
    return tuple(
        (cost + extra * (key != "proxy" and probe == "long")) / 3600
        for cost, extra in zip(base_cost, gate, strict=True)
    )


def cost(bank, table, tag, selected, pc, pace, probe="typical", reuse="none"):
    total, day, by, points = 0, 0, Counter(), Counter()
    for k, r in bank.items():
        if k not in selected:
            continue
        x, y = hours(r, pc, pace, table["rates"], table["station"], probe)
        ref = r["routes"]
        own = r["profiles"]
        identity = table["screen"][r["level"]]
        if reuse in ("env", "both"):
            # Per eligible menu only. A matching numerical score alone
            # cannot authorize the reuse of a future observation.
            own -= int(identity["screenCards"]) / 2
            ref -= int(identity["screen"]) / 2
        if reuse in ("refs", "both"):
            # One reserve per matching start and world, even when some
            # menus are eligible for the environmental sensitivity.
            ref = 1
        duration = (own * x + ref * y) * r["assigned"] / 24
        by[r["tier"]] += duration
        points[r["level"]] += duration
        total += duration
        if k == "3A":
            day += duration
    require(len(points) == 20, "missing levels")
    return {
        "set": tag,
        "slots": len(selected),
        "pc": pc,
        "pace": pace,
        "proxy": probe,
        "reuse": reuse,
        "days": round(total, 4),
        "road": round(day, 4),
        **{"tier" + str(t): round(by[t], 4) for t in range(1, 5)},
        "rankEligible": False,
    }


def decks():
    families = defaultdict(dict)
    for r in data(current_openings.FAMILIES):
        k, l = r["identity"], int(r["level"])
        if r["role"] == "subclass" and k.split("/")[0] in CLASSES:
            require(l not in families[k], "duplicate growth")
            families[k][l] = int(r["families"])
    to20 = {k: v for k, v in families.items() if 20 in v}
    require(
        len(to20) == 439 and all(len(q) == 20 for q in to20.values()), "changed cohort"
    )
    return to20


def single(
    bank, table, panel, pc, pace, *, start=3, reserve=False, probe="typical", worlds=2
):
    require(worlds in (1, 2) and 1 <= start <= 20, "bad opening")
    unit = Counter()
    target = Counter()
    overhead = 0
    for k, r in bank.items():
        level = r["level"]
        if k not in panel or level < start:
            continue
        a, b = hours(r, pc, pace, table["rates"], table["station"], probe)
        count = r["assigned"] * worlds / 2
        unit[level] += count * a
        target[level] += count
        if reserve:
            overhead += count * b
    return unit, overhead, target


def duration(weights, deck):
    per, overhead, _ = weights
    return sum(v * deck[l] for l, v in per.items()) + overhead


def new_cases(bank, table, options):
    roster = decks()
    for tag, panel in options.items():
        for pc, pace in product((0, 0.5, 1), ("busy", "wave")):
            warm = single(bank, table, panel, pc, pace)
            cold = single(bank, table, panel, pc, pace, start=1, reserve=True)
            for c in (*CLASSES, "mean", "one"):
                group = [
                    v for k, v in roster.items() if c == "mean" or k.split("/")[0] == c
                ]
                if c == "one":
                    group = [{i: 1 for i in range(1, 21)}]
                values = sorted(duration(warm, v) for v in group)
                yield {
                    "set": tag,
                    "pc": pc,
                    "pace": pace,
                    "class": c,
                    "n": len(group),
                    "mean": round(mean(values), 4),
                    "median": round(median(values), 4),
                    "p10": round(values[ceil(len(group) * 0.1) - 1], 4),
                    "p90": round(values[ceil(len(group) * 0.9) - 1], 4),
                    "newPair": round(mean(duration(cold, v) for v in group), 4),
                    "positions": round(
                        mean(sum(n * v[l] for l, n in warm[2].items()) for v in group),
                        2,
                    ),
                    "rankEligible": False,
                }


def budget_table(source):
    timings = json.loads((source / "timings.json").read_bytes())
    rates = {
        (r["case"], r["host"], mode): float(r[mode + "PerSecond"])
        for r in data(TIMES)
        for mode in ("busy", "wave")
    }
    for host in ("linux16", "win8"):
        n, busy, wave = base.rates(timings[host])
        require(n == 16, "missing road receipts")
        rates["3A", host, "busy"] = busy
        rates["3A", host, "wave"] = wave
    return {
        "rates": rates,
        "station": sum(timings[k]["seconds"] for k in ("station", "patrol")) / 46904,
        "screen": {int(v["level"]): v for v in data(source / "reuse.csv")},
    }
