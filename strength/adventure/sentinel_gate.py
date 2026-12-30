"""The surviving pair uses its own skills, clock, key, and remaining slots."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache

from . import horizon_check
from .chain_catalog import require
from .handoff_audit import draw


@lru_cache(None)
def before_help(hp, worst=0, turns=0):
    """P(disrupt), P(drop), P(stop while conscious), E(attempts) to FIRST regroup.

    An unassisted d20+2 succeeds on 13+. A Dispel Magic application expires
    after one minute. Attempts in this comparison are six seconds apart.
    """
    require(hp >= 0 and worst >= 0 and turns >= 0, "bad initial state")
    if not hp:
        return (0, 1, 0, 0)
    if hp <= worst:
        return (0, 0, 1, 0)
    miss = Fraction(3, 5) ** (2 if turns else 1)
    result = [1 - miss, 0, 0, 1]
    for damage in range(2, 13):
        p = miss * (6 - abs(7 - damage)) / 36
        sub = before_help(max(0, hp - damage), max(worst, damage), max(0, turns - 1))
        for j, val in enumerate(sub):
            result[j] += p * val
    require(sum(result[:3]) == 1, "lost probability")
    return tuple(result)


def gate(v):
    require(
        not v["problem"]
        and not v["rankEligible"]
        and v["at"] < 28800
        and v["left"] == "requested",
        "bad transfer",
    )
    horizon_check.arrival(v)
    horizon_check.exile(
        v | {"watch": [a for a in v["watch"] if a[2] == "cast-banishment"]}
    )
    departed = v["communications"][-1]
    require(
        departed["received"]
        and departed["actor"] == "rogue"
        and departed["keys"] == ["rebel-key"],
        "unreceived call",
    )
    gone = {"wizard", "warlock"}
    established = {
        e["target"]
        for e in v["treatment"]
        if e["kind"] == "attended"
        and e["actor"] == "rogue"
        and e["status"] == "dead"
        and e["at"] <= departed["at"]
    }
    require(
        gone == established == {x["id"] for x in v["final"] if x["dead"]}
        and not any(s[1] in gone for s in v["turns"] if s[0] > departed["at"]),
        "dead crew participated",
    )
    reading = [e for e in v["research"] if e["kind"] == "reading-complete"]
    talk = next(
        t
        for t, i, action, _, target, _ in v["turns"]
        if i == "rogue" and action == "interview" and target == "kelson"
    )
    require(
        len(reading) == 2
        and all(
            talk < e["start"] == e["at"] - 3600 and e["actor"] == "rogue"
            for e in reading
        )
        and "vault4" in reading[-1]["given"],
        "unsupported knowledge",
    )
    require(
        all(
            p["id"] == "rogue"
            and all(
                p["sequence"][0][1][k] for k in ("alive", "holds", "how", "why", "rim")
            )
            for p in v["phases"]
        ),
        "unearned key",
    )
    counts = Counter()
    receipts = [x for x in v["receipts"] if x[2] == "disrupt"]
    for hit, (t, actor, g, mod, floor, faces, adv, total) in zip(
        receipts, v["rolls"], strict=True
    ):
        counts[g] += 1
        boost = any(
            i == "cleric"
            and op == "cast-dispel-magic"
            and target == g
            and 0 <= t - when <= 60
            for when, i, op, n, route, target in v["spells"]
        )
        q = v["q"]
        prefix = ["vault/transfer/v1", q["seed"], q["level"], g, counts[g], "arcana"]
        require(
            hit[:4] == [t, actor, "disrupt", "main"]
            and hit[5] == g
            and actor == "rogue"
            and mod == 2
            and floor == 1
            and faces == [draw([*prefix, k], "little") for k in range(1 + int(adv))]
            and adv == boost
            and total == max(faces) + mod,
            "wrong operator, cost or die",
        )
    require(
        set(counts) == {"g31", "g33"}
        and [x[3] for x in v["spells"] if x[2] == "cast-dispel-magic" and x[5] == "g33"]
        == ([4] if q["higher"] else []),
        "missing payment",
    )
    require(
        any(
            r[1:3] == ["rogue", "give"] and r[5:7] == ["follow-lead", "rebel-key"]
            for r in v["receipts"]
        )
        and any(
            r[1:3] == ["rogue", "report"] and r[5] == "follow-lead"
            for r in v["receipts"]
        ),
        "no handoff",
    )
    require(
        v["passed"] and all(h["hp"] for h in v["final"] if h["id"] not in gone),
        "incomplete proof",
    )


def return_combat(v):
    event, noise, *entries = v["boundary"]
    now = event["at"]
    require(noise["at"] == now and len(entries) == 7, "unheard column")
    crew = v["q"]["returnGroup"]["people"]
    orders = v["orders"]
    require(
        len(orders) == len({(t, i, ch) for t, i, op, ch, _ in orders})
        and all(t >= now + 6 for t, *_ in orders),
        "double guard turn",
    )
    require(
        {r[1] for r in v["receipts"] if r[2] == "cross-black" and r[5] == "g31"}
        == {"cleric", "rogue"},
        "ghost crossing",
    )
    for person, arrival in zip(crew, entries, strict=True):
        i = person["id"]
        slow = person["type"] == "Zombie"
        require(
            arrival["actor"] == i
            and arrival["at"] == now + 6
            and arrival["feet"] == 30
            and arrival["dash"] == slow
            and arrival["speed"] == (20 if slow else 30)
            and [now + 6, i, "approach-from-bend", "movement", "area33"] in orders
            and (not slow or [now + 6, i, "rush-path", "main", None] in orders),
            "unpaid move",
        )
    shots = [e for e in v["stocks"] if e["actor"].startswith("roaming-")]
    require(
        [x["after"] for x in shots] == list(range(3, 3 - len(shots), -1))
        and len(shots) <= 4
        and all(
            e["actor"] == crew[0]["id"] and e["before"] == e["after"] + 1 for e in shots
        ),
        "unearned javelin",
    )
    for t, g, _, hits in v["salvos"]:
        if not g.startswith("roaming-"):
            continue
        if g == crew[0]["id"]:
            require(any(e["at"] == t for e in shots), "missing throw")
        else:
            require(
                any(
                    h[1:] == [g, "2e-guard-move", "movement", "press33"] and h[0] <= t
                    for h in orders
                ),
                "zombie out of reach",
            )
        require(
            len(hits) == 1 and [t, g, "2e-guard-attack", "main", hits[0][0]] in orders,
            "incorrect patrol sequence",
        )
    hero = crew[0]["id"]
    require(
        v["pending"]
        == [
            {
                "at": now + 24,
                "book": 3,
                "first": now + 6,
                "id": hero,
                "kind": "var-notice",
            }
        ]
        and any(
            x["kind"] == "proxy-glow" and x["id"] == hero and x["at"] == now + 24
            for x in v["contest"]
        ),
        "missed second contact",
    )
    require(
        [
            [e["at"], e["host"], "borrow-action", "main", e["target"]]
            for e in v["contest"]
            if e["kind"] == "proxy-declare" and e["host"] == hero
        ]
        == [x for x in orders if x[2] == "borrow-action"],
        "wrong renewed attack",
    )
    for h in v["patrolHits"]:
        expected = (
            h["before"]["hp"] > 0
            and h["amount"] >= h["before"]["hp"]
            and h["type"] != "radiant"
            and not h.get("critical")
        )
        require(expected == bool(h.get("fortitude")), "missing fortitude")
        if expected:
            test = h["fortitude"]
            require(
                test["dc"] == 5 + h["amount"]
                and test["modifier"] == 3
                and (test["faces"][0] + 3 >= test["dc"])
                == test["passed"]
                == (h["after"]["hp"] == 1),
                "bad save",
            )
