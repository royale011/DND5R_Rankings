"""Reconstruct the 4D reinforcement experiment and guard against changes outside real ties."""

import sys
from copy import deepcopy
from pathlib import Path

from strength.storage import ROOT

from . import daystart_report as old
from . import grid_policy
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .validation import digest, encode
from .veor_results import total

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/attention-20261220"
FIELDS = [
    "tieRounds",
    "draws",
    "changed",
    "changedFirst",
    "changedGoal",
    "changedHp",
    "changedReaction",
    "changedOrder",
    "changedOrder",
    "changedDeath",
    "beforeLow",
    "beforeHigh",
    "afterLow",
    "afterHigh",
]


def audit(a, b):
    # response.suffix contains the later decisions after reinforcements.
    def front(r):
        start = deepcopy(r["prefix"])
        start.get("response", {}).pop("suffix", None)
        return start

    require(a["q"] == b["q"] and front(a) == front(b) and a["before"] == b["before"], "changed front")
    old.audit.audit(b)
    q = b["q"]
    x, _ = old.opening(a, "march")
    y, _ = old.opening(b, "march")
    clean = deepcopy(b)
    original = a.get("air", {}).get("turns", [])
    now = clean.get("air", {}).get("turns", [])
    ties = rolls = first = 0
    for t in now:
        used = False
        for action in t["moves"]:
            for e in action.pop("draws"):
                used = True
                rolls += 1
                ranks = {
                    v["id"]: (not v["knownCaster"], not v["bloodied"], v["feet"])
                    for v in e["rows"]
                    if v["standing"]
                }
                first_rank = min(ranks.values())
                best = sorted(i for i, k in ranks.items() if k == first_rank)
                require(len(best) > 1 and best == e["candidates"], "different priority")
                die = roll(
                    q["seed"], len(best), "target-tie", "4D", "cordon", t["turn"], action["i"], e["part"]
                )
                require(die == e["die"] and best[die - 1] == e["target"], "wrong target die")
                require(
                    (action["id"] if e["part"] == "start" else action["shots"][1][0]) == e["target"],
                    "ignored draw",
                )
                if rolls == 1:
                    first = int(e["target"] != best[0])
        ties += int(used)
    # The audit tape includes the changed program address. Compare all other fields.
    require(
        rolls
        or {k: v for k, v in clean.items() if k != "tape"} == {k: v for k, v in a.items() if k != "tape"},
        "change without a tie",
    )

    def reactions(data):
        return [v for step in data for act in step["moves"] for v in act["react"]]

    def hp(z):
        return [m[0] for m in z.get("goal", {}).get("team", [])]

    return {
        "who": q["who"],
        "grid": q["grid"],
        "part": x["batch"],
        "seed": q["seed"],
        "tieRounds": int(ties > 0),
        "draws": rolls,
        "changed": int(now != original),
        "changedFirst": first,
        "changedGoal": int(x["result"] != y["result"]),
        "changedHp": int(hp(a) != hp(b)),
        "changedReaction": int(reactions(original) != reactions(now)),
        "changedOrder": int(a.get("orders") != b.get("orders")),
        "changedDeath": int(x["dead"] != y["dead"]),
        "beforeLow": x["low2"],
        "beforeHigh": x["high2"],
        "afterLow": y["low2"],
        "afterHigh": y["high2"],
        "original": x["result"],
        "replay": y["result"],
        "old": digest(a),
        "new": digest(b),
    }


def build(base, work, dest):
    require(all(not p.resolve().is_relative_to(ROOT.resolve()) for p in [base, work, dest]), "external only")
    prior = old.public()
    out = []
    meta = {
        "prior": digest(prior),
        "files": {},
        "code": {
            x: sha((HERE / x).read_bytes())
            for x in ("hostile_results.py", "hostile_workshop.py", "target_draw.mjs")
        },
        "rankEligible": False,
    }
    for who in old.GROUPS:
        name = "march-" + who + ".json.gz"
        a = old.raw(base / name)
        payload = old.raw(work / (who + ".gz"))
        b = payload["rows"]
        require(
            digest(a) == prior["files"][name] and [x["q"] for x in b] == old.trial.prepare(who, "march"),
            "untrusted march",
        )
        batches = {m: {} for m in grid_policy.MODES}
        for x, y in zip(a, b, strict=True):
            out.append(audit(x, y))
            p, q = y["prefix"], y["q"]
            book = p.get("day", {})
            batches[q["grid"]][q["seed"]] = (y if p["timeline"] else None, book if "steps" in book else None)
        require(all(len(g) == 128 for g in batches.values()), "missing seeds")
        meta["files"][who] = {
            "program": payload["program"],
            "hash": digest(b),
            "grid": grid_policy.choose(batches, old.audit.geometry),
        }
    dest.mkdir()
    meta["tables"] = [
        save(dest, "workshop", out, compress=True),
        save(dest, "reinforcements", total(out, ["who", "grid"], FIELDS)),
    ]
    (dest / "workshop.json").write_bytes(encode(meta) + b"\n")
    print(meta["files"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
