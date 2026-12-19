"""Separate the engine change, the scout's orders and the substitute's actual delivery."""

import csv
import json
from collections import defaultdict

from . import cavern_metrics as metrics
from . import tabletop_cases
from .field_profiles import require
from .live_pilot import sha

TRACK = (
    "down",
    "alert",
    "lostAtPost",
    "postDeaths",
    "reported",
    "installed",
    "slots",
    "earlyDoor",
)


def endpoint(f):
    if not f["marks"]:
        return ("", "", "")
    final = f["marks"][-1]
    (turn,) = (v for v in f["turns"] if v[0] == final["at"])
    return turn[2], final["paid"], turn[4] - turn[3]


def historical():
    root = tabletop_cases.PUBLIC
    src = root / "paired.csv"
    require(
        sha(src.read_bytes())
        == json.loads((root / "summary.json").read_bytes())["files"][src.name],
        "changed substitute",
    )
    result = {}
    controls = {}
    with src.open(encoding="utf-8-sig") as handle:
        for x in csv.DictReader(handle):
            if x["style"] != "standard" or x["team"] != "fixed" or x["seat"] == "Ref":
                continue
            k = metrics.key({**x, "seed": int(x["seed"])})
            alt = int(x["reference"])
            old = int(x["own"])
            require(
                k not in result
                and alt in (0, 1)
                and old in (0, 1)
                and x["scope"] == "installed"
                and old - alt == int(x["net"])
                and controls.setdefault((k[0], k[-1]), alt) == alt,
                "unpaired substitute",
            )
            result[k] = (old, alt)
    require(len(result) == 1024 and len(controls) == 256, "missing substitute")
    return result


def changes(rows, before, targets):
    controls = historical()
    roster = defaultdict(dict)
    for row in rows:
        k = metrics.key(row)
        require(row["arm"] not in roster[k], "repeated control")
        roster[k][row["arm"]] = row
    panel = []
    values = []
    for k, group in sorted(roster.items()):
        old = group["original"]
        now = group["ordinary"]
        quiet = group["quiet"]
        require(
            quiet["called"] == 0
            and all(
                quiet[n] == now[n]
                for n in (
                    "down",
                    "refresh",
                    "retreat",
                    "empty",
                    "deadAtDepth",
                    "stable",
                    "awake",
                )
            ),
            "changed silent flight",
        )
        fixed = group.get("legacy", old)
        changed = k[0] == "alternating"
        require(not changed or "legacy" in group, "missing movement control")
        if not changed:
            require(
                all(old[t] == fixed[t] for t in (*metrics.SUM, "outcome")),
                "changed square control",
            )
        fields = {
            t: now[t]
            for t in ("grid", "batch", "team", "seat", "plan", "seed", "entered")
        }
        if k in before:
            orig = before[k]
            corrected = targets.get((k, "legacy"), orig)
            current = targets[k, "ordinary"]
            require(
                orig == ((2, 65, 55) if changed else (18, 40, 0)),
                "different prior transition",
            )
            require(
                corrected == ((12, 65, 0) if changed else (18, 40, 0))
                and (
                    current == corrected or (now["retreat"] and current == ("", "", ""))
                ),
                "unattributed motion",
            )
            panel.append(
                {
                    **fields,
                    "priorEnd": orig[0],
                    "afterMarkPaid": orig[1],
                    "priorUnused": orig[2],
                    "fixedEnd": corrected[0],
                    "fixedUnused": corrected[2],
                    "newEnd": current[0],
                    "control": "replay" if "legacy" in group else "unchanged",
                    **{
                        name + label: slot[name]
                        for name in TRACK
                        for label, slot in [
                            ("Before", old),
                            ("Motion", fixed),
                            ("Quiet", quiet),
                            ("Decision", now),
                        ]
                    },
                }
            )
        if k[1] != "fixed":
            require(
                now["installed"] == fixed["installed"] == old["installed"] == "",
                "incomplete transport",
            )
            continue
        was, ref = controls.pop(k)
        require(old["installed"] == was, "disagrees with prior")
        moved = fixed["installed"]
        end = now["installed"]
        values.append(
            {
                **fields,
                "reference": ref,
                "original": was,
                "corrected": moved,
                "ordinary": end,
                "quiet": quiet["installed"],
                "protectionChange": quiet["installed"] - moved,
                "callChange": end - quiet["installed"],
                "motionChange": moved - was,
                "decisionChange": end - moved,
                "net": end - ref,
                "gain": int(end > ref),
                "loss": int(end < ref),
            }
        )
    require(not controls and len(panel) == len(before), "incomplete transition cohort")
    summary = defaultdict(list)
    for x in values:
        summary[tuple(x[n] for n in ("grid", "batch", "seat", "plan"))].append(x)
    totals = []
    for (m, b, s, p), block in sorted(summary.items()):
        require(len(block) == len({x["seed"] for x in block}) == 64, "partial net")
        totals.append(
            {
                "grid": m,
                "batch": b,
                "seat": s,
                "plan": p,
                "n": len(block),
                **{col: sum(x[col] for x in block) for col in tuple(block[0])[6:]},
                **{
                    a + term: sum(x[a + "Change"] == sign for x in block)
                    for a in ("motion", "protection", "call", "decision")
                    for term, sign in (("More", 1), ("Less", -1))
                },
            }
        )
    return panel, values, totals


def attribution(motion):
    """Disclose changes in either direction, including cancellations in a zero mean."""
    observations = defaultdict(list)
    for v in motion:
        for metric in TRACK:
            if metric == "installed" and v["team"] == "mixed":
                continue
            key = tuple(v[q] for q in ("grid", "batch", "team", "seat", "plan"))
            for label, left, right in (
                ("movement", "Before", "Motion"),
                ("protection", "Motion", "Quiet"),
                ("call", "Quiet", "Decision"),
            ):
                observations[key, metric, label].append(
                    v[metric + right] - v[metric + left]
                )
    results = []
    for (k, metric, stage), deltas in sorted(observations.items()):
        results.append(
            {
                **dict(zip(("grid", "batch", "team", "seat", "plan"), k, strict=True)),
                "metric": metric,
                "change": stage,
                "n": 64,
                "entered": len(deltas),
                "more": sum(d > 0 for d in deltas),
                "less": sum(d < 0 for d in deltas),
                "total": sum(deltas),
                "magnitude": sum(abs(d) for d in deltas),
            }
        )
    return results
