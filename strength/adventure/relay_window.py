"""Replay deaths against the actual boundary and the old post-combat wait."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import relay_trials as test
from .fort_trials import SIGNATURE, load
from .relay_rescue import Moment
from .relay_stock import STOCK
from .station_trials import dispatch
from .watch_day import junction
from .watch_trail import Ambush

FIELDS = (
    "clear",
    "deadWithin",
    "droppedWindow",
    "laterExpired",
    "before",
    "beforeActive",
    "beforeStable",
    "beforeDead",
    "beforeTicks",
    "beforeFour",
    "nowTicks",
    "nowFour",
    "fromWithin",
    "fromLate",
    "withoutDiamond",
    "tenth",
    "paidNow",
    "paidNext",
    "castNow",
    "castNext",
    "onlyPrompt",
    "onlyNext",
    "dropUsable",
    "dropPaid",
    "sameRound",
    "fourPrompt",
    "fourNext",
)


def time_test(crew, i, seed, m, panel):
    g = test.checkpoint(crew, seed, m, panel)
    state = Counter()
    if g.finished != "cleared":
        return [0] * len(FIELDS)
    old = g.branch(STOCK["ordinary"])
    Ambush.rescue(old)
    previous, _ = junction(old, i)
    elapsed = old.tick - g.tick
    dead = {q.i for q in g.team if q.life.dead and g.fallen[q.i].timely(g.last)}
    lost = {k for k in dead if not g.fallen[k].timely(Moment(old.tick + 1, 0))}
    state.update(
        clear=1,
        deadWithin=len(dead),
        droppedWindow=int(bool(lost)),
        laterExpired=len(lost),
        before=previous["continued"],
        beforeActive=previous["party"],
        beforeStable=previous["down"],
        beforeDead=previous["dead"],
        beforeTicks=elapsed,
        beforeFour=int(all(q.awake for q in old.team)),
    )
    q = g.branch(STOCK["ordinary"])
    q.settle_trail()
    state.update(
        nowTicks=q.tick - g.tick,
        nowFour=q.review["allWalk"],
        withoutDiamond=q.review["divine"],
        fromWithin=q.review["Revivify"],
        fromLate=q.review["Raise Dead"],
    )
    aided = g.branch(STOCK["gem"])
    later = g.branch(STOCK["gem"])
    # Counterfactual: complete the current round without rescue. Preserve
    # compulsory death saves and end-of-turn recovery even for this arm.
    later.tend = lambda p: None
    later.unplayed = {j for j in later.queue[later.last.order + 1 :] if isinstance(j, int)}
    for j in later.queue[later.last.order + 1 :]:
        if isinstance(j, int):
            later.after_turn(j)
    del later.tend
    later.last = Moment(g.last.rnd, len(later.queue) - 1)
    for tag, field in (("Now", aided), ("Next", later)):
        field.settle_trail()
        state["paid" + tag] = field.review["diamond"]
        state["cast" + tag] = field.review["Revivify"]
    state["tenth"] = sum(a[3] == "Revivify" and a[0] - a[6] == 10 for a in aided.actions)
    state["fourPrompt"] = aided.review["allWalk"]
    state["fourNext"] = later.review["allWalk"]
    state["sameRound"] = aided.review["castAtClear"]
    state["onlyPrompt"] = int(bool(state["castNow"] and not state["castNext"]))
    state["onlyNext"] = int(bool(state["castNext"] and not state["castNow"]))
    state["dropUsable"] = sum(a[3] == "Revivify" and a[4] in lost for a in aided.actions)
    state["dropPaid"] = sum(a[3] == "Revivify" and a[4] in lost and bool(a[5]) for a in aided.actions)
    return [state[k] for k in FIELDS]


def work(args):
    *inputs, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    options = test.teams.choices(load(inputs, SIGNATURE))
    maps, _ = test.day.fields()
    rows = []
    for s, perm, trio in list(test.schedule("earlier"))[i::n]:
        groups = {m: [] for m in maps}
        for who in test.teams.OPTIONS:
            team, h = test.teams.arrange(trio, who, options, s, perm)
            for m, panel in maps.items():
                groups[m].append(time_test(team, h, s, m, panel))
        rows.append([s, groups])
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relay_window", sys.argv[1:-1], int(sys.argv[-1]))
