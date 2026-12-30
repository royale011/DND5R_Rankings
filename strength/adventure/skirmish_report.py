"""Same opening, same kit. Compare tactics within a seat and school within a tactic."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import protector_results as base
    from . import skirmish_trials as trial
else:
    import protector_results as base
    import skirmish_trials as trial

PUBLIC = ROOT / "docs/work-notes/skirmish-20261226"
TAPE = "parties.jsonl.xz"
ARMS = ("aim", "parent", "off", "duel", "footwork", "both")
SITES = base.archive.AREAS
EXTRA = trial.skirmish.CUES
OBSERVED = ("duel", "opportunity", "saved", "dash")


def clean(arm, item):
    require(
        set(item) <= set(EXTRA) | {"duel", "opportunity"}
        and all(type(x) is int and x >= 0 for x in item.values()),
        "unexpected charge",
    )
    c = Counter(item)
    swings = c["bow"] + c["blade"]
    require(
        c["duel"] + c["overlap"]
        <= c["qualified"]
        <= c["alone"]
        <= c["contact"]
        <= swings
        and c["overlap"] <= c["plain"]
        and c["duel"] + c["plain"] <= c["hit"] <= swings
        and c["aim"] <= swings,
        "bad Sneak Attack",
    )
    require(
        c["opportunity"] <= c["threat"]
        and c["dash"] + c["saved"] + c["leave"] <= c["slip"] <= c["engage"]
        and max(c["withdraw"], c["stopped"]) <= c["slip"],
        "bad withdrawal",
    )
    require(not c["engage"] or arm != "aim", "unplanned advance")
    require(
        not (c["dash"] or c["saved"] or c["opportunity"])
        or arm in ("footwork", "both"),
        "unpaid Disengage",
    )
    require(not c["duel"] or arm in ("duel", "both"), "free Sneak Attack")
    return {k: v for k, v in item.items() if k not in EXTRA}


def points(slot, row, arm, log):
    g, key, z, paths, book, pins, out, series = row
    sites = {}
    for place, seen in book.items():
        counts = Counter()
        if place == "station":
            require(series and seen == series[0][2], "missing encounter")
            samples = [t[2] for t in series]
        else:
            samples = [seen]
        for sample in samples:
            clean(arm, sample)
            counts.update(sample)
        sites[place] = counts
        t = log[g, arm, place]
        t.update(visits=len(samples))
        for k in (*EXTRA, "duel", "opportunity"):
            t[k] += counts[k]
    q = {k: clean(arm, t) for k, t in book.items()}
    s = [[a, b, clean(arm, v)] for a, b, v in series]
    scores, _ = base.one("swash", slot, (g, key, z, paths, q, pins, out, s))
    for mission, v in scores.items():
        subset = (
            ("trail", "station") if mission == "road" else ("den", "mouth", "overhang")
        )
        evidence = sum((sites.get(t, Counter()) for t in subset), Counter())
        v["firedStart"] = int(any(evidence[k] for k in OBSERVED))
        v["engagedStart"] = int(bool(evidence["engage"]))
        v["attackStart"] = int(bool(evidence["duel"]))
        v["positionStart"] = int(
            bool(evidence["dash"] or evidence["saved"] or evidence["opportunity"])
        )
    return scores


def naked(v):
    return [v[0], v[1], v[2], v[3], v[6], [t[:2] for t in v[7]]]


def compare(j, rows, historical, events, stats):
    seed, seat, mass, lines = rows
    key, slot, earlier = historical
    ref = [t for t in earlier if t[0] == "swash"]
    order = trial.pilot.draws()[j]
    require(
        seed == key == order[0]
        and seat == slot == order[1].index(0)
        and len(ref) == 1
        and ref[0][1:4] == [292, 0, mass],
        "mismatched equipment",
    )
    observed = {}
    for (g, i), (style, idx, row) in zip(
        product(base.archive.GRIDS, range(len(ARMS))), lines, strict=True
    ):
        method, who, option = trial.OPTIONS[i]
        arm = ARMS[i]
        require(
            style == method
            and row[:2] == [g, option]
            and idx == (271 if who == trial.ROGUE else 292),
            "unexpected assignment",
        )
        scores = points(seat, row, arm, events)
        if arm == "aim":
            [old] = [v for v in ref[0][-1] if v[:2] == [g, "off"]]
            require(
                naked(old) == naked(row),
                "parent tactic no longer reproduces prior results",
            )
        if arm == "parent":
            anchor = row
        if arm == "off":
            require(
                row[:5] == anchor[:5] and row[6:] == anchor[6:],
                "disabled subclass differs from parent",
            )
        for site, value in scores.items():
            observed[g, arm, site] = value
            same = observed[g, "aim" if arm == "aim" else "parent", site]
            if arm not in ("aim", "parent", "off"):
                require(
                    value["firedStart"] or value == same,
                    "movement with no ability decision",
                )
            for b in ("all", "a" if j < 286 else "b"):
                line = stats[g, arm, site, b]
                line.update(value)
                line["gain"] += value["lower"] > same["lower"]
                line["loss"] += value["lower"] < same["lower"]
                line["lifeOnly"] += int(
                    value["lower"] == same["lower"]
                    and any(value[k] != same[k] for k in base.archive.FIELDS)
                )
                line["vsAim"] += value["lower"] - observed[g, "aim", site]["lower"]
                line["vsParent"] += value["lower"] - same["lower"]
                line["earlierFinish"] += same["finish"]
                line["plus"] += max(0, value["finish"] - same["finish"])
                line["minus"] += max(0, same["finish"] - value["finish"])


def evaluate(folder, baseline):
    stats = defaultdict(Counter)
    events = defaultdict(Counter)
    with lzma.open(baseline / base.TAPE) as orig, lzma.open(folder / TAPE) as tape:
        for j in range(572):
            try:
                compare(
                    j, json.loads(next(tape)), json.loads(next(orig)), events, stats
                )
            except Exception as exc:
                raise ValueError(("check opening", j)) from exc
        require(not orig.read(1) and not tape.read(1), "extra opening")
    rows = []
    for (g, arm, task, b), v in sorted(stats.items()):
        n = v["starts"]
        d = n * (8 if task == "road" else 1)
        require(
            n == (572 if b == "all" else 286)
            and sum(v[k] for k in base.archive.FIELDS) == 4 * d
            and v["finish"] == v["earlierFinish"] + v["plus"] - v["minus"]
            and v["gain"] + v["loss"] + v["lifeOnly"] <= n
            and v["lower"] <= v["upper"],
            "population",
        )
        rows.append(
            dict(
                grid=g,
                arm=arm,
                task=task,
                batch=b,
                n=n,
                denominator=d * (12 if task == "road" else 1),
                **{
                    k: v[k]
                    for k in (
                        "firedStart",
                        "attackStart",
                        "positionStart",
                        "engagedStart",
                        "gain",
                        "loss",
                        "lifeOnly",
                        "first",
                        "unresolved",
                        "arrived",
                        "visits",
                        "finish",
                        "plus",
                        "minus",
                        "selfCrossed",
                        "friendsCrossed",
                        *base.archive.FIELDS,
                        "lower",
                        "upper",
                        "vsAim",
                        "vsParent",
                    )
                },
                rankEligible=False,
            )
        )
    return {
        "tactics": rows,
        "moves": [
            dict(grid=g, arm=a, room=p, **v, rankEligible=False)
            for (g, a, p), v in sorted(events.items())
        ],
    }


def inputs(folder, baseline):
    return {
        "code": sha(Path(__file__).read_bytes()),
        "method": trial.stamp(),
        "reference": sha((baseline / "evidence.json").read_bytes()),
        "observations": sha((baseline / base.TAPE).read_bytes()),
        "tape": sha((folder / TAPE).read_bytes()),
        "rankEligible": False,
    }


def publish(root, out, baseline=base.PUBLIC):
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
    tables = [save(out, k, v) for k, v in evaluate(out, baseline).items()]
    (out / "evidence.json").write_bytes(
        encode(inputs(out, baseline) | {"tables": tables}) + b"\n"
    )


def verify(folder=PUBLIC, baseline=base.PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(encode(info) == encode(inputs(folder, baseline)), "wrong source")
    for (k, v), (name, n, h) in zip(
        evaluate(folder, baseline).items(), tables, strict=True
    ):
        require(
            name == k + ".csv"
            and n == len(v)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{key: str(value) for key, value in row.items()} for row in v],
            "changed records",
        )
    return sum(t[1] for t in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) > 1:
        publish(*args)
    else:
        print(verify(*args))
