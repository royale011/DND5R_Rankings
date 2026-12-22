"""Second implementation of room continuity, arrival clock and H4 geometry."""

from itertools import pairwise

from . import grid_policy as grid
from . import picket_audit as base
from . import responder_verify as v
from .chain_catalog import require
from .cordon_grants import roll

SPAWN = {"pool-b": (22, 4), "pool-a": (24, 7), "courier": (23, 6)}
WEST = {(j, 5) for j in range(1, 8)} | {(8, 6), (9, 6), (10, 6), (11, 6), (11, 7)}
STREAM = {(i, j) for i in (11, 12) for j in range(8, 11)}
EAST = {
    (22, 4),
    (21, 4),
    (20, 4),
    (19, 4),
    (24, 7),
    (23, 7),
    (22, 7),
    (23, 6),
    (22, 6),
    (21, 6),
    (20, 6),
    (19, 5),
    (19, 3),
    (18, 3),
    (17, 3),
    (16, 3),
    (15, 3),
    (14, 4),
    (13, 5),
    (12, 6),
    (12, 7),
}
HIGH = {(24, 15), (23, 15), (22, 14), (21, 14), (20, 13), (19, 12), (19, 11), (17, 11)}
LANES = {"h6": WEST | STREAM, "h7": EAST | STREAM, "h8": HIGH, "patrol": EAST | STREAM}


