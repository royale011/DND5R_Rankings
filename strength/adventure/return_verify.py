"""Audit action costs without borrowing the controller's grid or dice calculations."""

from itertools import pairwise
from math import ceil

from . import branch_verify as old
from . import duty_later as again
from . import grid_policy as grid
from .chain_catalog import require
from .cordon_grants import roll

day = old.day
v = old.guards
test = grid.consistent
PEOPLE = day.PEOPLE
PATH = {(6, 5), (7, 5), (8, 6), (9, 6), (10, 6), (11, 6), (12, 7), (10, 12)}
PATH.update((11, n) for n in range(7, 12))
PATH.update((i, j) for i in (8, 9) for j in (12, 13))


def point(v):
    return tuple(v[:2])


def near(a, b):
    return max(abs(i - j) for i, j in zip(a[:2], b[:2], strict=True)) == 1


def distance(mode, path, rank=0):
    require(mode in grid.MODES and type(rank) is int and 0 <= rank <= 3, "bad line")
    test(path and all(point(p) in PATH for p in path), "off the ledge")
    diagonals = 0
    paid = rank * 5
    for a, b in pairwise(path):
        test(near(a, b), "skipped stone")
        diagonals += int(a[0] != b[0] and a[1] != b[1])
        paid += 5 + 5 * int(point(b) in ((8, 6), (10, 6)))
    return paid + (5 * (diagonals // 2) if mode == "alternating" else 0)


def fall(q, e):
    cells = {
        "single": {(9, 6)},
        "slope": {(9, 6), (10, 6)},
        "mouth": {(9, 6), (10, 6), (11, 6)},
    }
    require(q["edgeRule"] == e["shape"] and not e["snake"], "unbound rock")
    people = [
        who
        for who, p in zip(PEOPLE, e["before"], strict=True)
        if who not in e["passed"] and point(p) in cells[e["shape"]]
    ]
    test(
        people == [a["id"] for a in e["people"]] and e["id"] in people,
        "wrong footprint",
    )
    faces = [roll(q["seed"], 6, "west", "rock", e["id"], j) for j in (0, 1)]
    require(e["rolled"] == faces and sum(faces) == e["harm"], "shared roll")
    for t in e["people"]:
        require(
            t["roll"] == roll(q["seed"], 20, "west", "rubble-save", t["id"])
            and t["save"] == t["roll"] + t["mod"]
            and t["damage"] == sum(faces) // (1 if t["save"] < 10 else 2),
            "individual save",
        )


def carry(mode, m):
    crew = {a["id"]: a for a in m["members"]}
    patients = {i for i, a in crew.items() if a["stable"]}
    require(
        set(crew) == set(m["crew"]) & set(PEOPLE)
        and len(patients) == len(m["pairs"]) == len(m["grips"])
        and {a["patient"] for a in m["pairs"]} == patients,
        "absent patient",
    )
    require(
        m["leave"] == (len(crew) + len(m.get("staying", [])) < 4), "lost party member"
    )
    now = m["at"]
    for n, (a, g) in enumerate(zip(m["pairs"], m["grips"], strict=True)):
        by = a["by"]
        b = crew[by]
        require(
            b["up"] and b["hand"] and all(g[k] == v for k, v in a.items()),
            "unavailable rescuer",
        )
        test(
            point(a["path"][-1]) == point(a["end"])
            and near(a["end"], a["to"])
            and point(a["from"])
            == point(a["path"][0])
            == (point(b["point"]) if not n or not m.get("legs") else (10, 12))
            and point(crew[a["patient"]]["point"]) == point(a["to"])
            and distance(mode, a["path"], a["rank"]) == a["paid"],
            "grip range",
        )
        rise = 0 if n and m.get("legs") else b["rise"]
        require(
            a["reach"] == ceil((a["paid"] + rise) / b["pace"]) * 6
            and g["fromTime"] >= now
            and g["at"] == g["fromTime"] + a["reach"] + 6,
            "free carry",
        )
        now = g["at"]
        for e in m["equipment"]:
            if e["patient"] != a["patient"]:
                continue
            require(
                e["by"] == by
                and e["at"] >= now + 6
                and e["ready"] >= m["awake"] + 6
                and e["ready"] < m["rejoined"]
                and e["to"] == a["to"]
                and e["end"] == a["end"],
                "free equipment",
            )
            now = e["at"]
        if m.get("legs"):
            leg = m["legs"][n]
            test(
                leg["feet"] == distance(mode, leg["path"]) + 120
                and leg["by"] == by
                and leg["patient"] == a["patient"]
                and point(leg["path"][-1]) == (10, 12)
                and leg["seconds"] == 6 * ceil(2 * leg["feet"] / b["pace"]),
                "shuttle",
            )
            require(leg["arrival"] >= now + leg["seconds"], "unpaid shuttle")
            now = leg["arrival"]
            if n < len(patients) - 1:
                require(
                    leg["back"] == ceil(120 / b["pace"]) * 6
                    and leg["again"] >= now + leg["back"],
                    "no return",
                )
                now = leg["again"]
    if not m.get("legs"):
        require(len({a["by"] for a in m["pairs"]}) == len(m["pairs"]), "two passengers")
        for leg in m["costs"]:
            b = crew[leg["id"]]
            test(
                distance(mode, leg["path"], leg["rank"]) + 120 == leg["feet"]
                and point(leg["path"][-1]) == (10, 12),
                "cover route",
            )
            required = leg["feet"] * 2 if leg["hauling"] else leg["feet"] + b["rise"]
            require(
                6 * ceil(required / b["pace"]) == leg["seconds"], "undercharged travel"
            )
        require(
            sum(v["seconds"] for v in m["costs"]) == m["travel"], "parallel passage"
        )
        now += m["travel"]
    require(
        now <= m["clearAt"] <= m["awake"] <= m["clearAt"] + 4 * day.H + 60
        and m["rejoined"] >= m["awake"] + m["backCost"]
        and m["backCost"] == ceil(120 / min(v["pace"] for v in crew.values())) * 6 + 3,
        "waking up",
    )
    for i, (before, after) in enumerate(zip(m["before"], m["after"], strict=True)):
        require(
            before[1:4] == after[1:4]
            and (after[1] or after[0] > 0)
            and (
                PEOPLE[i] not in patients
                or before[0] == 0
                and before[4]
                and after[0] == 1
            ),
            "replenished at cover",
        )


def west(mode, x):
    if not x["west"]:
        return
    q = x["q"]
    visits = x["westHistory"] + [x["west"]]
    require(
        len(visits) <= 3 and x["firstWest"] == (visits[0] if len(visits) > 1 else None),
        "lost approach",
    )
    prefix = ()
    used = set()
    for j, zone in enumerate(visits, 1):
        require(zone["visit"] == j, "wrong attempt")
        if j > 1:
            prev = visits[j - 2]
            require(
                not prev["done"]
                and zone["at"] > prev["at"]
                and zone["earlier"] == bool(prev["earlier"] or prev.get("surge"))
                and not zone["snake"]
                and zone.get("returnOrder")
                and (not prev["debris"] or zone["debris"]),
                "reset obstacle",
            )
            prefix = ("revisit", j)
        old.west(dict(x, west=zone, firstWest=None), "day", 0)
        out = {}
        for e in zone["log"]:
            t = e["kind"]
            if t == "collapse":
                require(not used, "repeated collapse")
                used.add(t)
                fall(q, e)
            if t == "aid" and not e["kit"]:
                require(
                    e["roll"]
                    == roll(
                        q["seed"],
                        20,
                        "west",
                        *prefix,
                        "medicine",
                        e["round"],
                        e["id"],
                        e["target"],
                    ),
                    "reused check",
                )
            if t == "east-approach":
                test(
                    distance(mode, e["path"]) == e["paid"] <= e["speed"]
                    and point(e["to"]) == (10, 6)
                    and point(e["path"][0]) == point(e["from"])
                    and point(e["path"][-1]) == (10, 6),
                    "east approach",
                )
            if t == "assist-approach":
                test(
                    distance(mode, e["path"], e["rank"]) == e["paid"] <= e["speed"]
                    and e["start"][e["rank"]] == e["id"]
                    and point(e["end"]) == (8, 6)
                    and not out,
                    "west approach",
                )
                out[e["id"]] = e
            if t == "assist-return":
                previous = out.pop(e["id"])
                test(
                    distance(mode, e["back"], e["rank"])
                    == e["paid"]
                    <= previous["speed"]
                    and (
                        e["round"] > previous["round"]
                        or previous["paid"] + e["paid"] <= 2 * previous["speed"]
                    ),
                    "west return",
                )
        require(bool(out) == bool(zone.get("edgeHolder")), "stranded helper")
    for m in x["crossingCare"]:
        carry(mode, m)


def exterior(x):
    if not x.get("first"):
        return x
    return dict(x, **x["first"], h6=None, west=None, delivered=False)


def meeting(x):
    # survivorsOnly is appended when returning *from* the cave. Check
    # it against actual death, never as information available at muster.
    m = x.get("meeting")
    if not m:
        return m
    if "survivorsOnly" in m:
        require(
            m["survivorsOnly"] and x["crew"][PEOPLE.index(m["member"])][2],
            "false casualty",
        )
    return {k: v for k, v in m.items() if k != "survivorsOnly"}


def retreat_positions(z):
    # The older pursuit checker starts with only the three resident guards.
    # Reconstruct investigation reinforcements separately from paid arrivals.
    op = v.op(z)
    w = v.wave(z)
    e = op["breakAway"]
    if not w["arrivals"]:
        return z
    before = e["checkpoint"]
    pos = {a["id"]: a["point"] for a in w["arrivals"]}
    for t in op["log"][w["join"]["logSize"] : e["logSize"]]:
        a = t.get("id")
        if t["type"] == "move" and a in pos:
            pos[a] = t["end"]
        if t["type"] == "redirect":
            if a in pos:
                pos[a] = t["to"]
            if t["other"] in pos:
                pos[t["other"]] = t["from"]
    found = {t["id"] for t in before["enemies"]}
    additions = [{"id": a, "point": at} for a, at in pos.items() if a not in found]
    new = dict(before, enemies=before["enemies"] + additions)
    update = dict(op, breakAway=dict(e, checkpoint=new))
    return dict(z, contact=dict(z["contact"], operation=update))


def verify_return(prev, x):
    m = x["meeting"]
    a = x["recall"]
    roster = a["roster"]
    if next(t for t in roster if t["id"] == "watch-chief")["hp"]:
        again.verify_trip(prev, x)
    else:
        require(
            a["by"] is None
            and not a["actions"]
            and not a.get("told")
            and a["assembled"] == a["at"] + 120,
            "orders after death",
        )
        require(
            [(t["id"], t["from"], t["hp"]) for t in roster]
            == [(t["id"], t["point"], t["hp"]) for t in v.op(prev)["end"]["enemies"]],
            "revival",
        )
    party = x["contact"]["party"]
    require(
        x["look"]["crew"] == list(PEOPLE)
        and len(party) == 4
        and all(
            t["faces"][0]
            == roll(x["q"]["seed"], 20, "post-return", "initiative", t["id"], 0)
            for t in party
        ),
        "second initiative",
    )
    legs = [l for l in x["legs"] if l["at"] > m["at"]][:2]
    require(
        [(t["to"], t["seconds"]) for t in legs]
        == [("trail-break", 3600), ("threshold", 2400)]
        and all(
            set(PEOPLE) <= set(t["roster"])
            and not any(i.startswith("road-goblin") for i in t["roster"])
            for t in legs
        ),
        "second trip",
    )
    require(
        not v.wave(prev)["asked"] and "d4" not in x["q"], "unregistered nested trigger"
    )
    if v.wave(x)["asked"]:
        w = v.wave(x)
        die = roll(x["q"]["seed"], 4, "post-return", "H3", "investigators")
        require(
            w["asked"] == x["q"].get("face", die) and w.get("rolled", die) == die,
            "second die",
        )


def field(mode, floor, x):
    if not x:
        return
    z = exterior(x)
    if z.get("contact") and v.op(z).get("breakAway"):
        again.proof.outside(mode, None, retreat_positions(z))
        if x.get("first"):
            for t in x["recall"]["roster"]:
                if not t["hp"]:
                    continue
                path = t["path"]
                test(
                    path["start"] == t["from"]
                    and path["end"] == t["to"]
                    and again.proof.steps(mode, path) <= 600,
                    "repost",
                )
            old.check_map(mode, floor, x)
    else:
        old.check_map(mode, floor, x)
    if "westHistory" in x:
        west(mode, x)


def checkout(x, prior):
    loss = x["loss"]
    require(
        x["q"] == prior["q"]
        and loss["hit"] == prior["cut"]
        and x["crew"] == prior["crew"]
        and len(loss["falls"]) == 4
        and all(0 <= t <= loss["hit"] for t in loss["falls"])
        and loss["robbers"]
        and loss["removed"] == loss["hit"] + 1
        and max(loss["falls"]) + day.H
        <= loss["ready"]
        < max(loss["falls"]) + day.H + 6,
        "robbery",
    )
    load = {a["id"] for a in loss["sealed"]}
    require(
        len(load) == len(loss["sealed"])
        and ("spellbook" in load) == ("ref-dagger" not in load),
        "party inventory",
    )
    leg = x["legs"][-1]
    require(
        leg["from"] == "junction"
        and leg["to"] == "village"
        and leg["at"] == loss["arrival"] >= loss["ready"] + 4 * day.H
        and leg["driver"] is None
        and not set(leg["roster"]) & {"supply-wagon", "ox-a", "ox-b"}
        and day.status(x) == "VVVV"
        and not x["cargo"]
        and not x["delivered"]
        and not x["rest"]
        and not x["receipts"],
        "free replacement",
    )


def audit(x, prior):
    q = x["q"]
    require(
        x["road"] == prior["road"]
        and x["obstacles"] == prior["obstacles"]
        and x["roadFacts"] == prior["roadFacts"]
        and x["start"] == prior["start"],
        "rewritten opening",
    )
    if not x.get("first"):
        old.tail(x, "day", 0)
    else:
        prev = exterior(x)
        verify_return(prev, x)
        old.physical.clock(x)
        old.physical.clock(prev)
        require(
            meeting(x) == meeting(prev)
            and x["cut"]
            == day.mark(x, "last")["at"]
            <= day.END
            == day.mark(x, "horizon")["at"]
            and all(y["spent"] <= 8 * day.H for y in x["legs"])
            and all(a["at"] <= b["at"] for a, b in pairwise(x["marks"])),
            "second clock",
        )
        require(
            x["objectives"] == prior["objectives"]
            or all(
                a[:2] == b[:2]
                for a, b in zip(x["objectives"], prior["objectives"], strict=True)
            ),
            "new weights",
        )
        require(
            x["cargo"] == prior["cargo"]
            and len([e for e in x["receipts"] if e["id"] == "hand-over"]) == 1
            and x["delivered"]
            == (x["guide"]["at"] == "village" and not x["guide"]["dead"]),
            "second receipt",
        )
        if x["west"]:
            require(x["meeting"]["at"] + 6000 <= x["west"]["at"], "tunnel")
    if x.get("loss"):
        checkout(x, prior)
    if prior["west"]:
        require(
            x["contact"] == prior["contact"]
            and x["exit"] == prior["exit"]
            and meeting(x) == meeting(prior)
            and (x.get("firstWest") or x["west"])["at"]
            == (prior.get("firstWest") or prior["west"])["at"],
            "early change",
        )
    if x.get("rendezvous"):
        m = x["rendezvous"]
        require(
            m["member"] == q["driver"]
            and m["leave"] == m["from"] + 8 * day.H
            and m["reached"] == m["leave"] + 4 * day.H == day.mark(x, "alone")["at"]
            and x["cargo"] <= m["from"]
            and not x.get("meeting"),
            "courier",
        )
    if prior.get("exit") and prior["exit"]["stop"] == "back":
        z = exterior(x)
        op = v.op(z)
        before = v.op(prior)
        e = op["breakAway"]
        require(
            before["end"] == e["checkpoint"]
            and before["log"][:-1] == op["log"][: e["logSize"]]
            and before["stopAt"] == e["at"]
            and prior["look"] == z["look"]
            and prior["contact"]["party"] == z["contact"]["party"],
            "premature retreat",
        )
        if x["meeting"]:
            leg = next(
                g
                for g in x["legs"]
                if g["from"] == "threshold" and g["to"] == "junction"
            )
            require(
                {g["id"] for g in e["covered"]} == set(leg["roster"]) & set(PEOPLE)
                and leg["at"] <= x["rest"][0][1]
                and leg["seconds"] >= ceil((26400 - 30) / 4.4)
                and x["meeting"]["at"] == 24 * day.H,
                "rendezvous",
            )
        if x.get("recall") and x["recall"]["by"]:
            require(
                any(
                    t["id"] == "watch-chief" and t["hp"] for t in x["recall"]["roster"]
                ),
                "fallen commander",
            )
