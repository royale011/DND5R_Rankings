"""Cross the same thirteen candidates and one reserve with every distinct trio."""

import json
import sys
from collections import Counter
from itertools import combinations, permutations
from pathlib import Path

from . import fort_access, fort_trials
from .chain_catalog import require
from .landro_return import Stream
from .militia_replay import tasks
from .station_trials import dispatch

CLASSES = tuple(sorted(set(fort_trials.CORE) - {"Ref"}))
OPTIONS = ("Ref", *CLASSES)
TRIOS = tuple(combinations(CLASSES, 3))
ORIGINAL = tuple(tuple(sorted(fort_trials.TEAMS[g])) for g in ("adventurers", "mobile"))
POSITIONS = tuple(permutations(range(4)))
BATCHES = (652019, 652033)
OUTCOMES = (
    "court",
    "roof",
    "clear",
    "allied",
    "opened",
    "force",
    "key",
    "firstLoss",
    "attempted",
    "standing",
    "dying",
    "stable",
    "dead",
    "selfUp",
    "selfDead",
    "selfStable",
    "selfDying",
    "rounds",
    "slots",
    "ownSlots",
    "heals",
    "heroDmg",
    "window",
    "attackers",
    "early",
    "stun",
    "outAll",
    "norUp",
    "norDead",
    "endHP",
    "damage",
)
PAIRS = ("court", "roof", "clear", "allied", "opened", "selfUp", "selfDead", "outAll", "norUp")


def choices(cards):
    groups = {key[0]: given for key, given, _, _ in tasks(cards) if key[-1] == "Ref" and key[0] in OPTIONS}
    require(set(groups) == set(OPTIONS) and len(groups) == 14, "missing base")
    return groups


def arrange(trio, index, options, seed, permutation):
    require(trio in TRIOS and index in OPTIONS and permutation in POSITIONS, "unregistered lineup")
    labels = (index, *trio)
    rng = Stream(seed)
    team = tuple(rng.hand(options[labels[target]], j) for j, target in enumerate(permutation))
    return team, permutation.index(0)


def evidence(game, hero):
    row = game.play()
    person = game.party[hero]
    spent = len(person.used)
    post = fort_access.examine(game, row) if row["clear"] and not row["met"] else Counter()
    r = {
        k: row[k]
        for k in (
            "court",
            "roof",
            "clear",
            "allied",
            "firstLoss",
            "attempted",
            "standing",
            "dead",
            "stable",
            "slots",
            "norUp",
            "norDead",
            "outAll",
            "damage",
        )
    }
    r.update(
        opened=row["allied"] + post["force"],
        force=post["force"],
        key=post["key"],
        dying=row["pending"],
        selfUp=int(person.hp > 0),
        selfDead=int(person.life.dead),
        selfStable=int(person.life.stable),
        selfDying=int(person.life.dying),
        rounds=row["combatRounds"],
        ownSlots=spent,
        heals=row["raised"],
        heroDmg=row["partyDamage"],
        window=int(row["stop"] == "window"),
        attackers=row["removed"],
        early=row["gate"],
        stun=row["stunAttempt"],
        endHP=person.hp,
    )
    require(
        r["standing"] + r["dead"] + r["dying"] + r["stable"] == 4
        and r["selfUp"] + r["selfDead"] + r["selfStable"] + r["selfDying"] == 1,
        "personnel",
    )
    require(r["opened"] <= r["clear"] <= r["roof"] <= r["court"] <= 1, "unearned meeting")
    return r


def collect(target, row, ref, bit):
    for k in OUTCOMES:
        target[k] += row[k]
    for k in PAIRS:
        target[k + "Win"] += int(row[k] > ref[k])
        target[k + "Loss"] += int(row[k] < ref[k])
        target[k + "Bits"] |= int(row[k]) << bit


def panel(trio, seed_base, options, maps, *, size=24):
    tally = {mode: {k: Counter() for k in OPTIONS} for mode in maps}
    for j in range(size):
        seed = 10000 * seed_base + j
        seats = POSITIONS[j % 24]
        for name in OPTIONS:
            crew, i = arrange(trio, name, options, seed, seats)
            for m, p in maps.items():
                try:
                    scene = fort_trials.Encounter(crew, seed, m, p, fort_trials.OPTIONS["threshold"])
                    row = evidence(scene, i)
                except Exception as exc:
                    raise ValueError((seed, trio, m, name, i)) from exc
                if name == "Ref":
                    tally[m]["control"] = row
                collect(tally[m][name], row, tally[m]["control"], j)
    for group in tally.values():
        del group["control"]
    return trio, seed_base, tally


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = fort_trials.load(paths, fort_trials.SIGNATURE)
    options = choices(cards)
    maps, _ = fort_trials.fields()
    plans = [(t, b) for t in TRIOS for b in BATCHES]
    results = [panel(t, b, options, maps) for t, b in plans[i::n]]
    (out / f"{i}.json").write_text(json.dumps(results), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("watch_teams", sys.argv[1:-1], int(sys.argv[-1]))
