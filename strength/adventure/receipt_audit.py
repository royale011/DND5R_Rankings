"""Independent F2 appointment, transfer, active-clock and cutoff checks."""

from copy import deepcopy

from . import aftermath_audit as combat
from . import aftermath_evidence as old
from . import draw_report as draws
from . import frontier_crown_report as c
from . import grid_policy as grid
from . import rescue_audit as policy
from . import rescue_watch_report as watch
from .field_profiles import require

LIMITS = {"field": 0, "hour": 3600, "four": 14400, "clear": 14460}


def witness(names, actual):
    require(
        actual == [n for n in c.PARTY if n in names],
        "missing or foreign Session witness",
    )


def transit(mode, e, f, crossing):
    actor = e["id"]
    seats = e["seats"]
    require(
        actor == e["owner"] in c.PARTY
        and e["steps"]
        and [t for t, _, _ in seats] == [t for t in c.PARTY if t != actor]
        and all(f[3][c.PARTY.index(t)][1] == dead for t, _, dead in seats),
        "changed carrier or obstruction",
    )
    obstacles = {c.point(p): dead for _, p, dead in seats}

    def free(x, y):
        return (
            5 <= y <= 65
            and abs(x) <= (5 if y == 5 else 20)
            and (x, y) != c.point(watch.ELF)
            and (crossing or not obstacles.get((x, y), False))
        )

    start = c.point(e["start"])
    left, carry = e["left"], e["debt"]
    grid.consistent(
        len(obstacles) == 3
        and start not in obstacles
        and free(*start)
        and 0 <= left <= 60
        and carry in (0, 1),
        "invalid approach",
    )
    for serial, who, a, b, prior, after, price, budget in e["steps"]:
        paid, new = combat.segment(
            mode, a, b, carry, int(crossing and obstacles.get(tuple(b), False))
        )
        grid.consistent(
            serial == e["steps"][0][0]
            and who == actor
            and tuple(a) == start
            and free(*b)
            and free(a[0], b[1])
            and free(b[0], a[1])
            and prior == carry
            and after == new
            and budget == left
            and paid == price <= left,
            "invalid approach step",
        )
        start, carry, left = tuple(b), new, left - paid
    grid.consistent(
        start not in obstacles and left == e["after"], "invalid approach stop"
    )


