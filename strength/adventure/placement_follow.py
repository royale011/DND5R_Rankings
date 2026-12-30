"""Audit the return separately from acquiring the two stones."""

from . import cavern_fall as fate
from . import courier_audit as cargo
from . import dens_grid as board
from . import grid_policy as grid
from . import harbour_audit as shore
from . import placement_revival as revival
from . import signal_audit as signal
from .field_profiles import require
from .grasp_audit import dice
from .validation import digest


def through(r, op, number):
    charges = r["carrierTest"]["timeline"]
    indices = [i for i, a in enumerate(charges) if a[3] == op]
    return digest([cargo.prefix(r), charges[: indices[number] + 1]])


def flight(r):
    return digest([cargo.prefix(r), r["route"], r["escape"]])


def volley(m, j, r):
    """Both volleys use the same corners. A shouted warning is not a decoded PC signal."""
    q = r["route"]
    esc, z = r["escape"], r["rescue"]
    if not esc:
        require(not z, "untriggered response")
        return 0
    alarm = q["lookout"]["alarm"]
    seen = alarm["reason"] == "open-cargo"
    if seen:
        (eye,) = [
            x for w in q["lookout"]["windows"] for x in w["turns"] if x.get("observed")
        ]
        proof = eye["observed"]
        require(
            q["rushed"]
            and eye["id"] == alarm["id"]
            and eye["at"] == alarm["at"] >= proof["time"]
            and proof["index"] in q["lookout"]["windows"][-1]["trail"]
            and signal.watch.sees(proof["point"], proof["index"]),
            "unobserved warning",
        )
    informed = {a[0] for a in alarm["call"]["listeners"] if a[3]}
    if z["mail"]["cue"]:
        informed.update(
            v["listener"]
            for v in z["mail"]["cue"]["readings"]
            if v["content"] == "meet"
        )
    if not esc["hp"]:
        require(signal.sequence(j, r) == z["order"], "lost turn order")
    require(not z["rankEligible"] and z["at"] < r["first"]["night"], "wrong contact")
    due = min(
        [z["mail"]["order"]["limit"]]
        + [x["at"] + 6 for x in z["news"]["observations"] if not x["public"]]
    )
    require(
        all(x[0] >= due for x in z["moves"] if x[1] == "cleric"),
        "mobilised without information",
    )
    struck = set()
    saved = 0
    for x in [*esc["log"], *z["fire"]]:
        later = "tick" in x
        shooter = x.get("who", x["id"])
        role, n = shooter.split("/")
        points, (_, count, bonus, near, far, nd, sides, add) = shore.foes.PROFILES[role]
        tick = x["tick"] if later else x["turn"]
        no = x["k"] if later else x["j"]
        victim = x["id"] if later else "wizard"
        identity = (later, tick, shooter, no)
        require(0 <= no < count and identity not in struck, "extra attack")
        struck.add(identity)
        origin = alarm["positions"].get(shooter, points[int(n)])
        i = x["i"]
        target = board.TRACK[i]
        dist = board.span(m, origin, target)
        cover = 0
        if role.startswith("cave-"):
            require(shooter in informed or seen, "unknown signal")
            lines = shore.corners(tuple(origin), tuple(target))
            grid.consistent(80 <= i < 111 and lines > 0, "blocked B2 shot")
            cover = 0 if lines == 4 else 2 if lines >= 2 else 5
        else:
            grid.consistent(signal.watch.sees(origin, i), "no sight from B6")
        grid.consistent(
            dist == x["feet" if later else "dist"] <= far and x["cover"] == cover,
            "different sight or cover",
        )
        unit = next(a for a in r["released"] if a["id"] == victim)
        ac = 18 if "/" in unit["role"] else 11
        dim = x.get("dim", False)
        prone = x.get("prone", False)
        low = (dist > near or dist <= 5 or prone or dim) and not (prone and dist <= 5)
        key = (
            f"signal/{tick}/{shooter}/{victim}/{no}"
            if later
            else f"bearing/alarm/{tick}/{shooter}/{no}"
        )

        def roll(label, times, s, key=key):
            return [dice(r["seed"], key + "/" + label, k + 1, s) for k in range(times)]

        ds = roll("check" if later else "attack", 1 + int(low), 20)
        face = min(ds)
        base = x["base" if later else "ac"]
        allowed = {10 + unit["stats"][1]} if later else set()
        if victim == "wizard":
            allowed.add(ac)
        require(base - cover in allowed and ds == x["ds"], "incorrect armor or dice")
        if later:
            require(
                x["from"] == origin and x["at"] == z["rounds"][tick - 1][1] and not dim,
                "wrong target or time",
            )
        else:
            require(face + bonus == x["total"] and not x["paid"], "ineligible reaction")
        hit = face == 20 or (face != 1 and face + bonus >= base)
        saved += int(1 < face < 20 and base - cover <= face + bonus < base)
        times = int(hit) * (1 + int(face == 20))
        normal = roll("base" if later else "damage", nd * times, sides)
        extra = roll(
            "extra" if later else "poison",
            6 * times if role == "vault-assassin" else 0,
            6,
        )
        harm = sum(normal + extra) + add * int(hit)
        if not later:
            require(hit == bool(x["damage"]), "wrong hit")
        y = x if later else x["damage"]
        if y:
            hp, temp = y["before"][:2]
            require(
                hp > 0
                and [normal, extra, harm]
                == [y["normal"], y["extra"], y["amount" if later else "value"]]
                and y["after"][:2]
                == [max(0, hp - max(0, harm - temp)), max(0, temp - harm)],
                "wrong damage",
            )
    return saved


