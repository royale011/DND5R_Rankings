"""After a prior look, did anyone hear the lock give way?
This is a conditional observation, never permission to erase a character's return.
"""

from fractions import Fraction

from . import cove_watch_audit as audit
from .field_profiles import require


def question(r):
    if r["stop"] != "returned":
        return None
    log = r["log"]
    swing = next(t for t in log["contacts"] if t["key"] == "swing")
    listeners = [t[0] for t in swing["senses"] if t[3]]
    look = next((z for z in log["looks"] if z["cue"]["feature"] == "lock"), None)
    # A completed Search followed by a separate audible swing, even
    # if the swing was resolved later in the same six-second interval.
    if not listeners or not look or look["at"] > swing["at"]:
        return None
    require(
        look["cue"]["at"] < swing["at"]
        and look["cue"]["key"] == "pick"
        and not look["result"],
        "not a new clue",
    )
    exit0 = next(
        z["at"]
        for z in log["contacts"]
        if z["noise"] == "leave" and z["point"] == audit.LANE[audit.BANK]
    )
    at = swing["at"] + 6
    if at > exit0:
        return None
    prev = next(t for t in reversed(log["contacts"]) if t["at"] == swing["at"])
    observer = listeners[0]
    require(
        swing["origin"] == audit.LANE[audit.LOCK + 1], "sound is not at the doorway"
    )
    return_to_door = next(
        when
        for when, i, op, *_ in log["mapLog"]
        if when > swing["at"] and i == audit.LOCK + 1 and op == "move"
    )
    minimum = next(v[1] for v in swing["senses"] if v[0] == observer)
    seen = next(v for v in prev["senses"] if v[0] == observer)
    # No intervening action by the guide is assumed. At most ONE additional
    # Search, by the first eligible listener, before the guide next moves.
    hearing = prev["key"] in ("step", "lift") and seen[3]
    sight = seen[2] and not prev["magic"]
    score = next(passive for who, _, _, passive in audit.OBSERVERS if who == observer)
    faces = sum(d20 + score - 10 >= prev["dc"] for d20 in range(1, 21))
    odds = Fraction(faces, 20)
    chance = odds if hearing else odds**2 if sight else Fraction(0)
    return {
        "at": swing["at"],
        "firstLook": look["at"],
        "listener": observer,
        "earliest": at,
        "sideDoorReturn": return_to_door,
        "listenerMinimumFeet": minimum,
        "distanceOnlyWithinMove": int(minimum <= 30),
        "distanceOnlyWithinDash": int(minimum <= 60),
        "actualInterception": None,
        "clear": exit0,
        "availableSeconds": exit0 - swing["at"],
        "hearing": int(hearing),
        "sight": int(sight),
        "source": prev["key"],
        "dc": prev["dc"],
        "passive": score,
        "conditionalSearch": chance,
    }
