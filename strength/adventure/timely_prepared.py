"""Audit the actual L13 spell choice; propagate a single pre-briefing change to allies too."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from . import bard_selection
from . import timely_colossus as room
from . import timely_trials as test
from .chain_catalog import read, require
from .chapter_hands import EXTRA, full_vocabulary, options
from .roles_exit import maps
from .roles_loadout import choose
from .station_trials import dispatch
from .validation import digest

TRAVEL = "Teleport"
INSTEAD = "Forcecage"
CHOICES = ("original", "ownBard", "peers", "allBards", "suppressOwn")
FOCAL = ("Ref", "Bard", "Sorcerer", "Wizard", "Fighter", "Cleric", "Paladin", test.study.CANDIDATES[-1])
COLUMN = (
    "trigger",
    "eligible",
    "paid",
    "arrived",
    "personal",
    "ally",
    "scroll",
    "safe",
    "dead",
    "joined",
    "slots",
)


def evidence(source):
    from .chapter_hands import CHECKS
    from .fort_cards import SPELLS

    tables = read("class/class-bard.json", "/class/1/classTableGroups/0/rows")
    require(
        [tables[j][-1] for j in (11, 12)] == [16, 17] and INSTEAD not in SPELLS and INSTEAD not in CHECKS,
        "reprice the outgoing spell",
    )
    for name in (TRAVEL, INSTEAD):
        require(
            read("generated/gendata-spell-source-lookup.json", "/xphb/" + name.lower() + "/class/XPHB/Bard"),
            "not native",
        )
    openings = json.loads((source / "openings.json").read_bytes())
    rows = []
    with full_vocabulary() as modules:
        prep = modules[2]
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key in ("Bard", "Sorcerer", "Wizard"):
                    cards = [r for r in openings if r["key"] == key and r["level"] == 13]
                    earlier = options(key, 12, 0, 0)
                    current = options(key, 13, 0, 0)
                    require(len(earlier) == len(current) == len(cards) == 8, "unexpected cohort")
                    for i, ((_, (a,)), (mass, (b,))) in enumerate(zip(earlier, current, strict=True)):
                        added = INSTEAD if key == "Bard" else TRAVEL
                        x, y = set(a["releasable"]), set(b["releasable"])
                        require(
                            len(x) == 16
                            and len(y) == 17
                            and y == x | {added}
                            and TRAVEL not in x
                            and ((TRAVEL in b["known"]) == (key != "Bard"))
                            and b["slots"][6] == 1,
                            "different investment",
                        )
                        h = digest(b)
                        require(
                            any(r["source"] == h and abs(float(r["mass"]) - mass) < 1e-10 for r in cards),
                            "unmatched hand",
                        )
                        rows.append(
                            {
                                "class": key,
                                "index": str(i),
                                "share": mass,
                                "before": digest(a),
                                "source": h,
                                "added": added,
                                "ready": int(TRAVEL in b["known"]),
                                "replace": "",
                                "count": len(y),
                            }
                        )
        finally:
            prep.normal.cache_clear()
    for candidate in bard_selection.catalogue()["candidates"]:
        name = candidate["id"]
        start = bard_selection.request(name, 12)
        current = bard_selection.request(name, 13)
        last = current["growth"][-1]
        require(len(current["prepared"]) == 17 and TRAVEL in current["prepared"], "career changed")
        rows.append(
            {
                "class": "Bard",
                "index": name,
                "share": "",
                "before": digest(start),
                "source": digest(current),
                "added": last["add"][0],
                "ready": 1,
                "replace": json.dumps(last["replace"], sort_keys=True),
                "count": len(current["prepared"]),
            }
        )
    return rows


def switch(card, add):
    kit = card.kit
    supply = kit.origin
    grant = supply.aid
    hand = grant.hand
    name = hand.cls
    require(
        card.training == ((name, 13),)
        and (name == "Bard" if add else name in ("Wizard", "Sorcerer"))
        and TRAVEL not in card.spells
        and (TRAVEL in hand.spells) != add,
        "not this spell owner",
    )
    # The omitted option has no action in either of these narrow controls.
    # No other controller or class feature is granted by a name change.
    spells = set(hand.spells)
    if add:
        spells.add(TRAVEL)
    else:
        spells.remove(TRAVEL)
    new = grant._replace(hand=hand._replace(spells=tuple(sorted(spells))))
    return card._replace(kit=kit._replace(origin=supply._replace(aid=new)))


def formation(actors, hero, policy):
    require(policy in CHOICES, "unknown preparation")
    result = []
    for i, p in enumerate(actors):
        name = p.kit.origin.aid.hand.cls
        if name == "Bard" and (policy == "allBards" or policy == ("ownBard" if i == hero else "peers")):
            p = switch(p, True)
        elif i == hero and policy == "suppressOwn" and name in ("Sorcerer", "Wizard"):
            p = switch(p, False)
        result.append(p)
    return tuple(result)


def day(dataset, crew, forms, slot, seed, mode, panel, cost):
    if dataset == "giant":
        g = room.Gate(crew, forms, cost, mode, seed, panel, policy="again", hero=slot)
        r = g.checkpoint()
        return [
            r["released"],
            r["qualified"],
            r["paid"],
            r["arrived"],
            r["source"],
            r["otherSource"],
            0,
            0,
            0,
            0,
            0,
        ]
    g, d = test.path(crew, forms, slot, seed, mode, panel, cost, False)
    v = test.transfer(g, crew, slot, seed, panel, d, "standard", False)
    return [
        v["active"],
        v["canCast"],
        v["slot"],
        v["home"],
        v["ownSlot"],
        v["slot"] - v["ownSlot"],
        v["spentScroll"],
        v["safe"],
        v["dead"],
        v["joined"],
        v["slots"],
    ]


def replay(dataset, case, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    stream = test.base.Stream(seed)
    team = [stream.hand(options[trio[z - 1]], i) if z else None for i, z in enumerate(seats)]
    forms = [""] * 4
    rows = []
    for key, hands in jobs:
        if key[0] not in FOCAL:
            continue
        team[hero] = stream.hand(hands, hero)
        forms[hero] = choose(key[0], team[hero])
        for m, panel in sorted(panels.items()):
            cache = {}
            raw = []
            for policy in CHOICES:
                crew = formation(team, hero, policy)
                if crew not in cache:
                    cache[crew] = day(dataset, crew, forms, hero, seed, m, panel, cost)
                raw.extend(cache[crew])
            rows.append([key[0], m, bytes(raw).hex()])
    return seed, rows


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, panels, cost = test.load(folders, health, "old")
    other, _ = maps()
    rows = []
    for dataset, series in (
        ("giant", list(test.base.independent())),
        ("station", test.cases("old") + test.cases("new")),
    ):
        for case in series[i::n]:
            rows.append(replay(dataset, case, jobs, options, other if dataset == "giant" else panels, cost))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_prepared", sys.argv[1:-1], int(sys.argv[-1]))
