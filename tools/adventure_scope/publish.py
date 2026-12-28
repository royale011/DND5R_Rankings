"""Signed hand and roster-position reports, with independent cost verification."""

import csv
import io
import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from math import prod
from pathlib import Path

import batch
import briefing
import dependencies as dep
import fold
import margins
import observations as obs
import openings
import priority
import reconcile as back
import schedule as sched

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

DEST = ROOT / "docs/work-notes/scope-20261228"
HERE = Path(__file__).resolve().parent
DAYS = ("2A", "3A")
N = {"2A": 7680, "3A": 6912}
BASE = (0, 0, 0, 0)


def read(f):
    return json.loads(f.read_bytes())


def rows(data):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(data[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    return buf.getvalue().encode("utf-8-sig")


def part(d, i):
    if d == "2A":
        return (
            "replacement" if i < 96 else "cleric",
            "square" if i % 96 >= 48 else "alternating",
        )
    return ("post" if i < 516 else "rotate", "split" if i % 2 else "default")


def spend(x):
    return sum(t for t, h in x["groups"])


def validate_day(day, data, manifest, report):
    require(
        report["stats"]["roster"] == manifest["table"]
        and report["stats"]["roles"] == manifest["short"],
        "wrong opening table",
    )
    owners = back.validate_controller(report, day)
    sheets = report["cards"]
    for n in sheets.values():
        require(sum(f[2] for f in n) == dep.S, "bad weight")
    require(len(data) == N[day] == len(owners), "wrong denominator")
    bank = {(row[0], tuple(row[1])): row for row in data}
    require(set(bank) == set(owners), "missing leaf")
    launches = set()
    roster = []
    leaders = []
    count = Counter()
    for (i, c), r in sorted(bank.items()):
        _phase, leader = owners[i, c]
        launches.add((i, leader))
        other = bank[i, leader]
        require(obs.normal(r) == obs.normal(other), "wrong continuation")
        if c == leader:
            leaders.append([i, list(c), other[3]])
        roster.append([*r[:3], *r[4:]])
        m = prod(k[2] for k in dep.select(sheets, i < 96, c))
        require(m > 0, "empty hand")
        count[i] += m
        require(
            len(r) == 9 and all(len(r[j]) == 64 for j in [2, 3, 4, 7, 8]),
            "missing evidence",
        )
    require(
        digest(sorted(leaders)) == report["leaders"]
        and report["stats"]["physical"] == len(launches)
        and report["stats"]["assembled"] == digest(roster)
        and set(count.values()) == {dep.S**4},
        "wrong owner, weight, or payment",
    )
    fees = report["schedule"]
    scheduled = report["stats"]
    require(
        fees["elapsed"] >= fees["pilot"] + spend(fees["tail"])
        and min(
            fees["elapsed"],
            fees["pilot"],
            scheduled["check_and_restore"],
            scheduled["build"],
        )
        > 0,
        "clock",
    )
    categories = defaultdict(list)
    counts = Counter()
    for ids in batch.cases(day):
        for entries in dep.group(sheets, day, ids, sched.POLICY[day]):
            for i in ids:
                base = bank[i, entries[0][0]]
                needs = part(day, i)
                counts[needs] += 1
                for c, m in entries:
                    r = bank[i, c]
                    require(obs.normal(r) == obs.normal(base), "not equivalent")
                    categories[needs].append((r, m))
    scans = []
    for (team, label), values in sorted(categories.items()):
        total = sum(m for _, m in values)
        seats = len({r[0] for r, m in values})
        require(total == seats * dep.S**4, "mass changed")
        scans.append(
            {
                "day": day,
                "arm": team,
                "condition": label,
                "openings": seats,
                "units": len(values),
                "safeKeys": counts[team, label],
                "seenOnly": len({r[2] for r, m in values}),
                "scoredOnly": len(
                    {
                        (r[0], tuple(r[5][:4] if day == "2A" else r[5][3:5]))
                        for r, m in values
                    }
                ),
                "actualKeys": len(
                    {(r[0], owners[r[0], tuple(r[1])][1]) for r, m in values}
                ),
                "rankEligible": False,
            }
        )
    full = spend(report["independent"])
    total = (
        fees["elapsed"]
        + scheduled["build"]
        + scheduled["check_and_restore"]
        + scheduled["roles"]
    )
    times = {
        "day": day,
        "fullCases": N[day],
        "pilotCases": sum(n[0] for q in fees["times"] for n in q),
        "ran": len(launches),
        "wins": fees["choice"]["wins"],
        "shared": fees["choice"]["use_table"],
        "fullSec": round(full, 4),
        "pilotSec": round(fees["pilot"], 4),
        "estimatedTailSec": round(fees["forecast"], 4),
        "tailSec": round(spend(fees["tail"]), 4),
        "scheduledSec": round(fees["elapsed"], 4),
        "referenceAndRestoreSec": round(total - fees["elapsed"], 4),
        "withChecksSec": round(total, 4),
        "rankEligible": False,
    }
    return scans, times, bank


def fixed(day, bank, source):
    # Vary one member only, retaining the original weights. Grouping under
    # multiple counterfactual teammates does not license a hit across seeds.
    out = []
    for role in range(3):
        for ref in [True, False] if day == "2A" else [False]:
            if ref and role == 1:
                continue
            relevant = [(i, hand) for i, hand in bank if (i < 96) == ref]
            independent = set()
            within = set()
            shadow = defaultdict(set)
            for i, card in relevant:
                names = tuple(dep.select(source, ref, card))
                fixed = tuple(x[0] for j, x in enumerate(names) if j != role)
                choice = dep.program(day, names[1][3], sched.POLICY[day], ref)
                independent.add((i, fixed))
                within.add((i, fixed, names[role][1], choice))
                shadow[i, names[role][0]].add((tuple(q[1] for q in names), choice))
            out.append(
                {
                    "day": day,
                    "party": "replacement" if ref else "ordinary",
                    "focus": dep.ROLES[role],
                    "positions": len(relevant),
                    "fixedTeams": len(independent),
                    "samePartnersKeys": len(within),
                    "nominalHands": len(shadow),
                    "selfOnlyCollisions": sum(len(q) > 1 for q in shadow.values()),
                    "rankEligible": False,
                }
            )
    return out


def weights(day, bank, source):
    # Equal mass on the opening and external conditions. Cohort and
    # preparation shares stay on individual cards as exact integers.
    parties = defaultdict(Counter)
    for (i, c), r in bank.items():
        weight = prod(u[2] for u in dep.select(source, i < 96, c))
        sums = parties[part(day, i)]
        sums["mass"] += weight
        fields = (
            (
                "residentMin",
                "residentMax",
                "relicMin",
                "relicMax",
                "teamMin",
                "teamMax",
                "dead",
                "sentMin",
                "sentMax",
                "at",
            )
            if day == "2A"
            else ("stopped", "map", "dead", "minimum", "maximum", "at")
        )
        for name, value in zip(fields, r[5], strict=True):
            sums[name] += value * weight
    out = []
    for (patch, condition), sums in sorted(parties.items()):
        mass = sums.pop("mass")
        require(mass == dep.S**4 * (48 if day == "2A" else 8), "wrong seed weights")
        out.append(
            dict(
                day=day,
                party=patch,
                condition=condition,
                **{k: round(float(Fraction(n, mass)), 7) for k, n in sums.items()},
                rankEligible=False,
            )
        )
    return out


def verify_grid(records, inputs):
    from strength.adventure.grid_policy import MODES

    require(
        records["choice"] == {"primary": "square", "quarantined": {}}
        and not records["rankEligible"],
        "check ruler first",
    )
    by = {(s, k): note for s, k, note in records["measured"]}
    require(
        len(by) == records["units"] and records["pairs"] == len(inputs) // 2,
        "missing geometry",
    )
    n = Counter()
    for row in inputs:
        mode = part("2A", row[0])[1]
        n[mode, row[2]] += 1
    require(
        set(by) == n.keys() and set(records["totals"]) == set(MODES),
        "unpaired measurements",
    )
    for s in MODES:
        amount = [
            sum(v[i] * n[g, k] for (g, k), v in by.items() if g == s) for i in range(3)
        ]
        require(
            amount == records["totals"][s] and min(amount) > 0, "prices or step count"
        )
    return rows(
        [
            {
                "grid": s,
                "positions": records["pairs"],
                "rangeCalls": v[0],
                "steps": v[1],
                "moves": v[2],
                "rankEligible": False,
            }
            for s, v in sorted(records["totals"].items())
        ]
    )


def verify_signals(entries):
    result = []
    require(len(entries) == 2, "missing initial condition")
    for level, (source, roster, prior) in zip((5, 11), entries, strict=True):
        require(
            len(source) == 13 and all(len(k) == 64 for k in source.values()),
            "missing input",
        )
        fact = briefing.analyze(level, roster)
        require(prior == fact, "changed offer")
        result.append(fact)
    return rows(result)


def opening_records(root):
    a, b = (read(root / d / "manifest.json") for d in ("cleanEntries", "reports"))
    require(
        a["people"] == b["people"] and a["entries"] == b["entries"], "new party mix"
    )
    return {
        "short": b["elapsed"],
        "whole": a["elapsed"],
        "table": digest(b),
        "cells": len(b["entries"]),
        "seats": len(b["people"]),
        "basis": sum(
            len(openings.representatives("2A" if n < 500 else "3A", n))
            for n in (0, 48, 96, 144, 500)
        ),
        "rankEligible": False,
    }


def split_teams(banks):
    # These checks are deliberately unweighted failure searches. Compare
    # identical three other hands and the exact same draw across the two roles.
    saved = []
    for grid, start in (("square", 48), ("alternating", 0)):
        z = Counter()
        for i in range(start, start + 48):
            for card in batch.hands("2A", i + 96):
                w, _c, t, r = card
                old = banks[i, (w, 0, t, r)]
                new = banks[i + 96, card]
                bounds = old[5][:9] != new[5][:9]
                no_order = old[6][4] == 0
                z.update(
                    pairs=1,
                    rawChanges=int(old[5] != new[5]),
                    bounds=int(bounds),
                    noOrders=int(no_order),
                    stillChanged=int(no_order and bounds),
                    newReserve=int(new[6][1] > 0),
                    noClericPaid=int(new[6][1] > 0 and not new[6][3]),
                )
        saved.append(dict(grid=grid, **z, rankEligible=False))
    return saved


def calculate(saved):
    import contrasts

    m = saved["opening"]
    require(
        m["cells"] == 376 and m["basis"] == 22 and m["whole"] > 0 and m["short"] > 0,
        "missing role-specific openings",
    )

    boards = {}
    scans = []
    seconds = []
    roles = []
    outputs = {}
    for k in DAYS:
        base = saved[k]
        data = base["all"]
        summary, t, bank = validate_day(k, data, saved["opening"], base["meta"])
        boards[k] = bank
        scans.extend(summary)
        seconds.append(t)
        roles.extend(fixed(k, bank, base["meta"]["cards"]))
        outputs[k + ".csv"] = rows(weights(k, bank, base["meta"]["cards"]))
        require(len({r[3] for r in data}) > 0, "unrecorded")
    added = fold.verify(
        saved["3A"]["meta"]["cards"], saved["3A"]["all"], saved["together"]
    )
    outputs["meeting.csv"] = rows([added])
    outputs["priority.csv"] = rows(
        priority.compare(saved["priority"], saved["extra"]["fire"])
    )
    trends, history = margins.summarize(boards["2A"], saved["2A"]["meta"]["cards"])
    outputs["directions.csv"] = rows(trends)
    outputs["history.csv"] = rows(history)
    solo, fire, roads = contrasts.analyze(saved["extra"], boards)
    outputs.update(
        {
            "offers.csv": rows(
                [
                    {
                        k: m[k]
                        for k in (
                            "short",
                            "whole",
                            "table",
                            "cells",
                            "seats",
                            "basis",
                            "rankEligible",
                        )
                    }
                ]
            ),
            "swaps.csv": rows(split_teams(boards["2A"])),
            "signals.csv": verify_signals(saved["support"]),
            "geometry.csv": verify_grid(saved["sight"], saved["2A"]["all"]),
            "comparison.csv": rows(scans),
            "cost.csv": rows(seconds),
            "fixed.csv": rows(roles),
            "casting.csv": rows(fire),
            "reserve.csv": rows(solo),
            "orders.csv": rows(roads),
        }
    )
    frame = {
        "groups": scans,
        "together": added,
        "roles": roles,
        "times": seconds,
        "city": weights("2A", boards["2A"], saved["2A"]["meta"]["cards"]),
        "road": roads,
        "signals": [r[-1] for r in saved["support"]],
    }
    outputs["compare.html"] = page(frame)
    return outputs


def page(frame):
    template = (HERE / "page.html.in").read_text(encoding="utf-8")
    require(template.count("__DATA__") == 1, "ambiguous HTML")
    return template.replace(
        "__DATA__", encode(frame).decode().replace("<", "\\u003c")
    ).encode()


def pack(root, dest):
    import fire

    fire.pin()
    briefing.verify_sources()
    saved = {
        "support": read(root / "signals.json"),
        "together": [read(root / "meeting.json"), read(root / "shared.json")],
        "opening": opening_records(root),
        "priority": read(root / "priority.json"),
        "extra": back.unpack(root / "contrasts.xz"),
        "sight": read(root / "distances.json"),
    }
    for day in DAYS:
        saved[day] = {
            "all": back.unpack(root / (day + "-original.xz")),
            "meta": read(root / (day + "-proof.json")),
        }
    outputs = calculate(saved)
    dest.mkdir()
    for key, v in outputs.items():
        (dest / key).write_bytes(v)
    for key, content in saved.items():
        (dest / (key + ".json.xz")).write_bytes(
            lzma.compress(encode(content), preset=2)
        )
    manifest = {p.name: checksum(p) for p in sorted(dest.iterdir())}
    (dest / "summary.json").write_bytes(
        encode({"files": manifest, "program": sched.PROGRAM, "rankEligible": False})
    )


def verify(dest=DEST):
    import fire

    fire.pin()
    briefing.verify_sources()
    signed = read(dest / "summary.json")
    require(
        signed["program"] == sched.PROGRAM and not signed["rankEligible"],
        "not a signed trial",
    )
    saved = {
        k: back.unpack(dest / (k + ".json.xz"))
        for k in ("support", "opening", "extra", "sight", "together", "priority", *DAYS)
    }
    result = calculate(saved)
    files = set(result) | {k + ".json.xz" for k in saved}
    require(
        set(signed["files"]) == files
        and all(checksum(dest / k) == signed["files"][k] for k in files),
        "different files",
    )
    require(
        all((dest / k).read_bytes() == v for k, v in result.items()),
        "changed summaries",
    )
    print("two pre-departure panels, 7680 town and 6912 road results verified")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        pack(*map(Path, sys.argv[1:]))
    else:
        verify(Path(sys.argv[1]) if len(sys.argv) > 1 else DEST)
