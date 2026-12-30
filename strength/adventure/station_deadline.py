"""Screen an unchanged approach against alternative deadlines. No automatic counterfactual wins."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import return_clocks, watch_signal
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import station_approach as first
else:
    import station_approach as first

PUBLIC = ROOT / "docs/work-notes/first-approach-20261226"
TAPE = "march.jsonl.xz"
PHASES = ("near", "endCombat", "trail", "goodRoad")
BOOK = {
    "8/entries/3/entries/0": "3b9525828479ed98983f2867e053722f739e35fa693da6b3d29cf2e4a4fd6ee4",
    "8/entries/3/entries/6": "fc8a36e92a4dc552b30d7f584a1c785cfc49129eacdabd9fe9b43b4af2bbc920",
    "9/entries/2/entries/1": "729dae2b431fabe8565f87958ab1fd267dc983e7832638b2761ca52ed01b8c1a",
    "9/entries/4/entries/0": return_clocks.BOOK["9/entries/4/entries/0"],
}


def verify_route(v, seed, signature):
    (
        h,
        fight,
        stable,
        move,
        start,
        pace,
        paid,
        look,
        hear,
        distance,
        entry,
        wait,
        actors,
        watchers,
        walkers,
        escort,
        pass_,
    ) = v
    route = watch_signal.observe(seed, "hill", turns=start, progress=70)
    require(
        h == signature
        and 0 < fight <= stable <= move + stable <= start
        and (route.seen, route.heard, route.progress, route.pace)
        == (look, hear, paid, pace)
        and 15 <= distance <= look
        and not distance % 5
        and entry == route.at(distance)
        and wait == entry - route.at(look)
        and 0 <= wait < 100
        and 1 <= actors <= 4
        and len(set(walkers)) == len(walkers) == actors
        and set(walkers) <= set(range(4))
        and len(set(watchers)) == len(watchers)
        and set(watchers) <= set(range(7))
        and len(set(escort)) == len(escort)
        and set(escort) <= set(range(4, 7))
        and set(watchers).isdisjoint(walkers + escort)
        and pass_ in (0, 1),
        "clock does not match",
    )
    fast = watch_signal.observe(
        seed, "hill", turns=start, progress=paid, good_road=True
    )
    altered = fast.at(distance)
    require(fast.pace == 40 and altered <= entry, "different distance")
    return [wait, entry - fight, entry, altered]


def checks(root):
    table = defaultdict(Counter)
    cases = defaultdict(set)
    with lzma.open(root / TAPE) as tape:
        for (j, case, x, y), raw in zip(first.m.inputs(), tape, strict=True):
            seed, rows = json.loads(raw)
            require(seed == case[0], "other route")
            for (key, status, tries), (k, v) in zip(
                first.entries(x, y), rows, strict=True
            ):
                require(
                    key == k and status[10] and not sum(status[5:7]), "teleported crew"
                )
                waits = verify_route(v, seed, tries[0][0])
                won = sum(bool(t[1][2]) for t in tries)
                for phase, delay in zip(PHASES, waits, strict=True):
                    for wave in ("all", "a" if j < 286 else "b"):
                        place = (*key, wave, phase)
                        overdue = delay >= 100
                        table[place].update(
                            arrived=1,
                            opportunities=len(tries),
                            confirmed=won,
                            expired=int(overdue),
                            atLimit=int(delay == 100),
                            lostReceipt=won * overdue,
                            exactLoss=won * (delay == 100),
                            retained=won * (not overdue),
                            short=int(overdue and v[12] < 4),
                            postCare=int(
                                overdue and delay - (v[4] - v[2] - v[3]) < 100
                            ),
                        )
                        if won and overdue:
                            cases[place].add(seed)
    data0 = data(return_clocks.panel.PUBLIC / "branches.csv")
    output = []
    by = {}
    for row in data0:
        fields = (*return_clocks.KEY, "batch")
        frame = tuple(row[k] for k in fields)
        for phase in PHASES:
            idx = (*frame, phase)
            q = table.pop(idx, Counter())
            require(
                q["arrived"] * 8 == q["opportunities"] == int(row["arrived"])
                and q["confirmed"]
                == int(row["finish"])
                == q["lostReceipt"] + q["retained"],
                "changed delivery",
            )
            entry = {k: row[k] for k in fields} | dict(
                phase=phase,
                starts=int(row["starts"]),
                lostSeeds=len(cases[idx]),
                **q,
                rankEligible=False,
            )
            output.append(entry)
            by[idx] = q
    require(not table, "other role")
    for t in output:
        for key in (
            "arrived",
            "opportunities",
            "confirmed",
            "expired",
            "atLimit",
            "lostReceipt",
            "exactLoss",
            "retained",
            "short",
            "postCare",
        ):
            t.setdefault(key, 0)
    compare = []
    for name in return_clocks.panel.SLOTS:
        for g in ("square", "alternating"):
            for cohort, n in (("all", 572), ("a", 286), ("b", 286)):
                for bg in ("original", "farmer"):
                    for phase in PHASES:

                        def loss(role, style, origin, g=g, cohort=cohort, phase=phase):
                            return by[origin, style, role, g, cohort, phase][
                                "lostReceipt"
                            ]

                        own = F(
                            loss(name, "front", "original") + loss(name, "archer", bg),
                            2,
                        )
                        comparison = loss("off", "reserve", "original")
                        compare.append(
                            {
                                "name": name,
                                "grid": g,
                                "batch": cohort,
                                "origin": bg,
                                "phase": phase,
                                "delta": F(75, 8 * n) * (comparison - own),
                                "team": own,
                                "reference": comparison,
                                "rankEligible": False,
                            }
                        )
    return output, compare


def meta(out):
    require(
        all(
            digest(
                read(
                    "adventure/adventure-aud.json",
                    "/adventureData/0/data/4/entries/" + p,
                )
            )
            == s
            for p, s in BOOK.items()
        ),
        "clock assumptions changed",
    )
    return {
        "book": BOOK,
        "base": first.stamp(),
        "calc": sha(Path(__file__).read_bytes()),
        "raw": sha((out / TAPE).read_bytes()),
        "table": sha((return_clocks.panel.PUBLIC / "branches.csv").read_bytes()),
        "rankEligible": False,
    }


FILES = ("waits", "impact")


def generate(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(first.stamp()),
        "not the same experiment",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as tape:
        for i in range(572):
            tape.write((src / f"{i}.json").read_bytes() + b"\n")
    rows = [save(out, k, t) for k, t in zip(FILES, checks(out), strict=True)]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"files": rows}) + b"\n")
    print(rows)


def verify(out=PUBLIC):
    manifest = json.loads((out / "evidence.json").read_bytes())
    stamps = manifest.pop("files")
    require(encode(meta(out)) == encode(manifest), "different sources")
    for (name, n, h), key, rows in zip(stamps, FILES, checks(out), strict=True):
        require(
            name == key + ".csv"
            and n == len(rows)
            and h == sha((out / name).read_bytes())
            and data(out / name) == [{k: str(a) for k, a in r.items()} for r in rows],
            "changed schedule",
        )
    return [s[1] for s in stamps]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        generate(*args)
    else:
        print(verify(*args))
