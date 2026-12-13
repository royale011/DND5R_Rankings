"""1E objective shared by route adapters. A search or an approach is not an arrival."""

from dataclasses import dataclass
from fractions import Fraction as F
import json

from .field_profiles import require
from .live_pilot import ROOT, sha, encode
from .mountain_sources import RECORDS

REVISION = "1E-mountain-door-interior-v2"
BOOK = "5etools-src/data/adventure/adventure-tftyp-tfof.json"
# The named thresholds are concrete entries to the guard level. The third is
# the top of the Grand Stair; this does not assert a free path from 21 to 15.
INTERIOR = {("2", "3"), ("B", "7"), ("15", "10")}
TUNNEL = ("C", "21")
PINS = {
    "hills": ((5, 3, 4), "490bf64080947ca457c36b5dcdb37db954ace1b60cee5e07e069d78fbc0c9d05"),
    "2": ((7, 5), RECORDS["door"][2]),
    "3": ((7, 6), RECORDS["rift"][2]),
    "7": ((7, 10), "d58008f745ed5ed54ff77a7f8b492d31cbf18c64e96a65dfe13819f8d0a1d5c0"),
    "10": ((7, 13), "96a3999ff18312b9fdfc8f255e06621e7dda4e597d7079e517ade3e56a96dee6"),
    "15": ((8, 6), "7a5ecf28e7c654d3e7ab7cc3f3cad9fb98bb90b2ac5c84dde8dadc6acbd2171c"),
    "21": ((8, 13), "5bb98be165a8b7106e426538dd379dbb7a3760ac30590d00c54bb91aa9f04425"),
}


def verify_rooms():
    doc = json.loads((ROOT / BOOK).read_bytes())["adventureData"][0]["data"][1]
    pins = {}
    for room, (ids, expected) in PINS.items():
        node = doc
        pointer = "/adventureData/0/data/1"
        for i in ids:
            node = node["entries"][i]
            pointer += f"/entries/{i}"
        require(sha(encode(node)) == expected, "changed mountain area " + room)
        pins[room] = dict(pointer=pointer, page=node["page"], sha256=expected)
    return pins


@dataclass(frozen=True)
class Crossing:
    """A resolver-confirmed physical transfer, not a proposed path or a roll."""

    member: str
    origin: str
    destination: str
    at: int
    event: str


def entrance(members, crossings, *, closed=False):
    """Fold only authenticated threshold crossings from one ongoing journey.

    Verifying the path TO each threshold belongs to the source resolver. E.g.
    the C-to-21 transfer alone can never manufacture a 15-to-10 crossing.
    """
    require(
        len(members) == len(set(members)) == 4 and all(type(m) is str and m for m in members),
        "need the four original members",
    )
    require(type(closed) is bool, "missing outcome horizon")
    at = -1
    entered = {}
    seen = set()
    for e in crossings:
        require(
            isinstance(e, Crossing)
            and e.member in members
            and type(e.at) is int
            and e.at >= at
            and type(e.event) is str
            and e.event
            and (e.event, e.member) not in seen,
            "bad or repeated crossing",
        )
        at = e.at
        seen.add((e.event, e.member))
        edge = e.origin, e.destination
        require(edge in INTERIOR or edge == TUNNEL, "no verified boundary for this route")
        if edge in INTERIOR:
            entered.setdefault(e.member, e)
    done = len(entered) == len(members)
    return dict(
        entrance=True if done else False if closed else None,
        earliest=max(e.at for e in entered.values()) if done else None,
        events={k: e.event for k, e in entered.items()},
    )


def front(row):
    # Only called after the existing native audit, roster, carry and transfer
    # checks. A point at x=90 is across the zone line but still in the doorway.
    from .mission_outcomes import PARTY, check_load

    crossed = []
    seen = set()
    for who, event, at, x, mover, step in row["inside"]:
        require(
            92.5 <= x <= 100 and who not in seen and event.startswith("e") and event[1:].isdigit(),
            "body not clear of doorway or repeated entry",
        )
        seen.add(who)
        index = int(event[1:]) - 1
        done = [e for e in row["history"] if e["index"] < index]
        transfers = [m for m in row["moves"] if who in m["ids"] and m["index"] < index]
        require(transfers and transfers[-1]["to"] == "fort", "not inside the gate")
        transfer = transfers[-1]
        require(
            transfer["at"] <= at
            and not transfer["vital"][who]["dead"]
            and any(
                h["id"] == who
                and h["action"] == "passed-door"
                and h["step"] == transfer["step"]
                and h["at"] == transfer["at"]
                and transfer["index"] < h["index"] < index
                for h in done
            ),
            "no matching inward passage",
        )
        require(
            any(
                e == event
                and t == at
                and src == step
                and actor == mover
                and dest == x
                and distance > 0
                and 0 < cost <= budget + 1e-8
                and (who == actor or who in passengers)
                for e, t, src, actor, dest, distance, cost, budget, passengers in row["placements"]
            ),
            "unwitnessed physical position",
        )
        if mover != who:
            check_load(done, dict(index=index, mover=mover, at=at), who)
            require(
                any(
                    h["action"] == "movement"
                    and h["id"] == mover
                    and h["index"] == index
                    and who in h["passengers"]
                    and h["step"] == step
                    and h["at"] == at
                    and h["to"] == x
                    and h["feet"] > 0
                    and h["cost"] <= h["budget"] + 1e-8
                    for h in row["history"]
                ),
                "unverified passenger",
            )
        crossed.append(Crossing(who, "2", "3", at, event))
    result = entrance(PARTY, crossed)
    for move in row["moves"]:
        if move["to"] == "outside" and any(
            h["action"] == "withdrew" and h["step"] == move["step"] for h in row["history"]
        ):
            require(
                result["entrance"] and all(int(v[1:]) - 1 < move["index"] for v in result["events"].values()),
                "cannot credit withdrawal before entry",
            )
    return result


def descent(check, *, anchored):
    """A single conditional attempt, before any save, damage or rescue."""
    from .field_challenges import probability

    require(type(anchored) is bool, "explicit anchorage required")
    dc = 5 if anchored else 15
    made = probability(check, dc)
    save_needed = 1 - probability(check, dc - 4)
    short = 1 - made - save_needed
    require(min(made, short, save_needed) >= 0, "overlapping climb outcomes")
    return made, short, save_needed


def direct_check(bonus, save, *, anchored):
    """Independent face enumeration for the four ordinary level-3 seats."""
    dc = 5 if anchored else 15
    total = fall = 0
    for face in range(1, 21):
        for reaction in range(1, 21):
            total += int(face + bonus >= dc)
            fall += int(face + bonus <= dc - 5 and reaction + save < 10)
    return F(total, 400), F(fall, 400)
