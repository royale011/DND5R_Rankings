"""Independent audit of the two waves in Seagrow. No score or rank is published."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import drake_order as run
from . import turn_checks, turn_ledger, turn_pair, turn_report, turn_tables
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/drake-order-20261223"
HERE = Path(__file__).parent
TABLES = ("individual", "grouped", "moments", "comparison", "routines", "history")
FIELDS = (
    "score",
    "gift",
    "cleared",
    "safe",
    "selfSafe",
    "othersSafe",
    "dead",
    "unresolvedGift",
)


def pins():
    return {
        "drake_order.py": sha((HERE / "drake_order.py").read_bytes()),
        "drake_proof.py": sha(Path(__file__).read_bytes()),
        "turns": sha((turn_report.PUBLIC / "evidence.json").read_bytes()),
        "rule": run.captive_initiative.authority(),
    }


def check(x):
    values = x["drakeOrder"]
    require(
        not x["reroll"]
        and not x["orders"]
        and len(values) == 3 + 3 * int(x["opened"] is not None),
        "unregistered actors or resumed rolls",
    )
    words = {tuple(k): v for k, v in x["words"]}
    rolls = words["round", 1, "-", 0, "other"]
    require(len(rolls) == 3, "entry addresses")
    die = lambda n: 1 + 20 * n // 2**32
    require(
        values[:3]
        == [
            ["entry", "drake-" + str(i + 1), "drake-1", die(rolls[0]), 2, 1, "-"]
            for i in range(3)
        ],
        "different initial group",
    )
    order = x["turnLedger"][-1]["turns"]
    slots = [(t["rd"], t["seat"]) for t in order if t["phase"] == "turn"]
    require(len(slots) == len(set(slots)), "extra turn")
    if len(values) > 3:
        _, _, _, _, _, rd, i = values[3]
        hatch = words["turn", rd, i, 0, "other"]
        require(
            len(hatch) == 3
            and (rd, i) in slots
            and i in range(4)
            and len(x["air"]) == 1
            and x["air"][0][0] == x["opened"],
            "wrong entry",
        )
        require(
            values[3:]
            == [
                ["hatch", "fire-snake", "fire-snake", die(hatch[0]), 2, rd, i],
                ["hatch", "drake-4", "drake-4", die(hatch[1]), 2, rd, i],
                ["hatch", "drake-5", "drake-4", die(hatch[1]), 2, rd, i],
            ],
            "wrong wave",
        )
        require(
            all(seat < 19 for _, seat in slots[: slots.index((rd, i))]), "early release"
        )
    else:
        require(all(seat < 19 for _, seat in slots), "actor appeared early")
    for first, last in ((16, 18), (20, 21)):
        for rd, seat in slots:
            if first <= seat < last and (rd, seat + 1) in slots:
                require(
                    slots.index((rd, seat)) + 1 == slots.index((rd, seat + 1)),
                    "group turns interrupted",
                )
    return values


def gift_at_end(row):
    # This branch requires an actual member of the original four to return.
    # Clearing the air still counts, even after the last hero dies.
    absent = int(row.get("noReceipt", row["unresolvedGift"]))
    terminal = int(absent and row["life"] == "DDDD" and not int(row["gap"]))
    require(not (absent and int(row["gift"])), "gift already collected")
    return row | {
        "noReceipt": absent,
        "partyLost": terminal,
        "unresolvedGift": absent - terminal,
    }


def summarize(records):
    old, new = records
    a, _ = turn_tables.cross("1B", [gift_at_end(t) for t in old])
    b, timing = turn_tables.cross("1B", [gift_at_end(t) for t in new])
    arms = turn_tables.CAVE
    key = lambda t: (t["site"], t["part"], t["role"], t["action"])
    earlier = {key(t): t for t in a}
    grouped = {key(t): t for t in b}
    comparison = []
    for (site, part, role, mode), row in sorted(grouped.items()):
        if mode != "now" or role == arms[-1]:
            continue
        ref = site, part, arms[-1], mode
        old_row = earlier[key(row)]
        for metric in FIELDS:
            now, peer, then, base = [
                F(x[metric], x["n"]) for x in (row, grouped[ref], old_row, earlier[ref])
            ]
            dx = now - then
            dy = peer - base
            comparison.append(
                {
                    "site": site,
                    "part": part,
                    "role": role,
                    "metric": metric,
                    "n": row["n"],
                    "team": now,
                    "sub": peer,
                    "before": then - base,
                    "after": now - peer,
                    "diff": dx - dy,
                    "teamChange": dx,
                    "otherChange": dy,
                    "direction": classify((dx, dx), (dy, dy)),
                }
            )
    history = []
    for metric in FIELDS:
        marks = Counter(
            t["direction"]
            for t in comparison
            if t["part"] != "all" and t["metric"] == metric
        )
        require(sum(marks.values()) == 32, "missing B6 controls")
        history.append(
            {
                "scope": "1B/initiative/" + metric,
                "n": 32,
                **{k: marks[k] for k in LABELS},
            }
        )
    marks = Counter(t["scoreDirection"] for t in timing if t["part"] != "all")
    history.append(
        {
            "scope": "1B/initiative/heal-now",
            "n": sum(marks.values()),
            **{k: marks[k] for k in LABELS},
        }
    )
    return {
        "individual": a,
        "grouped": b,
        "comparison": comparison,
        "routines": timing,
        "history": history,
    }


def file(k):
    require(k in TABLES, "unregistered result")
    return k + (".csv.gz" if k == "moments" else ".csv")


def rows(k, folder=PUBLIC):
    return data(folder / file(k))


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["files"] == pins()
        and h["rankEligible"] is h["scoresWritten"] is False
        and [k for k, _, _ in h["tables"]] == [file(n) for n in TABLES]
        and len(h["editions"]) == 3
        and h["geometry"] == "continuous",
        "wrong calibration",
    )
    for name, (k, n, d) in zip(TABLES, h["tables"], strict=True):
        require(
            sha((folder / k).read_bytes()) == d and len(rows(name, folder)) == n > 0,
            "stale " + k,
        )
    values = rows("moments", folder)
    require(sum(x["role"] == "now" for x in values) == 2560, "missing B6 sample")
    return h


def emit(source, work, out, partial=False):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    versions = run.editions(source, work)
    previous = turn_report.rows("1B-records")
    prior = {(int(x["seed"]), x["site"], x["config"], x["role"]): x for x in previous}
    current = []
    raw = []
    for q in run.turn_cave.jobs():
        if partial and not (work / (digest(q) + ".gz")).exists():
            continue
        old = run.turn_cave.old.readout(source, q)
        got = run.turn_cave.old.readout(work, q)
        a, b = versions[q["key"]]
        require(old["edition"] == a and got["edition"] == b.name, "different edition")
        case = {
            "site": q["geometry"] + "/" + q["policy"],
            "config": q["key"] + str(int(q["armor"])),
        }
        x, y = got["current"], got["later"]
        require(
            x["firstVitals"] == old["current"]["firstVitals"]
            and x["startBattle"] == old["current"]["startBattle"],
            "changed pre-battle choices",
        )
        old_receipt = digest([q, case, "now", digest(old["current"])])
        require(
            old_receipt
            == prior[q["seed"], case["site"], case["config"], "now"]["receipt"],
            "different earlier results",
        )
        require(
            not x["deferred"] and bool(y) == bool(turn_pair.mark(x, "b6")),
            "changed second chance",
        )
        key = dict(day="1B", part=q["block"], seed=q["seed"], **case)
        outcomes = []
        for label, t in [("now", x), ("wait", y)]:
            if t is None:
                continue
            order = check(t)
            facts = turn_checks.metrics(q, t, label)
            ev = turn_ledger.episodes(t)
            outcomes.append(ev)
            summary = gift_at_end(key | facts | turn_pair.effects(t, ev))
            current.append(summary)
            raw.append(
                summary
                | {
                    "earlier": old_receipt,
                    "program": b.name,
                    "initiative": json.dumps(order, separators=(",", ":")),
                }
            )
        if y:
            turn_pair.link(x, y, turn_pair.mark(x, "b6"), *outcomes)
    if partial:
        print("partial", len(raw))
        return
    reports = summarize((previous, current))
    reports["moments"] = raw
    out.mkdir(parents=True)
    meta = {
        "geometry": "continuous",
        "files": pins(),
        "rankEligible": False,
        "scoresWritten": False,
        "editions": {k: [i, j.name] for k, (i, j) in versions.items()},
        "tables": [save(out, k, reports[k], compress=k == "moments") for k in TABLES],
    }
    (out / "evidence.json").write_text(
        json.dumps(meta, sort_keys=True, indent=2) + "\n"
    )
    verify(out)
    print("1B", len(raw))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:4]), partial="partial" in sys.argv)
