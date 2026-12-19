"""Recreate group initiative and sight before validating a single hostile roll."""

from copy import deepcopy
from fractions import Fraction

from . import dens_grid as board
from . import grid_policy as grid
from . import wing_count as prior
from .bearing_survival import price
from .field_profiles import require
from .grasp_audit import dice
from .perch_audit import W

MAP = board.sight.lane.DATA
VAULT = [[x * 5, y * 5, 0] for x, y in prior.sight.POSTS]
PIRATE = (5, 2, 5, 20, 60, 1, 4, 3)
PROFILES = {
    "vault-pirate": (VAULT[:4], PIRATE),
    "vault-mage": (VAULT[4:6], (2, 3, 6, 120, 120, 3, 8, 3)),
    "vault-assassin": (VAULT[6:], (10, 3, 7, 80, 320, 1, 8, 4)),
    "cave-pirate": ([[5 * x for x in p] for p in MAP["pirates"]], PIRATE),
    "cave-captain": (
        [[5 * x for x in p] for p in MAP["pier"]],
        (7, 3, 7, 30, 90, 2, 10, 4),
    ),
    "cave-crocodile": ([[5 * x for x in MAP["crocodile"]]], (-1, 1, 8, 5, 5, 3, 10, 5)),
}


def lane(a, b):
    times = [0, 1]
    for j in range(2):
        delta = b[j] - a[j]
        if not delta:
            continue
        for k, edge in enumerate((-5, 5)):
            t = Fraction(10 * MAP["hut"][j + 2 * k] + edge - 2 * a[j], 2 * delta)
            if 0 <= t <= 1:
                times.append(t)
    return not any(
        all(
            10 * MAP["hut"][j] - 5
            <= 2 * (a[j] + (b[j] - a[j]) * t)
            <= 10 * MAP["hut"][j + 2] + 5
            for j in range(2)
        )
        for t in times
    )


