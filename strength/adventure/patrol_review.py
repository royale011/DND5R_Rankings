"""Overlay alternative cross-room registrations on the whole day, without changing its opening."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import interpret_report as report
from . import interpret_results as results
from . import patrol_sight as test
from .chain_catalog import read, require
from .chapter_trials import save
from .grid_policy import MODES
from .live_pilot import sha
from .timely_review import REF
from .validation import digest

PUBLIC = report.PUBLIC / "station"
PHASES = (
    "entered",
    "across",
    "moved",
    "differentReach",
    "changed",
    "changedTeam",
    "lostDeal",
    "newDeal",
    "changedSlots",
)
SOURCES = (
    "patrol_fates.py",
    "patrol_sight.py",
    "patrol_review.py",
    "station_lines.py",
    "station_lines.mjs",
    "fort_map.py",
    "fort_aid.py",
    "fort_field.py",
    "station_pressure.py",
)


def scripts():
    return {n: sha((report.HERE / n).read_bytes()) for n in SOURCES}


def public(root=PUBLIC):
    info = json.loads((root / "audit.json").read_bytes())
    require(
        info["source"] == sha((report.PUBLIC / "audit.json").read_bytes())
        and info["code"] == scripts()
        and not info["rankEligible"]
        and info["registration"] == test.registration()
        and digest(read(*test.SOURCE)) == info["map"],
        "changed S3 evidence",
    )
    for name, n, h in info["files"]:
        require(n > 0 and sha((root / name).read_bytes()) == h, "changed output " + name)
    return info


def changed(hero, before, after):
    names = test.bank.fight.FIELDS
    a = dict(zip(names, before, strict=True))
    b = dict(zip(names, after, strict=True))
    require(
        all(
            a[k] == b[k]
            for k in ("signal", "moves", "trip", "present", "patrol", "patrolDead", "station", "roadClear")
        )
        and a["station"] == 1
        and not b["trip"],
        "changed road before the station",
    )
    result = Counter()
    for v, sign in ((a, -1), (b, 1)):
        r = results.audit.old.profile(v, hero)
        for name in ("team", "personal", "others", "dead", "open", "joined", "slots"):
            result[name] += sign * r[name]
        for name in ("laterSlot", "laterScroll"):
            result[name] += sign * v[name]
    result.update(
        entered=1,
        changed=int(before != after),
        changedTeam=int(a["safe"] != b["safe"]),
        lostDeal=int(result["joined"] < 0),
        newDeal=int(result["joined"] > 0),
        changedSlots=int(a["slots"] != b["slots"]),
    )
    return result


def baseline(keys):
    sums = defaultdict(Counter)
    by = {(k[0], k[2]): k for k in keys}
    require(len(by) == 548, "variant missing")
    with gzip.open(report.PUBLIC / "batches.csv.gz", "rt", encoding="utf-8-sig") as fp:
        for r in csv.DictReader(fp):
            if r["study"] != "roster" or r["arm"] != "mind":
                continue
            k = by[r["identity"], r["variant"]]
            for plan in test.PLANS:
                sums[k, plan, r["mode"], int(r["batch"])].update({x: int(r[x]) for x in results.DISPLAY})
    require(len(sums) == 548 * 4 * 4, "missing baseline")
    return sums


def build(folders, health, work, dest):
    require(
        not dest.exists()
        and not dest.resolve().is_relative_to(ROOT)
        and not work.resolve().is_relative_to(ROOT),
        "scratch only",
    )
    pin = report.public()
    registration = test.registration()
    jobs, *_ = test.bank.trial.load(folders, health, "whole")
    keys = [k for k, _ in jobs]
    sums = baseline(keys)
    tables = defaultdict(list)
    tables["history"] = report.census.csvrows(report.PUBLIC / "history.csv")
    tables["fates"] = report.census.csvrows(work / "status1/fates.csv")
    status = json.loads((work / "status1/audit.json").read_bytes())
    require(
        status["input"] == sha((report.PUBLIC / "audit.json").read_bytes())
        and status["code"] == scripts()["patrol_fates.py"]
        and sha((work / "status1/fates.csv").read_bytes()) == status["file"][2],
        "changed outcome sample",
    )
    bank = work / "bank"
    book = dict(json.loads((bank / "sums.json").read_bytes()))
    require(digest(sorted(book.items())) == pin["trials"]["roster"]["source"], "wrong bank")
    full = json.loads((work / "fort/sums.json").read_bytes())
    pilot = json.loads((work / "nor/sums.json").read_bytes())
    for (expected, seats, _), (s, raw), (p, sample) in zip(
        sorted(test.bank.trial.cases("whole")), full, pilot, strict=True
    ):
        require(s == expected == p, "wrong opening")
        _, hero, hands = report.census.member_data(bank, s, book[s])
        require(seats.index(0) == hero, "changed subject")
        trial = {(n, m): payload for n, m, *payload in sample}
        saved = list(test.bank.expand(hands))
        encounters = {
            (j, m)
            for j, m in product(range(548), MODES)
            if next(x for x in reversed(saved[2 * j + sorted(MODES).index(m)]) if x)[0][
                test.bank.fight.FIELDS.index("station")
            ]
        }
        require(len(raw) == len(encounters) and len(trial) == len(sample), "duplicate party")
        for j, m, seen, witness, records in raw:
            encounters.remove((j, m))
            k = keys[j]
            if k[0] in test.bank.trial.study.CANDIDATES:
                require(trial.pop((k[0], m)) == [seen, witness, records], "pilot mismatch")
            prior, adjusted = saved[2 * j + sorted(MODES).index(m)]
            require(records[0] == (adjusted or prior)[0], "original action changed")
            for plan, v in zip(test.PLANS, records, strict=True):
                delta = changed(hero, records[0], v)
                require(not delta["changed"] or seen[plan] and witness, "unobserved change")
                delta.update(
                    across=int(bool(seen.get("calls"))),
                    moved=int(bool(seen.get("moved"))),
                    differentReach=seen.get(plan, 0),
                )
                sums[k, plan, m, s // 10000].update(delta)
            if witness:
                t, actor, location, feet, moved, verdict = witness
                tables["contact"].append(
                    {
                        "seed": s,
                        "identity": k[0],
                        "variant": k[2],
                        "mode": m,
                        "tick": t,
                        "who": actor,
                        "x": location[0],
                        "y": location[1],
                        "feet": feet,
                        "moved": moved,
                        **{name: int(x) for name, x in zip(test.PLANS, verdict, strict=True)},
                        **{
                            plan + "Joined": values[test.bank.fight.FIELDS.index("joined")]
                            for plan, values in zip(test.PLANS, records, strict=True)
                        },
                        "changed": "/".join(
                            p for p, v in zip(test.PLANS, records, strict=True) if v != records[0]
                        ),
                    }
                )
        require(not trial and not encounters, "missing contacts")
    for row in sums.values():
        require(
            row["entered"] == row["arrival"]
            and row["n"] * 4 == row["team"] + row["dead"] + row["open"]
            and row["team"] == row["personal"] + row["others"],
            "missing PC",
        )
    pairs = (("old", "shift"), ("shift", "opening"), ("old", "opening"), ("opening", "south"))
    results.publish(tables, "station", sums, report.census.BATCHES, pairs, ref=REF)
    for row in tables["station"]:
        key = (row["identity"], row["role"], row["variant"])
        for col in PHASES:
            row[col] = sum(sums[key, row["arm"], row["mode"], b][col] for b in report.census.BATCHES)
    results.old.compare(tables)
    files = []
    dest.mkdir()
    for name, rows in sorted(tables.items()):
        if name in ("opposite", "comparisons") and not rows:
            require(
                not tables["opposite"]
                and not tables["history"][-1]["opposite-up"]
                and not tables["history"][-1]["opposite-down"],
                "missing reversals",
            )
            continue
        require(rows and all(tuple(r) == tuple(rows[0]) for r in rows), "inconsistent columns " + name)
        files.append(save(dest, name, rows, compress=name not in ("history", "fates", "comparisons")))
    stats = tables["history"][-1]
    require(stats["opposite-up"] + stats["opposite-down"] == len(tables["opposite"]), "missing change")
    meta = {
        "source": sha((report.PUBLIC / "audit.json").read_bytes()),
        "code": scripts(),
        "map": digest(read(*test.SOURCE)),
        "registration": registration,
        "origin": test.ORIGIN,
        "aperture": test.OPENINGS,
        "rankEligible": False,
        "legacyUse": "diagnostic-only",
        "files": files,
        "pilot": digest(pilot),
        "roster": digest(full),
        "fates": status["results"],
        "comparisons": stats["n"],
        "reversed": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
    }
    (dest / "audit.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(len(full), meta["comparisons"], meta["reversed"], meta["both"])


if __name__ == "__main__":
    *paths, health, work, out = map(Path, sys.argv[1:])
    build(paths, health, work, out)
