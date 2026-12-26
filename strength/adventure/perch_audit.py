"""Reprice both rulers and reconstruct lives, table order, committed actions and cargo."""

from collections import Counter
from itertools import pairwise, product

from . import contest_audit as old
from . import grid_audit as geom
from . import grid_policy as grid
from . import treasury_account as site
from . import treasury_sight as sight
from .field_profiles import require

W, H, B, G = "wizard", "cleric", "warlock", "rogue"
PEOPLE = (W, H, B, G)
HOME = ("cove", "vane", "square")
SPOT = "B13-entry"
A, D = "B6-gem", "B13-gem"
NODES = (
    SPOT,
    "stop/B13-entry>B13-turn/1",
    "B13-turn",
    "stop/B13-turn>B13-cover/1",
    "B13-cover",
    "stop/B13-cover>B13-hoard/1",
    "B13-hoard",
)
POS = dict(zip(NODES, site.WALK, strict=True))


def scene(m, q, r):
    p = r["prior"]
    data = r["after"]
    initial = data["initial"]
    entry = data["record"]
    combat = entry["combat"]
    opened = entry["started"]
    hero = {v[0]: v for v in initial["people"]}
    then = p["last"]
    require(
        not data["rankEligible"]
        and then["stage"] in ("entry-contact", "guide-contact", "hand-contact")
        and initial["at"] == then["at"] == opened["trigger"]
        and entry["strategy"] == q["world"]["situation"]["strategy"]
        and initial["gems"] == then["places"][4:]
        and initial["gems"][0] == [A, "cove", H]
        and data["fire"] == then["party"]
        and p["log"]["veil"]["until"] > opened["at"],
        "wrong interruption",
    )
    require(
        [v[:2] for v in initial["people"]] == [v[:2] for v in then["places"][:4]]
        and [[k, hero[k][8], hero[k][2]] for k in PEOPLE] == then["spells"]
        and hero[B][7] == "Invisibility"
        and hero[G][1] in NODES
        and hero[B][1] == SPOT,
        "restored party or altered inventory",
    )
    require(
        opened["at"] == max([initial["at"]] + [e["ready"] for e in opened["actors"]])
        and [v["id"] for v in opened["actors"]] == [B, G]
        and all(t["at"] == hero[t["id"]][1] for t in opened["actors"]),
        "extra turn",
    )
    roles = [("Sablewing", 12), ("Darkmantles", 3), ("pilot", 2), ("guide", 3)]
    if any(u[0] == W for u in combat["initial"]):
        roles.append(("second", 3))
    order = []
    for idx, (role, mod) in enumerate(roles):
        dice = [old.face(p["seed"], role)]
        if role == "guide":
            dice.append(old.face(p["seed"], "guide/advantage"))
        order.append(
            dict(
                index=idx,
                role=role,
                mod=mod,
                total=mod + max(dice),
                face=max(dice),
                **({"dice": dice} if len(dice) > 1 else {})
            )
        )
    require(
        sorted(order, key=lambda d: (-d["total"], d["index"])) == combat["order"],
        "initiative or mistimed advantage",
    )
    require(
        all(
            t[1] == hero[t[0]][2] and t[4] == (t[0] == W) and t[5] == hero[t[0]][7]
            for t in combat["initial"]
            if t[0] in PEOPLE
        ),
        "combat health or observers",
    )
    points = {k: v for k, *rest, v in combat["initial"]}
    grid.consistent(
        points[G] == POS[hero[G][1]]
        and points[B] == sight.TARGET
        and points["Sablewing"] == q["world"]["situation"]["ledge"],
        "different square",
    )
    return combat, points


def wall(p):
    x, y, z = p
    return (
        (x <= 130 and y <= 80 and z < 40)
        or (x <= 135 and z < 5)
        or (x == 160 and y in (85, 95) and z < 10)
    )


