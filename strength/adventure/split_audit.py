"""Recover each local decision from observations, costs and physical movements."""

from collections import Counter

from . import contest_audit as raid
from . import contest_scores
from . import grid_audit as grid
from .field_profiles import require
from .grid_policy import consistent

GEMS = ("B6-gem", "B13-gem")
HOME = {"wizard": (380, 465, 0), "warlock": (375, 470, 0)}
PADS = {"wizard": (165, 85, 0), "warlock": (160, 90, 0)}
PILE = (150, 110, 0)
ROOM = "B13-entry"
CAVE = "cove"
LOOT = "B13-hoard"


def on_entry(jump, point):
    busy = False
    for name, p, ape in jump["occupants"]:
        dx, dy, dz = grid.diff(p, point)
        offsets = (-5, 0, 5) if name == raid.DRAGON else (-10, -5, 0) if ape else (0,)
        if dz == 0 and dx in offsets and dy in offsets:
            busy = True
    return busy


def classify(first):
    if not first:
        return "none"
    return ("wizard-" if first["caster"] == "wizard" else "bard-") + str(
        len(first["objects"])
    )


def cargo(row):
    rally = row["rally"]
    trips = rally["trips"]
    require(bool(trips) == rally["handled"], "interrupted trip missing")
    if not trips:
        return set()
    first = rally["first"]
    require(first and len(trips) in (1, 2), "owner missing")
    by = {x["by"] for x in trips}
    require(
        len(by) == len(trips)
        and Counter(i for t in trips for i in t["items"]) == Counter(GEMS),
        "unpaired owners",
    )
    for t in trips:
        who = t["by"]
        when = t["departure"]
        require(
            t["due"] == when + 7200
            and first["at"] + 6 <= when < raid.NIGHT
            and [who, when, t["due"], t["id"]] in row["road"],
            "unconfirmed journey",
        )
        require(
            any(
                d["at"] == when
                and d["due"] <= when
                and who in d["owners"]
                and who in d["ready"]
                and who in d["team"]
                and {v["id"] for v in d["objects"] if v["holder"] == who}
                == set(t["items"])
                for d in rally["decisions"]
            ),
            "out-of-date order",
        )
        for key in t["items"]:
            item = row["port"]["items"][GEMS.index(key)]
            require(
                item["by"] == who
                and item["departure"] == when
                and item["completed"] == t["due"]
                and item["mounted"] is not None
                and item["mounted"] >= t["due"],
                "missing delivery",
            )
    require(
        row["vane"] is True
        and all(reason.startswith("B13: ") for reason in row["gap"]),
        "unsafe override",
    )
    return by


