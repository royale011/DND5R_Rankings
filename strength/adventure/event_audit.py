"""Replay random words without JS, inspect custody and price, reprice every step."""

from collections import Counter
from hashlib import sha256

from . import aftermath_audit as movement
from . import grid_policy as grid
from .draw_controls import xorshift
from .field_profiles import require
from .validation import encode

PEOPLE = ("wizard", "cleric", "warlock", "rogue")
VISITORS = ("Wizard", "Fighter", "Bard", "Rogue")


def face(day, seed, job, n, i, sides):
    for trial in range(32):
        block = sha256(encode(["day/check/v1", day, seed, job, n, i, trial])).digest()
        x = int.from_bytes(block[:4], "big")
        if x < 2**32 - 2**32 % sides:
            return 1 + x % sides
    raise ValueError("discard limit")


def replay(day, arm, seed, events):
    x = seed
    for shift, mul in ((16, 0x85EBCA6B), (13, 0xC2B2AE35)):
        x = ((x ^ (x >> shift)) * mul) & 0xFFFFFFFF
    x = (x ^ (x >> 16)) or 1
    counts = Counter()
    out = {}
    for job, rolls in events:
        k = tuple(job)
        counts[k] += 1
        faces = []
        for i, (sides, value) in enumerate(rolls):
            require(
                type(sides) is int and sides in (8, 10, 20) and type(value) is int,
                "unknown draw",
            )
            x = xorshift(x)
            expected = (
                1 + x * sides // 2**32
                if arm in ("original", "shift")
                else face(day, seed, job, counts[k], i, sides)
            )
            require(value == expected, "different random word")
            faces.append(value)
        require(faces, "missing roll")
        out[k, counts[k]] = faces
    require(
        counts[("discard",)] == int(arm in ("shift", "unused"))
        and (
            not counts[("discard",)]
            or events[0][0] == ["discard"]
            and len(events[0][1]) == 1
        ),
        "invalid negative control",
    )
    out.pop((("discard",), 1), None)
    return out


def transit(action, v, rolls):
    ids = PEOPLE[::-1] if action == "reverse" else PEOPLE
    require(
        [r["id"] for r in v["rows"]] == list(ids)
        and v["parts"] == [True, False, False],
        "unproved travel",
    )
    if action == "study":
        require(len(rolls.pop((("study", "wizard"), 1))) == 1, "no research")
    for i, x in enumerate(v["rows"]):
        who = x["id"]
        k = PEOPLE.index(who)
        dice = rolls.pop((("travel", who), 1))
        damage = rolls.pop((("arrival", who), 1))
        bonus = (10, 1, 5, 3)[k]
        total = max(dice) + bonus
        require(
            x["roll"]
            == {
                "dc": 20,
                "exhaustion": 0,
                "faces": dice,
                "floor": 1,
                "modifier": bonus,
                "success": total >= 20,
                "total": total,
            }
            and len(dice) == 1
            and x["damageDice"] == damage
            and len(damage) == (5 if total >= 20 else 10)
            and x["before"] == (107, 123, 123, 108)[k]
            and x["after"] == x["before"] - sum(damage) > 0
            and x["at"] == 6 * (i + int(action == "study")),
            "unpaid notes or arrival",
        )


def deal(action, v, rolls):
    dice = rolls.pop((("bargain",), 1))
    bonus = (-1, 6, 11, 6)[PEOPLE.index(action)]
    floor = 10 if action == "rogue" else 1
    total = max(floor, *dice) + bonus
    require(
        len(dice) == 1
        and v
        == {
            "at": 13,
            "minimum": floor,
            "modifier": bonus,
            "faces": dice,
            "exhaustion": 0,
            "total": total,
            "success": total >= 20,
            "price": 250 if total >= 20 else 500,
        },
        "wrong price",
    )


def office(action, v, rolls):
    first = 0
    rescued = False
    if action != "pass":
        e = v["checks"][0]
        faces = rolls.pop((("Persuasion",), 1))
        total = max(faces) + 17
        rescued = total >= 30
        first = 1
        require(
            e
            == {
                "at": 18,
                "skill": "Persuasion",
                "faces": faces,
                "dc": 30,
                "total": total,
                "success": rescued,
            }
            and len(faces) == 1 + int(action == "offer"),
            "unearned release",
        )
    searches = v["checks"][first:]
    require(
        searches
        and v["ring"] == ("Nykaia" if rescued and action == "offer" else "Bard"),
        "wrong payment",
    )
    for n, x in enumerate(searches, 1):
        d = rolls.pop((("Investigation",), n))
        total = d[0] + 12
        require(
            len(d) == 1
            and x["faces"] == d
            and x["total"] == total
            and x["skill"] == "Investigation"
            and x["dc"] == 18
            and x["success"] == (total >= 18)
            and (not x["success"] or n == len(searches))
            and x["at"] == searches[0]["at"] + 60 * (n - 1),
            "unpaid repeated search",
        )
    require(
        v["parts"] == [True, rescued]
        and searches[-1]["success"]
        and searches[-1]["at"] <= v["elapsed"] <= 43200,
        "unearned fragment or rescue",
    )


