"""Explore a balanced subset, then compare all four team selections on new, paired starts."""

import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

from . import watch_join as join
from . import watch_teams as design
from .chain_catalog import require
from .fort_trials import OPTIONS as POLICIES
from .fort_trials import SIGNATURE, Encounter, load
from .landro_return import Stream
from .station_trials import dispatch
from .watch_signal import observe

# The two difference triples contain distances 1,3,4 and 2,5,6 modulo 13.
# The class order is alphabetical and does not use the combat results.
REDUCED = tuple(
    sorted(
        tuple(sorted(design.CLASSES[(j + step) % 13] for step in base))
        for base in ((0, 1, 4), (0, 2, 7))
        for j in range(13)
    )
)
GROUPS = ("A", "B", "balanced", "all")
BATCHES = {"fixed": (923407, 923413), "approach": (379577, 379579), "stress": (163601, 163613)}
SIZES = {"fixed": 572, "approach": 572, "stress": 208}
SCENES = {
    "hill": ("hill", "reach", False, True, True),
    "mountain": ("mountain", "reach", False, True, True),
    "bend": ("bend", "reach", False, True, True),
    "rush": ("hill", "rush", False, True, True),
    "stand": ("hill", "stand", False, True, True),
    "openRush": ("mountain", "rush", False, True, True),
    "openStand": ("mountain", "stand", False, True, True),
    "buff": ("hill", "reach", True, True, True),
    "quiet": ("hill", "reach", True, False, True),
    "noStep": ("hill", "reach", False, True, False),
    "openNoStep": ("mountain", "reach", False, True, False),
}
STAGES = (
    "court",
    "roof",
    "opened",
    "selfUp",
    "selfDead",
    "outAll",
    "norUp",
    "firstLoss",
    "slots",
    "heals",
    "window",
    "rounds",
    "endHP",
    "attempted",
    "allied",
    "force",
    "clear",
    "stun",
    "selfStable",
    "selfDying",
    "standing",
    "stable",
    "dying",
    "dead",
)
METRICS = (
    *STAGES,
    "seen",
    "heard",
    "noiseFirst",
    "alertFirst",
    "leadTurns",
    "offered",
    "byFocal",
    "walkOffered",
    "feet",
    "over100",
    "over120",
    "seenToContact",
    "journey",
    "readyBuff",
    "preSlots",
    "fired",
    "foeAct",
    "fromPlan",
    "firstPair",
    "walkThenStep",
    "prepSpent",
)


def registered():
    pairs = Counter(p for team in REDUCED for p in combinations(team, 2))
    require(
        len(set(REDUCED)) == 26 and pairs == Counter(combinations(design.CLASSES, 2)),
        "unbalanced trio design",
    )
    return REDUCED


def cycle(items, batch, key):
    random = Stream(batch)
    return sorted(items, key=lambda t: random.number(f"{key}/{t}", 10**15))


def schedule(name, batch):
    registered()
    require(batch in BATCHES[name], "unknown batch")
    for j in range(SIZES[name]):
        if j % 24 == 0:
            orders = cycle(design.POSITIONS, batch, f"seats/{j}")
        if j % 26 == 0:
            small = cycle(REDUCED, batch, f"teams/{j}")
        if j % 286 == 0:
            large = cycle(design.TRIOS, batch, f"all/{j}")
        sets = {"balanced": small[j % 26]}
        if name != "stress":
            sets.update(A=design.ORIGINAL[0], B=design.ORIGINAL[1], all=large[j % 286])
        yield batch * 10000 + j, orders[j % 24], sets


def arms(name):
    return ("fixed",) if name == "fixed" else ("hill", "mountain") if name == "approach" else tuple(SCENES)


def resolve(crew, seed, mode, panel, seat, tag, trace=False):
    if tag == "fixed":
        scene = Encounter(crew, seed, mode, panel, POLICIES["threshold"], trace=trace)
        result = design.evidence(scene, seat)
        result["feet"] = 100
    else:
        terrain, policy, prepared, loud, reverse = SCENES[tag]
        route = observe(seed, terrain, loud=loud)
        scene = join.Approach(
            crew, seed, mode, panel, route, policy, prep=prepared, move_then_step=reverse, trace=trace
        )
        result = scene.metrics(seat)
    return result, scene


def one(name, seed, order, groups, maps, choices):
    result = {}
    for group, trio in groups.items():
        for mode, panel in maps.items():
            for tag in arms(name):
                values = []
                for cls in design.OPTIONS:
                    crew, seat = design.arrange(trio, cls, choices, seed, order)
                    try:
                        row, _ = resolve(crew, seed, mode, panel, seat, tag)
                    except Exception as ex:
                        raise ValueError((name, mode, tag, trio, seed, order, cls)) from ex
                    values.append([row[t] for t in (STAGES if tag == "fixed" else METRICS)])
                result[group + "/" + mode + "/" + tag] = values
    return seed, order, groups, result


def work(args):
    name = args[0]
    *paths, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    cards = load(paths, SIGNATURE)
    options = design.choices(cards)
    maps, _ = join.fields()
    jobs = [plan for b in BATCHES[name] for plan in schedule(name, b)]
    rows = [one(name, *plan, maps, options) for plan in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("watch_panels", sys.argv[1:-1], int(sys.argv[-1]))