def hide(r, attempt):
    q = r["route"]
    turns = q["turns"]
    marks = {a[1]: a for a in r["carrierTest"]["timeline"]}
    trials = [x for x in q["hides"] if x["i"] == 45]
    if attempt != "window":
        require(len(trials) == (3 if attempt == "hide" else 2), "wrong retry budget")
    for n, x in enumerate(trials, 1):
        d = dice(r["seed"], "outbound/cover", n, 20)
        t = x["at"]
        require(
            (x["mod"], x["extra"], x["dice"]) == (5, 0, [d])
            and x["dc"] == (d + 5 if d >= 10 else None)
            and (n == len(trials) or x["dc"] is None)
            and t == trials[0]["at"] + 6 * (n - 1)
            and marks[x["id"]][2:6] == ["wizard", "wing-hide", "main", t]
            and [t, 45, 45, 0, 60] in turns,
            "free or speculative retry",
        )
    require(
        bool(q["rushed"]) == (not trials[-1]["dc"])
        and any(
            x[0] == trials[-1]["at"] + 6 and x[1] == 45 and x[2] > 45 for x in turns
        ),
        "stopped clock",
    )
    return through(r, "wing-hide", len(q["hides"]) - len(trials) + 1)


def rise(k, r):
    q = r["route"]
    link = q["second"]
    before = link["previous"]
    verify = fate.review(k[0], {"seed": r["seed"], "route": before}, k[-1] == "spores")
    clock = link["clockAtWake"]
    recovery = link["fall"]
    saves = "|".join(
        f"{t}/{event['face']}/{int(old[-1])}"
        for t, op, event, old, _ in recovery["events"]
        if op == "save"
    )
    require(
        verify["condition"] == "awake"
        and not recovery["faults"]
        and recovery["wake"] == "immediate"
        and saves == verify["saves"]
        and saves.split("|")[-1] == f"{clock}/20/0"
        and not verify["acid"],
        "false self-recovery",
    )
    uses = before["wild"]
    slots = before["after"][:]
    trade = link["trade"]
    if not uses:
        require(
            slots[0] > 0
            and trade
            == {
                "at": clock,
                "rank": 1,
                "slot": slots[0],
                "after": slots[0] - 1,
                "wild": 1,
                "source": revival.grant()["sourceId"],
            },
            "unpaid Wild Resurgence",
        )
        slots[0] -= 1
        uses += 1
    require(
        bool(trade) == (not before["wild"])
        and recovery["slots"] == slots == r["final"][0]["slots"]
        and recovery["wild"] == uses - 1 == r["final"][0]["wild"],
        "invalid slots or shape",
    )
    actions = [(x[2], x[3]) for x in recovery["receipts"]]
    require(
        actions[:4]
        == [
            ("scout-stand", "movement"),
            ("wing-shift", "bonus"),
            ("retrieve-fallen", "free"),
            ("scout-lift", "movement"),
        ]
        and recovery["receipts"][2][1] == link["picked"]
        and recovery["receipts"][3][1] == recovery["lift"],
        "invalid re-entry",
    )
    idx = before["i"]
    logs = iter(q["legs"][len(before["legs"]) :])
    for t, start, end, spent, limit in q["turns"][len(before["turns"]) :]:
        if start >= 45:
            break
        grid.consistent(
            start == idx and t >= clock and start < end <= 45, "wrong recovery point"
        )
        paid = 15 + verify["height"] + 5 * verify["overlap"] if t == clock else 0
        phase = 0
        while idx < end:
            i, at, _, ft, odd, total = next(logs)

            def point(i):
                return [*board.TRACK[i][:2], 10 if 18 <= i <= 35 else 5]

            cost, phase = board.price(k[0], point(idx), point(i), phase)
            paid += cost
            grid.consistent(
                i == idx + 1 and (at, ft, odd, total) == (t, cost, phase, paid),
                "invalid second flight",
            )
            idx = i
        grid.consistent(
            spent == paid <= limit
            and limit
            == 60
            * (
                1
                + sum(
                    a[0] == t and a[2:5] == ["wizard", "dash", "main"]
                    for a in r["carrierTest"]["timeline"]
                )
            ),
            "unpaid second move",
        )
    require(
        (idx == 45 or "again" in link)
        and ("again" in link) == (q["outcome"] == "second-drop"),
        "missing second fall",
    )
    return digest({key: x for key, x in before.items() if key != "second"})


