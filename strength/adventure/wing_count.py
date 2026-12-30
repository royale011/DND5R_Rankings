"""Independent identity, action, movement, threat and report checks."""

from collections import Counter
from itertools import pairwise

from . import dens_grid as board
from . import dens_survey as sight
from . import grid_policy as grid
from . import wing_audit as carry
from . import wing_staff as staff
from .field_profiles import require
from .grasp_audit import dice
from .perch_audit import B, G, W

PWT = "Pass without Trace"
POINTS = [[165, 90, 5], [165, 90, 0], [160, 90, 0], [165, 90, 0], [165, 90, 5]]


def roll(seed, key, ordinal=1, sides=20):
    return dice(seed, key, ordinal, sides)


def budget(m, r):
    # Replay from the actual location of the last paid step, not an end point.
    cells = iter(r["legs"])
    marks = iter(r.get("marks", []))
    pts = iter(pairwise(POINTS))
    shift = r["report"]["state"]
    moving = [a for a in r["actions"] if a[3] in ("wing-fly", "wing-mark", "dash")]
    require(len(moving) == len({v[0] for v in moving}), "duplicate travel")
    now = shift["at"]
    i = board.COVE
    start = now
    delta = -1
    at_mark = False
    body = []
    receipts = iter(moving)
    op = next(receipts, None)
    for t, u, end, cost, cap in r["turns"]:
        require(
            i == u and t >= now + 6 and t < shift["until"] and (t - start) % 6 == 0,
            "out-of-turn motion",
        )
        now = t
        paid = odd = 0
        allowed = 60
        while op and op[1] == t:
            tx, _, who, kind, ch, to = op
            require(who == W, "wrong traveller")
            if kind == "dash":
                require(ch == "main" and allowed == 60, "second dash")
                allowed += 60
            elif kind == "wing-mark":
                x = next(marks)
                a, b = next(pts)
                require(
                    i == 2
                    and ch == "movement"
                    and x["at"] == t
                    and x["id"] == tx
                    and a == x["from"]
                    and b == to == x["to"],
                    "teleported to anchor",
                )
                grid.consistent(
                    board.travel(m, [a, b]) == (5, 0)
                    and x["budget"] == allowed
                    and x["paid"] == paid + 5 <= allowed,
                    "unpaid survey",
                )
                paid += 5
                if b == list(sight.ENTRY):
                    at_mark = True
                if b == POINTS[-1]:
                    delta = 1
            else:
                rec = next(cells)
                j = i + delta
                a = sight.point(i, True)
                b = sight.point(j, True)
                charge, odd = board.price(m, a, b, odd)
                paid += charge
                require(
                    ch == "movement"
                    and to == board.ZONES[j]
                    and rec == [j, t, tx, charge, odd, paid],
                    "broken step",
                )
                grid.consistent(
                    2 <= j <= board.COVE
                    and paid <= allowed
                    and (
                        max(i, j) > board.WEST
                        or not any(board.wall(p) for p in board.sweep(a, b))
                    ),
                    "unpaid or clipped move",
                )
                i = j
                if i == 16 and "marks" not in r:
                    delta = 1
                body.append(i)
            op = next(receipts, None)
        grid.consistent(end == i and cost == paid <= cap == allowed, "unpaid flight")
    require(
        op is None
        and next(cells, None) is None
        and next(marks, None) is None
        and i == r["i"],
        "unmatched travel",
    )
    if at_mark:
        require(next(pts, None) is None and len(r["marks"]) == 4, "incomplete landing")
    return body