def distance(mode, a, b):
    x, y = sorted((abs(a[0] - b[0]), abs(a[1] - b[1])))
    return 5 * (y + (x // 2 if mode == "alternating" else 0))


def extended(a, b):
    if a in STREAM or b in STREAM:
        return (a in STREAM and b in STREAM) or (
            (a if a in STREAM else b)[1] == 10 and (b if a in STREAM else a) in {(10, 11), (11, 11), (12, 11)}
        )
    return base.allowed(a, b)


def visible(a, b, lit):
    if a not in STREAM and b not in STREAM:
        return base.visible(a, b, lit)
    return lit and (
        a in STREAM and b in STREAM or (b if a in STREAM else a) in ((10, 11), (11, 11), (12, 11))
    )


def audit_arrival(x):
    u = v.wave(x)
    if not u["join"]:
        return
    o = v.op(x)
    early = [t for t in u["arrivals"] if not t.get("late")]
    step = u["join"]
    require(step["roster"] and len({tuple(t["point"]) for t in early}) == len(early), "occupied marker")
    for m in u["movement"]:
        if not m.get("reason") and m["spent"] > 30:
            require(m["dash"], "unpaid march")
    roster = {r[0]: r[1] for r in step["roster"]}
    for t in early:
        require(
            roster[t["id"]] == "threshold"
            and any(
                m["condition"] == "arrived" and m["id"] == t["id"] and m["at"] <= step["at"]
                for m in u["movement"]
                if not m.get("reason")
            ),
            "premature arrival",
        )
    first = {r["id"]: r["at"] for r in u["seen"]}
    for e in o["log"]:
        if e["type"] == "attack" and e["id"] in v.SOURCE:
            require(
                e["id"] in first and first[e["id"]] <= e["at"] and e["at"] >= step["at"],
                "attack without sight",
            )
    # Only the second turn can fill vacant places. No own turn can be
    # counted twice, including a slot shared with an earlier initiative.
    alarm = o["pack"]["alarm"]
    ordinal = u["clock"][0][1]
    first_turn = alarm["rd"] + int(ordinal <= alarm["order"])
    for r in u["movement"]:
        require(r["rd"] >= first_turn, "before alarm")
        if r["id"] in v.PATROL:
            require(x["q"]["replacement"] == "fill" and r["rd"] == first_turn + 1, "extra patrol turn")
    for t in u["arrivals"]:
        last = next(m for m in u["movement"] if m["id"] == t["id"] and m.get("condition") == "arrived")
        require(bool(t.get("late")) == (last["rd"] > first_turn + 1), "timing at contact")
    if u.get("reporter"):
        q = u["reporter"]
        require(q["id"] in first and first[q["id"]] <= q["at"], "reporter did not see")
    require(
        all(e["edge"] in (-1, 0, 1) for e in o["log"] if e["type"] in ("attack", "counter", "bite")),
        "undefined advantage",
    )
    for e in o["log"]:
        if e["type"] == "counter" and e["target"] in v.SOURCE:
            require(
                e["target"] in {a["id"] for a in u["arrivals"]} and e["at"] >= step["at"],
                "unobserved assailant",
            )


def geography(mode, key, x):
    if x is None:
        return
    test = grid.consistent
    w = v.wave(x)
    step = w["join"]
    test(x["q"]["grid"] == mode, "mixed rulers")
    for m in w["movement"]:
        v.route(mode, m)
        if m.get("reason"):
            continue
        cells = LANES[v.SOURCE[m["id"]]]
        test(tuple(m["start"]) in cells and all(tuple(e["to"]) in cells for e in m["path"]), "wrong passage")
    courier = w.get("reporter") or {}
    if courier.get("delivered"):
        path = [tuple(y) for y in courier["path"]]
        paid = 0
        phase = 0
        left = 60
        for a, b in pairwise(path):
            test(
                a in EAST | STREAM and b in EAST | STREAM and distance(mode, a, b) == 5,
                "wrong return corridor",
            )
            diag = a[0] != b[0] and a[1] != b[1]
            cost = 5 + 5 * int(mode == "alternating" and diag and phase % 2 == 1)
            if cost > left:
                left = 60
                phase = 0
                cost = 5
            phase += diag
            left -= cost
            paid += cost
        test(
            paid == courier["distance"] and path[0] == tuple(courier["point"]) and path[-1] == (20, 4),
            "wrong runner budget",
        )
    if step:
        after_join(mode, x)
    area = x.get("west")
    if area:
        for e in area["log"]:
            if e["kind"] == "relay":
                test(
                    e["paid"] == (25 if mode == "square" else 30)
                    and e["path"][0] == [14, 4, 4]
                    and e["path"][-1] == [19, 7, 4],
                    "bridge distance",
                )
            if e["kind"] == "aid":
                test(e["range"] <= 5, "remote kit")
            if e["kind"] == "return":
                test(e["distance"] <= e["speed"], "instant flood return")


def after_join(mode, x):
    o = v.op(x)
    w = v.wave(x)
    j = w["join"]
    test = grid.consistent
    positions = {
        t["id"]: tuple(t["point"]) for t in j["players"]["players"] + j["wolves"] + j["players"]["enemies"]
    }
    positions.update({t["id"]: tuple(t["point"]) for t in w["arrivals"]})

    def d(a, b):
        return distance(mode, positions[a], positions[b])

    for e in o["log"][j["logSize"] :]:
        t = e["type"]
        a = e.get("id")
        b = e.get("target")
        if t in ("move", "wolf-move"):
            p = positions[a]
            test(p == tuple(e["start"]), "teleport")
            phase = 0
            cost = 0
            for m in e["path"]:
                q = tuple(m["point"])
                test(distance(mode, p, q) == 5 and extended(p, q), "wall")
                diag = p[0] != q[0] and p[1] != q[1]
                phase += diag
                step = (
                    5
                    + 5 * int(phase % 2 == 0 and diag and mode == "alternating")
                    + 5 * int(q in ((11, 13), (11, 14)))
                )
                test(m["step"] == step, "wrong step")
                cost += step
                p = q
            test(cost == e["paid"] <= e["budget"] and p == tuple(e["end"]), "wrong budget")
            positions[a] = p
        elif t == "water":
            for r in e["people"]:
                test(
                    positions[r["id"]] == tuple(r["loc"])
                    and positions[r["id"]] in (STREAM | {(11, 11), (12, 11), (10, 11)}),
                    "off-channel surge",
                )
                if r.get("to"):
                    positions[r["id"]] = tuple(r["to"])
        elif t in ("counter", "bite", "attack"):
            test(
                visible(positions[a], positions[b], True) and 0 < d(a, b) == e.get("d", e.get("reach", 5)),
                "reach after response",
            )
            if t == "attack" and a in v.SOURCE:
                test(d(a, b) <= 60, "unconfirmed target")
        elif t in ("aid", "heal"):
            test(d(a, e["target"]) <= (5 if t == "aid" else 60), "aid range")
    for r in o["end"]["players"] + o["end"]["enemies"] + o["pack"]["end"]:
        test(positions[r["id"]] == tuple(r["point"]), "missing final position")
    for id, zone, _, point in w["end"]:
        if zone == "threshold":
            test(positions[id] == tuple(point), "missing sentry step")


def west_audit(x, base_row):
    if x["q"]["behavior"] == "join" or not v.wave(base_row).get("reporter", {}).get("to"):
        require(
            x["exit"] == base_row["exit"]
            and x["contact"] == base_row["contact"]
            and x["meeting"] == base_row["meeting"],
            "H4 changed H2",
        )
    else:
        prev = v.op(base_row)["log"]
        e = v.op(x)["log"]
        prior = [
            q for q in prev if q["at"] < v.wave(base_row)["reporter"]["delivered"] and q["type"] != "stop"
        ]
        require(e[: len(prior)] == prior, "foreknowledge of report")
    area = x.get("west")
    if not area:
        return
    require(
        area["crew"] == [name for name in area["crew"] if name in v.SOURCE]
        and len(area["crew"]) == len(set(area["crew"])),
        "unknown resident",
    )
    seed = x["q"]["seed"]

    def die(n, *tags):
        return roll(seed, n, "west", *tags)

    support = False
    passed = set()
    for e in area["log"]:
        k = e["kind"]
        rd = e["round"]
        if k == "cross":
            require(e["id"] not in passed and e["position"] == len(passed) + 1, "duplicate crossing")
            passed.add(e["id"])
        if k in ("held", "cross") and e["test"]:
            t = e["test"]
            require(
                t["face"] == die(20, "balance", e["id"]) and ("harm" in t) == (t["face"] + t["mod"] < 10),
                "balance",
            )
            if "harm" in t:
                require(t["harm"] == sum(die(6, "rock", e["id"], i) for i in range(2)), "rubble")
        if k == "bite":
            require(e["faces"] == [die(20, "bite", rd, e["id"], j) for j in range(2)], "snake initiative")
        if k == "aid":
            require(e["passed"] == (e["kit"] or e["roll"] + e["mod"] >= 10), "medicine")
        if k == "relay":
            require(e["to"] in area["crew"] and e["round"] == area["receipt"]["round"], "signal")
        if k == "loosen":
            require(
                area["receipt"] and rd == area["receipt"]["round"] + 1 and e["id"] == area["receipt"]["to"],
                "supports",
            )
            support = True
        if k == "flood":
            require(
                support
                and rd == area["receipt"]["round"] + 2
                and all(t["id"] not in passed for t in e["group"]),
                "unpaid surge",
            )
    require(set(area["passed"]) == passed, "passed records")


def verify_aid(x, y):
    u = x["west"]
    v1 = y["west"]
    require(
        x["q"] == y["q"]
        and x["contact"] == y["contact"]
        and x["meeting"] == y["meeting"]
        and u["at"] == v1["at"],
        "earlier changes",
    )
    if a := next((i + 1 for i, t in enumerate(v1["log"]) if t["kind"] == "aid"), None):
        require(u["log"][: a - 1] == v1["log"][: a - 1], "changed before care")
    else:
        require(x == y, "unobserved treatment")