def plan_check(row, request):
    r = row["rally"]
    first = r["first"]
    side = row["relief"]
    cfg = request["world"]["situation"]
    require(
        side["plan"] == cfg["rescue"] and side["delay"] == cfg["delay"],
        "changed instructions",
    )
    if first is None:
        require(
            not (r["arrivals"] or r["trips"] or side["mission"] or side["ledger"]),
            "phantom arrival",
        )
        return
    require(first == r["arrivals"][0] and len(row["travel"]) >= 3, "missing entry")
    t, lead, other, to, *_ = row["travel"][2]
    require(
        to == CAVE
        and [first["at"], first["caster"], first["passenger"]] == [t, lead, other]
        and set(first["team"]) == set(first["ready"]) == {lead, other},
        "incorrect returning party",
    )
    ability = first["ability"]
    bag = first["objects"]
    known = [
        {"id": g, "holder": other}
        for g, item in zip(GEMS, row["port"]["items"], strict=True)
        if any(
            v[1:] == [t, "cast:Dimension Door", CAVE, other] for v in item["custody"]
        )
    ]
    require(
        bag == known and all(x["holder"] == other for x in bag),
        "traveller saw distant items",
    )
    initial = next(x[4] for x in row["slots"] if x[0] == lead).copy()
    for when, id0, _, level, *_ in row["paid"]:
        if id0 == lead and when <= t and level:
            initial[level - 1] -= 1
    for when, id0, level in row["battle"]["shields"]:
        if id0 == lead and when <= t:
            initial[level - 1] -= 1
    require(
        initial == ability["slots"]
        and ability["hp"] > 0
        and ability["doors"]
        and not ability["maintaining"]
        and first["remaining"] == sum(initial[3:]),
        "invented live resource",
    )
    observed = side["ledger"]
    if side["plan"] in ("courier", "stay"):
        require(not observed and side["mission"] is None, "unexpected return plan")
        require(
            ability["hp"] == next(t[2] for t in row["slots"] if t[0] == lead),
            "escaped caster hit outside",
        )
        if side["plan"] == "stay":
            require(not r["trips"] and not r["decisions"], "unexpected courier")
    checks = [e for e in observed if e["key"] == "check"]
    require(len(checks) <= 1, "unbounded retry")
    if not checks:
        require(side["mission"] is None and not observed, "missing check-in")
        return
    check = checks[0]
    inputs = check["inputs"]
    require(
        check == observed[0]
        and check["id"] == lead
        and lead in check["seen"]["ready"]
        and check["at"] >= t + side["delay"]
        and inputs["elapsed"] == check["at"] - t
        and inputs["cargo"] == len(bag)
        and inputs["slots"] == first["remaining"]
        and set(inputs)
        == {
            "plan",
            "elapsed",
            "delay",
            "cargo",
            "credentials",
            "slots",
            "knownPile",
            "missing",
        }
        and inputs["plan"] == side["plan"]
        and inputs["delay"] == side["delay"],
        "unobserved state or early decision",
    )
    sent = {x["by"] for x in r["trips"] if x["departure"] <= check["at"]}
    seen = set(check["seen"]["team"])
    require(
        not sent & seen and inputs["missing"] == (len(sent | seen) < 4),
        "wrong rendezvous",
    )
    sight = row["reach"]["discovery"]
    require(
        inputs["knownPile"]
        == bool(
            sight
            and sight["actor"] == lead
            and sight["at"] < t
            and sight["finding"] == "loose"
        )
        and inputs["credentials"]
        and row["knowledge"]["source"] < t,
        "missing personal survey",
    )
    target = (
        "wait"
        if not inputs["missing"]
        else (
            "delivered-first"
            if side["plan"] == "fetch" and len(bag) == 2
            else (
                "no-return-reserve"
                if inputs["slots"] < (1 if side["plan"] == "risk" else 2)
                else (
                    "pile"
                    if side["plan"] == "fetch" and len(bag) == 1 and inputs["knownPile"]
                    else "pad"
                )
            )
        )
    )
    require(check["intent"] == target, "decision differs from declared policy")
    if target not in ("pad", "pile"):
        require(
            len(observed) == 1
            and side["mission"] == {"id": lead, "state": "stayed", "reason": target},
            "unexpected trip",
        )
    else:
        require(
            side["mission"]["decided"] == check["at"]
            and side["mission"]["id"] == lead
            and side["mission"]["to"] == (LOOT if target == "pile" else ROOM),
            "undisclosed destination",
        )


