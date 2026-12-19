"""Independent receipt checks for a reported displacement and resulting day.

Only the auditor, never the choice function, reads the complete map or report.
"""

import ast
import itertools
import math
import re
from fractions import Fraction as F
from functools import lru_cache

from . import aid_checks as aid
from . import aid_edition, relief_ledger
from .field_profiles import require
from .live_pilot import HERE, sha
from .response_value import Action, Point, Trigger, causes

EYE, DOOR = aid.EYE, aid.DOOR
SEAT = "warlock"
OTHER = "wizard"
STOCK = [4, 3, 3, 3, 2, 0, 0, 0, 0]
DOOR_COST = "4th or higher"
SOURCE = "project:actively-recorded-displacement"


@lru_cache(1)
def vectors():
    # Independent reading of the chosen 5-ft trace. Do not sum rounded feet.
    raw = (HERE / "horizon_map.mjs").read_bytes()
    require(
        sha(raw) == "dc2655551ed3e383aeed1aa33b2f1c07b2684a6654c76d0c0f86a2417d1b0471",
        "review route choices",
    )

    def route(name):
        return ast.literal_eval(
            re.search("const " + name + r" = (\[.*?\]);", raw.decode(), re.DOTALL)[1]
        )

    points = route("trace")
    end = next(i for i, v in enumerate(points) if v[0] == "B6-side")
    path = points[: end + 1] + route("north")
    answer = []
    for (_, x, y), (_, u, v) in itertools.pairwise(path):
        dx, dy = 5 * (u - x), 5 * (v - y)
        count = math.ceil(math.hypot(dx, dy) / 30)
        answer.extend([(F(dx, count), F(dy, count), F(0))] * count)
    require(
        len(answer) == 33 and tuple(map(sum, zip(*answer))) == (-215, -380, 0),
        "wrong survey",
    )
    return tuple(answer)


def inspect_route(r, q, who):
    detail = r["route"]
    lines = detail["log"]
    notes = q["policy"].get("notes", "active")
    world = q["world"]
    casts = [t for t in r["witness"]["spells"] if t[1] == EYE]
    require(
        not world["survey"]
        and len(casts) == int(bool(lines))
        and bool(detail["source"]) == bool(lines),
        "eye without a cast",
    )
    require(len(lines) <= len(vectors()), "extra movements")
    seen = set()
    for i, (line, actual) in enumerate(zip(lines, vectors()), 1):
        require(
            casts[0][0] == who
            and casts[0][3] <= line["at"] < casts[0][3] + 3600
            and (i == 1 or lines[i - 2]["at"] + 6 <= line["at"])
            and line["id"] not in seen,
            "unpaid, stale or reused movement",
        )
        seen.add(line["id"])
        blocked = world["corridor"] == "blocked" and i == 22
        keep = notes != "view" and notes != i
        require(
            line["blocked"] is blocked and line["record"] is keep, "invalid declaration"
        )
        v = line["vector"]
        if keep and not blocked:
            require(
                v is not None
                and len(v) == 3
                and all(
                    abs(F(n) - expected) < F(1, 10**8) for n, expected in zip(v, actual)
                )
                and math.hypot(*v) <= 30 + 1e-8,
                "unmeasured vector",
            )
        else:
            require(v is None, "restored a missing leg")
    status = detail["status"]
    require((status is not None) == bool(lines), "unbound sensor")
    if lines:
        expected = {
            "blocked": (22, "solid-barrier"),
            "unmeasured": (25, "unknown-cover"),
            "investigate": (25, "response-unknown"),
        }.get(
            world["corridor"],
            (
                33,
                "observed-blockage" if world["landing"] == "rockfall" else "visualized",
            ),
        )
        require((len(lines), status) == expected, "past the last permitted observation")
    sight = detail["picture"]
    require(
        sight == (lines[-1]["at"] if status == "visualized" else None),
        "premature destination",
    )
    msg = detail["message"]
    receiver = SEAT if who == OTHER else OTHER
    require(
        bool(msg)
        == (
            sight is not None
            and all(v["vector"] is not None for v in lines)
            and q["policy"].get("tell", True)
        ),
        "missing or unauthorized report",
    )
    if not msg:
        return
    total = [sum(axis) for axis in zip(*(x["vector"] for x in lines))]
    require(
        msg["origin"] == "cove"
        and msg["source"] == detail["source"]
        and msg["event"] == lines[-1]["id"]
        and msg["actor"] == who
        and msg["recipient"] == receiver
        and msg["action"] not in seen
        and msg["count"] == len(lines)
        and msg["feet"] == total
        and msg["observed"] == sight
        and msg["received"] >= sight + 6,
        "stale, misdirected or invented coordinates",
    )


