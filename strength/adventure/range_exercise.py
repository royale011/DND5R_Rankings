"""Read existing L13 histories through the interval machinery. No tier, grade or rank is issued."""

import json
import lzma
import sys
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import ability_outcomes, day_ranges, rotation_report
from strength.adventure import delivery_bounds as day
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.score_ranges import Span

PUBLIC = ROOT / "docs/work-notes/day-ranges-20261226"
TRIAL = day.style_report
FIRST = TRIAL.PUBLIC / TRIAL.read.TAPE
SECOND = day.origin_results.PUBLIC / day.origin_results.TAPE
KEYS = tuple(
    product(
        day.PACKS,
        ("square", "alternating"),
        ("same", "fast"),
        ("a", "b", "all"),
        day.GROUPS,
    )
)


def observations():
    roster = tuple(day.rotation.Start(*v) for v in TRIAL.run.cases())
    rotation = day.rotation.Rotation((roster[:286], roster[286:]))
    evidence = defaultdict(list)
    visits = 0
    for j, seat, key, raw in day.starts():
        require(roster[j] == seat, "roster mismatch")
        leaf = day.value(raw, "lit", "/".join((str(seat.seed), *key)))[0]
        evidence[key].append((seat, leaf))
    for label, source in zip(day.PACKS, (FIRST, SECOND), strict=True):
        with lzma.open(source) as batch:
            for seat, line in zip(roster, batch, strict=True):
                seed, slot, series = json.loads(line)
                require(
                    seat.seed == seed and seat.order.index(0) == slot, "changed slot"
                )
                for role, name, i, _, pairs in series:
                    require(
                        (role == "reserve" and name == "off" and not i)
                        or role in day.ROLES
                        and name in day.GROUPS,
                        "other contract",
                    )
                    for grid, tr, _, _, sequence, _ in pairs:
                        _raw, readings, _ = ability_outcomes.episodes(
                            "reserve",
                            "off",
                            tr,
                            {},
                            slot,
                            [[pin, t, None] for pin, t, _ in sequence],
                        )
                        marker = sequence[0][0] if sequence else None
                        key = (label, role, name, grid, "road")
                        tree = rotation_report.fort(
                            readings, marker, "/".join((str(seed), *key))
                        )
                        visits += len(sequence)
                        evidence[key].append((seat, tree))
    return rotation, evidence, visits


def readback():
    rotation, evidence, visits = observations()
    previous = {
        (r["input"], r["grid"], r["exit"], r["batch"], r["name"], r["style"]): r
        for r in data(day.PUBLIC / "intervals.csv")
        if r["condition"] == "lit"
    }
    matched = {}
    for key, group in evidence.items():
        kit, role, name, g, mission = key
        if role == "reserve":
            continue
        ref = evidence["original", "reserve", "off", g, mission]
        is_road = mission == "road"
        design = rotation_report.DESIGN if is_road else day.score.Design(())
        rows = rotation.compare(design, group, ref)
        require(len(rows) == 572, "incomplete rotation")
        # Actual study trees must stay excluded even if a particular
        # comparison happens to collapse to a single point.
        try:
            day_ranges.reviewed(rotation, design, group, ref)
        except ValueError as e:
            require(str(e) == "diagnostic or duplicate endpoint", "not a diagnostic")
        else:
            raise ValueError("promoted research")
        for b, draw in (("a", rows[:286]), ("b", rows[286:]), ("all", rows)):
            n = len(draw)
            x = Span(sum(z.own[0] for z in draw) / n, sum(z.own[1] for z in draw) / n)
            y = Span(sum(z.ref[0] for z in draw) / n, sum(z.ref[1] for z in draw) / n)
            require(
                x - y
                == Span(sum(z.low for z in draw) / n, sum(z.high for z in draw) / n),
                "wrong pairing",
            )
            matched[*key, b] = x, y
    require(len(matched) == 3 * 2 * 3 * (6 * 2 + 6), "missing subject")
    records = []
    for kit, g, who, b, name in KEYS:
        sides = []
        for role in day.ROLES:
            h = kit if role == "archer" else "original"
            t = previous[kit, g, who, b, name, role]
            x, y = matched[h, role, name, g, "road", b]
            u, v = matched[h, role, name, g, who, b]
            require(
                u - v == Span(F(t["deliveryLow"]), F(t["deliveryHigh"]))
                and u.low - v.low == F(t["deliveryKnown"])
                and (x.low - y.low + u.low - v.low) / 2 == F(t["deliveryTwoTasks"]),
                "other result",
            )
            sides.append((x, y, u, v))
        for test, z in zip(
            day.ROLES + ("mean",),
            (
                *sides,
                tuple((x + y).scale(F(1, 2)) for x, y in zip(*sides, strict=True)),
            ),
            strict=True,
        ):
            x, y, u, v = z
            left = (x + u).scale(F(1, 2))
            right = (y + v).scale(F(1, 2))
            interval = left - right
            records.append(
                {
                    "origin": kit,
                    "grid": g,
                    "exit": who,
                    "batch": b,
                    "name": name,
                    "style": test,
                    "starts": 572 if b == "all" else 286,
                    "firstLow": (x - y).low,
                    "firstHigh": (x - y).high,
                    "secondLow": (u - v).low,
                    "secondHigh": (u - v).high,
                    "confirmed": left.low - right.low,
                    "actorOpen": left.high - left.low,
                    "reserveOpen": right.high - right.low,
                    "low": interval.low,
                    "high": interval.high,
                    "rankEligible": False,
                }
            )
    return records, {
        "starts": 572,
        "groups": len(matched) // 3,
        "station": visits,
        "rankEligible": False,
    }


def signature():
    return {
        str(p.relative_to(ROOT)): sha(p.read_bytes())
        for p in (
            FIRST,
            SECOND,
            day.PUBLIC / "intervals.csv",
            day.blast.PUBLIC / day.blast.TAPE,
            Path(day_ranges.__file__),
        )
    } | {"source": sha(Path(__file__).read_bytes())}


def evaluate(folder=PUBLIC, create=False):
    table, info = readback()
    if create:
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
            "external",
        )
        folder.mkdir()
        meta = {
            "evidence": signature(),
            "summary": info,
            "table": save(folder, "scenarios", table),
            "rankEligible": False,
        }
        (folder / "evidence.json").write_bytes(encode(meta) + b"\n")
    check = json.loads((folder / "evidence.json").read_bytes())
    f, size, h = check.pop("table")
    require(
        check == {"summary": info, "evidence": signature(), "rankEligible": False}
        and f == "scenarios.csv"
        and len(table) == size
        and sha((folder / f).read_bytes()) == h
        and data(folder / f) == [{k: str(v) for k, v in r.items()} for r in table],
        "damaged results",
    )
    return info


if __name__ == "__main__":
    print(evaluate(Path(sys.argv[1]), True) if len(sys.argv) > 1 else evaluate())