def door(action, v, rolls):
    delayed = action == "late"
    alternative = action in ("ordinary", "retry", "wait")
    extended = action in ("retry", "wait")
    doctor = "Melecio"
    loss = Counter()
    for turn, (t, target, face0, hit, damage) in enumerate(v["hits"]):
        ds = rolls.pop((("swipe", str(turn)), 1))
        require(
            t == 3 + 6 * turn
            and target == (doctor if delayed and not turn else "Fighter")
            and ds[0] == face0,
            "wrong target",
        )
        landed = face0 + 8 >= (12 if target == doctor else 17)
        require(
            hit == landed
            and len(ds) == (1 if not hit else 5 if face0 == 20 else 3)
            and damage == (sum(ds[1:]) + 4 if hit else 0),
            "bad strike",
        )
        loss[target] += damage
    n = 3 + int(loss[doctor] > 0)
    open_at = 6 * n
    require(
        v["health"] == [[158, 158 - loss["Fighter"], 17], [99, 99 - loss[doctor], 12]]
        and v["guards"] == n - int(delayed)
        and len(v["hits"]) == n
        and v["opened"] == open_at <= 36,
        "miss charged as an interruption",
    )
    cloth = "worlds-cloth"
    first = rolls.pop((("cooldown", cloth), 1))[0]
    deployed = [[open_at, cloth, first]]
    attempts = []
    folds = [open_at if alternative else open_at + 12]
    back = ["Rogue", "Wizard", "Bard", "Fighter"] if alternative else VISITORS
    transits = [[open_at, i, "danger-side"] for i in VISITORS] + [
        [open_at + 6, i, "home-side"] for i in back
    ]
    if alternative:
        second = "expedition-well"
        deployed.append([open_at + 6, second, rolls.pop((("cooldown", second), 1))[0]])
        if action != "wait":
            attempts.append([30, "failure"])
        if extended:
            seconds = 14400 if first <= 4 else 28800
            if seconds > 14400:
                attempts.append([14400, "failure"])
            attempts.append([seconds, "completion"])
            t = open_at + seconds
            deployed.append([t, cloth, rolls.pop((("cooldown", cloth), 2))[0]])
            transits.extend(
                [[t, "Wizard", "danger-side"], [t + 6, "Wizard", "home-side"]]
            )
            folds.append(t + 12)
    require(
        v["attempts"] == attempts
        and v["launches"] == deployed
        and v["transits"] == transits
        and v["folds"] == folds
        and v["parts"] == [True, True, True, action != "ordinary"],
        "invented re-entry",
    )


def geometry(mode, k, v):
    def feet(cell):
        require(len(cell) == 2 and all(type(a) is int for a in cell), "bad coordinate")
        return [5 * p for p in cell]

    require(v["ranges"] and v["moves"], "missing grid")
    for a, b, cost in v["ranges"]:
        grid.consistent(
            movement.span(mode, [5 * (a[0] - b[0]), 5 * (a[1] - b[1]), 0]) == cost,
            "bad local range",
        )
    state = {}
    for when, actor, a, b, prior, after, left, paid in v["moves"]:
        balance, carry = state.get((when, actor), (30, 0))
        p, c = (
            (5, carry) if a == b else movement.segment(mode, feet(a), feet(b), carry, 0)
        )
        grid.consistent(
            prior == carry and c == after and balance == left and paid == p <= left,
            "turn budget mismatch",
        )
        state[when, actor] = (left - paid, c)
    require(
        len(v["moves"]) == 2 * len(v["transits"]) + 2 * int(len(v["launches"]) > 1),
        "missing steps",
    )


def inspect(q, row):
    require(q["seed"] == row["seed"] and q["action"] == row["action"], "unpaired")
    rolls = replay(q["day"], q["arm"], q["seed"], row["rolls"])
    audit = {"3D": door, "3C": transit, "4C": deal, "4E.17": office}[q["day"]]
    audit(q["action"], row["value"], rolls)
    require(not rolls, "unexpected roll")