def path_ok(k, track):
    shifts = tuple(product((-5, 0, 5), repeat=2)) if k == "Sablewing" else ((0, 0),)
    for a, b in pairwise(track["cells"]):
        for x, y, z in product(*[set(z) for z in zip(a, b, strict=True)]):
            grid.consistent(
                not any(wall((x + i, y + j, z)) for i, j in shifts),
                "flight crossed the cliff",
            )


def fight(m, q, r):
    c, points = scene(m, q, r)
    s = r["after"]
    t = s["record"]["started"]["at"]
    events = {v[1]: v for v in s["actions"]}
    need = set()
    fallen = set()
    per_turn = Counter()
    debt = {}
    flight = Counter()
    forms = Counter()
    live = set()
    drops = []
    tracks = set()
    waiting = set()
    seen = set()
    rounds = 0
    for n, owner, what, *args in c["tape"]:
        if what == "round":
            require(rounds + 1 == n and args[0] == n, "jump in rounds")
            rounds = n
            for k, _, _, _, gone, _, p in args[1]:
                if k == G and not gone:
                    grid.consistent(points[G] == p, "teleported scout")
                points[k] = p
            live = {u[0] for u in args[1] if u[1] > 0 and not u[4]}
            continue
        require(rounds == n and owner, "off-turn frame")
        now = t + 6 * (n - 1)
        if what == "flight":
            k, track = args
            grid.consistent(
                k == owner and track["budget"] == (80 if k == "Sablewing" else 30),
                "wrong flight",
            )
            points[k] = old.check_flight(track, points[k], m)
            path_ok(k, track)
            flight[n, k] += track["feet"]
            grid.consistent(flight[n, k] <= track["budget"], "multiple flight budgets")
        elif what == "attach":
            points[args[0]] = points[args[1]]
        elif what == "hit" and not args[4]:
            live.discard(args[0])
        elif what == "left":  # folded below after checking the range
            group = args[0]
            live.difference_update(group)
            if group[0] == B:
                grid.consistent(
                    group in ([B], [B, G])
                    and (
                        len(group) == 1
                        or geom.span(geom.diff(points[B], points[G]), m) <= 5
                    ),
                    "absent return passenger",
                )
        elif what == "rejoined":
            live.add(args[0])
            points[args[0]] = args[1]
        elif what == "heal" or what == "death" and args[2]:
            live.add(args[0])
        elif what == "detach" and args[-1]:
            x, y, z = points[args[0]]
            z += 5
            while any(points[w] == [x, y, z] for w in live if w != args[1]):
                z += 5
            points[args[1]] = [x, y, z]
        elif what == "breath":
            ray, targets, rolls = args
            grid.consistent(
                len(rolls) == 12
                and len(set(targets)) == len(targets)
                and targets
                and all(points[p] in ray["cells"] for p in targets)
                and all(
                    geom.span(geom.diff(ray["start"], cell), m) <= 60
                    for cell in ray["cells"]
                ),
                "unreachable breath",
            )
        elif what == "down" and args[0] in PEOPLE:
            fallen.add(args[0])
            need.add(args[0])
        elif what == "dropped":
            who, where, contents, action = args
            require(
                who in need and action not in seen, "fall without loss of consciousness"
            )
            need.remove(who)
            seen.add(action)
            drops.append([now, n, who, where, contents, action])
        elif what == "rise":
            who, cost, token = args
            require(
                owner == who
                and who in fallen
                and events[token][:6]
                == [who, token, "perch-rise", "movement", now, now],
                "unpaid rise",
            )
            fallen.remove(who)
            grid.consistent(cost == 15 and not per_turn[n, who], "wrong recovery cost")
            per_turn[n, who] = cost
        elif what == "disengage":
            require(
                events[args[0]][:6]
                == [G, args[0], "perch-disengage", "main", now, now],
                "no Disengage",
            )
            waiting.add(n)
        elif what == "step":
            action, i, j, feet, prior, carry, paid, cap, safe = args
            require(
                owner == G
                and action not in tracks
                and G not in fallen
                and events[action][:7]
                == [G, action, "perch-step", "movement", now, now, NODES[j]],
                "unpaid movement or still prone",
            )
            tracks.add(action)
            a, b = site.WALK[i], site.WALK[j]
            diag = (
                m == "alternating"
                and sum(x != y for x, y in zip(a, b, strict=True)) > 1
            )
            was = debt.get(n, 0)
            fee = 5 + 5 * int(diag and was)
            debt[n] = (was + int(diag)) % 2
            per_turn[n, G] += fee
            grid.consistent(
                points[G] == a
                and abs(i - j) == 1
                and prior == was
                and debt[n] == carry
                and feet == fee
                and paid == per_turn[n, G] <= cap
                and cap in (30, 60)
                and safe == (n in waiting),
                "different trail or lost diagonal",
            )
            if cap == 60:
                require(
                    any(
                        e[0] == G and e[2] == "dash" and e[5] == now
                        for e in s["actions"]
                    ),
                    "unpaid Dash",
                )
            points[G] = b
        elif what == "action":
            forms[owner, args[1]] += 1
    require(
        rounds == c["round"] <= 30
        and not need
        and drops == [[*v[:5], v[-1]] for v in s["falls"]]
        and tracks == {k for k, v in events.items() if v[2] == "perch-step"},
        "incomplete rounds",
    )
    require(
        s["record"]["ending"]["at"] == t + 6 * (rounds - 1)
        and c["slain"] == ("Sablewing" in c["defeated"])
        and c["victory"] == (len(c["defeated"]) == 4),
        "ambiguous end",
    )
    return c


