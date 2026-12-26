"""Fixed first volley with an actual shaft fallback, separate from the live initiative trial."""

import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import secure_checks
from . import timely_prepared as switch
from . import timely_trials as trial
from .chain_catalog import require
from .roles_exit import maps
from .roles_flight import Departure
from .station_trials import dispatch

ROSTER = ("Ref", "Bard", "Wizard", "Sorcerer")
PLANS = ("original", "ownBard", "peers", "allBards")
METHODS = ("formed", "formedPortal", "formedOutside")
COLUMNS = (
    "trigger",
    "collected",
    "allOut",
    "rodOut",
    "readyWithin8",
    "portal",
    "sevenPaid",
    "rescuePending",
    "hourCost",
    "overEight",
    "arrived",
    "own",
    "ally",
)


def same(case, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = trial.base.Stream(seed)
    team = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    rows = []
    for key, weights in jobs:
        if key[0] not in ROSTER:
            continue
        team[hero] = rng.hand(weights, hero)
        for m, paths in sorted(panels.items()):
            done = {}
            for policy in PLANS:
                crew = switch.formation(team, hero, policy)
                if crew not in done:
                    args = (crew, [""] * 4, cost, m, seed, paths)
                    gate = switch.room.Gate(*args, hero=hero, policy="again").checkpoint()
                    summary = []
                    for move in METHODS:
                        r = Departure(*args, method=move, hero=hero).play()
                        # Never merge people or clocks from the two encounters.
                        require(r["trigger"] == gate["released"], "different acquisition")
                        r.update(arrived=gate["arrived"], own=gate["source"], ally=gate["otherSource"])
                        summary.extend(r[k] for k in COLUMNS)
                    done[crew] = bytes(summary).hex()
                rows.append([key[0], m, policy, done[crew]])
    return [seed, rows]


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, _, cost = trial.load(folders, health, "old")
    panels, _ = maps()
    series = list(trial.base.independent()) + trial.cases("new")
    results = [same(c, jobs, options, panels, cost) for c in series[i::n]]
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf8")


def report(records, panels, anchors, tables):
    expected = set(product(ROSTER, panels, PLANS))
    baseline = {(seed, k, m): bytes.fromhex(txt) for seed, rows in anchors for k, m, txt in rows}
    source = dict(records)
    require(len(source) == len(records) == 1144, "unmatched return panel")
    for name, series in (("prior", list(trial.base.independent())), ("replication", trial.cases("new"))):
        result = defaultdict(Counter)
        pairings = defaultdict(Counter)
        for seed, seats, trio in series:
            arrived = {}
            rows = source.pop(seed)
            require(
                len(rows) == len(expected) and {(k, m, p) for k, m, p, _ in rows} == expected, "missing exit"
            )
            for k, m, plan, blob in rows:
                tab = bytes.fromhex(blob)
                n = len(COLUMNS)
                require(len(tab) == n * len(METHODS), "incomplete exits")
                for i, method in enumerate(METHODS):
                    r = dict(zip(COLUMNS, tab[i * n : (i + 1) * n], strict=True))
                    require(
                        r["allOut"] == r["readyWithin8"] + r["overEight"]
                        and r["portal"] <= r["readyWithin8"] <= r["allOut"] <= r["rodOut"] <= r["collected"]
                        and r["portal"] <= r["sevenPaid"] <= r["trigger"] <= 1,
                        "unconfirmed exit",
                    )
                    if name == "prior":
                        j = switch.CHOICES.index(plan) * len(switch.COLUMN)
                        earlier = baseline[seed, k, m][j : j + len(switch.COLUMN)]
                        require(
                            [r["arrived"], r["own"], r["ally"]] == list(earlier[3:6]), "different opening"
                        )
                    require(
                        arrived.setdefault((k, m, plan), r["arrived"]) == r["arrived"],
                        "duplicate use of a transfer",
                    )
                    v = result[k, plan + "/" + method, m, seed // 10000]
                    v.update(r)
                    v.update(cases=1)
            for m, plan in product(sorted(panels), PLANS):
                x = arrived["Bard", m, plan]
                y = arrived["Wizard", m, plan]
                original = arrived["Bard", m, "original"]
                pairings[m, seed // 10000, plan].update(
                    both=x * y,
                    onlyBard=x * (1 - y),
                    onlyWizard=y * (1 - x),
                    neither=(1 - x) * (1 - y),
                    added=x * (1 - original),
                    lost=(1 - x) * original,
                )
        for (m, b, plan), v in sorted(pairings.items()):
            bard = result["Bard", plan + "/formed", m, b]["arrived"]
            mage = result["Wizard", plan + "/formed", m, b]["arrived"]
            require(
                v["both"] + v["onlyBard"] == bard
                and v["both"] + v["onlyWizard"] == mage
                and v["both"] + v["onlyBard"] + v["onlyWizard"] + v["neither"] == 286
                and v["added"] - v["lost"] == bard - result["Bard", "original/formed", m, b]["arrived"],
                "unmatched arrival",
            )
            tables["paired"].append({"sample": name, "mode": m, "batch": b, "plan": plan, **v})
        metrics = ("allOut", "readyWithin8", "portal", "sevenPaid")
        for (k, p, m, b), r in sorted(result.items()):
            ref = result["Ref", p, m, b]
            require(r["cases"] == ref["cases"] == 286, "different denominator")
            tables["return"].append(
                {
                    "sample": name,
                    "identity": k,
                    "mode": m,
                    "batch": b,
                    "strategy": p,
                    **r,
                    **{key + "Net": r[key] - ref[key] for key in (*metrics, "arrived")},
                }
            )
        pairs = [
            (a + "/" + method, b + "/" + method)
            for method in METHODS
            for a, b in (("original", "ownBard"), ("original", "allBards"))
        ]
        batches = sorted({s // 10000 for s, _, _ in series})
        secure_checks.direction(tables, "timely-return-" + name, result, "Ref", pairs, metrics, batches)
        if name == "replication":
            # The live initiative arm is identical across all three shaft
            # strategies and already included in the older panel's results.
            secure_checks.direction(tables, "timely-recheck", result, "Ref", pairs[:2], ("arrived",), batches)
    require(not source, "extra return")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_return", sys.argv[1:-1], int(sys.argv[-1]))
