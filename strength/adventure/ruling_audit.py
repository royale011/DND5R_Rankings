"""Independent checks of payments, motion, intervening custody and actual receipt."""

from . import grid_policy as grid
from . import museum_arrival as arrival
from . import ruling_flight as air
from .chain_catalog import require
from .museum_floor import die

EGG = arrival.EGG
SEAT = "658d1385f58baeceefdc5529734619ceba47d22614bac4a2bb4ca4c199ff2789"
STUDY = "f055ebbd63a5db7b8a5625f5ce102554a982f490ba054db7d3ae957495c934b7"
EDITION = "787839610147dcfa4a342fe019afc03abf6af547a34621a5cb50e1fbc063df98"


def movement(mode, key, row):
    seed, n, name = key
    plan = air.PLANS[name]
    if plan.grab == "blocked":
        require(not row["events"] and row["at"] is None, "illegal carrier")
        return
    alt = mode == "alternating"
    pos = air.grid.INSIDE
    first = plan.entry == "stand"
    route = air.path(plan.climb)
    incoming = 0 if first else (30 if alt else 25)
    full = incoming
    last = 0
    acted = False
    used = set()
    # A readied shot on emergence can precede the move summary.
    when = {}
    for t, verb, *a in row["events"]:
        if verb == "take":
            require(not acted and a == [plan.grab], "second pickup")
            acted = True
        elif verb == "move":
            i, end, budget, spent, location = a
            require(
                acted and i == last and i < end <= len(route) and t not in when,
                "jumped step",
            )
            expected = 120 if i else 120 - incoming - 60 * int(plan.grab == "secure")
            require(
                expected == budget and spent <= budget,
                "action spent on both grip and Dash",
            )
            costs = diags = 0
            for e in route[i:end]:
                diffs = [abs(x - y) for x, y in zip(e.to, pos, strict=True)]
                grid.consistent(max(diffs) == 1 and e.factor == 1, "teleport")
                if e.part == "east aisle":
                    grid.consistent(e.to[0] == -1 and 0 <= e.to[2] <= 5, "ceiling")
                if e.part == "V14":
                    grid.consistent(e.to[2] == 2, "hall crossing")
                costs += 5
                diags += int(sum(diffs) > 1)
                pos = e.to
            costs += 5 * (diags // 2) if alt else 0
            grid.consistent(spent == costs and pos == location, "wrong debit")
            last = end
            full += spent
            when[t] = pos
    require(
        acted
        and full == row["feet"]
        and len(when) == row["moves"]
        and pos == row["location"],
        "movement ledger",
    )
    for t, verb, *a in row["events"]:
        if verb != "spear":
            continue
        who, start, to, how, dist, rolls, hit, ac = a
        impact = (
            air.grid.INSIDE
            if who == "west"
            else (-1, 6, 2)
            if how == "ready"
            else when[t]
        )
        require(
            who not in used
            and impact == to
            and (
                how != "ready"
                or (plan.post == "warning" and who != "west")
                or (who == "west" and any(e[1] == "watch-stand" for e in row["events"]))
            ),
            "missing sight or spent spear",
        )
        used.add(who)
        sides = sorted(abs(x - y) for x, y in zip(start, to, strict=True))
        grid.consistent(
            dist == 5 * (sides[2] + (sides[1] // 2 if alt else 0)) and 0 < dist <= 60,
            "throw range",
        )
        require(
            ac == (14 if plan.protection else 11)
            and rolls
            == [die(seed, n, f"spear/{who}/{i}") for i in range(1 + int(dist > 20))]
            and hit == (min(rolls) + 3 >= ac),
            "unearned protection or disadvantage",
        )
    require(
        (row["stop"] == "street") == (pos == air.grid.GARDEN),
        "missed delivery location",
    )


def validate(q, v, cards, driver):
    e = q["expedition"]
    g = v["gate"]
    actor = e["prep"]["runner"]
    courier = e["prep"]["street"]
    plan = air.PLANS[q["method"]]
    paid = plan.targets
    fourth = q["team"] == "patrol"
    study = e.get("study")
    recovered = 0
    rests = [z for z in v["transitions"] if z[2] == "short-rest"]
    if study:
        rec = g["study"]
        book = rec["book"]
        have = study["holder"] == actor
        finished = have and study["start"] + 3600 <= study["end"]
        recovered = int(finished)
        require(
            book["holder"] == study["holder"]
            and book["at"] == ("bay" if have else "pane")
            and any(
                z[0] <= study["start"] and ["folio", "bay", actor] in z[3]
                for z in v["transitions"]
            )
            == have
            and rec["used"] is finished
            and rec["rests"] == recovered
            and rests
            == ([[study["start"] + 3600, actor, "short-rest", []]] if finished else []),
            "ineligible recovery",
        )
        if finished:
            require(
                not any(
                    z[1] == actor
                    and study["start"] < z[0] <= study["start"] + 3600
                    and z[2] != "short-rest"
                    for z in v["transitions"]
                ),
                "interrupted study",
            )
    else:
        require(not rests, "invented short rest")
    require(
        v["q"] == q
        and not v["dead"]
        and not v["rankEligible"]
        and v["edition"] == (SEAT if fourth else STUDY if study else EDITION)
        and v["driver"] == driver,
        "wrong native trial",
    )
    require(
        actor == ("examined" if fourth else "one")
        and g["admission"]
        == {
            "payment": [[s, 6 * i, 2 - i] for i, s in enumerate(paid, 1)],
            "remaining": 2 - len(paid),
            "lead": 4206 + 6 * len(paid),
        }
        and v["body"][0 if fourth else 1][0:2] == [actor, "bay"]
        and v["body"][0 if fourth else 1][3][0] == 2 - len(paid) + recovered
        and e["targets"] == paid
        and e["casting"]["slots"] == [2, 2]
        and e["cut"] + 18 < 8 * 3600,
        "admission cost or expiry",
    )
    require(
        [(r["id"], r["at"]) for r in g["watch"]]
        == [("predators-guard", "east-aisle"), ("predators-partner", "east-aisle")],
        "wrong watch",
    )
    if fourth:
        from . import museum_outfit as gear

        p = e["prep"]
        roster = gear.roster(q)
        require(
            (roster[actor], roster[p["agent"]], roster[courier])
            == ("Wizard", "Bard", "Paladin")
            and p["resources"] == gear.budget(q, "class", True)
            and p["resources"]["spent"] == 3700 <= p["resources"]["cash"] == 4000,
            "wrong kit or role",
        )
        seq = [
            r
            for r in v["transitions"]
            if r[2] in ("survey-vent", "compare-exits", "stay-upstairs")
        ]
        require(
            [z[1:3] for z in seq]
            == [
                [actor, "survey-vent"],
                [actor, "compare-exits"],
                [p["agent"], "stay-upstairs"],
            ]
            and ["bought-kit", "V15", p["agent"]] in seq[2][3]
            and seq[0][0] + 180 <= seq[1][0] < seq[2][0] < 3600
            and any(row[1] == "investigate" and row[-1] for row in v["check"]),
            "unknown route",
        )
        actions = [
            z[0]
            for z in v["transitions"]
            if z[2] == "prepare-exit" and z[1] == p["agent"]
        ]
        require(
            actions == [z[0] for z in p["actions"]]
            and actions[-1] == p["at"]
            and g["picked"]
            and g["lifted"]
            and g["fixed"]
            and p["actions"]
            == gear.prepare(q, q["repeat"], cards, "class", False)["actions"],
            "unpaid opening",
        )
    else:
        arrival.prep(q, v, cards)
    events = v["transitions"]
    steps = [r for r in events if r[2] == "roof-step"]
    require(
        g["progress"] == len(steps) == len(e["path"]) and g["clearance"],
        "incomplete route",
    )
    room = "pocket"
    holder = None
    where = "gallery"
    released = None
    road = [
        "gallery",
        "vent",
        "east-aisle",
        "upper-hall",
        "stair",
        "loft",
        "pane",
        "roof",
        "rim",
    ]
    if plan.entry == "door":
        road.insert(0, "bay")
    last = 7500
    for (t, kind, to), change, log in zip(
        e["path"], steps, g["milestones"], strict=True
    ):
        require(
            last <= t <= e["cut"]
            and change[:3] == [t, None, "roof-step"]
            and log == {"t": t, "from": room, "to": to, "key": kind},
            "impossible order",
        )
        last = t
        updates = change[3]
        if kind in ("launch", "step"):
            require(
                (kind == "launch") == (room == "pocket")
                and to == road.pop(0)
                and ["owl", to, None] in updates
                and (to != "roof" or t >= e["prep"]["at"]),
                "missing bird or exit",
            )
            room = to
            if to not in ("bay", "gallery"):
                require(holder == "owl" and [EGG, to, holder] in updates, "lost cargo")
                where = to
        elif kind == "take":
            require(
                where == room == "gallery"
                and holder is None
                and [EGG, room, "owl"] in updates,
                "pickup",
            )
            holder = "owl"
        elif kind == "lose":
            require(
                room == where
                and holder == "owl"
                and [EGG, where, None] in updates
                and ["owl", "vanished", None] in updates,
                "physical loss",
            )
            holder = None
            room = "vanished"
        elif kind == "secure":
            s = e["recovery"]
            walk = [s["start"]] + s["walk"]
            require(
                room == "vanished"
                and holder is None
                and s["at"] == t
                and s["feet"] == 5 * (len(walk) - 1) <= 30
                and all(
                    sum(abs(a - b) for a, b in zip(u, v, strict=True)) == 1
                    for u, v in zip(walk, walk[1:])
                )
                and max(abs(a - b) for a, b in zip(walk[-1], s["ground"], strict=True))
                <= 1
                and to == s["who"]
                and updates == [[EGG, where, to]],
                "guard too far or occupied",
            )
            holder = to
        else:
            require(
                kind == "release"
                and not road
                and holder == "owl"
                and where == room == "rim"
                and [EGG, "street", None] in updates
                and ["owl", "street", None] in updates,
                "not over street",
            )
            released = t
            holder = None
            where = "street"
    require(
        (released is not None) == (e["stop"] == "street")
        and (e["recovery"] is not None) == e["stop"].startswith("dropped-"),
        "wrong stop",
    )
    after = [r for r in events if r[0] > e["cut"]]
    if released and q.get("control") != "nobody":
        require(
            after[0]
            == [released + 6, courier, "recover-egg", [[EGG, "street", courier]]],
            "no actual pickup",
        )
        holder = courier
        if "control" not in q:
            for i, room in enumerate(("alley", "quill-entry", "quill-room"), 1):
                w, o = after[2 * i - 1 : 2 * i + 1]
                require(
                    w[:3] == [released + 12 * i, courier, "walk"]
                    and [courier, room, None] in w[3]
                    and [EGG, room, courier] in w[3]
                    and o[:3] == [w[0] + 6, courier, "observe"],
                    "unknown recipient or abandoned egg",
                )
            where = "quill-room"
            holder = "recipient"
            require(
                len(after) == 8
                and after[-1]
                == [released + 54, courier, "receipt", [[EGG, where, holder]]]
                and v["receiver"]["at"] == where == v["box"]["at"]
                and v["box"]["holder"] == holder
                and v["at"] == released + 54 < 16200,
                "late or false receipt",
            )
        else:
            require(len(after) == 1, "no identification")
    else:
        require(not after, "phantom pickup")
    award = v["award"]
    delivered = holder == "recipient"
    require(
        (v["stone"]["holder"], v["stone"]["at"]) == (holder, where)
        and award["handoff"] == (75 if delivered else None)
        and bool(award["event"]) == delivered
        and award["free"] is None
        and award["total"] is None
        and not award["rankEligible"],
        "unsupported score",
    )
    return holder