def paid(s):
    actions = s["actions"]
    ids = {e[1]: e for e in actions}
    require(
        len(ids) == len(actions)
        and all(e[4] <= e[5] <= s["end"]["at"] for e in actions),
        "invalid order or duplicate actions",
    )
    budgets = Counter()
    for actor, token, op, ch, start, when, *_ in actions:
        if ch in ("main", "bonus", "free"):
            if op == "split-accept":
                continue
            budgets[actor, ch, start] += 1
            require(budgets[actor, ch, start] == 1, "duplicate action")
    costs = {e[1]: e for e in s["debits"]}
    require(len(costs) == len(s["debits"]), "repeated payment")
    slots = {e[0]: list(e[8]) for e in s["initial"]["people"]}
    for actor, token, when, ok, before, after in costs.values():
        require(
            token in ids and ids[token][0] == actor and ids[token][4] == when and ok,
            "unfunded action",
        )
        delta = [x - y for x, y in zip(before, after, strict=True)]
        require(
            sum(delta) <= 1 and all(z >= 0 for z in delta + after), "invalid slot debit"
        )
        if ids[token][2] in ("cast:Dimension Door", "split-jump"):
            require(sum(delta[3:]) == 1, "unfunded teleport")
        for i, amount in enumerate(delta):
            slots[actor][i] -= amount
    for at, who, rank in s["record"]["shields"]:
        slots[who][rank - 1] -= 1
    require(
        slots == {e[0]: e[8] for e in s["end"]["people"]}
        and all(
            k in costs
            for k, e in ids.items()
            if e[2] in ("cast:Dimension Door", "split-jump", "perch-word")
        ),
        "missing slot or charge",
    )


