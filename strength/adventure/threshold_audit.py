"""Replay an inserted round without moving a participant's place in initiative."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import product

from . import cavern_audit as prior
from . import courier_sight as optics
from . import dens_grid as board
from . import grid_policy as grid
from . import recognition_carry as after
from .field_profiles import require
from .grasp_audit import dice
from .perch_audit import W
from .validation import digest
from .wing_staff import MOON

BORDER = [170, 85, 5]
ENTRY = [165, 90, 5]
GATE = [160, 90, 0]
STONE = [150, 110, 0]
ROOM = {"idle", "evade", "assess"}
PAUSES = {"wait", "dodge", "edge"}


@lru_cache(maxsize=2)
def sight(m):
    # Use the same physical point for both observations. A visible corner
    # proves neither visibility of the centre nor a hidden object's identity.
    a = tuple(Fraction(x, 10) for x in (1524, 1124, 0))
    result = []
    for loc in (BORDER, ENTRY):

        def eye(x, y, loc=loc):
            return (loc[0] + Fraction(x, 2), loc[1] + Fraction(y, 2), 5)

        corners = [eye(x, y) for x, y in product((-5, 5), repeat=2)]
        edge = [optics.rays(pt, a) for pt in corners]
        centre = [optics.rays(pt, STONE) for pt in corners]
        grid.consistent(
            edge == [False, False, False, True]
            and not any(centre)
            and board.segment(tuple(loc), tuple(STONE)),
            "unsupported stone location",
        )
        result.append([loc, board.span(m, loc, STONE), edge, centre])
    grid.consistent(
        board.TRACK[3][:2] == BORDER[:2]
        and board.TRACK[2][:2] == ENTRY[:2]
        and board.segment(tuple(BORDER), tuple(GATE))
        and optics.rays(BORDER, GATE),
        "unrecognized approach",
    )
    return result


def samples():
    # Five locations along each axis, including the centre. There is no
    # prior on the gem's placement, so these must never become weights.
    rows = []
    for dx, dy in product((-24, -12, 0, 12, 24), repeat=2):
        target = (150 + Fraction(dx, 10), 110 + Fraction(dy, 10), 0)
        row = {"tenthsEast": dx, "tenthsSouth": dy}
        for tag, loc in (("before", BORDER), ("at", ENTRY), ("beyond", [165, 95, 5])):
            row[tag] = int(
                any(
                    optics.rays(
                        (loc[0] + Fraction(u, 2), loc[1] + Fraction(v, 2), 5), target
                    )
                    for u, v in product((-5, 5), repeat=2)
                )
            )
        rows.append(row)
    return rows


def before(r):
    """Stop just after the last common five-foot cell, before spending the action."""
    f = r["route"]
    leg = next(x for x in f["legs"] if x[0] == 3)
    cut = next(i for i, x in enumerate(r["carrierTest"]["timeline"]) if x[1] == leg[2])
    return digest(
        [
            prior.start_hash(r),
            f["picture"],
            f["peek"],
            f["join"],
            f["legs"][: f["legs"].index(leg) + 1],
            r["carrierTest"]["timeline"][: cut + 1],
            [x for x in f["deep"]["records"] if x["at"] <= leg[1]],
            [
                {k: v for k, v in x.items() if k != "drawGroup"}
                for x in f["watch"]
                if x["round"] < 2
            ],
        ]
    )


def defence(room, mode):
    combat = room["room"]
    moments = [x for x in room["events"] if x["op"] == "opposition"]
    window = mode == "evade"
    require(
        all(bool(x.get("dodge")) == (window and i == 0) for i, x in enumerate(moments)),
        "lingering defence",
    )
    advantage = 0
    for x in combat["tape"]:
        if x[2] != "save" or x[3] != W or x[5] != 1:
            continue
        expected = int(window and x[0] == 1)
        require(
            x[12] == expected and len(x[6]) == 1 + expected, "incorrect Dodge window"
        )
        advantage += expected
    return advantage


def rotation(r, roll, tag, entry, area, eye):
    """Two separate attacks. Never strip an unspent Wild Shape to resolve the first one."""
    moon = r["released"][0]["role"] == MOON
    record = entry["melee"]
    ac = 18 if moon else 11
    swings = record["attacks"]
    require(
        record["origin"] == eye
        and record["point"] == area
        and area[2] == 10
        and record["ac"] == ac
        and 1 <= len(swings) <= 2,
        "unknown contact",
    )
    hp = temp = focus = None
    for index, row in enumerate(swings):
        name = f"{tag}/rot/{index}/"
        d = roll(name + "attack", 20)
        critical = d == 20
        hit = critical or (d != 1 and d + 7 >= ac)
        dice = (1 + int(critical)) * int(hit)
        club = [roll(name + "blunt", 10) for _ in range(dice)]
        rot = [roll(name + "necrotic", 6) for _ in range(2 * dice)]
        amount = sum(club + rot) + 4 * int(hit)
        require(
            [row[k] for k in ("d", "critical", "hit", "club", "rot", "loss")]
            == [d, critical, hit, club, rot, amount],
            "wrong attack roll or damage",
        )
        if not index:
            hp, temp, focus = row["hp"], row["buffer"], row["focus"]
        require(
            row["hp"] == hp > 0 and row["buffer"] == temp and row["focus"] == focus,
            "unearned second slam",
        )
        hp = max(0, hp - max(0, amount - temp))
        temp = max(0, temp - amount)
        if hit and focus:
            dc = max(10, amount // 2)
            result = roll(name + "focus", 20)
            mod = 4 if moon else -1
            require(
                row["check"] == {"dc": dc, "face": result, "bonus": mod}, "missing save"
            )
            if result + mod < dc:
                focus = None
        else:
            require("check" not in row, "unneeded roll")
        if not hp:
            focus = None
        require(
            (hp, temp, focus) == (row["after"], row["temp"], row["con"]),
            "injury not carried",
        )
    require(len(swings) == 2 or not hp, "lost second attack")
    return [x["loss"] for x in swings]


def spore(m, r, paired):
    f = r["route"]
    join = f["join"]
    start = join["at"]
    p = f.get("pause")
    require(
        join["hero"] == fhero(join, r["seed"])
        and join["foe"] == join["enemy"] + 4
        and join["first"] == (join["hero"] > join["foe"]),
        "different B12 order",
    )
    turns = {t: end for t, _, end, _, _ in f["turns"]}
    windows = {
        x["at"]: x["point"]
        for x in r["carrierTest"]["room"]["events"]
        if x["op"] == "opposition"
    }
    places = [[x * 5, y * 5, 0] for x, y in board.MAP["sentries"]]
    charges = [True, True]
    touched = []
    previous = None
    rolls = Counter()

    def face(name, sides):
        rolls[name] += 1
        return dice(r["seed"], name, rolls[name], sides)

    waiters = []
    for x in f["watch"]:
        wave, k = x["round"], x["k"]
        slot = wave
        if paired and wave >= p["k"]:
            slot = "insert" if wave == p["k"] else wave - 1
        require(
            (not paired and "drawGroup" not in x)
            or (paired and slot == x["drawGroup"]),
            "unpaired random input",
        )
        tag = f"wing/{slot}/{k}"
        now = start + 6 * wave
        require(
            (wave, k) == (previous or (int(join["first"]), 0))
            and x["at"] == now + 6 * int(not join["first"])
            and turns[now] == x["i"]
            and x["from"] == places[k],
            "missing or late response",
        )
        previous = (wave, 1) if k == 0 else (wave + 1, 0)
        die = None if charges[k] else face(tag + "/recharge", 6)
        require(x["recharge"] == die, "recharge clock reset")
        charges[k] = die is None or die >= 5
        if x["trail"]:
            trail = x["trail"]
            grid.consistent(
                trail["cells"][0] == places[k]
                and board.travel(m, trail["cells"], 2)
                == (trail["feet"], trail["carry"])
                and trail["feet"] <= 40
                and not trail["cut"],
                "impossible pursuit",
            )
            places[k] = trail["cells"][-1]
        if "close" in x:
            from .threshold_pursuit import close

            path = x["close"]
            target = (*board.TRACK[x["i"]][:2], 10)
            grid.consistent(
                wave > 2
                and 18 <= x["i"] <= 35
                and x["melee"]
                and not charges[k]
                and not x["trail"]
                and path == close(m, tuple(places[k]), tuple(places[1 - k]), target)
                and path["feet"] == board.travel(m, path["cells"], 2)[0] <= 40,
                "unpaid charge or occupied path",
            )
            places[k] = path["cells"][-1]
        if p and wave == p["k"]:
            waiters.append(k)
            require(
                x["i"] == 3 and x["last"] not in (None, 3) and not x["hit"],
                "unresolved contact while waiting",
            )
        idx = x["i"]
        loc = windows.get(now) or prior.point(idx, wave > 1 and 18 <= idx <= 35)
        eye = places[k]
        sees = board.visible(m, eye, 2, loc, 60) or (
            loc[2] == 10 and board.visible(m, [*eye[:2], 5], 2, loc, 60)
        )
        grid.consistent(
            bool(x["hit"]) == bool(sees and charges[k] and x["last"] is not None),
            "spore range",
        )
        near = board.visible(m, eye, 2, loc, 10) or (
            loc[2] == 10 and board.visible(m, [*eye[:2], 5], 2, loc, 10)
        )
        grid.consistent(
            bool(x.get("melee"))
            == bool(not charges[k] and near and x["last"] is not None),
            "missed melee reach",
        )
        if x.get("melee"):
            require(wave > 2 and 18 <= idx <= 35 and not x["hit"], "double attack")
            rotation(r, face, tag, x, loc, eye)
        hit = x["hit"]
        if not hit:
            continue
        charges[k] = False
        prefix = "inbound" if wave == 0 else f"owl/reply/{k}" if wave == 1 else tag
        save = face(prefix + "/save", 20)
        ds = [face(prefix + "/damage", 6) for _ in range(8)]
        mod = 4 if r["released"][0]["role"] == MOON else -1
        failed = save + mod < 15
        amount = sum(ds) // (1 if failed else 2)
        hp = max(0, hit["before"] - max(amount - hit["buffer"], 0))
        temp = max(0, hit["buffer"] - amount)
        require(
            [hit[a] for a in ("d", "ds", "score", "fail", "amount", "after", "temp")]
            == [save, ds, mod, failed, amount, hp, temp],
            "altered Constitution save",
        )
        if hit["con"]:
            dc = max(10, amount // 2)
            test = face(prefix + "/con", 20)
            require(
                hit["test"] == {"r": test, "score": mod, "dc": dc}
                and hit["focus"] == (hit["con"] if hp and test + mod >= dc else None),
                "lost concentration",
            )
        if wave >= 2:
            touched.append([k, slot, amount])
    if p:
        require(waiters == [0, 1], "unpaid pause")
    return touched


def fhero(join, seed):
    require(
        join["faces"] == [dice(seed, "inbound/hero", i, 20) for i in (1, 2)]
        and join["enemy"] == dice(seed, "inbound/foe", 1, 20),
        "different initiative dice",
    )
    return join["faces"][0] + 1


def approach(m, mode, r):
    central = mode in ("middle-pass", "middle-wait")
    if central:
        mode = "wait" if mode == "middle-wait" else "through"
    q = r["route"]
    trial = r["carrierTest"]
    room = trial["room"]
    events = room["events"]
    p = q.get("pause")
    leg = next(x for x in q["legs"] if x[0] == 3)
    t = leg[1]
    entry = room["arrived"]
    cost = board.price(m, BORDER, ENTRY, leg[4])[0]
    require(
        t == q["join"]["at"] + 12
        and q["picture"]
        and q["picture"]["at"] <= t
        and q["picture"]["place"] == "B13-entry"
        and bool(p) == (mode in PAUSES),
        "decision at a hidden landmark",
    )
    actions = [
        e for e in trial["timeline"] if e[2] == W and e[4] == "main" and e[0] == t
    ]
    if p:
        require(
            p["choice"] == ("try" if central else mode)
            and p["k"] == 2
            and p["at"] == t
            and p["i"] == 3
            and p["view"]
            == {
                "landmark": True,
                "spent": leg[5],
                "remaining": 60 - leg[5],
                "step": cost,
                "inward": True,
                "used": False,
                "canAct": True,
            }
            and cost <= 60 - leg[5]
            and p["point"] == BORDER,
            "unavailable pause",
        )
        dodge = mode == "dodge"
        missed = [x for x in events if x["op"] == "missed-check"]
        if central:
            require(
                len(missed) == len(actions) == 1
                and missed[0]["at"] == t
                and missed[0]["source"] == events[0]["token"]
                and actions[0][1] == missed[0]["token"]
                and missed[0]["point"] == BORDER,
                "free first look or leaked gem",
            )
        else:
            require(not missed, "spurious comparison")
        expected = {
            "wait": [],
            "edge": ["threshold-compare"],
            "dodge": ["threshold-dodge"],
        }[mode]
        require(
            [e[3] for e in actions] == (["threshold-compare"] if central else expected)
            and (p["token"] == actions[0][1] if dodge else not p["token"]),
            "unpaid action",
        )
        n = p["resumed"]
        require(
            n
            and n["turn"] != p["turn"]
            and n["at"] == t + 6
            and not n["moved"]
            and n["main"]
            and n["speed"] == 60
            and all(p[k] == n[k] for k in ("hp", "temp", "wild")),
            "early turn or borrowed form",
        )
    loc = next(x for x in q["legs"] if x[0] == 2)
    grid.consistent(
        loc[1] == entry["t"] == t + 6 * int(bool(p))
        and entry["spent"] == loc[5] == (5 if p else leg[5] + cost)
        and entry["budget"] == 60
        and entry["main"]
        and entry["point"] == ENTRY,
        "reset movement during flight",
    )
    kind = (
        "edge-check"
        if mode == "edge"
        else "later-check"
        if mode in ("idle", "evade")
        else "identify"
    )
    if central:
        kind = "center-check"
    checks = [
        a
        for a in events
        if a["op"] in ("identify", "edge-check", "later-check", "center-check")
    ]
    require(
        len(checks) <= 1 and events[0]["op"] == "sample" and events[0]["at"] < t,
        "unknown sample",
    )
    if not checks:
        require(
            mode in ("idle", "evade") and not room["carry"] and room["stop"],
            "missing check",
        )
    else:
        event = checks[0]
        when = t if mode == "edge" else entry["t"] + 6 * int(kind == "later-check")
        require(
            event["at"] == when
            and event["op"] == kind
            and any(
                e[:5]
                == [
                    when,
                    event["token"],
                    W,
                    "threshold-compare" if mode == "edge" else "haul-check",
                    "main",
                ]
                for e in trial["timeline"]
            ),
            "unpaid comparison",
        )
        if mode == "edge":
            require(
                event["source"] == events[0]["token"]
                and event["corner"] == [172.5, 87.5, 5]
                and event["exposed"] == [152.4, 112.4, 0]
                and event["point"] == BORDER
                and event["feet"] == board.span(m, BORDER, STONE)
                and event["token"] == actions[0][1],
                "lost sight before inspection",
            )
        elif central:
            first = next(x for x in events if x["op"] == "stride")
            require(
                first["n"] == event["depth"] == 1
                and event["identified"]
                and first["at"] == when
                and event["point"] == first["to"] == [165, 95, 5]
                and events.index(first) < events.index(event)
                and optics.rays((Fraction(335, 2), Fraction(195, 2), 5), STONE),
                "unearned central sight",
            )
        else:
            require(
                event["depth"] == 0 and event["identified"] and event["point"] == ENTRY,
                "unknown gem",
            )
    if mode in ROOM:
        opening = next(e for e in events if e["op"] == "opposition")
        require(
            [x[3] for x in actions]
            == {"idle": [], "evade": ["threshold-cover"], "assess": ["haul-check"]}[
                mode
            ]
            and opening["point"] == ENTRY
            and not opening["seen"]
            and opening["at"] == t
            and not any(
                a["op"] in ("land", "stride", "pick") and a["at"] == t for a in events
            ),
            "free movement during alarm",
        )
    return t


def losses(m, j, r):
    # A courier can leave the dragon's reach and still be attacked in B12.
    # Rebuild all intervals, including those for which the dragon has no turn.
    after.air.check(m, j, r)
    optics.check(m, r)
    route = r["route"]
    test = r["carrierTest"]
    join = route["join"]
    require(j[-1]["world"]["situation"]["cavern"]["reserve"] == 1, "different reserve")
    budget = route["before"]["wild"] - 1
    hp = route["before"]["hp"]
    buffer = boost = 30 if j[0] == MOON else 10
    own = join["at"]
    marks = {x[1]: x for x in test["timeline"] if x[2] == W and x[3] == "wing-shift"}
    spent = set()
    injuries = Counter()
    spores = Counter()
    room = test["room"]
    turns = [e for e in room["events"] if e["op"] == "opposition"]
    for turn, _, op, *data in room["room"]["tape"]:
        if op == "hit" and data[0] == W:
            require(1 <= turn <= len(turns), "unknown attack window")
            wave = (turns[turn - 1]["at"] - own) // 6
            injuries[wave] += data[2]
    for line in route["watch"]:
        wave = line["round"]
        if line["hit"]:
            amount = line["hit"]["amount"]
            injuries[wave] += amount
            spores[wave] += amount
        if "melee" in line:
            injuries[wave] += sum(a["loss"] for a in line["melee"]["attacks"])
    peak = earlier = 0
    for i, item in enumerate(route["deep"]["records"]):
        view = item["view"]
        loss = injuries[i]
        peak = max(peak, loss)
        earlier = max(earlier, spores[i])
        hp -= max(0, loss - buffer)
        buffer = max(0, buffer - loss)
        require(
            item["at"] == own + 6 * (i + 1)
            and hp > 0
            and (
                view["hp"],
                view["buffer"],
                view["charges"],
                view["boost"],
                view["loss"],
                view["peak"],
            )
            == (hp, buffer, budget, boost, spores[i], earlier),
            "lost injury or extra turn",
        )
        choice = item["choice"]
        renew = after.should_renew(view, peak)
        token = item["renew"]
        require(
            choice["knownPeak"] == peak
            and choice["earlierRenew"] == after.should_renew(view, earlier)
            and choice["renew"] == renew == bool(token),
            "wrong renewal threshold",
        )
        if renew:
            require(
                token not in spent
                and marks[token][:5] == [item["at"], token, W, "wing-shift", "bonus"],
                "unpaid renewal",
            )
            spent.add(token)
            budget -= 1
            buffer = boost
    require(
        len(spent) + 1 == len(marks) and budget == r["final"][0]["wild"], "reused shape"
    )
    return after.earlier.summarize(r)


def verify(tag, k, j, r):
    m, _, seat, _, seed, mode = k
    require(
        r["seed"] == seed
        and j[0] == seat
        and mode == j[-1]["world"]["situation"]["threshold"]
        and not j[-1]["world"]["situation"]["wing"]["surprise"],
        "unmatched courier",
    )
    sight(m)
    row = losses(m, j, r)
    t = approach(m, mode, r)
    room = r["carrierTest"]["room"]
    order = room["room"]["order"]
    require(
        [x["total"] for x in order] == sorted([x["total"] for x in order], reverse=True)
        and next(x for x in order if x["role"] == "courier")["total"]
        == r["route"]["join"]["hero"],
        "rerolled at the door",
    )
    later = spore(m, r, tag == "aligned")
    adv = defence(room, mode)
    return row, t, later, adv
