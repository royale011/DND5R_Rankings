"""Independent checks on the order of events, costs and contact distances."""

from collections import defaultdict

from . import grid_policy as grid
from . import responder_physical as board
from . import responder_verify as v
from .chain_catalog import require
from .cordon_grants import roll

test = grid.consistent


def schedule(op):
    # Reserve units have their actual initiative ordinals. Fill the intervening
    # slots in order with the party, sentries and wolves, even at the same second.
    groups = defaultdict(list)
    for rd, k, actor, at in op["pack"]["turns"]:
        groups[rd].append((rd, actor, at))
    for rd, k, actor, at in op["relief"]["clock"]:
        require(k <= len(groups[rd]), "missing turn before reinforcement")
        groups[rd].insert(k, (rd, actor, at))
    seq = [r for key in sorted(groups) for r in groups[key]]
    return {j: z for j, z in enumerate(seq, 1)}


def bite(seed, w):
    a, b = w["before"], w["after"]

    def die(n, kind, i):
        return roll(
            seed,
            n,
            "post-entry",
            "H3",
            "snap",
            w["by"],
            w["round"],
            w["target"],
            kind,
            i,
        )

    require(
        w["faces"] == [die(20, "hit", j) for j in range(2)]
        and w["dice4"] == [die(4, "harm", j) for j in range(4)],
        "wrong attack dice",
    )
    face = max(w["faces"])
    hit = face == 20 or (face != 1 and face + 4 >= w["ac"])
    amount = 2 + sum(w["dice4"]) if hit else 0
    require(
        a["id"] == w["target"]
        and a["hp"] == 0
        and w["hit"] == hit
        and amount == w["amount"]
        and (w["ac"] == a["ac"] or a["id"] == "wizard" and w["ac"] == a["ac"] + 5),
        "wrong attack",
    )
    if a["dead"] or not hit:
        require(b == a, "body reused")
    else:
        require(
            b
            == dict(
                a,
                stable=False,
                bad=a["bad"] + 2,
                dead=a["bad"] >= 1 or amount >= a["max"],
            ),
            "critical hit at zero",
        )


def clock(x):
    op = v.op(x)
    turns = schedule(op)
    plan = x["q"]["custody"]
    attempted = set()
    paid = set()

    def position(r):
        require(turns.get(r["seq"]) == (r["round"], r["by"], r["at"]), "borrowed turn")

    for window in op["interruptions"]:
        position(window)
        require(
            all(not b["hp"] for b in window["body"]) and window["threats"],
            "premature collapse",
        )
        guards = {(r["by"], r["seq"]): r for r in window["guards"]}
        acted = {e["by"]: e["seq"] for e in window["turns"]}
        called = set()
        for r in window["guards"]:
            position(r)
            require(
                r["seq"] >= window["seq"]
                and r["immediate"] == (r["seq"] == window["seq"])
                and (not r["immediate"] or plan in ("signal", "call")),
                "out of turn",
            )
        for r in window["orders"]:
            position(r)
            g = guards[r["by"], r["seq"]]
            key = r["by"], r["wolf"]
            require(
                r["wolf"] in g["seen"]
                and key not in attempted
                and r["wolf"] not in called
                and r["seq"] < acted.get(r["wolf"], float("inf"))
                and r["start"] == g["start"],
                "late, unobserved or repeated order",
            )
            attempted.add(key)
            action = plan in ("attempt", "approach", "trust", "willing")
            count = {"attempt": 1, "approach": 1, "trust": 2}.get(plan, 0)
            faces = [
                roll(x["q"]["seed"], 20, "post-entry", "H3", "recall", *key, j)
                for j in range(count)
            ]
            require(
                faces == r["faces"]
                and (not faces or max(faces) - 1 >= 15) == r["ok"]
                and r["cost"] == int(action),
                "wrong handling",
            )
            if action:
                require(
                    r["seq"] not in paid and r["seq"] > window["seq"],
                    "duplicate action",
                )
                paid.add(r["seq"])
            if r["ok"]:
                called.add(r["wolf"])
        require(
            set(window["called"]) == called and list(acted) == window["spent"],
            "unearned success",
        )
        threats = {w["id"]: w for w in window["threats"]}
        if window.get("rise"):
            position(window["rise"])
        if plan != "quiet" and not window.get("rise") and op["stop"]:
            require(set(acted) == set(threats), "stopped the clock early")
        for t in window["turns"]:
            position(t)
            due = next(
                seq
                for seq, tr in turns.items()
                if seq > window["seq"] and tr[1] == t["by"]
            )
            require(
                due == t["seq"]
                and t["seq"] not in paid
                and t["called"] == (t["by"] in called)
                and (not t["called"]) == ("target" in t),
                "missed first opportunity",
            )
            if not t["called"]:
                require(
                    t["target"] in [i["id"] for i in threats[t["by"]]["near"]],
                    "ineligible victim",
                )
                paid.add(t["seq"])
                bite(x["q"]["seed"], t)


