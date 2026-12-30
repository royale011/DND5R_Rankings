"""An independent read of the duty events, not a new route selector."""

import itertools

from . import grid_policy as grid
from . import support_aisle as aisle
from . import watchhouse_escort as escort
from . import watchhouse_gate as ledger
from .chain_catalog import require
from .museum_floor import die
from .support_gateproof import EGG
from .validation import digest

CODE = {
    "grasp": "3dd7193a03ccf1cbca83582fa7d76f5dfd37f3f4a2e8a48af08913725e3b7762",
    "none": "7c47c55b17eb7297655f8701c951edbc8e125865eef7ebcc992035819e21352f",
}
DRIVER = {k: digest(ledger.driver(k == "grasp")) for k in CODE}


def initial(v):
    return next((r for r in v["steps"] if r[1] == "grab" and not r[5]), None)


def incident(key, v, policy):
    seed, n, mode, plan = key
    edges = aisle.course(bool(v["spot"]))
    idx = v["begin"]
    log = v["steps"]
    spent = False
    held = set()
    fallen = False
    hp = 12
    paid = 0
    resistance = False
    blows = {}
    observed = set()
    locations = {"tail": (-2, 6 if v["begin"] == 8 else 2, 0)}
    if v["spot"]:
        locations["post"] = aisle.g.POST
    lantern = True
    acts = set()

    def debit(t, who, kind):
        k = t, who, kind
        require(k not in acts, "repeated action")
        acts.add(k)

    for t, k, *a in log:
        require(
            not fallen and v["start"] <= t <= v["end"] and (t - v["start"]) % 6 == 0,
            "unpaid time",
        )
        turn = 1 + (t - v["start"]) // 6
        if k == "inspire":
            label, r, mod, dc, bonus, ok = a
            require(
                plan == "grasp"
                and not (spent or v["spentV13"])
                and t < 9006
                and r == die(seed, n, label)
                and dc == 11
                and r + mod < dc
                and bonus == die(seed, n, "night/bardic/three", 6)
                and ok == (r + mod + bonus >= dc)
                and v["spent"] == [t, k, *a],
                "illegal help",
            )
            spent = True
        elif k == "move":
            start, end, budget, cost, point, main = a
            debit(t, "runner", "move")
            require(
                idx == start <= end
                and end <= 47
                and (
                    not held
                    or start == end
                    or point
                    in [e[7] for e in log if e[0] == t and e[1] == "grab" and not e[5]]
                )
                and cost <= budget <= 60
                and (main == "dash" or budget <= 30),
                "invalid run",
            )
            charge = 0
            diags = 0
            for j in range(start, end):
                left, right = edges[j - 1].to, edges[j].to
                diff = [abs(x - y) for x, y in zip(left, right)]
                diag = sum(diff) > 1
                diags += diag
                factor = (
                    3
                    if j == 6
                    else 2
                    if j in (8, 9, *range(25, 31), *range(34, 40))
                    else 1
                )
                charge += (
                    5
                    * factor
                    * (1 + int(diag and mode == "alternating" and diags % 2 == 0))
                )
                grid.consistent(
                    max(diff) == 1 and (not v["spot"] or right != aisle.g.POST),
                    "impassable",
                )
            grid.consistent(
                cost == charge and point == edges[end - 1].to, "changed geometry"
            )
            idx = end
        elif k == "grab":
            name, label, r, saved, src, target, trigger = a
            debit(
                t,
                name,
                "reaction" if "opp" in trigger or "ready" in trigger else "action",
            )
            if name == "corner":
                require(
                    policy.north and v["shifts"]["V11-1"]["arrive"] < t, "early arrival"
                )
            grid.consistent(
                aisle.lane.span(src, target, mode == "alternating") == 5, "remote hold"
            )
            extra = v["spent"][6] if spent and label == v["spent"][2] else 0
            require(
                name not in held
                and r == die(seed, n, label)
                and saved == (r + 5 + extra >= 11),
                "invalid hold",
            )
            if not saved:
                held.add(name)
        elif k == "escape":
            name, r, ok = a
            debit(t, "runner", "action")
            count = sum(x[1] == "escape" and x[0] <= t for x in log)
            label = f"aid/free/{name}/{count}"
            extra = v["spent"][6] if spent and label == v["spent"][2] else 0
            require(
                name in held
                and r == die(seed, n, label)
                and ok == (r + 3 + extra >= 11),
                "unearned release",
            )
            resistance = True
            observed.update(
                w
                for w, p in locations.items()
                if aisle.lane.span(p, edges[idx - 1].to, mode == "alternating") == 5
            )
            if ok:
                held.remove(name)
        elif k == "set-lantern":
            require(lantern and a[0] == "tail", "lost hand")
            lantern = False
        elif k == "strike":
            who, face, ac, beforeFloor, out, weapon, amount, src, target = a
            require(not policy.personal or who in observed, "no witness")
            blows[who] = blows.get(who, 0) + 1
            number = f"count/{blows[who]}" if policy.ordinal else turn
            debit(t, who, "action")
            grid.consistent(
                aisle.lane.span(src, target, mode == "alternating") == 5
                and target == edges[idx - 1].to,
                "remote strike",
            )
            require(
                policy.force
                and resistance
                and held
                and (policy.assist or who in held)
                and (not weapon or policy.armed and who == "tail" and not lantern)
                and face == die(seed, n, f"aid/{who}/unarmed/{number}")
                and ac == policy.ac,
                "invalid force",
            )
            damage = (
                1
                + sum(
                    die(seed, n, f"aid/tail/spear/{number}/{j}", 6)
                    for j in range(1 + (face == 20))
                )
                if weapon
                else 2
            )
            if face + 3 < ac:
                damage = 0
            fallen = hp <= damage
            hp = max(1, hp - damage)
            require((amount, out, beforeFloor) == (damage, fallen, hp), "invalid KO")
        elif k == "heal":
            debit(t, "runner", "action")
            old, new, rolls, slot = a
            require(
                policy.healing
                and hp == old <= 6
                and slot == paid + 1 <= 2
                and rolls
                == [die(seed, n, f"watch/cure/{paid}/{j}", 8) for j in range(2)]
                and new == min(12, old + sum(rolls) + 3),
                "unpaid healing",
            )
            paid, hp = slot, new
        elif k == "watch":
            locations["corner"] = (-2, -1, 0)
        elif k == "follow":
            locations["tail"] = a[1]
            require(a[2] <= 2 * a[3], "guard speed")
            if a[2] > a[3]:
                debit(t, "tail", "action")
        else:
            require(k in ("cover", "wear"), "unreviewed event")
    require(
        paid == v["heals"]
        and hp == v["hp"]
        and sorted(held) == v["holders"]
        and fallen == (v["stop"] == "knocked-out")
        and v["reached"] == (idx == 47)
        and bool(v["spent"]) == spent,
        "stale terminal state",
    )