def transfer(m, r):
    """Audit the new custody transitions without changing the prior all-four-party ledger."""
    z = r["carrierTest"]
    sites = {u["id"]: u["where"] for u in r["released"]}
    home = {x["id"]: x["where"] for x in r["final"]}
    party = {x["id"]: x for x in r["final"]}
    items = {"B6-gem": ("cove", "rogue"), "B13-gem": ("B13-hoard", None)}

    def manifest():
        return [[i, *site] for i, site in items.items()]

    escort = z.get("escort", False)
    group = {"cleric", "rogue"} if escort else set(sites)
    if escort:
        patient = r["rescue"]["people"][0]
        require(
            r["rescue"]["status"] == "safe"
            and patient["stable"]
            and not (patient["dead"] or patient["hp"])
            and party["warlock"]["hp"] > 0
            and set(home.values()) == {"cove"},
            "no safe companion",
        )
    moved = set()
    charges = set()
    installed = set()
    picked = None
    loose = None
    recovered = set()
    for t, token, who, op, ch, start, _, changes in z["timeline"]:
        if ch in ("main", "bonus", "free"):
            require((t, who, ch) not in charges, "double action")
            charges.add((t, who, ch))
        if op == "journey":
            if not moved:
                require(
                    sites == home
                    and manifest() == z["before"]
                    and all(
                        site == "cove" and owner in group
                        for site, owner in items.values()
                    ),
                    "missing party or stone",
                )
            require(
                who in group - moved
                and party[who]["hp"] > 0
                and start == z["depart"] < r["first"]["night"]
                and t == z["returned"] == start + 8400,
                "wrong courier",
            )
            moved.add(who)
        for item, a, b, u, v in changes:
            if item in sites:
                require(sites[item] == a and not u and not v, "jumped")
                sites[item] = b
                continue
            require(items[item] == (a, u), "lost object")
            if u != v:
                if op == "haul-pick":
                    require(
                        item == "B13-gem"
                        and not u
                        and v == who == "wizard"
                        and token == z["room"]["carry"]
                        and a == "B13-hoard",
                        "uncertain origin",
                    )
                elif op == "haul-drop":
                    require(
                        item == "B13-gem"
                        and u == "wizard"
                        and not v
                        and a == b == sites[u]
                        and loose is None,
                        "unobserved loss",
                    )
                    loose = a
                elif op in ("recover-gem", "retrieve-fallen"):
                    require(
                        token not in recovered
                        and loose == a
                        and item == "B13-gem"
                        and not u
                        and v == who
                        and b == sites[who]
                        and ch == "free",
                        "free recovery",
                    )
                    recovered.add(token)
                    loose = None
                    picked = who
                    if op == "retrieve-fallen":
                        require(
                            who == "wizard"
                            and a == b
                            and token == r["route"]["second"]["picked"],
                            "remote recovery",
                        )
                    else:
                        bark = r["rescue"]["aid"]["bark"]
                        (e,) = [e for e in bark if e["op"] == op and e["id"] == token]
                        require(
                            e["at"] == t
                            and [a, b, who] == [e["from"], e["to"], e["who"]]
                            and 0 < e["burden"] <= e["capacity"],
                            "overloaded helper",
                        )
                        if who == "cleric":
                            i, j = (int(s.split("/")[1]) for s in (a, b))
                            grid.consistent(
                                j == i + 1
                                and board.span(m, board.TRACK[i], board.TRACK[j]) <= 5
                                and shore.visual(i, j, True),
                                "outside reach",
                            )
                            earlier = bark[: bark.index(e)]
                            require(
                                (e["burden"], e["capacity"]) == (193, 240)
                                and sites["wizard"] == a
                                and any(
                                    x["op"] == "sight"
                                    and x["found"] == i
                                    and shore.visual(x["from"], i, True)
                                    for x in earlier
                                )
                                and any(x.get("stable") for x in earlier),
                                "unknown drop or unstable ally",
                            )
                        else:
                            require(a == b and who == "wizard", "unexpected courier")
                else:
                    require(
                        op == "install"
                        and moved == group
                        and who == u
                        and v is None
                        and a == b == "vane"
                        and item not in installed
                        and ch == "free"
                        and t >= z["returned"],
                        "invalid installation",
                    )
                    installed.add(item)
            items[item] = (b, v)
        require(
            all(not owner or sites[owner] == place for place, owner in items.values()),
            "orphan stone",
        )
    require(
        manifest() == z["after"]
        and bool(z["installed"]) == (len(installed) == 2) == bool(moved)
        and (not moved or group == moved)
        and ("travellers" not in z or set(z["travellers"]) == moved)
        and (moved or (home == sites and manifest() == z["before"])),
        "false return",
    )
    return picked or ""