def check(m, job, r):
    role, arm, tag, q = job
    v = r.get("escape") or r["loss"]["exit"]
    f = r["route"]
    seed = r["seed"]
    wizard = role == prior.staff.AU
    if "loss" in r:
        z = r["loss"]
        hp = z["condition"][0]
        temp = z["temp"]
        i = 51
        t = z["at"]
        focus = None
        require(
            z["status"] == "seen-out-B6" and hp == 1 and z["where"] == board.ZONES[51],
            "wrong return",
        )
    else:
        hp = f["hp"]
        temp = f["temp"]
        i = f["i"]
        t = f["at"]
        focus = f["focus"]
        require(f["outcome"].startswith("seen-"), "no alarm")
    slots = f["after"]
    if wizard:
        require(
            focus == "Polymorph" and temp == 1 and "Shield" in f["before"]["known"],
            "unavailable defense",
        )
        focus = None
        temp = 0
    contacts = [{"at": t, "i": i, "post": "vault" if i <= 66 else "cave", "turn": 0}]
    for j, step in enumerate(v["trail"], 1):
        if step[1] < 80 <= step[2]:
            contacts.append({"at": step[0], "i": 80, "post": "cave", "turn": j})
    require(
        v["contacts"] == contacts and all(row["at"] <= t for row in v["stations"]),
        "contact timing",
    )
    hero = dice(seed, "bearing/alarm/hero", 1, 20)
    roster = []
    for item in contacts:
        for k, (_, stats) in PROFILES.items():
            if k.startswith(item["post"]):
                d = dice(seed, "dens/join/" + k, 1, 20)
                roster.append({"face": d, "total": d + stats[0], "role": k})
    require(
        v["hero"] == {"face": hero, "total": hero + 1} and v["roster"] == roster,
        "illegal initiative",
    )
    defensive = False
    records = iter(v["log"])
    turns = iter(v["trail"])

    def phase(before, turn):
        nonlocal hp, temp, slots, defensive, focus
        for group in sorted(roster, key=lambda x: -x["total"]):
            name = group["role"]
            area = name.split("-")[0]
            if (group["total"] >= hero + 1) != before:
                continue
            if not any(
                x["post"] == area and x["turn"] < turn + int(not before)
                for x in contacts
            ):
                continue
            points, (_, attacks, bonus, near, far, number, sides, add) = PROFILES[name]
            for pos, cell in enumerate(points):
                target = board.TRACK[i]
                feet = board.span(m, cell, target)
                visible = (
                    51 <= i <= 66 and board.segment(tuple(cell), tuple(target))
                    if area == "vault"
                    else 80 <= i < 111 and lane(cell, target)
                )
                if not visible or feet > far:
                    continue
                for j in range(attacks):
                    if not hp:
                        return
                    shooter = f"{name}/{pos}"
                    addr = f"bearing/alarm/{turn}/{shooter}/{j}"

                    def roll(label, count, d, addr=addr):
                        return [
                            dice(seed, addr + "/" + label, n + 1, d)
                            for n in range(count)
                        ]

                    ds = roll("attack", 1 + int(feet > near), 20)
                    face = min(ds)
                    total = face + bonus
                    base = 13 if wizard else 18 if role == prior.staff.MOON else 11
                    ac = base + 5 * int(defensive)
                    paid = None
                    if (
                        wizard
                        and not defensive
                        and tag == "escape"
                        and face != 1
                        and (face == 20 or total >= ac)
                    ):
                        left = prior.carry.spell(slots, 1)
                        paid = [slots, left]
                        slots = left
                        defensive = True
                    hit = None
                    if face == 20 or face != 1 and total >= base + 5 * int(defensive):
                        mult = 2 if face == 20 else 1
                        damage = roll("damage", number * mult, sides)
                        extra = (
                            roll("poison", 6 * mult, 6)
                            if name == "vault-assassin"
                            else []
                        )
                        value = sum(damage) + sum(extra) + add
                        start = [hp, temp, focus]
                        test = []
                        if focus:
                            dc = min(30, max(10, value // 2))
                            d = roll("focus", 1, 20)[0]
                            mod = 4 if role == prior.staff.MOON else -1
                            test = [[dc, d, mod]]
                            if d + mod < dc:
                                focus = None
                        hp = max(0, hp - max(0, value - temp))
                        temp = max(0, temp - value)
                        if not hp:
                            focus = None
                        hit = {
                            "before": start,
                            "after": [hp, temp, focus],
                            "check": test,
                            "extra": extra,
                            "normal": damage,
                            "value": value,
                        }
                    rec = next(records, None)
                    grid.consistent(
                        rec is not None and rec["dist"] == feet and rec["i"] == i,
                        "shot through cover or wrong range",
                    )
                    require(
                        rec
                        == {
                            "turn": turn,
                            "id": shooter,
                            "j": j,
                            "i": i,
                            "at": t + 6 * turn,
                            "dist": feet,
                            "ds": ds,
                            "total": total,
                            "ac": ac,
                            "paid": paid,
                            "damage": hit,
                        },
                        "post reaction or damage",
                    )

    if not wizard:
        price(m, v, i)
    for turn in range(1, 7):
        phase(True, turn)
        if not hp:
            break
        if wizard:
            jump = v["jump"]
            grid.consistent(
                jump
                and jump["feet"]
                == board.span(m, board.TRACK[i], board.TRACK[-1])
                <= 500,
                "illegal retreat",
            )
            left = prior.carry.spell(slots, 4)
            require(
                jump["rank"] == 4
                and jump["at"] == t + 6
                and v["costs"] == [[jump["id"], W, t + 6, True, slots, left]],
                "unpaid jump",
            )
            slots = left
            i = board.COVE
            break
        at, start, i, *_ = next(turns)
        require(at == t + 6 * turn and start < i, "extra time")
        if i == board.COVE:
            break
        phase(False, turn)
        if not hp:
            break
    require(
        next(records, None) is None
        and next(turns, None) is None
        and v["slots"] == slots
        and v["location"] == board.ZONES[i]
        and v["hp"] == hp
        and v["temp"] == temp
        and v["con"] == focus
        and bool(hp) == (i == board.COVE),
        "unsettled post",
    )
    require(
        (v["status"] == "down") == (not hp)
        and bool(r.get("visit")) == (v["status"] in ("ready", "reported")),
        "unearned sequel",
    )
    if wizard and hp:
        care = r["care"]
        require(bool(care) == (hp < 62), "treatment")
        if care:
            cast = care["hit"]
            ds = [dice(seed, "wing/treat", j, 4) for j in (1, 2)]
            require(
                cast["rank"] == 1
                and cast["before"] == hp
                and cast["dice"] == ds
                and cast["after"] == min(62, hp + 5 + sum(ds))
                and care["after"] == prior.carry.spell(care["before"], 1),
                "free healing",
            )
        visit = r["visit"]
        n = visit.get("first", visit)["prior"]["next"]
        require(
            n["before"] == slots
            and n["bardBefore"] == (care["after"] if care else r["first"]["after"]),
            "reset after retreat",
        )
        # The campaign reaction history includes the post fight. Its
        # cost is already in the later encounter's opening slots.
        scoped = deepcopy(visit)
        arena = scoped.get("first", scoped)["after"]
        if arena:
            expected = [[x["at"], W, 1] for x in v["log"] if x["paid"]]
            shield = arena["record"]["shields"]
            require(
                [x for x in shield if x[0] <= v["at"]] == expected, "unbound Shield"
            )
            arena["record"]["shields"] = [x for x in shield if x[0] > v["at"]]
        prior.sensor(m, ("sensor", role, arm, seed), q, scoped)
    elif r.get("visit"):
        require(
            v["picture"]["report"]["id"] == v["course"]["book"]["receipt"]["id"],
            "report before safety",
        )
        prior.transfer(
            m, role, q, {**r, "route": {**f, **v, "after": v["slots"], "focus": focus}}
        )