def journey(r, q, who):
    w = r["witness"]
    info = r["route"]
    moves = info["transits"]
    casts = [t for t in w["spells"] if t[1] == DOOR]
    require(len(casts) == len(moves) <= 2, "jump without payment")
    for i, (e, cast) in enumerate(zip(moves, casts, strict=True)):
        actor = e["actor"]
        start, end = ("cove", "B13-entry")[:: (-1 if i else 1)]
        require(
            (actor, e["at"]) == (cast[0], cast[3])
            and (e["from"], e["to"]) == (start, end)
            and e["offset"] == ([215, 380, 0] if i else [-215, -380, 0])
            and math.hypot(*e["offset"]) <= 500
            and info["picture"] is not None
            and info["picture"] < e["at"],
            "wrong origin, time or range",
        )
        require(
            any(
                m == actor
                and zone == "cove"
                and at < e["at"]
                and cost
                and cost[i] == cast[2]
                for m, at, zone, cost in w["offers"]
            ),
            "cast before offer",
        )
        if actor != who:
            m = info["message"]
            require(
                m and m["recipient"] == actor and m["received"] < e["at"],
                "casting on private sight",
            )
            require(
                causes(
                    aid.MEMBERS,
                    [Trigger(SOURCE, "transmit", "cast", "attempt")],
                    [Action(who, "transmit", Point(m["received"], 0))],
                    Action(actor, "cast", Point(e["at"], 0), paid=True),
                ),
                "unlinked message",
            )
        if e["outcome"] == "blocked":
            require(
                q["world"]["landing"] == "late"
                and len(moves) == 1
                and len(e["damage"]) == 4
                and all(type(d) is int and 1 <= d <= 6 for d in e["damage"])
                and r["installed"][1] is None,
                "unpaid collision",
            )
            for target in (actor, "rogue"):
                maximum = {"warlock": 73, "rogue": 73, "wizard": 62}[target]
                require(
                    next(hp for seat, _, _, hp in w["crew"] if seat == target)
                    == maximum - sum(e["damage"]),
                    "wrong damage",
                )
        else:
            require(
                e["outcome"] == "arrival"
                and not e["damage"]
                and q["world"]["landing"] == "clear",
                "incorrect arrival",
            )
    if r["vane"] is True:
        require(
            len(moves) == 2
            and moves[0]["actor"] == moves[1]["actor"]
            and moves[-1]["at"] < min(r["installed"]),
            "unearned delivery",
        )


def preparations(r, q, who):
    w = r["witness"]
    profile = q["world"]["field"]
    morning = {
        "locks": [DOOR, "Knock"],
        "standard": None,
        "recon": ["Invisibility", EYE],
        "keep-door": ["Magic Missile", "Knock"],
    }
    limits = w["book"]
    study = r["route"]["reading"]
    require(
        limits[0] == ["long-rest", morning[profile["opening"]]]
        and len(limits) == 1 + int(q["policy"]["rest"])
        and bool(study) == q["policy"]["rest"],
        "changed opening or rest",
    )
    ready = {DOOR, "Invisibility", "Magic Missile"}
    if study:
        require(
            study == [w["rest"], profile["book"] == "carried"]
            and study[0] >= w["fireAt"] + r["brief"] + 3600,
            "invalid rest",
        )
    for window, choice in limits:
        if not choice:
            continue
        old, new = choice
        require(
            old in ready
            and new not in ready
            and new in (EYE, DOOR, "Knock")
            and (window == "long-rest" or study and study[1]),
            "unpaid or impossible preparation",
        )
        ready.remove(old)
        ready.add(new)
    for seat, spell, _, when in w["spells"]:
        if seat == OTHER:
            require(
                spell in ready and (not study or when > study[0]), "unprepared spell"
            )
    if who == SEAT:
        require(
            not any(a[0] == OTHER and a[1] == EYE for a in w["spells"]),
            "duplicated scrying",
        )


