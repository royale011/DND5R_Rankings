"""Reconstruct the post geometry, available witness evidence, payments and actions."""

import json
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import pairwise, product

from . import bearing_defense as foes
from . import cavern_audit as flight
from . import cavern_return as handoff
from . import cavern_sound as sound
from . import dens_grid as board
from . import grid_policy as grid
from . import signal_audit as old
from . import treasury_lane
from .field_profiles import require
from .grasp_audit import dice
from .live_pilot import ROOT
from .validation import digest
from .wing_audit import spell

# Feet on the lower level. Entries are the centres of the bounding squares.
KITCHEN = ((47, 71, 49, 77), (50, 73, 54, 77))
M = 111


def blocked(a, b, walls=KITCHEN):
    for bounds in walls:
        constraints = []
        for axis in range(2):
            point = 2 * a[axis]
            turn = 2 * (b[axis] - a[axis])
            left = 10 * bounds[axis] - 5 - point
            right = 10 * bounds[axis + 2] + 5 - point
            if turn:
                constraints.append(
                    sorted([Fraction(left, turn), Fraction(right, turn)])
                )
            elif not left <= 0 <= right:
                break
        else:
            if max([0] + [r[0] for r in constraints]) <= min(
                [1] + [r[1] for r in constraints]
            ):
                return True
    return False


@lru_cache(maxsize=4096)
def corners(a, b):
    def points(p):
        for x, y in product((-5, 5), repeat=2):
            yield (p[0] + Fraction(x, 2), p[1] + Fraction(y, 2), 0)

    return max(
        sum(not blocked(start, end, (*KITCHEN, foes.MAP["hut"])) for end in points(b))
        for start in points(a)
    )


@lru_cache(maxsize=4096)
def visual(i, j, corner):
    if corner and min(i, j) >= 80 and max(i, j) < M:
        return (
            abs(i - j) <= 1 or corners(tuple(board.TRACK[i]), tuple(board.TRACK[j])) > 0
        )
    return sight(i, j)


@lru_cache(maxsize=2048)
def sight(i, j):
    a, b = board.TRACK[i], board.TRACK[j]
    return old.can_see(i, j) and not (
        80 <= min(i, j) and max(i, j) < M and blocked(a, b)
    )