def appointment(k, r):
    """Use the agreed five minutes, leaving time to fly out without a Dash."""
    q = r["route"]
    orders = [x for x in r["carrierTest"]["timeline"] if x[3] == "signal-agree"]
    (order,) = orders
    due = order[0] + 300
    start = next(x["at"] for x in q["hides"] if x["i"] == 45)
    path = q["legs"][: board.COVE - 45]
    price = sum(x[3] for x in path)
    reserve = 6 * ((price + 59) // 60)
    limit = (due - start - reserve) // 6
    require(
        [x[0] for x in path] == list(range(board.COVE - 1, 44, -1))
        and q["clockPlan"]
        == {
            "order": order[1],
            "due": due,
            "path": price,
            "start": start,
            "reserve": reserve,
            "limit": limit,
        },
        "mispriced clock",
    )
    attempts = [x for x in q["hides"] if x["i"] == 45]
    require(
        2 < len(attempts) <= limit and (attempts[-1]["dc"] or len(attempts) == limit),
        "unearned extra attempt",
    )
    for enemy in (0, 1):
        posts = [a for a in q["watch"] if a["i"] == 45 and a["k"] == enemy]
        earlier = start - 6 * int(q["join"]["first"])
        require(
            [x["at"] for x in posts]
            == [earlier + 6 * n for n in range(len(attempts) + 1)],
            "missed enemy turn",
        )
        for e in posts:
            location = e["trail"]["cells"][-1] if e["trail"] else e["from"]
            grid.consistent(
                not board.visible(k[0], location, 2, (*board.TRACK[45][:2], 5), 1000),
                "no cover for retry",
            )
            require(not e["hit"] and not e.get("melee"), "ignored pursuit")
    return {
        "start": start,
        "due": due,
        "budget": limit,
        "distance": price,
        "reserve": reserve,
        "tries": len(attempts),
        "dc": attempts[-1]["dc"],
        "pass": q["at"],
        "at": r["carrierTest"]["at"],
    }


def sighting(r):
    q = r["route"]
    (w,) = [w for w in q["lookout"]["windows"] if w["dir"] == 1]
    return digest(
        [
            through(r, "wing-hide", -1),
            q["hides"],
            q["legs"][
                : 1 + max(i for i, x in enumerate(q["legs"]) if x[0] == w["turnEnd"])
            ],
            q["watch"],
            {
                k: w[k]
                for k in ("at", "dc", "turnEnd", "trail", "repeat", "observer", "i")
            },
        ]
    )


def witness(k, r):
    q = r["route"]
    (window,) = [w for w in q["lookout"]["windows"] if w["dir"] == 1]
    alarm = q["lookout"]["alarm"]
    require(
        15 <= window["dc"] == q["hides"][-1]["dc"] <= 16 and not q.get("rushed"),
        "undetected bird",
    )
    if not alarm:
        return ""
    if alarm["reason"] == "seen-cargo":
        row = window["turns"][-1]
        report = row["observed"]
        origin = alarm["positions"][alarm["id"]]
        i = window["turnEnd"]
        require(
            alarm["id"] == window["observer"] == row["id"]
            and row["action"] == "search"
            and report == {"index": i, "point": origin, "time": row["at"]}
            and row["at"] == alarm["at"] >= window["at"]
            and row["see"],
            "unpaid observation",
        )
        grid.consistent(
            signal.watch.sees(origin, i)
            and row["feet"] == board.span(k[0], origin, board.TRACK[i]),
            "no view of claws",
        )
    return alarm["reason"]
