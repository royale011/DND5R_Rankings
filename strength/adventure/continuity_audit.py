"""Independent geometry, ledger and draw checks. Never use the observed grade to pick a route."""

from collections import Counter
from copy import deepcopy
from functools import lru_cache

from .chain_catalog import require
from .continuity_start import Trace, begin, catalogue
from .cordon_grants import roll
from .grid_policy import consistent
from .validation import digest

IDS = ["wizard", "cleric", "fighter", "rogue"]
VENTS = ((-9, 12, 0), (-6, 13, 0), (-3, 11, 0), (0, 13, 0), (2, 10, 0))
# Five-foot centres, not scene labels. No more than one character in a cell.
PATH = tuple(
    [(i, 1, 30) for i in range(0, -7, -1)]
    + [(-6, 2, i) for i in range(30, 19, -1)]
    + [(-6, i, 20) for i in range(3, 8)]
    + [(-6, 8, i) for i in range(20, -1, -1)]
    + [(-7, 9, 0)]
    + [(-8, i, 0) for i in range(10, 23)]
)
DEX = {"Rogue": 5, "Fighter": 5, "Cleric": 2, "Wizard": 3, "Sorcerer": 2, "Bard": 2}
SAVES = {"Rogue": 11, "Fighter": 5, "Cleric": 2, "Wizard": 3}


@lru_cache(None)
def nearest(mode, i):
    return min(distance(mode, i, j) for j in range(5))