def march(mode, k, v):
    escort.check(mode, k, v["escort"])
    escort.check(mode, "gate", escort.KEY)
    path = v["escort"]
    end = 0
    t = v["start"] + 12
    for at, a, b, paid in v["legs"]:
        require(at >= t + 6 and a == end < b and paid <= 30, "bad turn")
        dx = path[a : b + 1]
        fee = sum(10 + 5 * (i[2] != j[2]) for i, j in itertools.pairwise(dx))
        grid.consistent(fee == paid, "invalid carrying fee")
        if escort.PLATE in dx or escort.DOOR in dx:
            require(at > v["unlock"] > v["toggle"], "early gate")
        end, t = b, at
    require(
        path[end - 1] == escort.STREET
        and t == v["street"]
        and v["door"] - t == 6 * (1 + v["station"] // 15)
        and v["intake"] == v["door"] + 12,
        "unpaid road",
    )


def receipt(plan, v, q, r, *, clear=False):
    e = q["expedition"]
    results = r["transitions"]

    def rows(name):
        return [x for x in results if x[2] == name]

    require(
        r["driver"] == DRIVER[plan]
        and r["edition"] == CODE[plan]
        and not r["rankEligible"]
        and not r["dead"],
        "wrong edition",
    )
    gift = r.get("gift")
    if plan == "grasp":
        require(
            gift["given"] == 5406
            and gift["after"] == 2
            and gift["until"] == 9006
            and gift["target"] == "three"
            and gift["spent"] == e["song"]["roll"]
            and len(rows("augment")) == int(bool(gift["spent"])),
            "invalid gift",
        )
    else:
        require(not gift and not rows("augment"), "unearned die")
    duty = r["watchDuty"]
    require(
        [x[:4] for x in duty["dutyLog"]] == e["orders"]
        and len(rows("watch-duty")) == len(e["orders"])
        and r["gate"]["clearance"]
        and r["gate"]["fixed"]
        and r["night"]["downline"]
        and r["night"]["knotCount"] == 3,
        "duty missing",
    )
    require(duty["unconsciousRunner"] == (v["stop"] == "knocked-out"), "awake at 1 HP")
    body = {i: (room, hp, slots) for i, room, hp, slots in r["body"]}
    person, hp, slots = body["three"]
    require(
        hp == v["hp"]
        and slots[0] == 2 - v["heals"]
        and min(x[1] for x in body.values()) >= 1,
        "wrong actor resource",
    )
    points = r["award"]
    require(
        not points["rankEligible"]
        and points["handoff"] == (75 if v["reached"] else None)
        and points["free"] == (25 if clear else None)
        and points["total"] == (100 if clear else None)
        and r["night"]["terminal"] == clear,
        "unsupported score",
    )
    if v["reached"]:
        t = v["end"]
        require(
            rows("recover-egg")
            == [[t + 6, "two", "recover-egg", [[EGG, "street", "two"]]]]
            and rows("receipt")
            == [[t + 54, "two", "receipt", [[EGG, "quill-room", "recipient"]]]]
            and r["stone"]["holder"] == r["box"]["holder"] == "recipient"
            and r["stone"]["at"] == r["receiver"]["at"] == "quill-room"
            and points["event"]
            and not r["night"]["held"]
            and duty["detainedAt"] is None
            and (
                (
                    clear
                    and r["at"] == 21600
                    and all(
                        b[0] in ("street", "side", "quill-room") for b in body.values()
                    )
                )
                or not clear
                and r["at"] == t + 54
                and person == "rim"
            ),
            "unverified delivery",
        )
    else:
        route = escort.carry(v, q["alternate"])
        require(
            route is not None
            and person == "watch"
            and r["night"]["held"] == ["three"]
            and r["night"]["guard"]["at"] == "watch"
            and r["at"] == route["intake"]
            and duty["detainedAt"] == route["start"] + 6
            and not duty["net"]
            and duty["unlockedGate"]
            and not rows("receipt")
            and not points["event"],
            "no intake",
        )
        w = route["keeper"]
        holder = "watch-desk" if w == "tail" else ledger.IDS[w]
        require(
            r["stone"]["holder"] == holder
            and r["stone"]["at"] == ("watch" if w == "tail" else "east-aisle"),
            "remote pickup",
        )
        if route["drop"] is not None:
            require(
                any(
                    u[0] == route["drop"]
                    and any(c[0] == EGG and c[2] is None for c in u[3])
                    for u in rows("watch-duty")
                ),
                "unrecorded drop",
            )
    return [
        person,
        hp,
        slots[0],
        r["stone"]["holder"],
        r["at"],
        points["handoff"],
        points["free"],
    ]
