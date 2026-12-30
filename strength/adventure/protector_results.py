"""Distinguish raw opportunities, paid actions, paired task movement and four-person results."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import ability_outcomes as archive
from strength.adventure import (
    ability_review,
    ability_summary,
    assignment_entry,
    exit_confirm,
    exit_masks,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import protector_trials as trial
else:
    import protector_trials as trial

PUBLIC = ROOT / "docs/work-notes/ally-defense-20261226"
TAPE = "cases.jsonl.xz"
FIELDS = (*trial.feature.CUES, "advanced")
FEATURES = {
    "guardian": ("Spiritual Protectors", "Spirit Shield"),
    "brew": ("Leap to Your Feet",),
    "swash": ("Fancy Footwork", "Rakish Audacity"),
}
MOMENTS = ("trail", "station", "den", "mouth", "overhang", "exit-same", "exit-fast")


def sources():
    subjects = {v["identity"]: v for v in data(ability_review.PUBLIC / "subjects.csv")}
    nodes = data(ability_review.PUBLIC / "nodes.csv")
    out = {}
    for tag, (who, short, _) in trial.feature.SHEETS.items():
        record = subjects[who]
        require(
            record["reference"] == "XPHB"
            and record["group"] == "官方"
            and who.endswith("/WoW"),
            "edition",
        )
        for name in FEATURES[tag]:
            [t] = [v for v in nodes if v["identity"] == who and v["name"] == name]
            source = read(
                record["source"].removeprefix("5etools-src/data/"), t["pointer"]
            )
            require(
                source["subclassShortName"] == short
                and source["source"] == "WoW"
                and source["level"] <= 13
                and t["sha256"] == digest(source),
                "wrong source",
            )
            out[name] = [who, record["source"], t["pointer"], t["sha256"]]
    return out


def condition(tag, arm, counts):
    require(
        set(counts) <= set(FIELDS)
        and all(type(x) is int and x >= 0 for x in counts.values()),
        "unknown counter",
    )
    c = Counter(counts)
    require(
        0 <= c["onPatrol"] <= c["paid"] <= c["ready"] <= c["met"]
        and c["paid"] <= c["removed"] <= 18 * c["paid"]
        and c["advanced"] <= c["stand"]
        and (not c["stand"] or c["feet"] > 0),
        "invalid cost",
    )
    require(
        not c["paid"] or tag == "guardian" and arm in ("shield", "wait", "defend"),
        "wrong shield",
    )
    require(
        not (c["disadvantage"] or c["marked"])
        or tag == "guardian"
        and arm in ("distract", "defend"),
        "wrong distraction",
    )
    require(not c["duel"] or tag == "swash" and arm in ("duel", "both"), "wrong sneak")
    require(
        not c["opportunity"] or tag == "swash" and arm in ("footwork", "both"),
        "wrong attack",
    )
    require(not c["stand"] or tag == "brew" and arm == "stand", "wrong stance")
    return c


def combine(tag, arm, book, sequence):
    require(
        {"trail", "den"} <= book.keys() <= set(MOMENTS)
        and ("station" in book) == bool(sequence),
        "missing contact",
    )
    if sequence:
        require(
            len(sequence) == 8 and book["station"] == sequence[0][2],
            "wrong first battle",
        )
    return {
        room: [
            condition(tag, arm, x)
            for x in ([t[2] for t in sequence] if room == "station" else [seen])
        ]
        for room, seen in book.items()
    }


def exposure(counters, area):
    sites = (
        {"trail", "station"}
        if area == "road"
        else {"den", "overhang", "mouth", "exit-" + area}
    )
    c = Counter()
    for k, v in counters.items():
        if k in sites:
            for u in v:
                c.update(u)
    return int(
        any(c[k] for k in ("paid", "disadvantage", "opportunity", "duel", "stand"))
    )


def one(tag, slot, row):
    _grid, arm, z, giant, logs, pins, terminal, repeats = row
    ledger = combine(tag, arm, logs, repeats)
    _, scores, _ = archive.episodes(
        "reserve", "off", z, {}, slot, [[h, t, None] for h, t, _ in repeats]
    )
    out = {"road": archive.field(scores, 8)}
    observations = assignment_entry.outcomes(giant)
    assignment_entry.check(pins, observations)
    for area, (key, marks), end in zip(
        archive.paired.STYLES, terminal, observations, strict=True
    ):
        require(key == area, "different exit")
        out[key] = archive.colossus(end, exit_masks.verify(marks, slot, end))
        who = int(bool(marks[4] & (1 << slot)))
        require(
            out[key]["selfCrossed"] == who
            and out[key]["friendsCrossed"] == end["crossed"] - who,
            "mismatched portal membership",
        )
    for site, values in out.items():
        values["firedStart"] = exposure(ledger, site)
    return out, ledger


def compare(runs, prior, stats, room, j):
    seed, slot, rows = runs
    first, stock, reference = prior
    order = trial.pilot.draws()[j]
    require(
        seed == order[0]
        and slot == order[1].index(0)
        and [t[0] for t in rows] == list(trial.feature.SHEETS),
        "different trio",
    )
    for tag, i, h, mass, scenes in rows:
        name, _, arms = trial.feature.SHEETS[tag]
        require(
            (i, h) in first
            and first[i, h][0] == mass == stock[i, h][0]
            and [(r[0], r[1]) for r in scenes]
            == list(product(archive.GRIDS, ("off", *arms))),
            "other kit",
        )
        for row in scenes:
            grid, arm = row[:2]
            position = archive.GRIDS.index(grid)
            results, ledger = one(tag, slot, row)
            if arm == "off":
                require(
                    row[2][0] == first[i, h][1][position][1]
                    and row[3] == stock[i, h][1][position],
                    "off changed",
                )
                baseline = results
            for site, items in ledger.items():
                for c in items:
                    t = room[tag, grid, arm, site]
                    t["visits"] += 1
                    for k in FIELDS:
                        t[k] += c[k]
            for destination, item in results.items():
                x = baseline[destination]
                if not item["firedStart"]:
                    require(item == x, "unobserved effect")
                d = ability_summary.paired(item, x, reference[grid, destination])
                for b in ("all", "a" if j < 286 else "b"):
                    stats[name, tag, grid, arm, destination, b].update(item)
                    stats[name, tag, grid, arm, destination, b].update(d)


def prior(seed, slot, first, stock, witness):
    av, rows, *_ = first
    order, seat, cells, *_ = stock
    start, index, gear, tape = witness
    require(av == order == start == seed and seat == slot == index, "other comparison")
    e = {
        (i, h): (load, records)
        for (_, i, h, z, k), load, records in rows
        if not z and k == "base"
    }
    b = {(i, h): (load, records) for i, h, load, records in cells}
    require(b[0, 0][0] == gear == e[0, 0][0], "different reserve")
    result = {}
    for j, g in enumerate(archive.GRIDS):
        values = tape[j][2]
        require(tape[j][0] == g and values[0][0] == e[0, 0][1][j][1], "different hero")
        observations = [archive.proof(v, slot) for v in values]
        require(
            len(values) == (8 if observations[0]["arrived"] else 1),
            "unmatched arrivals",
        )
        result[g, "road"] = archive.field(observations, 8)
        paths = b[0, 0][1][j]
        exits = exit_confirm.identities("cards", seed, slot, "reserve", "off", g, paths)
        for label, entry, who in zip(
            archive.paired.STYLES, assignment_entry.outcomes(paths), exits, strict=True
        ):
            result[g, label] = archive.colossus(entry, who)
    return e, b, result


def evaluate(folder):
    stats = defaultdict(Counter)
    events = defaultdict(Counter)
    with (
        lzma.open(archive.PRIOR[0]) as f,
        lzma.open(archive.PRIOR[1]) as records,
        lzma.open(archive.PRIOR[2]) as ref,
        lzma.open(folder / TAPE) as latest,
    ):
        next(f)
        identities = {(i, h): k for i, h, k, *_ in json.loads(next(records))}
        for j in range(572):
            z = json.loads(next(latest))
            require(
                all(
                    identities[t[1], t[2]] == trial.feature.SHEETS[t[0]][0]
                    for t in z[2]
                ),
                "subclass mismatch",
            )
            compare(
                z,
                prior(
                    *z[:2],
                    json.loads(next(f)),
                    json.loads(next(records)),
                    json.loads(next(ref)),
                ),
                stats,
                events,
                j,
            )
        extra, _ = json.loads(next(f))
        require(
            all(x[0][3] is True for x in extra)
            and not any(t.read(1) for t in (f, records, ref, latest)),
            "extra observation",
        )
    summary = []
    for (name, tag, g, arm, site, wave), t in sorted(stats.items()):
        n = t["starts"]
        k = 8 if site == "road" else 1
        divisor = n * k * (12 if site == "road" else 1)
        require(
            n == (572 if wave == "all" else 286)
            and t["friends"] + t["selfSafe"] + t["dead"] + t["open"] == 4 * k * n
            and t["selfCrossed"] <= t["selfSafe"]
            and t["friendsCrossed"] <= t["friends"]
            and t["selfCrossed"] + t["friendsCrossed"] == t["crossed"]
            and t["lowerThanOff"] + t["higher"] + t["unchangedAfterUse"]
            == t["firedStart"],
            "unbalanced",
        )
        summary.append(
            {
                "identity": name,
                "tag": tag,
                "grid": g,
                "arm": arm,
                "task": site,
                "batch": wave,
                "n": n,
                **{
                    key: t[key]
                    for key in (
                        "firedStart",
                        "higher",
                        "lowerThanOff",
                        "unchangedAfterUse",
                        "lifeOnlyAfterUse",
                        "first",
                        "arrived",
                        "unresolved",
                        "visits",
                        "selfCrossed",
                        "friendsCrossed",
                        "finish",
                        "finishPlus",
                        "finishMinus",
                        "selfSafe",
                        "friends",
                        "dead",
                        "open",
                        "lower",
                        "upper",
                        "lowerNet",
                    )
                },
                "observedChange": F(t["lowerPlus"] - t["lowerMinus"], divisor),
                "net": F(t["lowerNet"], divisor),
                "denominator": divisor,
                "rankEligible": False,
            }
        )
    return {
        "outcomes": summary,
        "activity": [
            {"tag": t, "grid": g, "arm": a, "room": r, **dict(c), "rankEligible": False}
            for (t, g, a, r), c in sorted(events.items())
        ],
    }


def meta(folder):
    return {
        "rankEligible": False,
        "code": sha(Path(__file__).read_bytes()),
        "source": sources(),
        "earlier": [sha(p.read_bytes()) for p in archive.PRIOR],
        "endpoints": sha((exit_confirm.PUBLIC / "evidence.json").read_bytes()),
        "setting": trial.stamp(),
        "tape": sha((folder / TAPE).read_bytes()),
    }


def publish(root, out):
    require(
        (root / "inputs.txt").read_bytes() == encode(trial.stamp())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((root / f"{j}.json").read_bytes() + b"\n")
    tables = [save(out, k, v) for k, v in evaluate(out).items()]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"tables": tables}) + b"\n")


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(encode(info) == encode(meta(folder)), "different cohort")
    for (k, v), (name, n, h) in zip(evaluate(folder).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{key: str(value) for key, value in row.items()} for row in v],
            "different results",
        )
    return sum(t[1] for t in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