def receipts(mode, row):
    before, s = row["prior"], row["after"]
    final = s["end"]
    end = {u[0]: u for u in final["people"]}
    actions = s["actions"]
    returns = [a for a in actions if a[2] == "cast:Dimension Door"]
    fired = before["next"]["actions"][-1][5]
    require(
        all(v[2] > 0 or v[3] or v[4] for v in end.values()), "unresolved death saves"
    )
    require(len(s["jumps"]) == len(returns) <= 1, "extra door")
    for jump, a in zip(s["jumps"], returns, strict=True):
        grid.consistent(
            jump["origin"] == sight.TARGET
            and jump["destination"] == sight.HOME
            and jump["offset"] == [215, 380, 0]
            and jump["feet"] == geom.span(jump["offset"], mode) <= 500,
            "changed return reference frame",
        )
        require(
            jump["outcome"] == "arrival"
            and jump["ids"] == [B] + ([G] if a[7] else [])
            and (
                a[7] is None
                or any(
                    q[2] == "offer-passage" and q[6] == B
                    for q in before["last"]["completed"]
                )
                or any(q[2] == "perch-agree" and q[5] <= a[5] for q in actions)
            ),
            "undeclared passenger",
        )
    if "assistance" in s:
        support = s["assistance"]
        signal = support["look"]["signal"]
        ledger = support["rejoin"]["ledger"]
        turns = {u["role"]: i for i, u in enumerate(s["record"]["combat"]["order"])}

        def visible(when):
            if signal is None or signal > when:
                return False
            if signal < when:
                return True
            # A shared timestamp does not let the Wizard use later turns.
            cue = next(v for v in support["look"]["watchLog"] if v["clear"])
            actor = s["record"]["combat"]["tape"][cue["index"]][1]
            source = (
                "Darkmantles"
                if actor.startswith("mantle-")
                else {G: "guide", B: "pilot", W: "second"}.get(actor, actor)
            )
            return turns[source] < turns["second"]

        active = False
        for event in ledger:
            when = event["at"]
            if event["key"] == "decision":
                v = event["inputs"]
                require(
                    v["departed"] == fired
                    and not v["firstBack"]
                    and v["now"] == when
                    and v["sawHarm"] == visible(when),
                    "foreknowledge",
                )
                reason = event["reason"]
                if reason in ("signal", "missed"):
                    require(
                        not active
                        and v["ready"]
                        and v["route"]
                        and v["slots"] >= 2
                        and (
                            v["sawHarm"] and v["order"] == "standard"
                            if reason == "signal"
                            else when > fired + 24
                        ),
                        "unjustified dispatch",
                    )
                    active = True
            if event["key"] == "jump":
                grid.consistent(
                    event["feet"] == geom.span(event["offset"], mode) <= 500
                    and (event["distance"] is None or event["distance"] <= 5),
                    "unavailable jump",
                )
                require(
                    active
                    and event["ids"][0] == W
                    and any(
                        z[1] == event["id"] and z[2] == "split-jump" and z[5] == when
                        for z in actions
                    ),
                    "unpaid rescue",
                )
                if len(event["ids"]) > 1:
                    require(
                        any(
                            a[0] == event["ids"][1]
                            and a[2] == "split-accept"
                            and a[5] <= when
                            and a[6] == W
                            for a in actions
                        ),
                        "wrong caster or guest",
                    )
        for seen in support["look"]["watchLog"]:
            item = s["record"]["combat"]["tape"][seen["index"]]
            require(
                item[2] in ("hit", "down")
                and item[3] == seen["id"]
                and seen["index"] < seen["observedThrough"]
                and before["next"]["eye"]["sensor"]
                and before["next"]["eye"]["sensor"]["status"] == "watching",
                "unobserved signal",
            )
        require(
            signal
            == next((v["at"] for v in support["look"]["watchLog"] if v["clear"]), None),
            "different cue",
        )
    # Inventory changes recorded by the Session are checked separately from
    # the encounter engine. A collapse can interleave two actions at one time.
    for item, place, person in s["initial"]["gems"]:
        history = [(a, z) for a in actions for z in a[-1] if z[0] == item]
        falls = [d for d in s["falls"] if item in d[4]]
        live = person
        current = place
        departure = None
        mounted = None
        for a, change in history:
            _, origin, dest, prior, now = change
            if live and prior is None and live != "sapphire-hand":
                require(
                    falls and falls[0][2:4] == [live, current] and falls[0][0] <= a[5],
                    "lost object not on ground",
                )
                falls.pop(0)
                live = None
            require(origin == current and prior == live, "cargo discontinuity")
            if a[2] == "journey":
                require(
                    origin == "cove"
                    and dest == "square"
                    and prior == now == a[0]
                    and a[5] - a[4] == 8400
                    and a[4] < before["night"]
                    and departure is None,
                    "late or unpaid trip",
                )
                departure = a[5]
            if a[2] == "install":
                require(
                    departure is not None
                    and departure <= a[4]
                    and origin == dest == "vane"
                    and prior == a[0]
                    and now is None
                    and mounted is None,
                    "installation before delivery",
                )
                mounted = a[5]
            if a[2] == "take":
                require(
                    now == a[0] and prior is None and origin == dest,
                    "unavailable pickup",
                )
            current, live = dest, now
        if falls:
            require(
                len(falls) == 1 and falls[0][2:4] == [live, current],
                "wrong dropped item",
            )
            live = None
        if (
            live == "sapphire-hand"
            and (s["reach"]["hand"] or {}).get("ended", {}).get("cause") == "timeout"
        ):
            live = None
        require(
            [item, current, live] in final["gems"]
            and (mounted is not None) == (s["stage"] == "installed"),
            "unverified delivery",
        )
        if live == "sapphire-hand":
            require(
                end[B][1] not in HOME and final["at"] < s["reach"]["hand"]["until"],
                "hand left behind",
            )
    return end


