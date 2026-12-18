"""Exact approach controls and sampled extraction outcomes. No rating output."""

import csv
import gzip
import io
import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import ironrot_approach as road
from . import ironrot_grid, ironrot_paths
from . import militia_exchange as fight
from .chain_catalog import read, require
from .chapter_hands import load
from .chapter_replay import BATCHES, CONDITIONS, PROFILES, STARTS, jobs
from .live_pilot import sha
from .margin_review import LABELS, classify
from .social_report import percent
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "chapter_sources.json"
REF = ("Ref", "replacement", "")
UNITS = {
    "hours",
    "days",
    "helpHours",
    "extraLegHours",
    "workshopHours",
    "ruinsHours",
    "frozen",
    "actions",
    "cures",
    "lateActions",
    "earlyActions",
    "noCureActions",
    "stillFrozen",
    "slotLevels",
    "remainingHP",
    "flankActions",
    "backActions",
    "firstActions",
    "firstFromReachActions",
    "ownerFirstActions",
}
MEASURES = ("collected", "rodOut", "allOut")


def verify():
    data = json.loads(PINS.read_bytes())
    require(len(data["refs"]) == len({(f, p) for f, p, _ in data["refs"]}) == data["count"], "check sources")
    for f, p, h in data["refs"]:
        require(digest(read(f, p)) == h, "reread source: " + p)
    for f, h in data["previous"].items():
        require(sha((HERE / f).read_bytes()) == h, "previous input changed")
    require(len(data["additional"]) == 3, "missing individual ability evidence")
    for path, i, h in data["additional"]:
        file = (ROOT / path).resolve()
        require(
            file.is_relative_to(ROOT / "5etools-homebrew")
            or file.is_relative_to(ROOT / "5etools-unearthed-arcana"),
            "invalid reference",
        )
        require(digest(json.loads(file.read_bytes())["subclassFeature"][i]) == h, "changed ability")
    return data


def conditional(team, geom):
    """All with the same clear follow-up turns. The order controls are complete alternatives."""
    primary = fight.run(team, geom["packed-5"])
    close = fight.run(team, geom["packed-5"], first=True)
    reach = fight.run(team, geom["packed-10"], first=True)
    flank = fight.run(team, geom["flank-5"], first=True)
    backing = fight.run(team, geom["back-5"], first=True)
    return {
        **primary,
        "firstDown": close["down"],
        "firstActions": close["actions"],
        "firstFromReachDown": reach["down"],
        "firstFromReachActions": reach["actions"],
        "flankActions": flank["actions"],
        "flankAll": flank["allFrozen"],
        "backActions": backing["actions"],
        "noCureActions": fight.run(team, geom["packed-5"], permit=False)["actions"],
        "lateActions": fight.run(team, geom["packed-5"], order=(1, 2, 3, 0))["actions"],
        "ownerFirstActions": fight.run(team, geom["packed-5"], owner_first=True)["actions"],
    }


def exact(groups, layouts):
    result = {}
    for key, cards, npc, last in jobs(groups):
        totals = Counter()
        for subject, w in groups[(*key[:3], 13)].items():
            others = groups[key[3], "base" if key[3] == "Bard" else "replacement", "", 13]
            for fourth, z in others.items():
                team = (subject, *npc, fourth)
                for name, value in road.calibrate(team).items():
                    totals[name] += w * z * value
                for mode, layout in layouts.items():
                    for name, value in conditional(team, layout).items():
                        totals[mode + "-" + name] += w * z * value
        result[key] = totals
    return result


def named(key):
    return {"identity": key[0], "role": key[1], "variant": key[2], "anchor": key[3]}


def delta(values, alt, cohort):
    out = {}
    for k, v in values.items():
        divisor = 100 if k in cohort else 1
        out[k] = percent(v / divisor)
        out[k + "Net"] = percent((v - alt[k]) / divisor)
    return out


