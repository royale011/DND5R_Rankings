"""A second calculation of the player's evidence, clock, sight and jump, using rational rays."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import product

from . import courier_audit as motion
from . import courier_sight as optics
from . import dens_grid as board
from . import grid_policy as grid
from . import placement_moon as moon
from . import threshold_audit as former
from . import threshold_foot as standing
from .field_profiles import require
from .validation import digest

W = motion.W
STONE = (150, 110, 0)
EDGE = (Fraction(762, 5), Fraction(562, 5), 0)


@lru_cache(maxsize=128)
def corners(origin, target):
    return tuple(
        tuple(from_)
        for i, j in product((-5, 5), repeat=2)
        if optics.rays(
            from_ := (
                origin[0] + Fraction(i, 2),
                origin[1] + Fraction(j, 2),
                origin[2],
            ),
            target,
        )
    )


def cause(r, air):
    if air:
        return former.before(r)
    return standing.fingerprint(r)


def decision(m, r, air):
    q = r["route"]
    b = r["carrierTest"]["room"]
    (plan,) = [x for x in b["events"] if x["op"] == "plan"]
    charge = q.get("pause") if air else q.get("gateStop")
    if air:
        near = next(x for x in q["legs"] if x[0] == 3)
        at = near[1]
        paid = near[5]
        view = next(x for x in q["deep"]["records"] if x["at"] == at)["view"]
        recent, peak, health = view["loss"], view["peak"], view["hp"] + view["buffer"]
    else:
        near = standing.trigger(r)
        at, paid = near["time"], near["paid"]
        groups = Counter()
        w = q["log"]
        starts = [t[0] for t in q["turns"] if t[0] <= at]
        # At each turn the preceding injuries have become known. Same-tick
        # enemy actions are ordered by position in the original log.
        for x in w:
            if x is near:
                break
            if x["op"] == "harm":
                tick = x["time"]
                if (
                    x.get("label") not in ("acid",)
                    and q["join"]
                    and not q["join"]["first"]
                    and tick >= q["join"]["at"]
                ):
                    tick -= 6
                start = max((n for n in starts if n <= tick), default=starts[0])
                groups[start] += x["value"]
        recent = groups[starts[-2]] + groups[at]
        peak = max([recent, *groups.values()])
        health = next(x["hp"] for x in r["released"] if x["id"] == b["id"]) - sum(
            groups.values()
        )
        require(q["light"] <= at < q["light"] + 3600, "missing light")
    pos = (170, 85, 5 if air else 0)
    view = plan["facts"]
    require(
        at == plan["at"]
        and plan["who"] == b["id"]
        and set(view)
        == {
            "remaining",
            "distance",
            "canAct",
            "heap",
            "landmark",
            "hp",
            "sample",
            "recent",
            "peak",
        }
        and all(view[k] for k in ("heap", "canAct", "landmark", "sample"))
        and view["remaining"] == (60 if air else 30) - paid
        and view["hp"] == health
        and (view["recent"], view["peak"]) == (recent, peak),
        "information mismatch",
    )
    grid.consistent(
        board.segment(pos, STONE)
        and board.segment(pos, (160, 90, 0))
        and board.span(m, pos, STONE) == view["distance"]
        and bool(corners(pos, EDGE))
        and not corners(pos, STONE),
        "wrong known viewpoint",
    )
    expected = (
        "exposed"
        if recent or health <= peak
        else "try"
        if view["remaining"] < view["distance"]
        else "continue"
    )
    require(
        plan["choice"] == expected and bool(charge) == (expected == "try"),
        "used future danger",
    )
    if charge:
        require(
            charge["at"] == at and charge["turn"] == plan["turn"] and charge["i"] == 3,
            "unrecorded wait",
        )
    return plan


def observation(m, r, air, plan, site):
    z = r["carrierTest"]
    b = z["room"]
    sample = b["events"][0]
    require(
        sample["op"] == "sample" and sample["at"] < plan["at"],
        "no opportunity to compare",
    )
    cells = tuple(float(n) for n in EDGE) if site == "edge" else STONE
    stamps = {x[1]: x for x in z["timeline"]}
    seen = None
    charged = []
    for e in b["events"]:
        if e["op"] not in ("missed-check", "edge-check", "inside-check"):
            continue
        a = stamps[e["token"]]
        pos = (170, 85, 5 if air else 0) if e["early"] else (165, 95, 5 if air else 0)
        require(
            e["source"] == sample["token"]
            and e["placement"]
            == {
                "target": list(cells),
                "source": "contrast" if site == "edge" else "center",
            }
            and tuple(e["point"]) == pos
            and e["lit"]
            and e["depth"] == int(not e["early"])
            and a[2:6]
            == [
                b["id"],
                "threshold-compare" if e["early"] else "haul-check",
                "main",
                e["at"],
            ]
            and a[0] == e["at"]
            and seen is None,
            "wrong sample, target, position or price",
        )
        candidates = corners(pos, EDGE if site == "edge" else STONE)
        if candidates:
            grid.consistent(
                e["proof"]["result"] == "identified"
                and tuple(e["proof"]["from"]) in candidates
                and e["identified"],
                "unknown gem",
            )
            seen = e["at"]
        else:
            grid.consistent(
                not e["identified"]
                and e["proof"] == {"result": "obscured"}
                and e["op"] == "missed-check",
                "borrowed clue",
            )
        charged.append(e)
    require(
        sum(x["early"] for x in charged) == int(plan["choice"] == "try")
        and len(charged)
        == sum(x[3] in ("threshold-compare", "haul-check") for x in stamps.values())
        and (not charged or not charged[0]["early"] or charged[0]["at"] == plan["at"])
        and (len(charged) < 2 or charged[0]["at"] + 6 <= charged[1]["at"])
        and (not b["carry"] or (seen is not None and seen <= stamps[b["carry"]][0])),
        "unpaid second inspection",
    )
    if b["arrived"]:
        a = b["arrived"]
        t = plan["at"]
        wait = plan["choice"] == "try"
        grid.consistent(
            a["t"] == t + 6 * int(wait)
            and a["spent"]
            == (
                5
                if wait
                else (
                    (20 if m == "square" else 45)
                    if air
                    else (20 if m == "square" else 40)
                )
            ),
            "unexpected movement or reset",
        )
    return len(charged), sum(not e["identified"] for e in charged), seen


def grade(tag, k, j, r):
    m, _, _, _, seed, site = k
    air = tag != "foot"
    require(
        seed == r["seed"] == j[-1]["world"]["seed"]
        and not r["first"]["faults"]
        and not r["carrierTest"]["rankEligible"],
        "foreign trial",
    )
    plan = decision(m, r, air)
    count, missed, found = observation(m, r, air, plan, site)
    if not air:
        motion.check(m, j, r)
        optics.check(m, r)
    else:
        former.spore(m, r, False)
        former.defence(r["carrierTest"]["room"], plan["choice"])
        if tag != "moon":
            former.losses(m, j, r)
        else:
            check_step(m, j, r, site)
    return plan, count, missed, found


def signature(tag, r):
    b = r["carrierTest"]["room"]
    first = next(x for x in b["events"] if x["op"] == "plan")
    return digest([cause(r, tag != "foot"), first])


def check_step(m, j, r, site):
    """Price each segment once. A jump changes neither the diagonal phase nor the movement spent."""
    injuries(r)
    grant = moon.verify_grant()
    who = r["released"][0]
    require(
        who["role"] == moon.staff.MOON == j[0]
        and who["selection"] == grant["selection"]
        and j[-1]["world"]["situation"]["lunar"] == grant
        and site in ("in", "out"),
        "unowned movement",
    )
    ops = motion.custody(r)
    optics.check(m, r)
    q = r["route"]
    room = r["carrierTest"]["room"]
    events = room["events"]
    charges = max(1, who["stats"][4])
    evidence = {
        e["token"]: e
        for e in events
        if e["op"] in ("stride", "leap", "land", "rise", "pick")
    }
    steps = {l[2]: l for l in q["legs"]}
    index, depth = board.COVE, 0
    landed = inside = marked = picked = False
    feet = 5
    trace = []
    bank = q["before"]["wild"]
    for t, origin, stop, count, cap in q["turns"]:
        require(origin == index, "wrong starting step")
        budget = 60
        used = phase = 0
        for token, (when, actor, op, channel, to, changes) in ops.items():
            if when != t or actor != W:
                continue
            if op == "dash":
                require(channel == "main" and budget == 60, "double Dash")
                budget += 60
            if op == "wing-fly":
                n, at, _, cost, carry, paid = steps.pop(token)

                def place(c, back):
                    return [
                        *board.TRACK[c][:2],
                        0 if c >= 51 else 10 if back and 18 <= c <= 35 else 5,
                    ]

                a, b = place(index, n > index), place(n, n > index)
                ft, phase = board.price(m, a, b, phase)
                used += ft
                grid.consistent(
                    not inside
                    and abs(n - index) == 1
                    and (at, cost, carry, paid) == (t, ft, phase, used)
                    and (
                        max(index, n) > 66
                        or all(not board.wall(x) for x in board.sweep(a, b))
                    ),
                    "unpaid outside flight",
                )
                index = n
                if n == 2:
                    require(
                        room["arrived"]["spent"] == used and room["arrived"]["t"] == t,
                        "reset entry",
                    )
                    inside = True
            if op == "haul-check" or op == "threshold-compare":
                marked = any(
                    x.get("token") == token and x.get("identified") for x in events
                )
            if op in ("haul-step", "moonlight-step", "haul-altitude", "haul-pick"):
                e = evidence.pop(token)
                require(inside and t == e["at"], "escaped before moving")
                p = [*motion.CELLS[depth], feet]
                if op == "haul-step":
                    target = depth + (-1 if picked else 1)
                    end = [*motion.CELLS[target], feet]
                    ft, phase = board.price(m, p, end, phase)
                    used += ft
                    grid.consistent(
                        e["n"] == target
                        and not landed
                        and channel == "movement"
                        and (
                            e["from"],
                            e["to"],
                            e["feet"],
                            e["carry"],
                            e["budget"],
                            e["paid"],
                        )
                        == (p, end, ft, phase, budget, used)
                        and all(not board.wall(x) for x in board.sweep(p, end)),
                        "changed chamber path",
                    )
                    require(
                        [W, motion.NODES[depth], motion.NODES[target], None, None]
                        in changes,
                        "lost traveller",
                    )
                    depth = target
                    if not depth:
                        require(picked, "empty return")
                        inside = False
                elif op == "haul-pick":
                    require(
                        depth == 6
                        and landed
                        and not picked
                        and marked
                        and e["paid"] == used
                        and channel in ("free", "main"),
                        "pickup from afar",
                    )
                    picked = True
                elif op == "haul-altitude":
                    require(
                        depth == 6
                        and e["op"] == ("rise" if landed else "land")
                        and channel == "movement",
                        "wrong height",
                    )
                    landed = not landed
                    feet = 0 if landed else 5
                    used += 5
                    grid.consistent(
                        e["paid"] == used and e["budget"] == budget, "unpaid descent"
                    )
                else:
                    dest = 6 if site == "in" else 1
                    end = [*motion.CELLS[dest], 0 if dest == 6 else 5]
                    require(
                        not trace
                        and depth == (1 if site == "in" else 6)
                        and marked
                        and channel == "bonus"
                        and e["old"] == charges
                        and e["charges"] == charges - 1 >= 0
                        and e["carrying"] == picked == (site == "out")
                        and e["n"] == dest
                        and e["op"] == "leap"
                        and to == motion.NODES[dest],
                        "wrong bonus action or charge",
                    )
                    grid.consistent(
                        e["from"] == p
                        and e["target"] == end
                        and e["spent"] == used
                        and e["phase"] == phase
                        and tuple(e["corner"]) in corners(tuple(p), tuple(end))
                        and e["distance"] == board.span(m, p, end) <= 30
                        and not board.wall(end)
                        and not any(
                            tuple(end)
                            in board.squares(x[1:], 3 if x[0] == "Sablewing" else 1)
                            for x in e["enemies"]
                        ),
                        "illegal landing",
                    )
                    require(
                        [W, motion.NODES[depth], to, None, None] in changes
                        and ([motion.STONE, motion.NODES[depth], to, W, W] in changes)
                        == picked,
                        "teleport lost cargo",
                    )
                    trace.append(token)
                    depth, feet, landed = dest, end[2], dest == 6
            grid.consistent(used <= budget, "excessive movement")
        grid.consistent(
            (stop, count, cap) == (index, used, budget), "movement incorrectly restored"
        )
    require(
        not steps
        and not evidence
        and len(trace) <= 1
        and bank - sum(e[2] == "wing-shift" for e in ops.values() if e[1] == W)
        == r["final"][0]["wild"],
        "missing movement",
    )


def injuries(r):
    """Reconcile the extra movement with actual losses, not unused potential damage."""
    q = r["route"]
    b = r["carrierTest"]
    own = q["join"]["at"]
    hp = q["before"]["hp"]
    buffer = 30
    hits = Counter()
    poison = Counter()
    turns = [e["at"] for e in b["room"]["events"] if e["op"] == "opposition"]
    for n, _, op, *data in b["room"]["room"]["tape"]:
        if op == "hit" and data[0] == W:
            hits[(turns[n - 1] - own) // 6] += data[2]
    for event in q["watch"]:
        if "melee" in event:
            hits[event["round"]] += sum(a["loss"] for a in event["melee"]["attacks"])
        if event["hit"]:
            poison[event["round"]] += event["hit"]["amount"]
    hp_seen = peak = 0
    wild = q["before"]["wild"] - 1
    costs = {x[1]: x for x in b["timeline"] if x[3] == "wing-shift"}
    for n, rec in enumerate(q["deep"]["records"]):
        view = rec["view"]
        loss = hits[n] + poison[n]
        hp -= max(0, loss - buffer)
        buffer = max(0, buffer - loss)
        peak = max(peak, loss)
        hp_seen = max(hp_seen, poison[n])
        require(
            rec["at"] == own + (n + 1) * 6
            and hp > 0
            and (hp, buffer, wild, 30, poison[n], hp_seen)
            == tuple(
                view[x] for x in ("hp", "buffer", "charges", "boost", "loss", "peak")
            )
            and rec["choice"]["knownPeak"] == peak
            and former.after.should_renew(view, peak)
            == rec["choice"]["renew"]
            == bool(rec["renew"]),
            "changed available health",
        )
        if rec["renew"]:
            require(costs.pop(rec["renew"])[0] == rec["at"], "unpaid renewal")
            wild -= 1
            buffer = 30
    require(len(costs) == 1 and wild == r["final"][0]["wild"], "missing shape charge")