def field_proof(row):
    relief = row["relief"]
    mission = relief["mission"]
    jumps = []
    transferred = set()
    willing = None
    pile = None
    point = None
    actual = {event[3]: event for event in row["outside"]}
    require(len(actual) == len(row["outside"]), "duplicate action")

    def performed(turn, who, kind, *arguments):
        require(
            [turn + 1, who, kind, *arguments] in row["battle"]["combat"]["tape"],
            "missing action in room",
        )

    for entry in relief["ledger"]:
        key = entry["key"]
        if key == "check":
            continue
        id0 = entry.get("id", entry.get("action"))
        require(id0 in actual and mission is not None, "unauthorized follow-up")
        t, actor, move, _, changes = actual.pop(id0)
        require(
            t == entry["at"]
            and move
            == "split-" + {"heal": "word", "medicine": "stabilize"}.get(key, key)
            and actor == (entry["who"] if key == "accept" else mission["id"]),
            "different action",
        )
        round_no, offset = divmod(t - row["battle"]["started"]["at"], 6)
        require(not offset, "follow-up out of turn")

        if key == "jump":
            inward = not jumps
            require(
                t >= mission["decided"]
                and entry["rank"] >= 4
                and len(jumps) < 2
                and entry["ids"][0] == actor
                and entry["to"] == (mission["to"] if inward else CAVE),
                "forged crossing",
            )
            point = PADS[actor] if mission["to"] == ROOM else PILE
            if not inward:
                require(
                    not jumps[0]["obstructed"] and t >= jumps[0]["at"] + 6,
                    "impossible exit",
                )
            if len(entry["ids"]) > 1:
                require(
                    not inward and entry["ids"] == [actor, willing] and willing,
                    "missing consent",
                )
            if entry["obstructed"]:
                require(
                    inward
                    and not changes
                    and len(entry["rolls"]) == 4
                    and all(1 <= x <= 6 for x in entry["rolls"]),
                    "free retry",
                )
            else:
                require(
                    not entry["rolls"]
                    and all(
                        any(
                            c[0] == k
                            and c[1:3]
                            == (
                                [CAVE, entry["to"]] if inward else [mission["to"], CAVE]
                            )
                            for c in changes
                        )
                        for k in entry["ids"]
                    ),
                    "transfer not on ledger",
                )
                if inward and mission["to"] == LOOT:
                    pile = actor
            jumps.append(entry)
        elif key == "heal":
            performed(
                round_no, actor, "heal", entry["target"], entry["rolls"], 0, entry["hp"]
            )
            require(
                relief["plan"] in ("aid", "risk")
                and all(1 <= x <= 4 for x in entry["rolls"]),
                "invalid emergency treatment",
            )
            require(
                entry["hp"] == sum(entry["rolls"]) + 5
                and any(
                    x[-1] == id0
                    and x[2] == "Healing Word"
                    and x[3] * 2 == len(entry["rolls"])
                    for x in row["paid"]
                ),
                "unauthorized heal",
            )
        elif key == "medicine":
            performed(
                round_no,
                actor,
                "rescue-check",
                actor,
                entry["target"],
                entry["face"],
                entry["mod"],
            )
            require(relief["plan"] in ("aid", "risk"), "unexpected medicine")
            require(
                entry["stable"] == (entry["face"] + entry["mod"] >= 10)
                and 1 <= entry["face"] <= 20,
                "invalid medicine",
            )
        elif key == "accept":
            performed(round_no, actor, "volunteer", actor, mission["id"])
            require(willing is None and actor != mission["id"], "stale assent")
            willing = actor
        elif key == "transfer":
            performed(round_no, actor, "handover", actor, entry["from"], entry["item"])
            require(
                relief["plan"] == "fetch"
                and changes == [[entry["item"], ROOM, ROOM, entry["from"], actor]],
                "bad handoff",
            )
            transferred.add((t, entry["from"], actor, GEMS.index(entry["item"])))
        else:
            require(key == "detach", "unknown continuation")
    require(not actual, "unaccounted action")
    if jumps:
        state = (
            "blocked"
            if jumps[0]["obstructed"]
            else "back" if len(jumps) == 2 else "inside"
        )
        require(
            mission["state"] == state and jumps[0]["at"] == mission["decided"],
            "unmatched rescue state",
        )
        if state == "back":
            require(
                mission["passengers"] == jumps[1]["ids"]
                and mission["returned"] == jumps[1]["at"],
                "incorrect return",
            )
    couriers = cargo(row)
    return {
        "point": point,
        "pile": pile,
        "jumps": jumps,
        "handoffs": transferred,
        "delivered": bool(couriers),
        "couriers": couriers,
    }


def validate(row, request):
    raid.check_start(row, request)
    plan_check(row, request)
    evidence = field_proof(row)
    raid.check_payment(row, relief=evidence)
    raid.check_items(row, relief=evidence)
    return evidence


def inspect(mode, key, state, *, horizon=12, examinations=None):
    row, evidence = state
    for i, j in enumerate(evidence["jumps"]):
        pt = evidence["point"]
        home = HOME[j["ids"][0]]
        vector = grid.diff(pt, home) if i else grid.diff(home, pt)
        consistent(
            list(pt) == row["relief"]["mission"]["point"]
            and vector == j["offset"]
            and grid.span(vector, mode) == j["feet"] <= 500,
            "unsupported destination",
        )
        consistent(
            j["obstructed"] == on_entry(j, pt) and (not i or not j["occupants"]),
            "incorrect landing",
        )
        consistent(
            (j["distance"] is None if len(j["ids"]) == 1 else 0 <= j["distance"] <= 5),
            "incorrect passenger distance",
        )
    raid.check_trip(row, mode, relief=evidence)
    raid.check_fight(row, mode, relief=evidence, horizon=horizon, examinations=examinations)


def measure(row):
    # The battle can remain unresolved after the traveller completes the
    # task. This must not turn an unconfirmed leader outcome into a loss.
    b = row["battle"]
    return contest_scores.scores(
        len(row["victims"]),
        row["vane"],
        bool(b["combat"] and b["combat"]["slain"]),
        not row["gap"] and b["status"] != "pending",
    )
