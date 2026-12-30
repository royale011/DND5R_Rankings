"""Rebuild the sequence of legal opportunities. The observer's action is already spent."""

from copy import deepcopy

from . import bearing_audit as course
from . import bearing_defense as defense
from . import bearing_survival as life
from . import dens_grid as board
from . import grid_policy as grid
from . import lookout_clock as clock
from . import wing_audit as returned
from . import wing_count as check
from . import wing_staff as actors
from .field_profiles import require
from .grasp_audit import dice
from .perch_audit import B, W


def challenge(m, job, f, esc, call, bard=False):
    role, _, _, q = job
    seed = q["world"]["seed"]
    caster = bard or role == actors.AU
    v = esc["alarm"] if bard else esc
    target = B if bard else W
    start = f["turns"][-1][0]
    now = f["at"]
    where = f["i"]
    order = clock.order(seed)
    scores = dict(order["scores"])
    hp = f["hp"]
    buffer = f["temp"]
    focus = f["con"] if bard else f["focus"]
    if caster:
        require(buffer == 1 and focus == "Polymorph", "lost shape before response")
        buffer = 0
        focus = None
    slots = f["after"]
    permitted = {r[0] for r in call["call"]["listeners"] if r[3]}
    contacts = [{"i": where, "post": "vault", "turn": 0, "at": now}]
    actions = iter(v["log"])
    shield = False
    origins = call["positions"]
    established = order["scores"].copy()
    if not caster:
        life.price(m, v, where)

    def join(at, turn):
        contacts.append({"post": "cave", "i": 80, "turn": turn, "at": at})
        for k, (_, stats) in defense.PROFILES.items():
            if k.startswith("cave"):
                established.append([k, stats[0] + dice(seed, "dens/join/" + k, 1, 20)])

    def act(person, at, turn):
        nonlocal hp, buffer, focus, slots, shield
        if not hp:
            return
        role_name, j = person.split("/")
        spots, (_, times, bonus, near, far, number, sides, add) = defense.PROFILES[
            role_name
        ]
        pt = origins.get(person, spots[int(j)])
        cell = board.TRACK[where]
        if role_name.startswith("cave"):
            if (
                person not in permitted
                or not 80 <= where < 111
                or not defense.lane(pt, cell)
            ):
                return
        elif not clock.sees(pt, where):
            return
        feet = board.span(m, pt, cell)
        if feet > far:
            return
        for k in range(times):
            if not hp:
                return
            token = f"bearing/alarm/{turn}/{person}/{k}/"
            ds = [
                dice(seed, token + "attack", j + 1, 20)
                for j in range(1 + int(feet > near or feet <= 5))
            ]
            face = min(ds)
            total = face + bonus
            normal = 12 if bard else 13 if caster else 18 if role == actors.MOON else 11
            ac = normal + int(shield) * 5
            paid = None
            if (
                not bard
                and caster
                and not shield
                and face != 1
                and (face == 20 or total >= ac)
            ):
                left = returned.spell(slots, 1)
                paid = [slots, left]
                slots = left
                shield = True
            damage = None
            if face == 20 or face != 1 and total >= normal + int(shield) * 5:
                before = [hp, buffer, focus]
                times_ = 1 + int(face == 20)
                ds1 = [
                    dice(seed, token + "damage", j + 1, sides)
                    for j in range(number * times_)
                ]
                ds2 = (
                    [dice(seed, token + "poison", j + 1, 6) for j in range(6 * times_)]
                    if role_name == "vault-assassin"
                    else []
                )
                value = sum(ds1) + sum(ds2) + add
                tests = []
                if focus:
                    dc = min(30, max(10, value // 2))
                    d = dice(seed, token + "focus", 1, 20)
                    mod = 4 if role == actors.MOON else -1
                    tests = [[dc, d, mod]]
                    if d + mod < dc:
                        focus = None
                hp = max(0, hp - max(0, value - buffer))
                buffer = max(0, buffer - value)
                if not hp:
                    focus = None
                damage = {
                    "normal": ds1,
                    "extra": ds2,
                    "value": value,
                    "before": before,
                    "after": [hp, buffer, focus],
                    "check": tests,
                }
            receipt = next(actions, None)
            grid.consistent(
                receipt is not None
                and receipt["dist"] == feet
                and receipt["i"] == where,
                "missing view or distance",
            )
            require(
                receipt
                == {
                    "turn": turn,
                    "id": person,
                    "j": k,
                    "i": where,
                    "at": at,
                    "dist": feet,
                    "ds": ds,
                    "total": total,
                    "ac": ac,
                    "paid": paid,
                    "damage": damage,
                },
                "repeated turn or wrong cost",
            )

    for who in call["remaining"]:
        act(who, start + 6 * int(scores[who.split("/")[0]] >= order["target"]), 1)
    if not caster:
        for turn, (time, begin, end, *_) in enumerate(v["trail"], 1):
            require(
                time == start + 6 * turn and hp and begin == where, "late departure"
            )
            if begin < 80 <= end and permitted:
                join(time, turn)
            where = end
            if where == board.COVE:
                break
            for name, score in sorted(
                established, key=lambda row: (row[1] >= order["target"], -row[1])
            ):
                for k in range(len(defense.PROFILES[name][0])):
                    act(
                        f"{name}/{k}",
                        time + 6 * int(score >= order["target"]),
                        turn + int(score >= order["target"]),
                    )
        require(not hp or where == board.COVE, "truncated flight")
    elif hp:
        jump = esc["jump"]
        left = returned.spell(slots, 4)
        require(
            jump
            and jump["at"] == start + 6
            and jump["rank"] == 4
            and esc["costs"] == [[jump["id"], target, start + 6, True, slots, left]],
            "unpaid return",
        )
        grid.consistent(
            board.span(m, board.TRACK[where], board.TRACK[-1]) == jump["feet"] <= 500,
            "exit range",
        )
        slots = left
        where = board.COVE
    else:
        require(not esc["jump"] and not esc["costs"], "unconscious teleport")
    require(
        next(actions, None) is None
        and esc["hp"] == hp
        and esc["temp"] == buffer
        and esc["con"] == focus
        and (esc["after"] if bard else v["slots"]) == slots
        and (esc["where"] if bard else v["location"]) == board.ZONES[where],
        "lost actor state",
    )
    require(
        v["contacts"] == contacts
        and v["hero"] == {"face": order["target"] - 1, "total": order["target"]}
        and v["roster"]
        == [
            {"role": g, "total": score, "face": score - defense.PROFILES[g][1][0]}
            for g, score in established
        ],
        "unauthorized reinforcements",
    )


def wizard(m, job, r, field):
    role, arm, _, q = job
    hp = field["hp"]
    care = r["care"]
    require(
        role == actors.AU
        and hp > 0
        and field["jump"]
        and (field["location"] == "cove")
        and "Arcane Eye" in r["route"]["before"]["known"]
        and bool(care) == (hp < 62),
        "unearned sensor attempt",
    )
    charges = r["first"]["after"]
    if care:
        ds = [dice(r["seed"], "wing/treat", i, 4) for i in (1, 2)]
        hit = care["hit"]
        charges = returned.spell(charges, 1)
        require(
            care["after"] == charges
            and hit["rank"] == 1
            and hit["dice"] == ds
            and hit["before"] == hp
            and hit["after"] == min(62, hp + sum(ds) + 5)
            and care["newHP"] == hit["after"],
            "free treatment",
        )
    visit = deepcopy(r["visit"])
    entry = visit.get("first", visit)
    n = entry["prior"]["next"]
    require(
        n["before"] == (field["slots"] if r["escape"] else field["after"])
        and n["bardBefore"] == charges,
        "reset slots",
    )
    arena = entry["after"]
    if arena and r["escape"]:
        paid = [[x["at"], W, 1] for x in field["log"] if x["paid"]]
        all_casts = arena["record"]["shields"]
        require(
            [x for x in all_casts if x[0] <= field["at"]] == paid, "unbound reaction"
        )
        arena["record"]["shields"] = [x for x in all_casts if x[0] > field["at"]]
    check.sensor(m, ("sensor", role, arm, r["seed"]), q, visit)


def review(m, job, r, adjacent=False):
    role, _arm, _label, q = job
    f = r["route"]
    e = r["escape"]
    require(
        f["before"]["identity"] == role
        and r["first"]["initial"]["roster"] == [role, "Guard", "Bard", "Guide"]
        and not f["rankEligible"]
        and not r["first"]["faults"]
        and not q["world"]["survey"]
        and "packet" not in q["world"]["situation"],
        "foreign route",
    )
    call = clock.windows(m, job, r["first"], f, adjacent=adjacent)
    require(
        bool(call) == bool(e) == f["outcome"].startswith("seen-"), "turn not carried"
    )
    course.movement(m, job, r)
    course.clearance(m, f)
    field = e or f
    if call:
        challenge(m, job, f, e, call)
        require((e["status"] == "down") == (e["hp"] == 0), "false death")
    retry = (e and e["status"] == "ready") or (
        role == actors.AU and f["outcome"] == "back-without-view"
    )
    receipt = field["course"]["book"]["receipt"]
    require(bool(r["visit"]) == bool(retry or receipt), "free entry")
    if retry:
        wizard(m, job, r, field)
    else:
        require(not r["care"], "unearned treatment")
        if receipt and e:
            require(
                receipt["id"] == e["picture"]["report"]["id"]
                and e["location"] == "cove"
                and e["hp"] > 0
                and not e["report"]["active"],
                "remote report",
            )
            check.transfer(
                m,
                role,
                q,
                {**r, "route": {**f, **e, "after": e["slots"], "focus": e["con"]}},
            )


def companion(m, job, r):
    role, _arm, _label, q = job
    src = r["source"]
    f = src["probe"]
    ret = src["retreat"]
    require(
        src["first"]["initial"]["roster"] == [role, "Guard", "Bard", "Guide"]
        and not src["first"]["faults"]
        and src["seed"] == q["world"]["seed"]
        and bool(f) == (src["first"]["stop"] == "returned"),
        "changed party",
    )
    if not f:
        require(not ret and not r["trip"] and not r["visit"], "orphan visit")
        return
    require(
        f["after"] == returned.spell(f["before"], 4) and not f["rankEligible"],
        "unpaid polymorph",
    )
    call = clock.windows(m, job, src["first"], f, True)
    require(bool(call) == (f["outcome"] == "alarm"), "unknown warning")
    if call:
        require(not r["trip"] and not r["visit"] and not ret["seen"], "borrowed memory")
        challenge(m, job, f, ret, call, True)
    elif f["outcome"] == "declined":
        require(
            not ret and not r["visit"] and not r["trip"] and len(f["hides"]) == 2,
            "declined outside safety",
        )
    else:
        require(
            f["join"] and ret["jump"] and ret["after"] == returned.spell(f["after"], 4),
            "unpaid bard exit",
        )
        returned.check(m, ("bard", role, "observed", src["seed"]), q, r)