def battle(q, r):
    mode = q["mode"]
    combat.roster(q, r)
    order = [e[2] for e in r["frames"][:7]]
    require(
        set(order) == {*c.PARTY, c.DRAGON, *policy.FOES}
        and len(r["frames"]) == 7 * r["round"] <= 168
        and not r["gap"]
        and not r["begin"]["team"][3][3],
        "unexpected opening",
    )
    earlier = -1
    for i, f in enumerate(r["frames"]):
        require(
            f[0] >= earlier
            and f[1] == 1 + i // 7
            and order[i % 7] == f[2]
            and len(f[3]) == 4
            and 0 <= f[5] <= 222,
            "lost turn",
        )
        earlier = f[0]
    face = False
    appointed = None
    holder = c.DRAGON
    awarded = []
    assignment = None
    last_index = -1
    for i, e in enumerate(r["events"]):
        k = e["kind"]
        j = (e["round"] - 1) * 7 + order.index(e["owner"])
        f = r["frames"][j]
        require(j >= last_index and e["at"] == f[0], "out-of-order event")
        last_index = j
        if k == "after-check":
            grid.consistent(e["feet"] <= 5, "remote medicine")
            combat.medic(e)
        if k == "after-heal":
            grid.consistent(e["feet"] <= 60, "remote healing")
            require(
                not e["after"]
                or any(
                    p[:5] == [f[0], f[1], f[2], e["id"], "Healing Word"]
                    for p in r["paid"]
                ),
                "free spell",
            )
        if k == "mortality":
            require(
                e["hp"] in (0, 1) and not (e["hp"] and (e["dead"] or e["stable"])),
                "wrong death save",
            )
        if k not in {
            "visage",
            "gift-walk",
            "assignment",
            "crystal-gift",
            "crystal-handoff",
        }:
            continue
        require(f[4] and f[5] > 0 and not any(f[6]), "transfer before rescue")
        if k == "visage":
            grid.consistent(not face and e["place"] == watch.ELF, "incorrect elf space")
            face = True
            continue
        require(face, "visage missing")

        def active(name, f=f):
            return name == c.DRAGON or f[3][c.PARTY.index(name)][0] > 0

        if k == "gift-walk":
            require(
                active(e["id"])
                and (
                    holder == e["target"] == c.DRAGON
                    or (e["id"] == holder != appointed and e["target"] == appointed)
                ),
                "wrong transfer leg",
            )
            transit(mode, e, f, q["crossing"])
        elif k == "assignment":
            require(
                not assignment
                and holder == e["owner"] == c.DRAGON
                and e["original"] == c.NEXT
                and e["ready"] == active(c.NEXT)
                and active(e["recipient"]),
                "invalid assignment",
            )
            appointed = (
                e["recipient"]
                if q["duty"] == "nearest"
                or (q["duty"] in ("relief", "walls") and not e["ready"])
                else c.NEXT
            )
            require(
                e["appointed"] == appointed
                and r["events"][i + 1]["kind"] == "crystal-gift",
                "backdated role",
            )
            assignment = e
        else:
            require(
                assignment
                and holder == e["from"] == e["owner"]
                and e["to"] in c.PARTY
                and holder != e["to"]
                and e["sourceRef"] == c.SOURCE
                and e["items"] == c.ITEMS
                and e["receiver"]
                and e["reached"]
                and active(e["to"])
                and active(holder),
                "invalid gift",
            )
            if holder == c.DRAGON:
                require(
                    k == "crystal-gift"
                    and assignment["recipient"] == e["to"]
                    and e["round"] == assignment["round"]
                    and e["at"] == assignment["at"],
                    "wrong recipient",
                )
                grid.consistent(e["contact"][0] == watch.ELF, "old dragon footprint")
            else:
                require(
                    k == "crystal-handoff"
                    and e["to"] == appointed
                    and len(awarded) == 1,
                    "duplicate transfer",
                )
            grid.consistent(
                watch.distance(mode, *e["contact"]) == e["feet"] == 5,
                "unreachable handoff",
            )
            holder = e["to"]
            awarded.append(holder)
    witness(awarded, r["witnesses"])
    require(
        [a["id"] for a in r["custody"]] == c.ITEMS
        and all(a["holder"] == holder and a["at"] == "F2" for a in r["custody"]),
        "split custody",
    )
    last = r["views"][-1]
    require(
        1 <= len(r["views"]) <= 4
        and last["team"] == r["end"]
        and last["round"] == r["round"]
        and last["now"] == r["now"]
        and last["paused"] == r["paused"]
        and last["status"] == r["stop"]
        and last["stamp"] == r["tape"]
        and last["delivered"] == (holder == appointed),
        "wrong endpoint",
    )
    for n, v in enumerate(r["views"], 1):
        f = r["frames"][7 * v["round"] - 1]
        require(
            v["round"] <= 6 * n
            and (not v["paused"] or v["round"] == 6 * n)
            and f[:2] == [v["now"], v["round"]]
            and f[3] == [a[2:7] for a in v["team"]]
            and f[4] == (v["dragon"]["bonds"] == "unbound")
            and f[5] == v["dragon"]["hp"]
            and v["dragon"]["alive"] == (f[5] > 0)
            and v["chamber"] == (not any(f[6]))
            and v["delivered"]
            == any(
                e["kind"] in ("crystal-gift", "crystal-handoff")
                and e["round"] <= v["round"]
                and e["to"] == appointed
                for e in r["events"]
            ),
            "missing checkpoint",
        )
    if q["study"] != "legacy":
        policy.follow.cost(q, r)
        policy.camp(q, r)
        policy.check_policy(q, r)