def geography():
    s = json.loads(
        (ROOT / "5etools-src/data/adventure/adventure-drde-bts.json").read_bytes()
    )["adventureData"][0]["data"][1]["entries"][7]["entries"]
    image = s[0]["images"][0]
    (room,) = [r for r in image["mapRegions"] if r["area"] == "2cb"]
    xs = [x * 900 / image["width"] / 10.91 for x, y in room["points"]]
    ys = [y * 1166 / image["height"] / 10.92 for x, y in room["points"]]
    require(
        round(min(xs)) == 47
        and round(max(ys)) == 77
        and s[6]["entries"][4]["id"] == "2cb",
        "wrong room",
    )
    require(
        not treasury_lane.bad(
            [tuple(n // 5 for n in q[:2]) for q in board.TRACK[80 : M + 1]]
        ),
        "unsafe path",
    )
    for i, j in pairwise(board.TRACK[80 : M + 1]):
        grid.consistent(not blocked(i, j), "step into kitchen")
    for j in (88, 93):
        grid.consistent(not sight(110, j) and sight(106, j), "inconsistent corner")
    return {
        "room": digest(room),
        "book": digest(s[6]["entries"][4]),
        "map": board.MAP["sha256"],
        "footprint": KITCHEN,
    }


def prefix(r):
    first = r["first"]
    initial = {k: v for k, v in first["initial"].items() if k != "prior"}
    f = dict(r["route"])
    if not f["join"]:
        # Before the deep encounter, the former record had neither field.
        require(
            f.pop("contact", None) is None
            and f.pop("deep", {"call": None, "records": []})
            == {"call": None, "records": []},
            "premature alert",
        )
    return digest([{**first, "initial": initial}, r["released"], f])


def approach(m, job, r):
    # The alarm precedes the observations changed here. Check actual arrival
    # and any early expense separately. A public event cannot be a location.
    q = job[-1]["world"]
    f = r["route"]
    z = r["rescue"]
    require(
        q["seed"] == r["seed"]
        and not r["first"]["faults"]
        and f["lookout"]["alarm"]
        and not z["rankEligible"]
        and z["at"] < r["first"]["night"]
        and z["status"] not in ("bounded", "dusk"),
        "different scene",
    )
    if f["join"]:
        if not f.get("contact"):
            raise ValueError("missing rendezvous")
        sound.responder(m, job, r)
        flight.check_hits(m, job, r, flight.travel(m, r))
    old.initial_alarm(m, job, r)
    old.crossfire(m, job, r)
    corner = q["situation"]["rendezvous"] == "corner"
    for shot in [*r["escape"]["log"], *z["fire"]]:
        who = shot.get("who", shot["id"])
        if who.startswith("cave-"):
            role, n = who.split("/")
            start = tuple(foes.PROFILES[role][0][int(n)])
            end = tuple(board.TRACK[shot["i"]])
            if corner and "tick" in shot:
                lines = corners(start, end)
                cover = 0 if lines == 4 else 2 if lines >= 2 else 5
                grid.consistent(
                    lines > 0 and shot["cover"] == cover, "bad kitchen cover"
                )
                member = next(x for x in r["released"] if x["id"] == shot["id"])
                # The post-collapse volley is against untransformed rescuers
                # or a traveller who may have used another form on the way out.
                allowed = {10 + member["stats"][1]}
                if member["role"].startswith("Druid"):
                    allowed.add(18 if "/" in member["role"] else 11)
                require(shot["base"] - cover in allowed, "cover applied twice")
            else:
                grid.consistent(not blocked(start, end), "attack through B4")
    handoff.verify(m, job, r)


def path(m, src, to, carry=0):
    cost = 0
    while src != to:
        nxt = src + (1 if to > src else -1)
        ft, carry = board.price(m, board.TRACK[src], board.TRACK[nxt], carry)
        cost += ft
        src = nxt
    return cost, carry


def funding(m, e, crew, policy, slots, odd, paid, commands):
    def sight(i, j):
        return visual(i, j, policy == "corner")

    lines = e["path"]
    start = e["from"]
    end = e["target"]
    require(
        slots == e["available"]
        and e["max"] == e["pace"] + crew["speed"] * int(e["dash"])
        and e["pace"] + paid in (crew["speed"], crew["speed"] * 2)
        and 80 <= end < start < M
        and sight(start, end),
        "impossible plan",
    )
    when = e["at"]
    casted = any(v in ("signal-spell", "signal-conceal") for v in commands)
    words = (
        crew["role"] == "Bard"
        and "Healing Word" in crew["prepared"]
        and slots[0] > 0
        and not casted
    )
    require(
        e["voice"] == words
        and e["direct"]
        == (
            words
            and e["action"]
            and slots[3] > 0
            and "Dimension Door" in crew["prepared"]
        ),
        "unfunded rescue",
    )
    verdict = None
    for k, p in enumerate(lines):
        i = start - k
        require(i > end and not verdict and sight(start, i), "unearned path")
        effort, carry = path(m, start, i, odd)
        back, _ = path(m, i, M, carry)
        gap = board.span(m, board.TRACK[i], board.TRACK[end])
        grid.consistent(
            p
            == {
                "i": i,
                "gap": gap,
                "clear": sight(i, end),
                "effort": effort,
                "back": back,
            },
            "approach or retreat not paid",
        )
        if not p["clear"] or effort > e["max"]:
            continue
        touch = i == end + 1 and gap <= 5 and e["action"] and effort <= e["pace"]
        if touch and e["direct"]:
            verdict = "door"
        elif (
            words
            and gap > 30
            and gap <= 60
            and (policy != "reserve" or effort + back <= e["max"])
        ):
            verdict = "word"
        elif touch and not e["stable"]:
            verdict = "medicine"
        elif touch and e["stable"] and e["mode"] == "carry":
            verdict = "carry"
    require(
        bool(verdict)
        or len(lines) == start - end
        or not sight(start, start - len(lines)),
        "truncated effort",
    )
    require(
        e["goal"] == (lines[-1]["i"] if verdict else None)
        and (
            e["mode"] == verdict if verdict else e["mode"] in ("withdraw", "screened")
        ),
        "different decision",
    )
    return when


def verify(m, job, r):
    approach(m, job, r)
    z = r["rescue"]
    news = z["news"]
    situation = job[-1]["world"]["situation"]
    policy = situation["rendezvous"]

    def sight(i, j):
        return visual(i, j, policy == "corner")

    cfg = situation["signal"]
    s, helper = z["people"]
    S, R = s["id"], helper["id"]
    crew = next(x for x in r["released"] if x["id"] == R)
    require(
        S == "wizard"
        and R == cfg["responder"]
        and R == ("cleric" if job[3] == "mixed" else "warlock"),
        "borrowed rescuer",
    )
    slots = crew["slots"]
    prior = slots
    due = z["mail"]["order"]["limit"]
    for x in news["orders"]:
        known = news["observations"][: x["knowledge"]]
        first = min(
            [due]
            + [v["at"] + 6 for v in known if not v["public"] or cfg["style"] == "open"]
        )
        require(
            x["start"] == first <= x["at"]
            and all(v["at"] <= x["at"] for v in known)
            and all(v["at"] >= x["at"] for v in news["observations"][x["knowledge"] :]),
            "future alert",
        )
    moves = {}
    used = set()
    charges = iter(z["costs"])
    for t, who, token, op, ch, to, changes in z["moves"]:
        require(token not in moves and who in (R, S), "duplicate action")
        moves[token] = [t, who, op, ch, to, changes]
        if ch in ("main", "bonus"):
            require((t, who, ch) not in used, "action reuse")
            used.add((t, who, ch))
        if op in ("signal-spell", "signal-conceal"):
            rank = 2 if op == "signal-conceal" else 1 if to == S else 4
            require(
                who == R == "warlock"
                and t not in used
                and ch == ("bonus" if rank == 1 else "main"),
                "illegal payment",
            )
            used.add(t)
            after = spell(slots, rank)
            require(
                next(charges, None) == [t, token, True, slots, after],
                "unpaid extraction",
            )
            slots = after
    require(
        next(charges, None) is None and helper["slots"] == slots, "leftover payment"
    )
    paid = Counter()
    odd = Counter()
    turns = {}
    covered = False
    contact = None
    watched = None
    witness = None
    responder = board.COVE
    sequence = z["aid"]["bark"]
    events = []
    delayed = None
    for e in sequence:
        t = e["at"]
        op = e["op"]
        if op == "step":
            k = e["who"], t
            i = e["from"]
            j = e["to"]
            step, odd[k] = board.price(m, board.TRACK[i], board.TRACK[j], odd[k])
            paid[k] += step * (1 + int(e["drag"]))
            grid.consistent(
                abs(i - j) == 1
                and paid[k] == e["paid"] <= e["cap"]
                and e["odd"] == odd[k]
                and e["price"] == step * (1 + int(e["drag"])),
                "incorrect step",
            )
            require(
                [e["who"], board.ZONES[i], board.ZONES[j]] in moves[e["id"]][-1],
                "missing move",
            )
            if e["who"] == R:
                require(
                    i == responder
                    and (
                        j > i
                        or j >= (110 if policy == "wall" else 106)
                        or covered
                        or contact is not None
                    ),
                    "blind pursuit",
                )
                responder = j
        elif op in ("rise", "stand", "ashore"):
            paid[S if op == "stand" else R, t] += 10 if op == "ashore" else 15
        elif op == "turn":
            k = e["who"], t
            require(k not in turns and paid[k] == e["paid"] <= e["cap"], "wrong budget")
            if k[0] == R:
                require(
                    e["to"] == responder and any(x["at"] == t for x in news["orders"]),
                    "no order",
                )
            turns[k] = e
        elif op in ("sight", "moving", "find-dead", "clear-post"):
            grid.consistent(
                e["from"] == responder and sight(e["from"], e["found"]),
                "saw through B4",
            )
            if op == "sight":
                contact = e
            if op == "clear-post":
                require(e["found"] >= M and watched is not None, "no safe observation")
        elif op == "incoming":
            role, n = e["attacker"].split("/")
            grid.consistent(
                e["from"] == responder
                and sight(responder, e["target"])
                and (
                    corners(
                        tuple(foes.PROFILES[role][0][int(n)]),
                        tuple(board.TRACK[responder]),
                    )
                    > 0
                    if policy == "corner"
                    else not blocked(
                        foes.PROFILES[role][0][int(n)], board.TRACK[responder]
                    )
                ),
                "invisible danger",
            )
            require(
                any(
                    x["at"] == t
                    and x["i"] == e["target"]
                    and x.get("who", x["id"]) == e["attacker"]
                    for x in r["escape"]["log"] + [v for v in z["fire"] if v["id"] == S]
                ),
                "invented attack",
            )
            witness = t
        elif op == "look":
            cue = z["mail"]["cue"]
            signal = bool(
                cue
                and cue["at"] == t
                and any(
                    x["listener"] == R and x["content"] == "meet"
                    for x in cue["readings"]
                )
            )
            target = e["target"]
            require(
                e["from"] == responder
                and 106 <= responder < M
                and 80 <= target < M
                and sight(responder, target)
                and e["data"]
                == {
                    "moving": True,
                    "past": False,
                    "freshRequest": signal,
                    "exposed": True,
                    "observedAttack": witness == t,
                    "able": True,
                    "lastWatch": watched,
                    "now": t,
                }
                and (signal and watched is None or witness == t)
                and (watched is None or t > watched),
                "unearned observation",
            )
            watched = t
        elif op in ("plan", "assessment"):
            require(
                contact
                and e["target"] == contact["found"]
                and e["from"] == responder
                and sight(responder, e["target"]),
                "unknown casualty",
            )
            if op == "plan":
                if policy in ("covered", "corner"):
                    require(
                        e["retry"] == (delayed is not None), "fictitious second window"
                    )
                    if delayed:
                        require(
                            t >= delayed["time"] + 6
                            and responder == delayed["stop"]
                            and e["screened"] is None,
                            "unpaid follow-up",
                        )
                    if e["screened"]:
                        delayed = e["screened"]
                        stop = next(
                            q["i"]
                            for q in reversed(e["path"])
                            if q["effort"] <= e["pace"]
                        )
                        goal = next(
                            q["i"]
                            for q in e["path"]
                            if q["i"] <= stop and q["clear"] and 30 < q["gap"] <= 60
                        )
                        remaining, _ = path(m, stop, goal, 0)
                        require(
                            covered
                            and e["mode"] == "screened"
                            and not e["retry"]
                            and e["available"][0] > 0
                            and delayed
                            == {
                                "time": t,
                                "stop": stop,
                                "goal": goal,
                                "remaining": remaining,
                            }
                            and remaining <= 2 * crew["speed"],
                            "infeasible follow-up",
                        )
                    else:
                        require(e["mode"] != "screened", "unfunded waiting")
                bills = [
                    b[-1]
                    for b in z["costs"]
                    if b[0] < t or b[0] == t and b[1] in events
                ]
                funding(
                    m,
                    e,
                    crew,
                    policy,
                    bills[-1] if bills else prior,
                    odd[R, t],
                    paid[R, t],
                    [moves[q][2] for q in events if q in moves and moves[q][0] == t],
                )
            else:
                require(watched is not None and watched < t, "future intervention")
        elif op == "heal":
            grid.consistent(
                contact
                and responder == e["from"]
                and sight(responder, e["target"])
                and board.span(m, board.TRACK[responder], board.TRACK[e["target"]])
                <= 60,
                "no line for healing",
            )
            require(
                e["dice"] == [dice(r["seed"], "call/heal", k, 4) for k in (1, 2)]
                and e["mod"] == 5,
                "invalid heal",
            )
        elif op == "jump":
            require(
                e["from"] == responder
                and (
                    e["to"] == M
                    and e["passengers"] == [R]
                    or contact
                    and e["passengers"] == [R, S]
                    and z["mail"]["order"]["consent"]
                    and board.span(m, board.TRACK[responder], board.TRACK[e["start"]])
                    <= 5
                ),
                "unwilling transfer",
            )
            grid.consistent(
                board.span(m, board.TRACK[responder], board.TRACK[e["to"]]) <= 500,
                "out of range",
            )
            responder = e["to"]
        elif op == "veil":
            require(
                responder == M
                and any(x["protect"] and x["at"] == t for x in news["orders"]),
                "unexpected cloak",
            )
            covered = True
        elif op == "save":
            require(
                e["face"] == dice(r["seed"], f"call/save/{e['id']}/{e['tick']}", 1, 20),
                "wrong death save",
            )
        if e.get("id") in moves:
            events.append(e["id"])
    require(
        set(paid) <= turns.keys() and helper["site"] == board.ZONES[responder],
        "unpaid movement",
    )
    for person in z["people"]:
        found = next(v for v in r["final"] if v["id"] == person["id"])
        require(
            (person["hp"], person["slots"], person["site"])
            == (found["hp"], found["slots"], found["where"]),
            "restored party",
        )