def compare_exact(table, decision):
    journey = []
    militia = []
    flip = []
    flags = Counter()
    for key, row in table.items():
        ref = table[REF + (key[3],)]
        travel = {n: v for n, v in row.items() if "-" not in n}
        journey.append({**named(key), **delta(travel, ref, UNITS)})
        for mode in ("square", "alternating"):
            if mode in decision["quarantined"]:
                continue
            data = {n.split("-", 1)[1]: v for n, v in row.items() if n.startswith(mode + "-")}
            control = {k: ref[mode + "-" + k] for k in data}
            militia.append({**named(key), "mode": mode, **delta(data, control, UNITS)})
            if mode != decision["primary"] or key[1] == "replacement":
                continue
            for old, new in (
                ("actions", "firstActions"),
                ("firstActions", "firstFromReachActions"),
                ("noCureActions", "actions"),
                ("lateActions", "actions"),
                ("firstActions", "flankActions"),
                ("actions", "ownerFirstActions"),
            ):
                change = data[new] - data[old]
                base = control[new] - control[old]
                label = classify((change, change), (base, base))
                flags[key[3], old, new, label] += 1
                if label.startswith("opposite"):
                    flip.append(
                        {
                            **named(key),
                            "start": old,
                            "end": new,
                            "own": percent(change / 100),
                            "substitute": percent(base / 100),
                            "net": percent((change - base) / 100),
                        }
                    )
    return journey, militia, flags, flip


def readback(folder, hash_, expected):
    rows = json.loads((folder / "summary.json").read_bytes())
    require(digest(rows) == hash_, "changed starting cohort, seed, or trace")
    require([tuple(r[0]) for r in rows] == sorted(expected), "missing or duplicate team")
    by = {}
    for key, series in rows:
        require(tuple(b for b, r in series) == BATCHES, "wrong batches")
        for b, fields in series:
            require(fields.keys() == CONDITIONS.keys(), "missing control")
            for r in fields.values():
                require(all(type(t) is int and t >= 0 for t in r.values()), "invalid count")
                require(
                    0 <= r["allOut"] <= r["rodOut"] <= r["collected"] <= r["trigger"] <= STARTS,
                    "bad delivery counts",
                )
                require(
                    r["outside"] + r["down"] <= 4 * STARTS and r["outside"] >= 4 * r["allOut"],
                    "impossible evacuation",
                )
                require(r["slots"] >= r["feather"] + r["shields"] + r["fly"] + r["dispels"], "unpaid spell")
                require(
                    r["ownDown"] + r["othersDown"] == r["down"]
                    and r["ownOut"] + r["othersOut"] == r["outside"],
                    "inconsistent team state",
                )
            require(fields["noSlots"]["slots"] == 0, "used depleted slots")
        by[tuple(key)] = dict(series)
    return by


def summarize(counts, prefix):
    return [
        {"study": prefix, "anchor": a, "start": k, "end": j, **{q: counts[a, k, j, q] for q in LABELS}}
        for a, k, j in sorted({k[:3] for k in counts})
    ]


def sampled(by):
    means = []
    events = []
    changes = Counter()
    opposite = []
    for key, series in by.items():
        ref = by[REF + (key[3],)]
        for label in CONDITIONS:
            tot = Counter()
            alt = Counter()
            for batch, records in series.items():
                r = records[label]
                events.append({**named(key), "condition": label, "batch": batch, "starts": STARTS, **r})
                tot.update(r)
                alt.update(ref[batch][label])
            n = len(series) * STARTS
            if label in ("shared", "handoff"):
                vals = {
                    k: F(v, n)
                    for k, v in tot.items()
                    if k in MEASURES
                    or k
                    in (
                        "down",
                        "outside",
                        "slots",
                        "ownOut",
                        "othersOut",
                        "ownDown",
                        "othersDown",
                        "recovered",
                    )
                }
                others = {k: F(alt[k], n) for k in vals}
                means.append(
                    {
                        **named(key),
                        "condition": label,
                        **delta(vals, others, {"down", "outside", "slots", "othersOut", "othersDown"}),
                    }
                )
            if label != "shared" and key[1] != "replacement":
                for k in MEASURES:
                    shifts = [
                        (series[b][label][k] - series[b]["shared"][k], ref[b][label][k] - ref[b]["shared"][k])
                        for b in BATCHES
                    ]
                    x, y = map(sum, zip(*shifts, strict=True))
                    flag = classify((x, x), (y, y))
                    changes[key[3], k, label, flag] += 1
                    if flag.startswith("opposite"):
                        repeat = all(classify((a, a), (b, b)) == flag for a, b in shifts)
                        opposite.append(
                            {
                                **named(key),
                                "metric": k,
                                "control": label,
                                "own": x,
                                "substitute": y,
                                "net": x - y,
                                "bothBatches": repeat,
                            }
                        )
    return means, events, changes, opposite


