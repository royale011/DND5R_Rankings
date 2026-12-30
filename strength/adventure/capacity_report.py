"""Conditional runtime estimates. Never a roster, a launch plan or score data."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from math import isfinite, prod
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from strength.adventure import (
    chapter_menu,
    current_openings,
    local_mix,
    matched_days,
    snapshot_checks,
    watch_cycle,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.contracts import ENVIRONMENTS, tier

PUBLIC = ROOT / "docs/work-notes/capacity-20261227"
HOSTS = {"linux16": 16, "win8": 8}
TOPICS = (
    "3A-first",
    "3A",
    "1E-cleric",
    "1E-reference",
    "2C",
    "2D",
    "3D",
    "3E",
    "4B",
    "4D",
)
# Number of trajectories per worker. 2C reuses seeds for timing. 3E includes
# multiple complete policy executions for a single setup.
PROBES = {"2C": tuple(range(48, 96, 3)), "3E": (5,) + (3,) * 15}
UNITS = {
    "1E-cleric": 4,
    "1E-reference": 4,
    "3A-first": 1,
    "3A": 1,
    "2D": 4,
    "3D": 6,
    "4B": 6,
    "4D": 8,
}
ANCHORS = {"1E", "2C", "2D", "3A", "3D", "3E", "4B", "4D", "pyarados"}
SECONDS = 86400


def volumes(cards, routes, team_cells):
    require(
        all(type(n) is int and n >= 1 for n in (cards, routes, team_cells))
        and routes <= cards,
        "bad cohort",
    )
    return {
        "own": team_cells * cards,
        "perStart": team_cells,
        "perMenu": team_cells * routes,
        "noSharing": team_cells * cards,
    }


def inventory():
    chapter_menu.run()
    groups = watch_cycle.teams
    trios = groups.TRIOS
    require(
        len(set(trios)) == len(trios) == 286
        and set(trios) == set(combinations(groups.CLASSES, 3))
        and len(watch_cycle.BATCHES) == len(ENVIRONMENTS) == 2,
        "check roster and batches",
    )
    for b in watch_cycle.BATCHES:
        require(set(watch_cycle.sequence(b)) == set(trios), "not a full rotation")
    cards = defaultdict(dict)
    labels = set()
    for r in data(current_openings.FAMILIES):
        key = r["identity"], r["variant"]
        rows = cards[int(r["level"])]
        require(key not in rows and int(r["families"]) > 0, "duplicate or empty menu")
        rows[key] = int(r["families"])
        labels.add(key[0])
    require(
        len(labels) == 568 and sum(map(len, cards.values())) == 11140,
        "changed public cohort",
    )
    schedule = dict(matched_days.verify_schedule(20))
    output = []
    for row in data(chapter_menu.PUBLIC / "scope.csv"):
        level, day = int(row["level"]), row["day"]
        group = cards[level]
        require(
            (level, day) in schedule
            and row["condition"] == chapter_menu.CONDITION
            and row["rankEligible"] == "False"
            and int(row["memberRoutes"]) == len(group)
            and sum(group.values()) == int(row["profiles"]),
            "wrong scope",
        )
        conditions = len(matched_days.ROAD_TEST.probabilities) if day == "3A" else 1
        start = conditions * len(ENVIRONMENTS) * len(watch_cycle.BATCHES)
        joint = sum(prod(group[c, ""] for c in trio) for trio in trios)
        output.append(
            {
                "tier": tier(level),
                "level": level,
                "day": day,
                "routes": len(group),
                "profiles": sum(group.values()),
                "conditions": conditions,
                "rounds": start,
                "assigned": start * len(trios),
                "expanded": start * joint,
                "anchor": day if day in ANCHORS else "proxy",
                "rankEligible": False,
            }
        )
    require(
        len(output) == len(schedule) == 53
        and set(schedule) == {(r["level"], r["day"]) for r in output},
        "missing task",
    )
    return output


def rates(batch):
    n = batch["cores"]
    logs = batch["items"]

    def positive(v):
        return type(v) in (int, float) and isfinite(v) and v > 0

    waves = batch.get("waves", [batch["seconds"]])
    require(
        type(n) is int
        and n > 0
        and len(logs) == n * len(waves)
        and positive(batch["seconds"])
        and all(
            positive(wall) and len({v["cpu"] for v in logs[i * n : (i + 1) * n]}) == n
            for i, wall in enumerate(waves)
        )
        and abs(sum(waves) - batch["seconds"]) < 1e-5
        and all(
            type(x["count"]) is int
            and x["count"] > 0
            and positive(x["seconds"])
            and x["seconds"] <= waves[ix // n] + 1e-5
            and local_mix.fingerprint(x["result"])
            for ix, x in enumerate(logs)
        ),
        "bad timing record",
    )
    count = sum(v["count"] for v in logs)
    return count, count * n / sum(v["seconds"] for v in logs), count / batch["seconds"]


def checked(tape, audit):
    proof, four = snapshot_checks.verify()
    require(
        audit["rankEligible"] is False
        and audit["original"] == proof["reference"]
        and audit["witness"] == proof["runner"]
        and local_mix.fingerprint(audit["derived"])
        and audit["derived"] not in (proof["trial"], proof["reference"]),
        "wrong encounter",
    )
    ordered = sorted(audit["rows"], key=lambda v: (v["seed"], v["route"]))
    require(
        len(ordered) == 16
        and len({q["seed"] for q in ordered}) == 8
        and len({(q["seed"], q["route"]) for q in ordered}) == 16
        and all(
            v["route"] in ("default", "split")
            and type(v["events"]) is int
            and v["events"] > 0
            and local_mix.fingerprint(v["stamp"])
            for v in ordered
        ),
        "missing traces",
    )
    lookup = {(str(q["seed"]), q["route"]): q for q in ordered}
    for v in four:
        old = lookup[v["seed"], v["path"]]
        require(
            v["audit"] == old["stamp"] and int(v["events"]) == old["events"],
            "changed archived events",
        )
    require(
        tape["rankEligible"] is False and set(tape["native"]) == set(HOSTS),
        "missing host",
    )
    out = []
    for name, n in HOSTS.items():
        table = tape["native"][name]
        require(set(table) == set(TOPICS), "missing timings")
        for k in TOPICS:
            b = table[k]
            size = n if k == "3A-first" else 16
            require(
                b["cores"] == n
                and b["topic"] == k
                and [x["count"] for x in b["items"]]
                == (list(PROBES[k][:size]) if k in PROBES else [UNITS[k]] * size),
                "changed job",
            )
            for i, x in enumerate(b["items"]):
                require(
                    x["result"] == tape["native"]["linux16"][k]["items"][i]["result"],
                    "cross-host drift",
                )
                if k in ("3A-first", "3A"):
                    require(x["result"] == ordered[i]["record"], "changed view")
            count, busy, wave = rates(b)
            out.append(
                {
                    "host": name,
                    "case": k,
                    "n": count,
                    "cores": n,
                    "wall": b["seconds"],
                    "busyPerSecond": round(busy, 7),
                    "wavePerSecond": round(wave, 7),
                    "rankEligible": False,
                }
            )
    for key, total in (("pangil", 212992), ("pyarados", 46904)):
        b = tape["warm"][key]
        count, busy, wave = rates(b)
        require(
            count == total and b["cores"] == 16 and b["topic"] == key,
            "wrong warm replay",
        )
        out.append(
            {
                "host": "linux16",
                "case": key,
                "n": count,
                "cores": 16,
                "wall": b["seconds"],
                "busyPerSecond": round(busy, 7),
                "wavePerSecond": round(wave, 7),
                "rankEligible": False,
            }
        )
    return out


def project(rows, records, window, *, team, reference, pace, pc, unknown):
    require(
        team in ("assigned", "expanded")
        and reference in ("perStart", "perMenu", "noSharing")
        and pace in ("wave", "busy")
        and pc in (0, 0.5, 1)
        and unknown in ("short", "typical", "long"),
        "unknown estimate",
    )
    index = {(r["case"], r["host"]): r[pace + "PerSecond"] for r in records}
    times = {k: 1 / (index[k, "linux16"] + pc * index[k, "win8"]) for k in TOPICS}
    # The historical series timed all eight visits, from reconstructed starts.
    # Include its full expense once for patrol; no other task inherits the rule.
    patrol = next(r for r in records if r["case"] == "pyarados")
    times["pyarados"] = (patrol["wall"] + window) / patrol["n"]
    total = Counter()
    for row in rows:
        workloads = volumes(row["profiles"], row["routes"], row[team])
        a = workloads["own"]
        b = workloads[reference]
        total.update(own=a, reserve=b)
        gate = a * times["1E-cleric"] + b * times["1E-reference"]
        k = row["anchor"]
        if k == "proxy":
            seconds = {
                "short": (a + b) * times["3D"],
                "typical": (a + b) * times["2D"],
                "long": 2 * gate,
            }[unknown]
        else:
            seconds = gate if k == "1E" else (a + b) * times[k]
            if k == "3A":
                total["roadDays"] += seconds / SECONDS
            if unknown == "long":
                seconds += gate
        total["days"] += seconds / SECONDS
        total["tier" + str(row["tier"])] += seconds / SECONDS
    return dict(
        team=team,
        reference=reference,
        pace=pace,
        windowsShare=pc,
        proxy=unknown,
        own=total["own"],
        reserve=total["reserve"],
        **{
            k: round(total[k], 4)
            for k in ("days", "roadDays", "tier1", "tier2", "tier3", "tier4")
        },
        rankEligible=False,
    )


def estimate(rows, probes, window):
    return [
        project(rows, probes, window, team=t, reference=r, pace=b, pc=pc, unknown=work)
        for t, r, b, pc, work in product(
            ("assigned", "expanded"),
            ("perStart", "perMenu", "noSharing"),
            ("busy", "wave"),
            (1, 0.5, 0),
            ("short", "typical", "long"),
        )
    ]


def continuation(record):
    import lzma

    from strength.adventure import all_arrivals as repeat
    from strength.adventure import score_spread as published

    raw = lzma.decompress((published.PUBLIC / published.TAPE).read_bytes())
    require(
        sha(raw) == record["raw"] and sha(encode(repeat.stamp())) == record["inputs"],
        "different station evidence",
    )
    rows = record["events"]
    require(
        len(rows) == len(raw.splitlines()) == record["files"] == 572
        and local_mix.fingerprint(record["archive"]),
        "incomplete writes",
    )
    for i, ((j, stamp, n), line) in enumerate(zip(rows, raw.splitlines(), strict=True)):
        _, visits = json.loads(line)
        require(
            i == j
            and type(stamp) is int
            and 0 <= stamp <= record["span"]
            and n == len(visits)
            and all(len(q[-1]) == 8 for q in visits),
            "missing station visits",
        )
    span = [m for _, m, _ in rows]
    require(
        sum(n for _, _, n in rows) == record["admissions"] == 9444
        and record["runs"] == 8 * 9444
        and max(span) - min(span) == record["span"] > 0,
        "unexpected window",
    )
    return record["span"]


def sensitivity(rows, probes, window):
    # Translating an empirical rate to a *target*, not substituting outcomes.
    speeds = {r["case"]: r for r in probes if r["host"] == "linux16"}
    patrol = speeds["pyarados"]
    peak = speeds["pangil"]
    points = []
    for team in ("assigned", "expanded"):
        visits = [(r[team] * (r["profiles"] + r["routes"]), r["day"]) for r in rows]
        work = sum(n for n, _ in visits)
        actual = sum(n for n, d in visits if d == "pyarados")
        for budget in (30, 90, 180, 365):
            points.append(
                {
                    "team": team,
                    "work": work,
                    "budgetDays": budget,
                    "requiredPerSecond": round(work / (SECONDS * budget), 3),
                    "msPerCoreIdeal24": round(24000 * SECONDS * budget / work, 4),
                    "oneClearingDays": round(
                        work * peak["wall"] / peak["n"] / SECONDS, 4
                    ),
                    "onePatrolDays": round(
                        work * patrol["wall"] / patrol["n"] / SECONDS, 4
                    ),
                    "withRepeatsDays": round(
                        work * (patrol["wall"] + window) / patrol["n"] / SECONDS, 4
                    ),
                    "patrolWork": actual,
                    "patrolOnlyDays": round(
                        actual * (patrol["wall"] + window) / patrol["n"] / SECONDS, 4
                    ),
                    "rankEligible": False,
                }
            )
    return points


def public_editions(rows, table, window=0, stock=0):
    # Every eligible book variant is a separate launch contract. No extra
    # vote for a career. Preserve the current fixed manuscripts and trios.
    require(
        len(table) == 320
        and {(int(r["level"]), int(r["window"]), int(r["stock"])) for r in table}
        == set(product(range(1, 21), range(4), range(4))),
        "incomplete book audit",
    )
    index = {
        int(t["level"]): t
        for t in table
        if (int(t["window"]), int(t["stock"])) == (window, stock)
    }
    result = []
    for row in rows:
        r = index[row["level"]]
        profiles, menus, options, related, base, copies = (
            int(r[k])
            for k in (
                "profiles",
                "routes",
                "companionProfiles",
                "related",
                "same",
                "identicalMenus",
            )
        )
        require(
            r["rankEligible"] == "False"
            and local_mix.fingerprint(r["menu"])
            and menus == row["routes"] + related
            and 0 <= related <= 29
            and profiles >= base + related
            and 0 <= copies <= profiles - base
            and options >= 286,
            "wrong book conditions",
        )
        if window == stock == 0:
            require(
                row["profiles"] == base and row["expanded"] == options * row["rounds"],
                "changed ordinary roster",
            )
        result.append(
            {
                **row,
                "profiles": profiles,
                "routes": menus,
                "expanded": options * row["rounds"],
            }
        )
    return result


def variants(rows, table, probes, elapsed):
    for w, s in product(range(4), repeat=2):
        subjects = public_editions(rows, table, w, s)
        for team, pace in product(("assigned", "expanded"), ("busy", "wave")):
            trial = project(
                subjects,
                probes,
                elapsed,
                team=team,
                reference="perMenu",
                pace=pace,
                pc=1,
                unknown="typical",
            )
            yield {"window": w, "stock": s, **trial}


def export(source, out):
    tape = json.loads(gzip.decompress((source / "timing.json.gz").read_bytes()))
    audit = json.loads((source / "audit.json").read_bytes())
    cached = tape["projection"]

    require(
        cached["topic"] == "cached"
        and cached["rankEligible"] is False
        and cached["subjects"] == [588, 10]
        and cached["stages"] == [2308, 40]
        and cached["rows"] == [9232, 160]
        and len(cached["seconds"]) == 20
        and min(cached["seconds"]) > 0
        and cached["load"] > 0
        and median(cached["seconds"]) == cached["median"]
        and len(cached["evidence"]) == 2
        and all(local_mix.fingerprint(v) for v in cached["evidence"]),
        "stale projection",
    )
    times = checked(tape, audit)
    rows = inventory()
    window = continuation(tape["station"])
    books = data(source / "shelves.csv")
    whole = public_editions(rows, books)
    plans = estimate(whole, times, window)
    thresholds = sensitivity(whole, times, window)
    tables = [
        save(out, k, t)
        for k, t in (
            ("rates", times),
            ("tasks", rows),
            ("public", whole),
            ("same", estimate(rows, times, window)),
            ("conditions", list(variants(rows, books, times, window))),
            ("plans", plans),
            ("budgets", thresholds),
        )
    ]
    evidence = {
        "rankEligible": False,
        "protocol": "paired-capacity-v1",
        "condition": "same+related/0/0",
        "source": {
            p.name: sha(p.read_bytes())
            for p in (
                source / "timing.json.gz",
                source / "shelves.csv",
                source / "audit.json",
                chapter_menu.PUBLIC / "scope.csv",
                current_openings.FAMILIES,
            )
        },
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__).with_name(v)
                for v in (
                    "capacity_report.py",
                    "capacity_native.py",
                    "capacity_shelves.py",
                    "capacity_python.py",
                    "last_tree.mjs",
                    "road_reuse.py",
                )
            )
        },
        "tables": tables,
        "events": sum(x["events"] for x in audit["rows"]),
        "cachedSeconds": cached["median"],
        "archiveSpanSeconds": window,
    }
    (out / "evidence.json").write_bytes(encode(evidence))
    return evidence


def verify(source=PUBLIC):
    with TemporaryDirectory() as temp:
        out = Path(temp)
        proof = export(source, out)
        for p in out.iterdir():
            require(
                (source / p.name).read_bytes() == p.read_bytes(),
                "changed projection: " + p.name,
            )
        return proof


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(verify()["tables"])
    else:
        where = Path(sys.argv[1])
        require(
            not where.resolve().is_relative_to(ROOT.resolve())
            and {p.name for p in where.iterdir()}
            == {"timing.json.gz", "audit.json", "shelves.csv"},
            "use fresh external evidence",
        )
        print(export(where, where)["tables"])