def watches(m, seed, r, cfg):
    role = r["before"]["identity"]
    wizard = role == staff.AU
    hp = r["before"]["hp"]
    temp = r["report"]["state"]["temp"]
    focus = "Polymorph" if wizard else PWT if cfg["quiet"] else None
    join = r["join"]
    if not join:
        require(
            not r["watch"] and not r["picture"] and hp == r["hp"], "premature contact"
        )
        return focus
    spots = [[x * 5, y * 5, 0] for x, y in board.MAP["sentries"]]
    faces = [roll(seed, "inbound/hero", j) for j in (1, 2)]
    enemy = roll(seed, "inbound/foe")
    initiative = 1 + (min(faces) if cfg["surprise"] else faces[0])
    first = initiative > enemy + 4
    entered = next(v for v in r["legs"] if v[0] == board.END)
    require(
        join
        == {
            "at": entered[1],
            "i": 30,
            "faces": faces,
            "enemy": enemy,
            "hero": initiative,
            "foe": enemy + 4,
            "first": first,
        },
        "initiative change",
    )
    last = [None, None]
    charged = [True, True]
    flight = iter(r["legs"])
    step = next(flight, None)
    wave = int(first)
    k = 0
    here = None
    for v in r["watch"]:
        require(
            v["round"] == wave
            and v["k"] == k
            and v["from"] == spots[k]
            and v["at"] == entered[1] + 6 * (wave + int(not first))
            and hp > 0,
            "extra guardian turn",
        )
        while step and step[1] <= entered[1] + 6 * wave:
            here = step[0]
            if here <= 30 or any(x is not None for x in last):
                for j, g in enumerate(spots):
                    if board.visible(m, g, 2, sight.point(here, True), 60):
                        last[j] = here
            step = next(flight, None)
        grid.consistent(
            here == v["i"] and v["last"] == last[k], "following an unseen target"
        )
        tag = f"wing/{wave}/{k}"
        face = None if charged[k] else roll(seed, tag + "/recharge", 1, 6)
        require(face == v["recharge"], "unearned recharge")
        charged[k] = face is None or face >= 5
        target = sight.point(here, not wizard or bool(temp))
        should = (
            last[k] is not None
            and not cfg["hold"]
            and not board.visible(m, spots[k], 2, target, 60)
        )
        trial = v["trail"]
        grid.consistent(bool(trial) == should, "different sentry response")
        if trial:
            path = trial["cells"]
            grid.consistent(
                path[0] == spots[k]
                and board.travel(m, path, 2) == (trial["feet"], trial["carry"])
                and trial["feet"] <= 40 == trial["budget"]
                and not trial["cut"],
                "illegal approach",
            )
            for x, y in pairwise(path):
                grid.consistent(
                    all(
                        not board.water(t) and t not in board.squares(spots[1 - k], 2)
                        for j in board.sweep(x, y)
                        for t in board.squares(j, 2)
                    ),
                    "crossed acid or another sentry",
                )
            spots[k] = path[-1]
        can = board.visible(m, spots[k], 2, target, 60) and last[k] is not None
        if can:
            last[k] = here
        hit = v["hit"]
        grid.consistent(bool(hit) == (can and charged[k]), "blind fire")
        if hit:
            charged[k] = False
            addr = "inbound" if wave == 0 else f"owl/reply/{k}" if wave == 1 else tag
            mod = 6 if wizard and temp == 0 else 4 if role == staff.MOON else -1
            d = roll(seed, addr + "/save")
            ds = [roll(seed, addr + "/damage", i, 6) for i in range(1, 9)]
            fail = d + mod < 15
            amount = sum(ds) // (1 if fail else 2)
            calc = {
                "before": hp,
                "buffer": temp,
                "d": d,
                "ds": ds,
                "score": mod,
                "amount": amount,
                "fail": fail,
                "con": focus,
            }
            if wizard:
                focus = None
            elif focus:
                dc = max(10, amount // 2)
                test = roll(seed, addr + "/con")
                calc["test"] = {"dc": dc, "r": test, "score": mod}
                if test + mod < dc:
                    focus = None
            hp = max(0, hp - max(0, amount - temp))
            temp = max(0, temp - amount)
            if not hp:
                focus = None
            calc.update(after=hp, temp=temp, focus=focus)
            require(calc == hit, "damage, form, or concentration drift")
        wave += int(k == 1)
        k = 1 - k
    require(hp == r["hp"] and r["watch"] and (not hp or not k), "truncated turn")
    if hp and wizard:
        require(r["jump"] and r["at"] >= r["jump"]["at"] and r["temp"] == 0, "no exit")
        focus = None
    else:
        require(r["temp"] == temp, "temporary hp reset")
    return focus


def discipline(m, seed, r, opts):
    role = r["before"]["identity"]
    wizard = role == staff.AU
    shift = r["report"]["state"]
    slots = r["before"]["slots"]
    require(
        (r["before"]["hp"], r["before"]["wild"], slots)
        == (62 if wizard else 73, 0 if wizard else 3, [4, 3, 3, 3, 2, 0, 0, 0, 0])
        and r["rest"][0][:3] == ["long-rest", 28800, True],
        "unearned opening",
    )
    acts = {a[0]: a for a in r["actions"]}
    require(
        len(acts) == len(r["actions"]) and all(a[2] in (W, G) for a in acts.values()),
        "unbound actor",
    )
    prices = iter(r["spells"])

    def pay(id_, rank, name):
        tx = acts[id_]
        left = carry.spell(slots, rank)
        require(
            tx[3] == name
            and tx[4] == "main"
            and next(prices) == [id_, W, tx[1], True, slots, left],
            "wrong charge",
        )
        return left

    cover = r["report"]["cover"]
    require(bool(cover) == opts["quiet"], "missing preparation")
    if cover:
        require(
            PWT in r["before"]["known"]
            and cover["until"] == cover["at"] + 3600
            and not wizard,
            "unavailable aura",
        )
        slots = pay(cover["id"], 2, "wing-quiet")
    allowed = (opts["free"] and opts["modify"]) if wizard else opts["known"]
    require(allowed == bool(shift), "imagined power")
    if not shift:
        require(
            r["outcome"] == "no-grant"
            and not r["legs"]
            and r["wild"] == r["before"]["wild"]
            and not r["jump"]
            and not r["spells"],
            "free form",
        )
        return
    temp = 1 if wizard else 30 if role == staff.MOON else 10
    require(
        shift["source"] == staff.refs(role)[1]["sourceId"]
        and shift["form"] == "Owl"
        and shift["temp"] == temp
        and shift["mental"] == ([5, 1, -1] if wizard else [1, 5, 0])
        and shift["wild"] == ([0, 0] if wizard else [3, 2])
        and r["wild"] == shift["wild"][1]
        and shift["free"] == shift["modify"] == ([1, 0] if wizard else None)
        and shift["until"] - shift["at"] == (3600 if wizard else 18000)
        and acts[shift["id"]][1:]
        == [shift["at"], W, "wing-shift", "main" if wizard else "bonus", None],
        "unearned feature",
    )
    trail = budget(m, r)
    focus = watches(m, seed, r, opts)
    require(r["focus"] == focus, "lost concentration")
    attempts = Counter()
    done = set()
    for hide in r["hides"]:
        where = hide["i"]
        attempts[where] += 1
        key = ("in" if where == board.COVE else "out") + "bound/cover"
        d = roll(seed, key, attempts[where])
        extra = 10 if (opts["quiet"] if where == board.COVE else focus == PWT) else 0
        total = d + 5 + extra
        require(
            where in (45, board.COVE)
            and where not in done
            and attempts[where] <= 2
            and acts[hide["id"]][1:5] == [hide["at"], W, "wing-hide", "main"]
            and hide["dice"] == [d]
            and hide["mod"] == 5
            and hide["extra"] == extra
            and hide["dc"] == (total if total >= 15 else None),
            "reroll after success or missing stealth cost",
        )
        if total >= 15:
            done.add(where)
    if r["jump"]:
        tx = r["jump"]
        require(
            wizard
            and "Dimension Door" in r["before"]["known"]
            and tx["rank"] == 4
            and r["location"] == "cove",
            "borrowed exit",
        )
        grid.consistent(
            tx["feet"] == board.span(m, board.TRACK[r["i"]], board.TRACK[-1]) <= 500,
            "impossible exit",
        )
        slots = pay(tx["id"], 4, "wing-return")
    require(next(prices, None) is None and slots == r["after"], "unpriced spell")
    require((16 in trail) == bool(r["picture"]), "unseen gate")
    if r["picture"]:
        p = r["picture"]
        require(
            (p["owner"], p["i"], p["place"]) == (W, 16, "B13-entry")
            and acts[p["id"]][1:4] == [p["at"], W, "wing-fly"]
            and sight.central(16),
            "different observer",
        )
    if r["outcome"] == "reported":
        info = r["picture"]["report"]
        require(
            r["hp"]
            and r["location"] == "cove"
            and not r["report"]["active"]
            and info["when"] == r["at"]
            and info["to"] == B
            and acts[info["id"]][1:] == [r["at"], W, "wing-report", "exclusive", B]
            and r["at"] >= r["picture"]["at"] + 6,
            "remote report",
        )
        if "marks" not in r or opts.get("skip"):
            require(info["bearing"] is None, "unearned bearing")
        else:
            require(
                trail[:130] == list(range(131, 1, -1))
                and len(r["marks"]) == 4
                and info["bearing"] == [-215, -380, 0],
                "missing reference",
            )
    else:
        require(
            not r["picture"] or not r["picture"].get("report"), "report without return"
        )


def check(m, key, q, row):
    n, role, _arm, seed = key
    z = row["first"]
    route = row["route"]
    require(
        row["seed"] == q["world"]["seed"] == seed
        and z["initial"]["roster"] == [role, "Guard", "Bard", "Guide"]
        and not z["faults"]
        and not z["rankEligible"]
        and (z["stop"] == "returned") == bool(route),
        "missing origin",
    )
    require("packet" not in q["world"]["situation"] and not q["world"]["survey"], "map")
    if route:
        require(
            route["before"]["identity"] == role
            and not route["rankEligible"]
            and route["told"]["who"] == G
            and route["told"]["to"] == W
            and route["at"] < z["night"],
            "foreign scout",
        )
        discipline(m, seed, route, q["world"]["situation"]["wing"])
    if n in ("transfer", "posts"):
        grant = (
            route
            and route.get("picture")
            and route["picture"].get("report", {}).get("bearing")
        )
        require(bool(row["visit"]) == bool(grant), "free map")
        if grant:
            transfer(m, role, q, row)


def settle(m, role, q, row):
    # Do not use a base-class identity to validate a different character.
    first = row.get("first", row)
    src = first["prior"]
    seed = q["world"]["seed"]
    require(
        src["seed"] == seed
        and src["initial"]["roster"] == [role, "Guard", "Bard", "Guide"]
        and not src["faults"],
        "wrong crew",
    )
    if first["after"] is None:
        require(
            "first" not in row
            and (src["stop"] != "returned" or src["last"]["stage"] == "shore-alert"),
            "missing contact",
        )
        return
    carry.first.fight(m, q, first)
    f = first["after"]
    carry.first.paid(f)
    if "first" not in row:
        require(f["stage"] in ("installed", "lair", "split"), "lost mission")
        if f["stage"] == "installed":
            carry.first.receipts(m, first)
        return
    side = role in (staff.AU, "Wizard")
    who = W if side else "cleric"
    kind = "Wizard" if side else "Guard"
    post = row["after"]
    require(f["stage"] == "departed" and post["grasp"]["rider"] == who, "lost handoff")
    key = ("field", role, "guest" if side else "guard", "reserve", seed)
    old = carry.old
    old.previous.knowledge(m, ("field", False, "hand", "secure", seed), q, row)
    point = old.timing(m, key, f, post, kind, who)
    info = post["briefing"]
    facts = info["facts"]
    crew = info["seats"]
    hits = [e[6] - e[7] for e in f["record"]["combat"]["tape"] if e[2:4] == ["hit", B]]
    require(
        info["style"] == "usual"
        and facts["loss"] == max([0, *hits])
        and info["recommended"] == who
        and facts["pilot"] == info["state"]["people"][2][2]
        and facts["known"]
        and facts["backup"] == side
        and facts["canPay"]
        and facts["fit"]
        and facts["room"]
        and facts["time"] == src["night"] - info["at"]
        and info["advice"]["usual"]
        == (side or facts["pilot"] > facts["loss"])
        == bool(post["departed"])
        and [c["portal"] for c in crew] == [side, False],
        "retroactive risk choice",
    )
    old.consume(key, m, q, f, post, who, kind)
    old.custody(f, post, who, kind)
    if q["world"]["situation"].get("news") == "share" and post["departed"]:
        key = flight_side(m, key, src, f, post, point)
    old.combat(m, key, f, post, point, who, kind)


def transfer(m, role, q, row):
    r = row["route"]
    goal = row["visit"]
    prior = goal.get("first", goal)["prior"]
    n = prior["next"]
    packet = n["shared"]
    info = r["picture"]["report"]
    require(
        packet["speaker"] == W
        and packet["report"] == info["id"]
        and packet["at"] >= info["when"] + 6
        and n["start"] == info["when"]
        and packet["feet"] == packet["offset"] == info["bearing"]
        and not n["relay"]
        and not n["eye"]["sensor"]
        and n["before"] == r["after"] == n["casterSlots"]
        and n["bardBefore"] == row["first"]["after"],
        "lost messenger",
    )
    require(
        prior["last"]["stage"] == "hand-contact"
        and n["stage"] == "arrived"
        and len(n["charges"]) == len(n["jumps"]) == 1,
        "unearned visit",
    )
    charged = n["charges"][0]
    require(
        charged[0] == B
        and charged[3]
        and charged[4] == n["bardBefore"]
        and charged[5] == n["bardSlots"] == carry.spell(charged[4], 4),
        "unpaid entry",
    )
    verbs = [x[2] for x in n["actions"]]
    require(
        verbs[:3] == ["give", "compare-sapphire", "compare-directions"]
        and verbs[-2:] == ["offer-passage", "cast:Dimension Door"]
        and n["actions"][-2][0] == G
        and n["actions"][-1][7] == G
        and n["actions"][-1][1] == charged[1],
        "unpaid communication",
    )
    j = n["jumps"][0]
    span = board.span(m, j["origin"], j["destination"])
    grid.consistent(
        j["destination"] == list(sight.ENTRY)
        and span == j["feet"] <= 500
        and j["offset"] == board.delta(j["origin"], j["destination"]),
        "incorrect destination",
    )
    a = goal.get("first", goal)["after"]
    actor = a["initial"]["people"][0]
    require(
        actor[:3] == [W, "cove", r["hp"]]
        and actor[7:] == [r["focus"], r["after"], r["temp"]],
        "repaired scout",
    )
    settle(m, role, q, goal)


def sensor(m, key, q, r):
    _, role, _, seed = key
    start = r.get("first", r)["prior"]
    require(
        start["seed"] == seed
        and "packet" not in q["world"]["situation"]
        and not q["world"]["survey"],
        "extra information",
    )
    if "next" in start:
        n = start["next"]
        require(
            n["prepared"]
            and n["actions"][0][2] == "describe-return-route"
            and n["charges"][0][0] == W
            and n["charges"][0][3]
            and n["charges"][0][5] == carry.spell(n["charges"][0][4], 4),
            "unearned observation",
        )
        if n["stage"] == "arrived":
            board.check_eye(m, n["eye"])
            relay = n["relay"]
            require(
                relay["actor"] == W
                and relay["recipient"] == B
                and relay["feet"] == [-215, -380, 0]
                and relay["received"] < n["end"]
                and n["charges"][1][0] == B
                and n["charges"][1][3]
                and n["charges"][1][5] == carry.spell(n["charges"][1][4], 4),
                "unpaid report",
            )
        else:
            require(n["stage"] == "voice", "missing sensor")
    settle(m, role, q, r)


def flight_side(m, key, src, f, post, point):
    # The two equally priced approaches can expose opposite hands.
    # Derive the legal passenger square *before* comparing the recorded move.
    give = post["ready"]
    report = give["sight"]
    eye = src["next"]["eye"]
    shot = eye["sensor"]
    t = give["at"]
    require(
        report["available"]
        and post["shore"]["people"][0][7] == "Arcane Eye"
        and post["end"]["people"][0][7] is None
        and report["at"] == t
        and report["source"] == shot["id"]
        and report["picture"] == eye["picture"]["id"]
        and post["departed"]["at"] == t + 6 < shot["until"],
        "stale sensor",
    )
    spot = post["defender"]["truth"]
    hand = min(
        board.squares(point, 3),
        key=lambda pt: (
            board.span(m, pt, spot),
            sum(v * v for v in board.delta(pt, spot)),
            pt,
        ),
    )
    east = [155, 110, 0]
    west = [145, 110, 0]
    dark = [
        v[-1] for v in f["record"]["combat"]["final"] if v[1] and v[5] == "darkness"
    ]
    view = give["destination"] == "B13-hoard" and all(
        board.visible(m, sight.ENTRY, 1, k, 30)
        and all(board.span(m, k, pos) > 15 for pos in dark)
        for k in (sight.ENTRY, hand, east, west)
    )
    require(
        report["reason"] == ("shared" if view else "no-view")
        and report["message"]
        == (
            {
                "from": W,
                "recipient": B,
                "observed": t,
                "received": t,
                "source": give["id"],
                "expires": shot["until"],
                "hand": list(hand),
            }
            if view
            else None
        ),
        "unauthorized landing update",
    )
    if view and board.span(m, hand, east) > 5 and board.span(m, hand, west) <= 5:
        return ("side", *key[1:])
    return key


def reserve(m, key, q, row):
    n, role, _arm, _seed = key
    check(m, key, q, row)
    scout = row["route"]
    follow = row["retry"]
    safe = bool(
        scout
        and scout["outcome"] in ("declined", "back-without-view")
        and scout["hp"]
        and scout["location"] == "cove"
        and "Arcane Eye" in scout["before"]["known"]
    )
    require(safe == bool(follow), "borrowed retry")
    if not follow:
        return
    first = follow.get("first", follow)
    n = first["prior"]["next"]
    require(
        role == staff.AU
        and n["start"] == scout["at"]
        and n["before"] == scout["after"]
        and n["charges"][0][4] == scout["after"],
        "retry at full resources",
    )
    sensor(m, key, q, follow)
    if first["after"]:
        actor = first["after"]["initial"]["people"][0]
        require(
            actor[2] == scout["hp"]
            and actor[7] == "Arcane Eye"
            and actor[8] == n["casterSlots"]
            and not actor[9],
            "undone damage or doubled temp",
        )


def heal(m, key, q, row):
    _n, role, plan, seed = key
    check(m, key, q, row)
    route = row["route"]
    c = row["care"]
    rank = q["world"]["situation"]["treat"]
    require(
        route["outcome"] == "back-without-view"
        and route["hp"] == c["hp"]
        and role == staff.AU
        and route["at"] == c["start"]
        and c["focus"] == "Invisibility",
        "unearned treatment",
    )
    now = c["start"]
    way = ["trail-30", "trail-60", "trail-65", "trail-60", "trail-30", "cove"]
    require(
        c["path"]
        == [
            [now + j * 6, who, site]
            for j, site in zip([1, 2, 3, 5, 6, 7], way, strict=True)
            for who in (W, B)
        ]
        and c["end"] == now + 48,
        "unequal wait",
    )
    before = row["first"]["after"]
    require(
        c["before"] == before
        and rank == ("wait", "first", "second", "third").index(plan),
        "fee",
    )
    if rank:
        target = c["hit"]
        dice = [roll(seed, "wing/treat", i + 1, 4) for i in range(2 * rank)]
        after = carry.spell(before, rank)
        hp = min(62, c["hp"] + sum(dice) + 5)
        require(
            target["voice"] == carry.sight.sound(m, seed, "trail-65", "mend")
            and not target["voice"]["heard"]
            and [target[k] for k in ("at", "rank", "dice", "mod", "before", "after")]
            == [now + 24, rank, dice, 5, c["hp"], hp]
            and c["payments"] == [[target["id"], now + 24, B, True, before, after]],
            "wrong care",
        )
    else:
        hp, after = c["hp"], before
        require(not c["hit"] and not c["payments"], "free recovery")
    retry = row["retry"]
    pre = retry.get("first", retry)
    t = pre["prior"]["next"]
    require(
        c["after"] == t["bardBefore"] == after
        and c["newHP"] == hp
        and t["before"] == route["after"]
        and c["end"] == t["start"],
        "discarded costs",
    )
    if pre["after"]:
        require(pre["after"]["initial"]["people"][0][2] == hp, "healing not carried")
    sensor(m, key, q, retry)


def audit(m, key, q, r):
    return {
        "bard": carry.check,
        "reserve": reserve,
        "care": heal,
        "sensor": sensor,
        "muster": check,
        "posts": check,
        "transfer": check,
    }[key[0]](m, key, q, r)