def steps(mode, step, previous, phase, slow=False):
    to = tuple(step["point"])
    test(
        board.distance(mode, previous, to) == 5 and board.extended(previous, to),
        "obstructed step",
    )
    phase += int(previous[0] != to[0] and previous[1] != to[1])
    cost = 5 + 5 * int(
        mode == "alternating"
        and phase % 2 == 0
        and previous[0] != to[0]
        and previous[1] != to[1]
    )
    cost += 5 * int(slow or to in ((11, 13), (11, 14)))
    test(step["step"] == cost, "movement budget")
    return to, phase, cost


def sight(mode, x):
    for window in v.op(x)["interruptions"]:
        positions = {r["id"]: tuple(r["point"]) for r in window["body"]}
        threats = {r["id"]: r for r in window["threats"]}
        for t in threats.values():
            a = tuple(t["point"])
            for r in t["near"]:
                b = positions[r["id"]]
                test(
                    tuple(r["point"]) == b
                    and board.distance(mode, a, b) == 5
                    and board.visible(a, b, True),
                    "bite through a wall",
                )
        for r in window["guards"]:
            a = tuple(r["start"])

            def can_see(point, limit, a=a):
                return board.distance(mode, a, tuple(point)) <= limit and board.visible(
                    a, tuple(point), True
                )

            for k in r["seen"]:
                t = threats[k]
                test(
                    can_see(t["point"], 30)
                    and any(can_see(z["point"], 60) for z in t["near"]),
                    "unseen wolf",
                )
            m = r.get("move")
            if m:
                loc = tuple(m["start"])
                test(
                    tuple(m["p"]) == positions[m["by"]]
                    and board.distance(mode, loc, tuple(m["p"])) <= 60
                    and board.visible(loc, tuple(m["p"]), True),
                    "guard knew concealed location",
                )
                pace = phase = 0
                for step in m["path"]:
                    loc, phase, cost = steps(mode, step, loc, phase)
                    test(list(loc) not in m["occupied"], "guard walked through a body")
                    pace += cost
                test(
                    m["budget"] + m["rise"] in (20, 30)
                    and pace == m["paid"] <= m["budget"]
                    and a == tuple(m["end"]) == loc,
                    "unpaid guard move",
                )


def extract(mode, x):
    op = v.op(x)
    for e in op.get("extract", []):
        a = tuple(e["start"])
        patient = tuple(e["origin"])
        roster = {m["id"]: m for m in e["formation"]["players"]}
        target = roster[e["patient"]]
        test(
            target["stable"]
            and not target["hp"]
            and not target["dead"]
            and roster[e["id"]]["hp"] > 0
            and tuple(target["point"]) == patient
            and tuple(roster[e["id"]]["point"]) == a
            and board.visible(a, patient, True),
            "unknown casualty",
        )
        phase = spent = 0
        for name, price in (("join", 1), ("pull", 2)):
            path = e[name]
            test(tuple(path["start"]) == a, "lost grip")
            if name == "pull":
                test(
                    board.distance(mode, a, patient) == 5
                    and board.extended(patient, a)
                    and path["paid"] > 0,
                    "unreachable body",
                )
            for step in path["path"]:
                old = a
                a, phase, cost = steps(mode, step, a, phase)
                test(list(a) not in e["others"], "occupied space")
                spent += price * cost
            test(a == tuple(path["end"]), "unpaid landing")
        test(
            spent <= e["speed"]
            and old == tuple(e["to"])
            and board.distance(mode, a, old) == 5,
            "invalid haul",
        )