def validate(r, q, arm=None, source=None):
    require(
        (r["label"], r["seed"]) == (q["label"], q["world"]["seed"])
        and not r["rankEligible"],
        "mixed branches",
    )
    r["witness"]
    survey = r["route"]
    aid.aftermath(r, q)
    if arm is not None:
        results, roll = aid.fire(r, "seat", arm)
        require(
            survey["pledge"]
            is ((arm == "Warlock") if q["policy"].get("consult", True) else None),
            "claim before disclosure",
        )
        who = OTHER
    else:
        require(source is not None, "missing source")
        results, roll, who = check_guest(r, q, source)
    preparations(r, q, who)
    inspect_route(r, q, who)
    journey(r, q, who)
    return results, roll


def check_guest(r, q, source):
    relief_ledger.inspect(r, "tavern")
    w = r["witness"]
    s = r["route"]["assignment"]
    subject = q["world"]["subject"]
    require(
        s["subject"] == subject
        and s["identity"] == source["id"]
        and s["slots"] == source["slots"]
        and s["reference"] == source["source"],
        "wrong real selection",
    )
    require(
        w["crew"][2] == [SEAT, s["identity"], s["reference"], source["hp"]]
        and w["kind"] == s["identity"].split("/")[0],
        "identity changed",
    )
    require(
        s["scout"] == (EYE in source["active"])
        and s["transfer"] == (DOOR in source["active"]) == r["route"]["pledge"]
        and s["who"] == (SEAT if s["scout"] else OTHER),
        "impossible offer",
    )
    require(
        s["at"] > w["fireAt"] + r["brief"]
        and (w["rest"] is None or s["at"] < w["rest"]),
        "late disclosure",
    )
    if subject != aid_edition.REFERENCE:
        require(
            {t for t in source["active"]} <= {p[0] for p in source["provenance"]},
            "missing source grant",
        )
    stock = {
        SEAT: list(s["slots"]),
        OTHER: STOCK.copy(),
        "cleric": STOCK.copy(),
        "rogue": [],
    }
    for actor, spell, rank, _ in w["spells"]:
        require(
            type(rank) is int
            and 1 <= rank <= len(stock[actor])
            and stock[actor][rank - 1] > 0,
            "exhausted slot",
        )
        require(
            (actor == "cleric" and spell == aid.WATER and rank == 3)
            or (
                actor in (SEAT, OTHER)
                and spell in (EYE, DOOR)
                and rank >= 4
                and (actor != SEAT or spell in source["active"])
            ),
            "unqualified guest",
        )
        stock[actor][rank - 1] -= 1
    require(stock == w["stocks"], "final balances")
    require(
        len(w["checks"]) == 1 and w["checks"][0][1:] == source["speech"],
        "wrong Influence modifiers",
    )
    die, floor, mod = w["checks"][0]
    (roll,) = [e for e in r["flow"] if e["act"] == "rally"]
    require(
        roll["total"] == max(die, floor) + mod and roll["id"] == SEAT, "other speaker"
    )
    require(
        r["saved"] == 3
        and r["lost"] == 0
        and r["state"] == "clear"
        and r["fireOut"]
        and w["relief"]["rescued"] == list(aid.PEOPLE),
        "recheck fire performance",
    )
    for target, at, exit_record in zip(
        aid.PEOPLE, r["arrived"], w["exits"], strict=True
    ):
        i, who, when = exit_record
        require(
            target == who
            and when == at + w["fireAt"] < w["relief"]["at"]
            and any(
                e.get("target") == target and e["step"] < i and e["at"] <= when
                for e in r["flow"]
            ),
            "unproved rescue",
        )
    require(
        r["vane"] is all(t is not None and t < 61200 for t in r["installed"])
        and not r["gaps"],
        "unresolved or late delivery",
    )
    return (
        {"rescues/1": True, "rescues/2": True, "rescues/3": True, "vane": r["vane"]},
        roll["passed"],
        s["who"],
    )
