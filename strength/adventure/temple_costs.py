"""Audit actual hostileTurn targets separately from the two addressed 3E arms."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import temple_order as program
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, encode, verify_bundle
from .veor_results import total

HERE = Path(__file__).parent
ARMS = ("base", "weighted", "draw")
SEATS = ("Wizard", "Cleric", "Warlock", "Rogue")


def check(q, mode, row):
    keys = set()
    changes = 0
    four = 0
    counts = [0] * 4
    for actor, rd, live, pick, switched, selected in row["events"]:
        require(
            (actor, rd) not in keys
            and actor in ["rath", *[f"escort-{j}" for j in range(1, 6)]]
            and live
            and len(set(live)) == len(live)
            and set(live) <= set(range(4)),
            "absent candidate or duplicate event",
        )
        keys.add((actor, rd))
        four += int(len(live) == 4)
        require(pick in live and selected == (1 if switched else pick), "incorrect target")
        if mode != "base":
            address = ("3E", actor, rd, "attack")
            require(
                pick == sorted(live)[roll(q["seed"], len(live), "target-tie", *address) - 1],
                "wrong independent target",
            )
            require(
                switched
                == (
                    mode == "weighted"
                    and 1 in live
                    and roll(q["seed"], 100, "old-preference", *address) <= 38
                ),
                "slot leak",
            )
        changes += int(selected != pick)
        counts[selected] += 1
    record = row["record"]
    score = dict(record["score"])
    require(
        set(score) == {"prisoners", "stop", "reinforcement"} and all(type(v) is bool for v in score.values()),
        "unresolved objective",
    )
    metrics = {
        "choices": sum(counts),
        "allAvailable": four,
        "switched": changes,
        "stop": int(score["stop"]),
        "allThree": int(all(score.values())),
    }
    for label, n, (hp, dead, slots) in zip(SEATS, counts, record["party"], strict=True):
        metrics[label + "Target"] = n
        metrics[label + "HP"] = hp
        metrics[label + "Dead"] = int(dead)
        metrics[label + "Slots"] = sum(slots)
    return metrics


def build(work, dest):
    require(all(not d.resolve().is_relative_to(ROOT.resolve()) for d in (work, dest)), "external only")
    raw = load(work, "replays")
    for p in (program.PARENT, raw["program"]):
        verify_bundle(work / p, p)
    data = []
    for q, row in zip(program.questions(), raw["rows"], strict=True):
        require(q == row["q"], "changed seed or plan")
        a, b = (row[k]["record"] for k in ARMS[1:])
        for k in ARMS:
            m = check(q, k, row[k])
            data.append(
                {
                    "variant": q["variant"],
                    "mode": k,
                    "seed": q["seed"],
                    "part": "a" if q["seed"] < 109490001 else "b",
                    "trace": digest(row[k]),
                    **m,
                    "partyChange": int(a["party"] != b["party"]),
                    "roundChange": int(a["rounds"] != b["rounds"]),
                    "scoreChange": int(a["score"] != b["score"]),
                }
            )
    dest.mkdir()
    summary = total(data, ["variant", "mode"], list(data[0])[5:])
    meta = {
        "parent": program.PARENT,
        "program": raw["program"],
        "run": digest(raw),
        "rankEligible": False,
        "code": {
            x: sha((HERE / x).read_bytes())
            for x in (
                "temple_costs.py",
                "temple_order.py",
                "temple_order.mjs",
                "target_draw.mjs",
                "outpost_gate.mjs",
            )
        },
        "files": [save(dest, "temple", data, compress=True), save(dest, "temple_summary", summary)],
    }
    (dest / "temple.json").write_bytes(encode(meta) + b"\n")
    print(digest(meta))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