def continuation(q, r, v):
    start, end = v["start"], v["end"]
    limit = start + LIMITS[v["condition"]]
    require(
        start == r["now"]
        and v["limit"] == limit
        and start <= end <= limit
        and v["places"] == r["loc"]
        and v["current"] == [t["holder"] for t in r["custody"]]
        and (v["outcome"] != "unobserved" or end == limit),
        "bad watch boundary",
    )
    team = {t[0]: t for t in deepcopy(v["initial"])}
    require(
        list(team) == list(c.PARTY)
        and all(
            team[t[0]][1:4] == t[2:5]
            and team[t[0]][5] == t[7]
            and (t[2] or t[3] or t[4])
            for t in r["end"]
        ),
        "unsafe continuation",
    )
    if v["policy"] in ("accept", "refuse"):
        # Full replay, including checks on the payer's identity, the spell,
        # consent, resource deduction and actual -4 return penalty.
        watch.follow(
            {**q, "watch": v["policy"], "crossing": v["crossing"]}, {**r, "later": v}
        )
        witness(
            (
                r["witnesses"] + [v["recipient"]]
                if v["outcome"] == "received"
                else r["witnesses"]
            ),
            v["witnesses"],
        )
        return
    due = {}
    dice = draws.verify_words(q, "separate", v["words"])
    positions = {**dict(v["places"]), c.DRAGON: watch.ELF}
    prone = set()
    actions = []
    carrier = v["current"][0]
    selected = None
    at = start
    received = False

    def able(n):
        return n == c.DRAGON or (team[n][1] > 0 and not team[n][2])

    for e in v["journal"]:
        name, t, k = e["id"], e["at"], e["kind"]
        require(name in team and at <= t <= end and not received, "invalid order")
        at = t
        if k == "stable":
            n = c.PARTY.index(name)
            i = len(r["frames"]) - 1
            while i and r["frames"][i - 1][3][n][2]:
                i -= 1
            (word,) = dice.pop(("encounter", 0, "quiet", n + 1, "recovery", name, 0))
            require(
                t == start
                and team[name][1:4] == [0, False, True]
                and name not in due
                and e["since"] == r["frames"][i][0]
                and e["hours"] == 1 + word * 4 // 2**32
                and e["due"] == e["since"] + 3600 * e["hours"],
                "invented recovery",
            )
            due[name] = e["due"]
            prone.add(name)
        elif k == "wake":
            require(due.pop(name) == t and e["hp"] == 1, "early wake")
            team[name][1:4] = [1, False, False]
        elif k == "appointed":
            expected = (
                c.NEXT
                if able(c.NEXT)
                else next((a for a in c.PARTY if a != carrier and able(a)), None)
            )
            require(
                not selected
                and name != carrier
                and e["source"] == carrier
                and able(carrier)
                and name == expected
                and (name == c.NEXT or v["policy"] == "relief"),
                "invalid delegation",
            )
            selected = name
        else:
            require(
                k in ("walk", "receive")
                and name == selected
                and able(name)
                and carrier == e["target"]
                and able(carrier)
                and t >= 6 + (actions[-1][1] if actions else start),
                "unpaid action",
            )
            actions.append([t - 6, t, k, name, carrier])
            if k == "walk":
                watch.movement(q["mode"], e, positions, team, prone, v["crossing"])
            else:
                require(
                    e["items"] == c.ITEMS
                    and e["contact"] == [positions[carrier], positions[name]],
                    "false transfer",
                )
                grid.consistent(
                    watch.distance(q["mode"], *e["contact"]) == e["feet"] == 5,
                    "unreachable",
                )
                received = True
                carrier = name
    require(
        not dice
        and all(vv > end for vv in due.values())
        and (end == at or v["outcome"] == "unobserved")
        and v["team"] == list(team.values())
        and v["final"] == [[a, positions[a]] for a in c.PARTY]
        and v["recipient"] == selected
        and v["custody"] == [carrier] * 4
        and received == (v["outcome"] == "received")
        and actions == [x[:5] for x in v["checks"]]
        and len({x[5] for x in v["checks"]}) == len(actions),
        "altered watch",
    )
    witness([*r["witnesses"], carrier] if received else r["witnesses"], v["witnesses"])


def inspect(mode, key, r):
    if key == ("coverage",):
        return old.check_geometry(mode, *r)
    q = r["request"]
    grid.consistent(
        "rejected" not in r["geometry"], r["geometry"].get("rejected", "no geometry")
    )
    battle(q, r)
    last = r["views"][-1]
    eligible = (
        last["chamber"]
        and last["dragon"]["alive"]
        and last["dragon"]["bonds"] == "unbound"
        and not last["delivered"]
    )
    expected = [(q["watch"], name, q["crossing"]) for name in LIMITS]
    if q["duty"] == "fixed":
        expected.extend([(p, "clear", True) for p in ("accept", "refuse")])
    require(
        [(v["policy"], v["condition"], v["crossing"]) for v in r["watches"]]
        == (expected if eligible else []),
        "selective watch",
    )
    if not eligible:
        return
    full = r["watches"][3]
    for v in r["watches"]:
        continuation(q, r, v)
        if v["policy"] == q["watch"]:
            require(
                v["words"] == full["words"]
                and v["journal"]
                == [e for e in full["journal"] if e["at"] <= v["limit"]]
                and v["end"] == min(v["limit"], full["end"]),
                "watch changed an earlier choice",
            )
    if q["duty"] == "fixed":
        a, b = r["watches"][-2:]

        def before(v):
            return [
                e
                for e in v["journal"]
                if e["kind"] != "recall"
                and e["at"]
                < next(
                    (z["at"] for z in v["journal"] if z["kind"] == "recall"),
                    v["end"] + 1,
                )
            ]

        require(before(a) == before(b), "consent known in advance")
