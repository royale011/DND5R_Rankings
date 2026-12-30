"""Which check mattered? Matched early-only and late-only controls with the same prior travel."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import defense_review
    from . import initiative_segments as experiment
else:
    import defense_review
    import initiative_segments as experiment

TAB = experiment.trials
PUBLIC = ROOT / "docs/work-notes/initiative-parts-20261226"
BASE = defense_review.directory("order")
TAPE = "second.jsonl.xz"
JOBS = TAB.core.paired.STYLES
PHASES = ("off", "early", "late", "both")


def view(row):
    return (
        row[5],
        row[3],
        row[6],
        {k: row[4]["exit-" + k]["position"] for k in JOBS if "exit-" + k in row[4]},
    )


def verify_state(piece, seat, intermediate):
    pins, body, terminal, orders = piece
    values = TAB.assignment_entry.outcomes(body)
    TAB.assignment_entry.check(pins, values)
    require(
        [k for k, _ in terminal] == list(JOBS) and set(orders) <= set(JOBS),
        "unrecognized exit",
    )
    results = {}
    for (key, marks), v in zip(terminal, values, strict=True):
        result = TAB.exit_masks.verify(marks, seat, v)
        require(bool(v["acquired"]) == (key in orders), "missing order")
        position = 0
        if key in orders:
            if intermediate:
                line = orders[key]
                require(
                    len(line) == 5 and set(line) == {0, 1, 2, 3, "defenders"},
                    "not a party",
                )
                position = line.index(seat) + 1
            else:
                position = orders[key]
        results[key] = Counter(
            engine=v["engine"],
            acquired=v["acquired"],
            finish=v["delivered"],
            selfSafe=result["selfSafe"],
            friends=result["friends"],
            dead=result["dead"],
            open=result["open"],
            position=position,
        )
    return results


def match(left, right, key, one, two, j, counters, details):
    require(left[0] == right[0], "moved before the new initiative")
    locate = JOBS.index(key)
    same = left[1][locate] == right[1][locate] and left[2][locate] == right[2][locate]
    require(
        0 <= two["position"] <= one["position"] <= 5
        and bool(two["position"]) == bool(one["position"])
        and (one["position"] != two["position"] or same),
        "changed outcome without reordering",
    )
    counters["eligible" + str(j)] += int(one["acquired"])
    counters["moved" + str(j)] += int(one["position"] != two["position"])
    counters["altered" + str(j)] += int(not same)
    counters["wins" + str(j)] += int(one["finish"] < two["finish"])
    counters["losses" + str(j)] += int(one["finish"] > two["finish"])
    details["position" + str(j)] = one["position"]
    details["later" + str(j)] = two["position"]


def classify(seed, slot, raw, new, counts, examples, batch):
    keys = [(tag, g) for tag in experiment.arm.SHEETS for g in TAB.core.GRIDS]
    require([(v[0], v[1]) for v in new] == keys, "missing contact")
    for (tag, grid, early, late), (_, _, _, _, rows) in zip(
        new, [item for item in raw for _ in TAB.core.GRIDS], strict=True
    ):
        off, both = [v for v in rows if v[0] == grid]
        require(
            off[1] == "off" and both[1] == experiment.arm.SHEETS[tag][2][0],
            "different grouping",
        )
        pairs = (view(off), early, late, view(both))
        stats = [verify_state(row, slot, i in (1, 2)) for i, row in enumerate(pairs)]
        for key in JOBS:
            values = [z[key] for z in stats]
            outcomes = [v["finish"] for v in values]
            success = Counter(starts=1)
            row = {"seed": seed, "seat": slot, "tag": tag, "grid": grid, "task": key}
            for prefix, v in zip(PHASES, values, strict=True):
                row[prefix] = v["finish"]
                for k, value in v.items():
                    success[prefix + "_" + k] += value
            for i, j in ((0, 2), (1, 3)):
                match(pairs[i], pairs[j], key, values[i], values[j], i, success, row)
            a, b, c, d = outcomes
            term = d - b - c + a
            success.update(
                exchange=term,
                interactive=int(term != 0),
                earlyOnly=b - a,
                lateOnly=c - a,
                bothDiff=d - a,
            )
            if len(set(outcomes)) > 1:
                examples.append(dict(**row, rankEligible=False))
            for wave in ("all", batch):
                counts[tag, grid, key, wave].update(success)


def calculate(folder, base):
    counts = defaultdict(Counter)
    examples = []
    with lzma.open(base / defense_review.TAPE) as x, lzma.open(folder / TAPE) as y:
        for j, (a, b, case) in enumerate(zip(x, y, TAB.pilot.draws(), strict=True)):
            seed, seat, raw = json.loads(a)
            k, index, lines = json.loads(b)
            require(
                k == seed == case[0]
                and seat == index == case[1].index(0)
                and [q[0] for q in raw] == list(experiment.arm.SHEETS),
                "changed opening",
            )
            classify(seed, seat, raw, lines, counts, examples, "a" if j < 286 else "b")
    totals = []
    study = {
        (r["tag"], r["grid"], r["task"], r["batch"], r["arm"]): r
        for r in data(base / "outcomes.csv")
    }
    for tag, g, job, wave in product(
        experiment.arm.SHEETS, TAB.core.GRIDS, JOBS, ("all", "a", "b")
    ):
        key = tag, g, job, wave
        t = counts.pop(key)
        require(
            t["starts"] == (572 if wave == "all" else 286)
            and t["earlyOnly"] + t["lateOnly"] + t["exchange"] == t["bothDiff"],
            "incorrect weights",
        )
        for name, choice in [
            ("off", "off"),
            ("both", experiment.arm.SHEETS[tag][2][0]),
        ]:
            row = study[*key, choice]
            require(
                all(
                    t[name + "_" + k] == int(row[k])
                    for k in ("finish", "selfSafe", "friends", "dead", "open")
                ),
                "different endpoint",
            )
        for prefix in PHASES:
            require(
                sum(
                    t[prefix + "_" + k] for k in ("selfSafe", "friends", "dead", "open")
                )
                == 4 * t["starts"],
                "lost someone",
            )
        totals.append(
            dict(
                tag=tag,
                grid=g,
                task=job,
                batch=wave,
                **dict(t),
                change=F(t["bothDiff"], t["starts"]),
                rankEligible=False,
            )
        )
    require(not counts, "extra scenario")
    return totals, examples


def meta(out, base):
    return {
        "rankEligible": False,
        "runner": experiment.stamp(),
        "code": sha(Path(__file__).read_bytes()),
        "parent": sha((base / "evidence.json").read_bytes()),
        "raw": sha((out / TAPE).read_bytes()),
    }


NAMES = ("phases", "changed")


def generate(src, out, base):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes()
        == encode([experiment.stamp(), sha((base / defense_review.TAPE).read_bytes())]),
        "inputs",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as tape:
        for j in range(572):
            tape.write((src / f"{j}.json").read_bytes() + b"\n")
    tables = [save(out, k, v) for k, v in zip(NAMES, calculate(out, base), strict=True)]
    (out / "evidence.json").write_bytes(
        encode(meta(out, base) | {"tables": tables}) + b"\n"
    )
    print(tables)


def verify(out=PUBLIC, base=BASE):
    x = json.loads((out / "evidence.json").read_bytes())
    refs = x.pop("tables")
    require(encode(meta(out, base)) == encode(x), "inputs changed")
    for (name, n, h), key, v in zip(refs, NAMES, calculate(out, base), strict=True):
        require(
            name == key + ".csv"
            and n == len(v)
            and h == sha((out / name).read_bytes())
            and data(out / name) == [{k: str(z) for k, z in r.items()} for r in v],
            "not matched",
        )
    return [t[1] for t in refs]


if __name__ == "__main__":
    if len(sys.argv) == 4:
        generate(*map(Path, sys.argv[1:]))
    else:
        print(verify())
