"""A certificate must include the actual decision point, clock, people and cost."""

from copy import deepcopy
from itertools import product
from math import ceil

from . import grid_policy as grid
from . import outpost_audit as outside
from . import pursuit_audit as previous
from .field_profiles import require
from .pursuit_audit import IDS, NORTH, SOUTH


def branch(parent, b):
    # An unchanged action list is not a successful alternative.
    for name in ("before", "prepaid", "begin", "prefix", "epoch", "initialEquipment"):
        require(parent[name] == b[name], "different starting resources")
    require(all(b["q"][k] == v for k, v in parent["q"].items()), "different mission")
    new = b["finishState"]["escaped"]
    orders = [o for o in b["orders"] if o[3] == "border-flight"]
    if not new:
        require(
            not orders
            and parent["orders"] == b["orders"]
            and parent["end"] == b["end"]
            and parent["paid"] == b["paid"]
            and parent["withdrawal"] == b["withdrawal"],
            "unmotivated change of tactics",
        )
        return
    require(len(orders) == 1, "flight repeated")
    t, who, k, _, side, rank = orders[0]

    def prior(v):
        return [o for o in v["orders"] if o[0] < t]

    def lead(v):
        return [
            e for e in v["effects"] if e["round"] < t and e["type"] != "scout-warning"
        ]

    require(
        who == "wizard"
        and b["q"]["initiative"][0] == who
        and new["when"] == b["epoch"] + 6 * t
        and k == new["action"]
        and prior(parent) == prior(b)
        and lead(parent) == lead(b)
        and [r for r in parent["paid"] if r[2] < 6 * t]
        == [r for r in b["paid"] if r[2] < 6 * t],
        "changed before departure",
    )
    require(
        [k, who, 6 * t, rank, "Etherealness"] in b["paid"]
        and not any(v[0] == k for v in b["reactions"])
        and side == new["side"]
        and rank == 8 + int(side == "north"),
        "unpaid or intercepted",
    )
    manifest = list(IDS if side == "north" else IDS[:3])
    require(
        new["party"] == manifest
        and len(manifest) <= 3 * (rank - 7)
        and all(b["sites"][i] == "border-" + side for i in manifest)
        and all(v[2] > 0 for v in b["end"][: len(manifest)]),
        "wrong group",
    )
    require(
        not any(o[1] in manifest and o[0] >= t and o[2] != k for o in b["orders"]),
        "acted after crossing",
    )
    require(
        all(
            e["at"] < t * 6 or e["type"] not in ("pursuit", "opportunity-attack")
            for e in b["effects"]
        ),
        "pursuit across planes",
    )
    marks = [e for e in b["effects"] if e["type"] == "border-flight"]
    require(
        len(marks) == 1 and {key: marks[0][key] for key in new} == new,
        "missing phase record",
    )
    end = b["withdrawal"]["deadline"]
    require(
        b["goal"]["local"]["escaped"] == (new if 6 * t < end else None),
        "shifted cutoff",
    )
    if side == "north":
        panel = next(e for e in b["effects"] if e["type"] == "panel")
        require(
            panel["closing"]
            and panel["observedNorth"]
            and not any(e["type"] == "north" for e in b["effects"]),
            "unconfirmed protection",
        )
        arrived = {
            v["id"]: v["at"]
            for v in b["withdrawal"]["arrivals"]
            if v["from"] != "passage-13"
        }
        warning = new["warning"]
        require(
            len(arrived) == 4
            and max(arrived.values()) == arrived["rogue"] < 6 * t
            and warning
            == {
                "speaker": "rogue",
                "listener": who,
                "room": "11a",
                "at": b["epoch"] + arrived["rogue"],
            }
            and [e["warning"] for e in b["effects"] if e["type"] == "scout-warning"]
            == [warning]
            and b["post"]["meeting"] == b["epoch"] + max(arrived.values()),
            "missing personal warning",
        )
    else:
        require(
            side == "south"
            and b["post"]["border"]["begin"] == b["epoch"] + b["at"] + 6,
            "premature travel",
        )


def membership(b):
    q = b["q"]
    snap = b["goal"]["local"]
    flight = b["finishState"]["escaped"]
    if not flight:
        return previous.geometry(q["grid"], None, b)
    # The old lane auditor expects the terminal MATERIAL point. The
    # transition to the Border Ethereal has a distinct, audited receipt.
    material = []
    arrived = b["withdrawal"]["arrivals"]
    for i, loc in zip(IDS, snap["sites"], strict=True):
        tail = [
            a["from"]
            for a in arrived
            if a["id"] == i and a["at"] < b["withdrawal"]["deadline"]
        ]
        if loc == "border-north":
            loc = NORTH
        if loc == "border-south":
            loc = SOUTH if tail else "passage-13"
        material.append(loc)
    previous.geometry(
        q["grid"],
        None,
        {**b, "goal": {**b["goal"], "local": {**snap, "sites": material}}},
    )
    if flight["side"] == "north":
        grid.consistent(flight["feet"] == [0, 5, 5, 5], "unreachable ally")
        return
    positions = dict.fromkeys(IDS[:3], 0)
    for e in b["effects"]:
        if e["type"] == "aid-route" and e["id"] in positions:
            for who in (e["id"], e.get("target")):
                if who:
                    positions[who] += e["spent"]
    feet = [0] + [max(5, abs(positions[k] - positions["wizard"])) for k in IDS[1:3]]
    grid.consistent(
        list(positions.values()) == flight["along"]
        and flight["feet"] == feet
        and max(feet) <= 10
        and min(positions.values()) > 20
        and max(positions.values()) <= 20 + q["tail"],
        "caster cannot see or reach group",
    )
    post = b["post"]["border"]
    remaining = q["deploy"] + 20 + q["tail"] - min(positions.values())
    grid.consistent(
        remaining == post["step"]
        and post["cost"] == 6 * ceil(remaining / 30)
        and (
            not post["canReturn"]
            or b["post"]["meeting"]
            == post["begin"] + post["cost"]
            < flight["when"] + 28800
        ),
        "return speed or duration",
    )


