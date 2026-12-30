"""Reconstruct a paid look, forced contact, and the actual journey, from raw receipts."""

from itertools import pairwise

from . import return_verify as travel
from . import town_ledger as town
from . import town_recheck as fair
from .chain_catalog import require
from .cordon_grants import roll

day = travel.day
grid = travel.grid
proof = travel.old.physical
v = travel.v
START = (10, 12)
POST = (11, 13)
WATCH = ("watch-a", "watch-b", "watch-chief")
HOUNDS = {"hound-1": (15, 11), "hound-2": (15, 9), "hound-3": (16, 10)}


def locate(x):
    # The trace verifier for an isolated H2 starts the wolves on their tethers.
    # Prepend only *paid* wolf steps from the first engagement to the geometric
    # projection of the return. No edits to the combat trace or clocks.
    if not x.get("first"):
        return x
    previous = v.op(travel.exterior(x))
    wolves = previous["pack"]["end"]
    loc = {w["id"]: tuple(w["point"]) for w in wolves}
    require(loc.keys() == HOUNDS.keys(), "missing wolves")
    if loc == HOUNDS:
        return x
    prefix = []
    at = HOUNDS.copy()
    for movement in previous["log"]:
        if movement["type"] != "wolf-move":
            continue
        name = movement["id"]
        grid.consistent(tuple(movement["start"]) == at[name], "lost wolf step")
        at[name] = tuple(movement["end"])
        prefix.append(dict(movement, round=-movement["round"]))
    grid.consistent(
        at == loc
        and all(t["free"] or tuple(t["point"]) == HOUNDS[t["id"]] for t in wolves),
        "unverified release",
    )
    op = v.op(x)
    wave = v.wave(x)
    join = wave["join"]
    own = dict(op, log=prefix + op["log"])
    if join:
        key = next(k for k, value in op.items() if value is wave)
        own[key] = dict(wave, join=dict(join, logSize=join["logSize"] + len(prefix)))
    return dict(x, contact=dict(x["contact"], operation=own))


def field(mode, floor, x):
    if not x:
        return
    require(x["q"]["grid"] == mode, "different condition")
    if x.get("survey"):
        s = x["survey"]
        for i, m in enumerate(s["walks"]):
            a, b = (POST, START) if i else (START, POST)
            grid.consistent(
                tuple(m["from"]) == a
                and tuple(m["to"]) == b
                and m["feet"] == (5 if i else 10) <= m["speed"],
                "invalid bank crossing",
            )
        for t in s["report"]:
            grid.consistent(
                proof.board.visible(POST, tuple(t["at"]), True), "unseen post"
            )
    if x.get("first") and (cut := v.op(x).get("breakAway")):
        # The second encounter can also use the exterior escape lane. The
        # post board ends at y=18. Follow the lane beyond it with its own map.
        travel.again.proof.outside(mode, None, travel.retreat_positions(x))
        op = v.op(x)
        prefix = dict(op, log=op["log"][: cut["logSize"]], end=cut["checkpoint"])
        x = dict(x, contact=dict(x["contact"], operation=prefix))
    travel.field(mode, floor, locate(x))


def roll_check(seed, lead, a, back):
    name = "return-" if back else ""
    faces = [
        roll(seed, 20, "post-entry", name + "move", lead["id"], j)
        for j in range(1 + lead["mail"])
    ]
    total = min(faces) + lead["stealth"]
    guards = []
    for who in WATCH:
        face = roll(seed, 20, "post-entry", name + "notice", who)
        guards.append({"id": who, "raw": face, "mod": -1, "alert": face - 1 >= total})
    require(
        a
        == {
            "phase": "back" if back else "out",
            "faces": faces,
            "total": total,
            "watch": guards,
            "seen": any(r["alert"] for r in guards),
        },
        "bad opposed roll",
    )
    return a["seen"]