@lru_cache(None)
def distance(mode, i, j):
    d = sorted(abs(a - b) for a, b in zip(PATH[i], VENTS[j], strict=True))
    return 5 * (d[2] + (d[1] // 2 if mode == "alternating" else 0))


@lru_cache(None)
def price(mode, start, end):
    diagonal = feet = 0
    for i in range(start, end):
        x, y, z = (abs(a - b) for a, b in zip(PATH[i], PATH[i + 1], strict=True))
        consistent(max(x, y, z) == 1 and PATH[i + 1] not in VENTS, "invalid adjacent step")
        diagonal += int(x + y + z >= 2)
        feet += 5 * (1 + z)
    return feet + (5 * (diagonal // 2) if mode == "alternating" else 0)


def geometry(mode, key, r):
    gate = next(i for i in range(len(PATH)) if nearest(mode, i) <= 30)
    order = r["line"]
    q = r["q"]
    positions = [gate - i for i in range(4)]
    events = r["events"]
    timeline = sorted([*r["initiative"], ["spring", 20]], key=lambda x: -x[1])
    last = (-1, -1)
    hits = []
    limit = next(i for i, v in enumerate(PATH) if v[1] >= 16 and nearest(mode, i) > 5)
    for k, who, *extra in events:
        seq = next(i for i, t in enumerate(timeline) if t[0] == who)
        consistent(last < (k, seq), "interleaved actor")
        last = (k, seq)
        if who == "spring":
            vent, group, target, dice = extra
            consistent(
                vent == (q["phase"] + k) % 5 and group == positions and len(set(group)) == 4,
                "overlap at eruption",
            )
            ids = [i for i, j in zip(order, positions, strict=True) if distance(mode, j, vent) <= 5]
            consistent(ids == [a[0] for a in target], "missed or doubled target")
            for id_, die, mod, amount in target:
                require(mod == SAVES[id_] and die == draw(q["seed"], 20, "outlook-save", k, id_), "save")
                ok = die + mod >= 18
                expected = sum(dice) // (2 if ok else 1)
                if id_ == "Rogue":
                    expected = 0 if ok else sum(dice) // 2
                require(amount == expected, "wrong blast")
                hits.append((k, id_, amount))
        else:
            j = order.index(who)
            a, b, feet, budget = extra
            consistent(
                a == positions[j] and a <= b <= limit + 3 - j and (not j or b < positions[j - 1]),
                "overtook a companion",
            )
            consistent(price(mode, a, b) == feet <= budget == (60 if q["dash"] else 30), "broken budget")
            if q["care"] and nearest(mode, a) > 5:
                consistent(nearest(mode, b) > 5, "unsafe stop")
            positions[j] = b
    consistent(
        r["indices"] == positions
        and len(set(positions)) == 4
        and r["through"] == (not r["broken"] and all(v >= limit + 3 - j for j, v in enumerate(positions))),
        "unaccounted arrival",
    )
    require(hits == [(x[0], x[1], x[3]) for x in r["damage"]], "lost damage")
    require(len([a for a in events if a[1] == "spring"]) == r["seconds"] // 6, "wrong count 20 interval")


@lru_cache(maxsize=100000)
def draw(seed, die, *address):
    return roll(seed, die, *address)


def approach(r):
    q = r["q"]
    seed = q["seed"]
    team = list(r["end"])
    old = r["spec"]["cohort"] == "history"
    require(not r["rankEligible"] and sorted(r["secret"]) == team and len(team) == 4, "missing witness")
    require(len(r["hours"]) == 4 * q["rest"] and all(t == 3600 for _, t in r["hours"]), "free short rest")
    known = r["listen"]
    require(
        known["d"] == draw(seed, 20, "outlook-heading") and known["result"] == max(10, known["d"]) + 14,
        "unearned trail",
    )
    require(
        [x[1] for x in r["costs"]] == ([] if old else ["actual-armor"]) + ["cast-veil"]
        and r["expires"] == r["costs"][-1][-1] + 3600,
        "cast not paid",
    )
    require(r["armor"] == (None if old else 28806 + 3600 * q["rest"]), "armor time")
    require(all(v >= 15 for v in r["hidden"].values()) and r["scoreAt"] < r["expires"], "concealment failed")
    for id_, total, faces in r["initiative"]:
        require(
            faces == [draw(seed, 20, "outlook-order", id_, j) for j in (0, 1)]
            and total == max(faces) + DEX[id_],
            "initiative",
        )
    for event in r["events"]:
        if event[1] == "spring":
            require(event[5] == [draw(seed, 10, "outlook-damage", event[0], i) for i in range(8)], "area")
    state = deepcopy(r["initial"])
    if q["rest"] and old:
        state["Bard"]["song"] += 1
    require(state == r["rested"], "short rest refreshed another use")
    w = state["Wizard"]
    w["slots"][0] -= int(not old)
    w["slots"][4] -= 1
    w["con"] = "Invisibility"
    require(r["departed"] == state, "unauthorized spending")
    for k, id_, before, value, after, rolls, prior, later, at in r["damage"]:
        a = state[id_]
        require(
            at == r["entryAt"] + 6 * k
            and a["hp"] == before
            and after == max(0, before - value)
            and a["con"] == prior,
            "incorrect cost",
        )
        if prior:
            require(rolls == [draw(seed, 20, "outlook-concentration", k, id_, 0)], "wrong concentration tape")
            require(bool(later) == (rolls[0] + 4 >= max(10, min(30, value // 2))), "unearned concentration")
        else:
            require(not later and not rolls, "phantom check")
        a["hp"] = after
        a["con"] = later
    if r["reached"]:
        require(
            len(r["arrived"]) == 4
            and all(x[1] == r["scoreAt"] for x in r["arrived"])
            and r["objective"] == 1
            and w["con"] == "Invisibility"
            and r["scoreAt"] == r["entryAt"] + r["seconds"] + 120,
            "free arrival",
        )
        w["con"] = ""
    else:
        require(not r["arrived"] and not w["con"] and r["objective"] is None, "unproved defeat")
    require(r["end"] == state and r["reached"] == r["through"], "handoff changed")


def rolls(r):
    seen = set()
    for tag, dice in r["rolls"]:
        require(tuple(tag) not in seen, "duplicate action")
        seen.add(tuple(tag))
        counts = Counter()
        for sides, value in dice:
            require(
                value == draw(r["seed"], sides, "reseal-turn", *tag, sides, counts[sides]), "shifted roll"
            )
            counts[sides] += 1
    return len(seen)


def combat(before, after):
    require(
        not before["rankEligible"]
        and before["opening"] == after["opening"]
        and before["sealed"] == after["sealed"]
        and before["rolls"] == after["rolls"]
        and before["magic"] == after["magic"]
        and before["gap"] == "ridge-skirmish-and-guards",
        "changed encounter",
    )
    require(before["pulls"] == after["pulls"], "changed attempts")
    worst = 0
    for i, (at, hp, end, signal) in enumerate(before["pulls"]):
        if i:
            last = before["pulls"][i - 1]
            require(
                last[-1] == "failure" and last[0] + 6 == at and hp == last[2] and hp > worst,
                "unavailable retry",
            )
        require(signal in ("success", "failure") and hp >= end, "unknown response")
        worst = max(worst, hp - end)
    require(
        bool(before["pulls"] and before["pulls"][-1][-1] == "success") == before["sealed"], "missing seal"
    )
    for row in [before, after]:
        bags = {id_: s.copy() for id_, _, _, _, s, _ in row["opening"]}
        for _, id_, spell, n in row["magic"]:
            require(
                spell in ("Dispel Magic", "Heal", "Mass Heal", "Magic Missile") and n in range(10),
                "unexpected charge",
            )
            if n:
                bags[id_][n - 1] -= 1
        require(
            all(bags[id_] == slots and all(a >= 0 for a in slots) for id_, _, _, _, slots, _ in row["end"]),
            "unpaid later cast",
        )
        require(
            all(0 < hp <= 50 and ran <= 30 and live > 0 for _, _, hp, ran, live in row["chances"]),
            "false candidate turn",
        )
    if before["finalHP"] == 0:
        hit = before["edge"][-1]
        stopped, woke, spoke = after["mercy"]
        require(
            hit[0] == "Rogue"
            and hit[4] == "piercing"
            and hit[-1] >= hit[2]
            and not before["informed"]
            and stopped[0] == "spared"
            and stopped[4] == 1
            and stopped[1] == hit[1]
            and woke[0] == "awoke"
            and woke[3:5] == [1, 21]
            and stopped[1] < woke[1] == spoke[1]
            and spoke[0] == "Kas-spoke"
            and spoke[-1]
            and after["informed"],
            "speech without wake",
        )
    else:
        require(before["trace"] == after["trace"], "other branch changed")
    return rolls(before)


def handoff(r, payload, late):
    party = tuple(sorted(r["end"]))
    prior = Trace("4E", 18, party, r["spec"]["grid"], r["q"]["seed"], r["scoreAt"], digest(payload))
    arrival = begin(
        catalogue()["4E", 19], party, prior.grid, prior.seed, previous=prior, received=payload, advance=True
    )
    require(arrival.continuation and arrival.at == payload["at"], "unbound transition")
    for row in late:
        for id_, hp, hd, wind, slots, used in row["opening"]:
            old = r["end"][id_]
            wanted = old["hp"]
            if row["mode"] == "wounds":
                wanted += {"Fighter": 11, "Cleric": 28, "Rogue": 26, "Wizard": 8}[id_]
            copy = old["slots"].copy()
            if copy:
                copy[5] += 1
            require(
                wanted == hp
                and hd == old["dice"] + 1
                and old["wind"] == wind
                and copy == slots
                and used == old["used"],
                "silent reset at upgrade",
            )
    return arrival
