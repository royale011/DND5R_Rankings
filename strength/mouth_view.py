"""Build a self-contained H8 report from authenticated, unranked comparisons."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from strength.storage import ROOT

from .adventure import junction_revisit as junction
from .adventure import mouth_report as evidence
from .adventure.chain_catalog import require

TEMPLATE = ROOT / "strength/weight-preview/mouth.html"
PAGE = ROOT / "docs/weight-preview/mouth.html"


def examples(folder):
    ids = {"227122060", "227122057"}

    def match(v):
        return (
            v["seed"] in ids
            and v["grid"] == "square"
            and v["level"] == "2"
            and v["side"] == "ref"
            and v["study"] == "base"
            and v["mode"] in ("listen", "noise", "correct")
        )

    lookup = {
        (v["leaf"], v["mode"]): v for v in evidence.rows("records", folder) if match(v)
    }
    scenes = {}
    for t in evidence.rows("messages", folder):
        if not match(t):
            continue
        k = t["seed"] + "|" + t["mode"]
        require(k not in scenes and t["face"] == "0", "wrong example")
        summary = lookup[t["leaf"], t["mode"]]
        calls = json.loads(t["trace"])
        events = []
        for rd, ord_, at, seat, moves, hp in json.loads(t["turns"]):
            if rd > 2:
                break
            logs = [e for e in calls if (e["rd"], e["ord"]) == (rd, ord_)]
            info = []
            for e in logs:
                op = e["type"]
                if op == "word":
                    info.append(["call", e["word"]])
                if op == "heard" and e["word"] != "clash":
                    info.append(
                        ["heard", [z["id"] for z in e["receipts"] if z["heard"]]]
                    )
                if op == "answer":
                    info.append(["reply", e["answer"]])
                if op == "strike":
                    info.append(["strike", e["guard"], e["id"], e["hit"]])
                if op == "descent":
                    info.append(["down", e["from"], e["to"], e["kind"]])
                if op == "blocked":
                    info.append(["blocked"])
                if op == "rejoin":
                    info.append(["rejoin"])
            if info or hp or moves:
                events.append(
                    [rd, ord_, at - int(summary["entry"]), seat, moves, hp, info]
                )
        scenes[k] = {
            "events": events,
            **{j: summary[j] for j in ("life", "hostage", "cargo", "end")},
        }
    require(len(scenes) == 6, "missing scene")
    return scenes


def model(folder=evidence.PUBLIC):
    meta = evidence.verified(folder)
    table = {}
    names = [
        "n",
        "average",
        "exposed",
        "cargo",
        "hostage",
        "safe",
        "dead",
        "unknown",
        "selfSafe",
        "othersSafe",
        "openHostage",
        "back",
        "quick",
        "newOrder",
        "afterClash",
        "afterHit",
        "blocked",
        "newlyFree",
        "readyAfter",
        "passage",
    ]
    for v in evidence.rows("totals", folder):
        k = "|".join(v[m] for m in ("batch", "level", "grid", "part", "mode", "side"))
        require(k not in table, "duplicate group")
        table[k] = [float(Fraction(v[i])) for i in names]
    results = {}
    for v in evidence.rows("changes", folder):
        k = "|".join(v[m] for m in ("batch", "level", "grid", "part", "mode", "other"))
        require(k not in results, "duplicate pair")
        results[k] = [
            float(Fraction(v[i]))
            for i in ("team", "sub", "delta", "affected", "low", "high")
        ]
    junction.verified()

    def panel(rows, keys, labels):
        return {
            "|".join(r[k] for k in keys.split()): [
                float(Fraction(r[t])) for t in labels.split()
            ]
            for r in rows
        }

    return {
        "primary": meta["primary"],
        "pressure": panel(
            evidence.rows("pursuit", folder), "level grid mode side", "n slow fast"
        ),
        "window": panel(
            junction.captive_report.data(junction.PUBLIC / "clock.csv"),
            "level grid mode side",
            "window viaPossible",
        ),
        "limits": panel(
            junction.captive_report.data(junction.PUBLIC / "sensitivity.csv"),
            "level grid mode other",
            "minus plus",
        ),
        "names": names,
        "table": table,
        "net": results,
        "scenes": examples(folder),
    }


def render(folder=evidence.PUBLIC):
    template = TEMPLATE.read_text()
    require(template.count("@@EVIDENCE@@") == 1, "missing comparison")
    return template.replace(
        "@@EVIDENCE@@",
        json.dumps(
            model(folder), ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "refresh mouth.html")