def origin(parent, b):
    require(
        parent["before"] == b["before"]
        and parent["preparation"] == b["preparation"]
        and not b["rankEligible"],
        "altered outer journey",
    )
    require(
        parent["q"]["seed"] == b["q"]["seed"]
        and parent["q"]["grid"] == b["q"]["grid"]
        and parent["q"]["who"] == b["q"]["who"]
        and parent["q"]["condition"] == b["q"]["condition"],
        "different opening",
    )
    p = b["prefix"]
    c = p.get("response")
    if "volley" not in parent:
        require(
            not c
            and b["prefix"] == parent["prefix"]
            and b["orders"] == parent["orders"]
            and b["end"] == parent["end"],
            "foresaw alert",
        )
        return
    require(
        c
        and parent["volley"] == c["volley"]
        and parent["prefix"]["alert"] == p["alert"]
        and p["alert"]["open"] == c["at"],
        "restarted volley",
    )
    previous.volley(parent)
    team = deepcopy(c["volley"]["after"])
    actions = list(c["actions"])
    saves = list(c["saves"])

    def death(i):
        a = team[i]
        if a[2] or a[3] or a[4]:
            return
        die = outside.roll(b["q"]["seed"], 20, "11a-emergency", a[0])
        if die == 20:
            a[2] = 1
            a[5] = 0
        elif die >= 10:
            a[6] += 1
        else:
            a[5] += 1 + (die == 1)
            a[3] = a[5] >= 3
        require(saves.pop(0) == [a[0], die, a[2], a[3], a[5], a[6]], "free recovery")

    def spend(i, k, at, rank, slot, name):
        a = team[i]
        op = actions.pop(0)
        paid = b.get("prepaid", b.get("paid"))
        require(
            a[2] > 0
            and op[:3] == [a[0], k, at]
            and op[4] == rank
            and a[7][slot - 1] > 0
            and [op[3], a[0], at, slot, name] in paid,
            "unpaid spell",
        )
        a[7][slot - 1] -= 1

    death(0)
    if not team[0][2]:
        require(
            p["reason"] == "no-screen-caster"
            and not actions
            and not saves
            and p["end"]["team"] == team,
            "unearned screen",
        )
        return
    now = c["at"]
    spend(0, "seal-skulls", now, 5, 5, "Wall of Force")
    require(c["until"] == now + 600, "wrong concentration time")
    death(1)
    if team[1][3]:
        require(
            p["reason"] == "fallen"
            and not actions
            and not saves
            and p["end"]["team"] == team,
            "free resurrection",
        )
        return
    if len(actions):
        if actions[0][1] == "mend-party":
            spend(1, "mend-party", now, 9, 9, "Mass Heal")
            for j, v in enumerate(team):
                v[2] = min(b["before"]["team"][j][2], v[2] + 175)
                v[4:7] = [False, 0, 0]
        else:
            require(
                not team[1][2] and "Wish" in b["before"]["prepared"][0],
                "no crisis or no Wish",
            )
            now += 6
            spend(0, "mend-ally", now, 6, 9, "Heal")
            team[1][2] = 70
            team[1][4:7] = [False, 0, 0]
    require(
        team == c["recovered"]
        and not actions
        and not saves
        and c["continueAt"] == now + 12
        and c["start"] < c["until"],
        "stale rescue",
    )
    require(
        p["arrows"] == 20 - len(p["shots"])
        and not any(p["enemies"].values())
        and len(p["search"]) == 4
        and any(e["found"] for e in p["search"]),
        "free passage",
    )
    if p["reason"] == "wall-lost":
        lost = c["loss"]
        require(
            "goal" not in b
            and lost["at"] == p["at"] >= c["start"]
            and lost["payments"] == b["paid"]
            and any(e.get("attacks") for e in lost["passage"]),
            "unexplained barrier loss",
        )
    else:
        require(
            c["untilCheck"] == b["epoch"] + b["at"] < c["until"]
            and c["start"] == b["epoch"],
            "unpaid duration",
        )
        team[2][7][4] -= 1
        require(team == b["begin"]["team"], "restored health or reaction cost")


def aperture(b):
    p = b["prefix"]
    c = p.get("response", {})
    if c.get("geometry"):
        geom = c["geometry"]
        rad = geom["radius"]
        h = geom["height"]
        points = geom["centres"]
        grid.consistent(
            0 < rad <= 10
            and h - rad >= 5
            and h + rad <= geom["roomHeight"] == 20
            and geom["feet"] == 40
            and geom["feet"] <= 120
            and len(points) == len({tuple(v) for v in points}) == 7
            and all(
                tuple(z) in set(product((-1.25, 1.25), repeat=3))
                and sum((abs(v) + 1.25) ** 2 for v in z) <= rad**2
                for z in points
            ),
            "not enclosed",
        )
    if "goal" in b:
        previous.geometry(b["q"]["grid"], None, b)