def geometry(mode, key, x):
    if not x or not x.get("contact"):
        return
    test(x["q"]["grid"] == mode, "wrong grid")
    sight(mode, x)
    op = v.op(x)
    if not op.get("extract") and not op.get("crossings"):
        board.geography(mode, key, x)
    else:
        extract(mode, x)
    updated(mode, x)


def updated(mode, x):
    """Follow the original trace, retaining diagonal phase across a grapple."""
    op = v.op(x)
    wave = v.wave(x)
    join = wave["join"]

    for m in wave["movement"]:
        v.route(mode, m)
    positions = {
        t["id"]: tuple(t["point"])
        for t in x["contact"]["party"] + x["contact"]["guards"]
    }
    positions.update({"hound-1": (15, 11), "hound-2": (15, 9), "hound-3": (16, 10)})
    positions.update({t["id"]: tuple(t["point"]) for t in wave["arrivals"]})

    def gap(a, b):
        return board.distance(mode, positions[a], positions[b])

    crossed = iter(op.get("crossings", []))
    patients = iter(op.get("extract", []))
    phase_end = {}
    for j, e in enumerate(op["log"]):
        if join and j == join["logSize"]:
            for t in (
                join["players"]["players"] + join["wolves"] + join["players"]["enemies"]
            ):
                test(
                    positions[t["id"]] == tuple(t["point"]),
                    "position changed before reinforcements",
                )
        kind = e["type"]
        a, b = e.get("id"), e.get("target")
        if kind in ("move", "wolf-move"):
            p = positions[a]
            test(tuple(e["start"]) == p, "jump")
            used = 0
            key = e["round"], a
            phase = phase_end.get(key, 0)
            if e.get("why") == "pull-ashore":
                test(e["phase"] == phase, "phase lost")
            elif e.get("phase"):
                phase = e["phase"]
            proof = None
            if any(s.get("body") for s in e["path"]):
                proof = next(crossed)
                test(
                    proof["path"] == e["path"]
                    and proof["id"] == a
                    and proof["at"] == e["at"],
                    "different crossing",
                )
                test(
                    all(
                        tuple(pt)
                        in (
                            positions[k]
                            for k in ("wizard", "cleric", "warlock", "rogue")
                            if k in positions
                        )
                        for pt in proof["body"]
                    ),
                    "missing casualty",
                )
            for step in e["path"]:
                slow = bool(proof and step["point"] in proof["body"])
                test(slow == bool(step.get("body")), "difficult terrain missing")
                p, phase, cost = steps(mode, step, p, phase, slow)
                used += cost
            test(
                used == e["paid"] <= e["budget"] and p == tuple(e["end"]),
                "moved too far",
            )
            positions[a] = p
            phase_end[key] = phase
        elif kind == "to-bank":
            haul = next(patients)
            test(
                e["point"] == haul["to"]
                and b == haul["patient"]
                and e["at"] == haul["at"]
                and positions[b] == tuple(haul["origin"])
                and positions[a] == tuple(haul["pull"]["end"]),
                "different patient",
            )
            positions[b] = tuple(e["point"])
            test(gap(a, b) == 5, "dragged around wall")
        elif kind == "redirect":
            b = e["other"]
            test(
                gap(a, b) == 5
                and positions[a] == tuple(e["from"])
                and positions[b] == tuple(e["to"]),
                "goblin swap",
            )
            positions[a], positions[b] = positions[b], positions[a]
        elif kind == "water":
            for r in e["people"]:
                test(positions[r["id"]] == tuple(r["loc"]), "off-channel")
                if r.get("to"):
                    positions[r["id"]] = tuple(r["to"])
        elif kind in ("counter", "bite", "attack"):
            test(
                board.visible(positions[a], positions[b], True)
                and 0 < gap(a, b) == e.get("d", e.get("reach", 5)),
                "invalid hit",
            )
            if kind == "attack" and a in v.SOURCE:
                test(gap(a, b) <= 60, "out of sight")
        elif kind in ("heal", "aid"):
            test(gap(a, b) <= (5 if kind == "aid" else 60), "aid")
    for t in op["end"]["players"] + op["end"]["enemies"] + op["pack"]["end"]:
        test(positions[t["id"]] == tuple(t["point"]), "wrong exit")
    for who, zone, _, pt in wave["end"]:
        if zone == "threshold":
            test(positions[who] == tuple(pt), "lost responder")
    require(
        next(crossed, None) is None and next(patients, None) is None,
        "unpaid extraction",
    )