def save(folder, name, rows, *, compress=False):
    if not rows:
        return None
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    content = buf.getvalue().encode("utf-8-sig")
    if compress:
        content = gzip.compress(content, compresslevel=7, mtime=0)
    file = name + ".csv" + (".gz" if compress else "")
    (folder / file).write_bytes(content)
    return [file, len(rows), sha(content)]


def continuation(summary, details, follow):
    prior = ROOT / "docs/work-notes/tier-three-20261219/history.csv"
    with prior.open(encoding="utf-8-sig") as f:
        history = list(csv.DictReader(f))
    for label, data in (("militia", summary), ("ironrot", details)):
        for anchor in ("Ref", "Bard"):
            indicators = {k: sum(r[k] for r in data if r["anchor"] == anchor) for k in LABELS}
            history.append({"scope": f"{label}-{anchor}", "n": sum(indicators.values()), **indicators})
    for r in follow:
        require(
            r["neither"] + r["saveOnly"] + r["directOnly"] + r["both"] == r["n"]
            and r["directOnly"] + r["both"] == r["allOut"]
            and r["saveOnly"] + r["both"] == r["reserve_allOut"],
            "unpaired exercise",
        )
        if r["key"] in ("Wizard", "Ref"):
            require(not r["directOnly"] and not r["saveOnly"], "control changed")
    return history


def build(root, body, casts, extra, results, validation, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external work only")
    pins = verify()
    hands = load(root, body, casts, extra, PROFILES)
    layouts, pick = ironrot_grid.trial()
    paths, route = ironrot_paths.build()
    variants = {k: v for k, v in layouts.items() if k not in pick["quarantined"]}
    values = exact(hands, variants)
    approach, militia, flags, flip = compare_exact(values, pick)
    previous = readback(results, pins["summary"], values.keys())
    means, events, changes, opposite = sampled(previous)
    confirm = json.loads((validation / "follow.json").read_bytes())
    require(digest(confirm) == pins["follow"], "fresh-draw panel drift")
    d1 = summarize(flags, "militia")
    d2 = summarize(changes, "ironrot")
    rows = {
        "approach": approach,
        "militia": militia,
        "evacuation": means,
        "counts": events,
        "reserve": confirm,
        "directions": d1 + d2,
        "opposite": opposite,
        "militia-opposite": flip,
        "history": continuation(d1, d2, confirm),
    }
    out.mkdir()
    storage = [
        save(out, name, table, compress=name in ("counts", "opposite", "militia-opposite"))
        for name, table in rows.items()
    ]
    scripts = (
        "chapter_trials.py",
        "chapter_replay.py",
        "chapter_hands.py",
        "ironrot_approach.py",
        "ironrot_grid.py",
        "ironrot_grid.mjs",
        "ironrot_paths.py",
        "ironrot_paths.mjs",
        "landro_return.py",
        "militia_exchange.py",
        "rod_reserve.py",
        "grid_policy.py",
        "grid_geometry.mjs",
        "tier_three_cards.py",
        "landro.py",
        "pyarados.py",
        "inquiry_cards.py",
        "field_challenges.py",
        "social_actions.py",
    )
    audit = {
        "sources": sha(PINS.read_bytes()),
        "script": {s: sha((HERE / s).read_bytes()) for s in scripts},
        "counts": len(values),
        "rankEligible": False,
        "seeds": list(BATCHES),
        "perBatch": STARTS,
        "localGeometry": layouts,
        "shaft": paths,
        "selection": [pick, route],
        "tables": [e for e in storage if e],
    }
    (out / "audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return audit["tables"]


if __name__ == "__main__":
    print(build(*map(Path, sys.argv[1:])))