def look(x):
    q = x["q"]
    style = q["recon"]
    s = x.get("survey")
    if not s:
        require(
            x.get("loss")
            and not x["contact"]
            and not x["look"]
            and not x["west"]
            and not x["delivered"],
            "skipped watch",
        )
        return
    z = travel.exterior(x)
    start = s.get("before", z["look"])
    require(
        start["at"] == s["start"] == start["start"] + 60
        and [a["id"] for a in s["members"]]
        == start["crew"]
        == [i for i in day.PEOPLE if i != q["driver"]],
        "attendance",
    )
    from fractions import Fraction

    lead = max(
        s["members"],
        key=lambda a: (
            a["stealth"],
            style == "armor" and not a["mail"],
            Fraction(a["hp"], a["max"]),
            a["ac"],
        ),
    )
    require(
        s["lead"] == lead["id"]
        and all(
            m["hp"] == start["body"][day.PEOPLE.index(m["id"])][0] > 0
            for m in s["members"]
        ),
        "wrong lead",
    )
    posts = [[13 if style in ("offset", "space") else 12, 14], [13, 15], [16, 16]]
    require(
        [m["at"] for m in s["report"]] == posts
        and [m["weapon"] for m in s["report"]] == ["bow", "bow", "javelin"],
        "false layout",
    )
    seen = roll_check(q["seed"], lead, s["outbound"], False)
    ready = (
        s["light"]
        and s["help"]
        and sum(a["ranged"] for a in s["members"]) >= 2
        and sum(2 * a["hp"] > a["max"] for a in s["members"]) >= 3
    )
    three = len(s["members"]) == 3
    press = ready and (
        not three
        or style == "space"
        and not seen
        and all(a["ranged"] for a in s["members"])
        and all(max(abs(a - 11), abs(b - 13)) > 1 for a, b in posts)
    )
    require(s["plan"] == ("commit" if press else "signal-back"), "prescribed fight")
    returning = not (seen or press or style == "strict")
    require(
        len(s["walks"]) == 1 + returning
        and ("inbound" in s) == returning
        and s["pending"] is None,
        "missing steps",
    )
    end = start["at"]
    for i, m in enumerate(s["walks"]):
        require(
            m["phase"] == ("back" if i else "out")
            and m["id"] == lead["id"]
            and m["speed"] == lead["speed"]
            and m["fromTime"] == end
            and m["at"] == end + 6,
            "free scout",
        )
        end += 6
    if returning:
        spotted = roll_check(q["seed"], lead, s["inbound"], True)
        result = "inbound" if spotted and style != "quiet" else "unseen"
    else:
        result = "outbound" if seen else "chosen" if press else "immediate"
    require(s["outcome"] == result, "selected after the fight")
    c = z["contact"]
    if result != "unseen":
        checked = s["inbound" if returning else "outbound"]
        require(
            s["disengage"]
            == (not press and (not s["light"] or not s["help"] or style == "escape"))
            and c
            and c["at"] == s["combatAt"] == end
            and c["dc"] == checked["total"]
            and c["party"][0]["id"] == lead["id"]
            and c["party"][0]["cases"] == checked["faces"]
            and all(not t["cases"] for t in c["party"][1:]),
            "ambush trigger",
        )
        expected = [list(START if returning else POST), [9, 12], [9, 13], [8, 13]][
            : len(s["members"])
        ]
        grid.consistent(
            [t["point"] for t in c["party"]] == expected
            and [t["point"] for t in c["guards"]] == posts,
            "free deployment",
        )
        require(
            [(t["id"], t["perception"], t["penalty"]) for t in c["guards"]]
            == [(t["id"], t["raw"] - 1, not t["alert"]) for t in checked["watch"]],
            "wrong surprise",
        )
        return
    depart = next(l for l in x["legs"] if l["at"] > end)
    require(
        s["together"] == end
        and depart["at"] >= end + 6000
        and depart["from"] == "threshold"
        and depart["to"] == "junction"
        and depart["delta"] == 6000,
        "no quiet return",
    )
    if not three:
        require(
            not c
            and not x["west"]
            and x["legs"][-1]["to"] == "village"
            and day.status(x) == "VVVV",
            "absent retreat",
        )
        return
    m = travel.meeting(x)
    legs = [l for l in x["legs"] if l["at"] > m["at"]][:2]
    require(
        m == s["meeting"]
        and s["shared"] == m["at"] >= depart["at"]
        and m["member"] == q["driver"]
        and m["start"] >= m["campEnd"]
        and m["at"] == m["start"] + 14400
        and c["at"] == x["look"]["at"] >= m["at"] + 6060
        and x["look"]["crew"] == list(day.PEOPLE)
        and [(l["to"], l["delta"]) for l in legs]
        == [("trail-break", 3600), ("threshold", 2400)]
        and all(
            set(day.PEOPLE) <= set(l["roster"])
            and not any(t.startswith("road-goblin") for t in l["roster"])
            for l in legs
        ),
        "imaginary reunion",
    )
    for a in c["party"]:
        require(
            a["cases"]
            == [
                roll(q["seed"], 20, "post-entry", "fresh-move", a["id"], j)
                for j in range(1 + a["mail"])
            ]
            and a["check"] == min(a["cases"]) + a["mod"],
            "reused quiet move",
        )
    require(
        c["dc"] == min(a["check"] for a in c["party"])
        and all(
            t["perception"]
            == roll(q["seed"], 20, "post-entry", "fresh-notice", t["id"]) - 1
            and t["penalty"] == (t["perception"] < c["dc"])
            for t in c["guards"]
        ),
        "reused sentry roll",
    )