def survey(m, ref, arm, q, r):
    p = r["prior"]
    n = p["next"]
    require(
        p["initial"]["roster"][0] == ("Ref" if ref else "Wizard")
        and p["stop"] == "returned"
        and n["stage"] == "arrived"
        and n["start"] == p["end"]
        and n["eye"]["sensor"] is None
        and not n["relay"],
        "a real scouting gift in a control",
    )
    plan = n["actions"]
    require(
        [v[2] for v in plan[:3]] == ["give", "compare-sapphire", "compare-directions"]
        and [v[0] for v in plan[:3]] == [G, B, B]
        and plan[0][-2:] == [A, H]
        and plan[2][4] == n["start"] + 12
        and plan[2][5] == n["start"] + 18,
        "unprovided directions",
    )
    msg = n["shared"]
    require(
        msg["origin"] == "cove"
        and msg["feet"] == [-215, -380, 0] == q["world"]["situation"]["packet"]
        and msg["sourceRef"] == "project:2D-common-survey-control"
        and msg["event"] == plan[2][1]
        and msg["at"] == plan[2][5],
        "unearned note",
    )
    anchors = sight.anchors(m, msg["feet"], True)
    k = max(i for i, z in enumerate(anchors) if z["feet"] <= 500)
    anchor = anchors[k]
    grid.consistent(
        n["anchors"] == anchors
        and [[v[0], v[6], v[4]] for v in plan[3:-2]]
        == [
            [who, z["place"], msg["at"] + 6 * i]
            for i, z in enumerate(anchors[1 : k + 1])
            for who in (B, G)
        ],
        "after-handoff travel",
    )
    require(
        plan[-2][2] == "offer-passage"
        and plan[-2][6] == B
        and plan[-2][0] == G
        and plan[-1][2] == "cast:Dimension Door"
        and plan[-1][0] == B
        and plan[-1][7:9] == [G, 4]
        and n["end"] == plan[-1][5] == plan[-2][5] == msg["at"] + 6 * k + 6,
        "premature transfer",
    )
    before = list(p["after"])
    after = list(before)
    after[3] -= 1
    require(
        n["charges"] == [[B, plan[-1][1], n["end"], True, before, after]]
        and n["bardSlots"] == after
        and n["casterSlots"] == n["before"],
        "unauthorised payment",
    )
    (jump,) = n["jumps"]
    grid.consistent(
        jump["ids"] == [B, G]
        and jump["from"] == anchor["place"]
        and jump["offset"] == anchor["vector"]
        and jump["origin"] == sight.site(anchor["place"])
        and jump["destination"] == sight.TARGET
        and jump["feet"] == anchor["feet"]
        and jump["outcome"] == "arrival"
        and n["departure"] == sight.sound(m, p["seed"], anchor["place"], "door"),
        "unpaid chart attempt",
    )
    last = p["last"]
    witness = last["reach"]["specimen"]
    briefing = next(x for x in last["crew"] if x[0] == B)
    require(
        witness
        == dict(
            actor=B,
            at=plan[1][5],
            action=plan[1][1],
            who=H,
            item=A,
            **{"from": briefing[1]}
        )
        and "blue sapphire eyes" in briefing[2]
        and last["party"]
        == [[x, hp, k, place] for x, k, hp, place in p["initial"]["fire"]],
        "sample unseen",
    )
    d = [site.range_to(m, q["world"]["situation"]["ledge"], v) for v in site.WALK]
    obstructed = n["departure"]["heard"]
    status = (
        "shore-alert"
        if obstructed
        else "guide-contact" if min(d[1:]) <= 60 else "installed"
    )
    grid.consistent(
        status == last["stage"]
        and last["companion"] == site.WALK[0]
        and q["world"]["situation"]["ledge"]
        == ([80, 55, 40] if arm == "back" else [85, 55, 40]),
        "different lair",
    )
    if not obstructed:
        alt = int(m == "alternating")
        expected = [
            [dest, 10, odd * alt]
            for dest, odd in (
                ("B13-turn", 0),
                ("B13-cover", 0),
                ("B13-hoard", 1),
                ("B13-cover", 1),
                ("B13-turn", 1),
                (SPOT, 1),
            )
        ]
        grid.consistent(
            [e[2:] for e in last["strides"]]
            == expected[: 3 if status == "guide-contact" else 6],
            "wrong steps",
        )
    if status == "installed":
        deliveries = [x for x in last["completed"] if x[2] == "install"]
        people = {x[0]: x for x in last["completed"] if x[2] == "journey"}
        require(
            len(deliveries) == 2
            and set(people) == set(PEOPLE)
            and last["places"][4:] == [[A, "vane", None], [D, "vane", None]]
            and all(
                x[0] == who
                and x[6] == obj
                and x[5] >= people[who][5]
                and people[who][4] < p["night"]
                and people[who][5] - people[who][4] == 8400
                and x[-1] == [[obj, who, None, "vane"]]
                for x, (who, obj) in zip(deliveries, [(H, A), (G, D)], strict=True)
            ),
            "unpaid delivery",
        )
        (trip,) = last["returnTrip"]
        grid.consistent(
            trip["offset"] == [215, 380, 0]
            and trip["origin"] == sight.TARGET
            and trip["destination"] == sight.HOME
            and trip["ids"] == [B, G],
            "return to wrong endpoint",
        )
        (cost,) = last["debit"]
        require(
            cost[0] == B
            and cost[2]
            and cost[3] == after
            and cost[4][3] + 1 == after[3],
            "different caster",
        )
    else:
        require(
            not last["debit"]
            and not last["returnTrip"]
            and last["places"][5] == [D, "B13-hoard", None],
            "free return or gem",
        )
    return {"result": status}


def check(m, key, q, r):
    arm, plan, ref, seed = key
    before = r["prior"]
    s = r["after"]
    require(
        seed == before["seed"] == q["world"]["seed"]
        and not before["rankEligible"]
        and not before["faults"],
        "different opening",
    )
    if ref is not None:
        field = survey(m, ref, arm, q, r)
        require(
            (s is None) == (field["result"] in ("installed", "shore-alert")),
            "different response",
        )
        if s is None:
            return
    fight(m, q, r)
    paid(s)
    receipts(m, r)
    if plan in ("standard", "down"):
        for seen in s["assistance"]["look"]["watchLog"]:
            event = s["record"]["combat"]["tape"][seen["index"]]
            require(
                event[2] == ("hit" if plan == "standard" else "down"),
                "wrong observer trigger",
            )