def verify(x, probe, side):
    look(x)
    require(
        not x["rankEligible"]
        and x["road"]["lost"] != probe["won"]
        and v.address(x) == v.address(probe),
        "different departure",
    )
    if (x.get("survey") or {}).get("shared") and x["h6"]:
        require(
            any(l["to"] == "h6" and l["at"] >= x["h6"] for l in x["legs"]),
            "reunion blocked the door",
        )
    if probe["won"]:
        if side == "ref" and x["q"]["route"] != "deliver":
            fair.check_spent(x, probe)
        elif side == "ref":
            town.reference(x)
        if (x.get("survey") or {}).get("shared"):
            travel.old.tail(x, "day", 1)
        else:
            travel.audit(x, x)
    elif x["purchase"]["light"]:
        town.entry(x, probe)
    else:
        # The prior procedure ends *before* following tracks without a lamp.
        # Keep all actual costs. Outdoor contact no longer grants a safe exit.
        town.reference(x)
        town.awakening(x)
        town.account(x)
        l = x["loss"]
        a, b = x["legs"][1:3]
        require(
            not x["cargo"]
            and not x["delivered"]
            and not x["west"]
            and not any(t["id"] == "hand-over" for t in x["receipts"])
            and a["to"] == b["from"] == "village"
            and b["to"] == a["from"] == "junction"
            and not (a["driver"] or b["driver"])
            and all(
                t["delta"] == 14400 and set(day.PEOPLE) <= set(t["roster"])
                for t in (a, b)
            )
            and l["arrival"] == a["at"] >= l["ready"] + 14400
            and b["at"] >= a["at"] + 14400 + 28800
            and x["news"]["at"] == a["at"] + 60
            and x["chiefState"]["warned"],
            "robbed route",
        )
        if x["contact"]:
            travel.old.tail(x, "day", 1)
    require(
        x["cut"] == day.mark(x, "last")["at"] <= day.mark(x, "horizon")["at"] == day.END
        and all(a["at"] <= b["at"] for a, b in pairwise(x["marks"]))
        and all(l["spent"] <= 8 * day.H and l["at"] <= x["cut"] for l in x["legs"])
        and x["objectives"][0][:2] == ["cargo", [75, 1]]
        and x["objectives"][1][:2] == ["guide", [25, 1]]
        and bool(x["cargo"]) == (x["objectives"][0][2] is True)
        and x["delivered"]
        == (x["objectives"][1][2] is True)
        == (x["guide"]["at"] == "village" and not x["guide"]["dead"]),
        "clock or score",
    )
