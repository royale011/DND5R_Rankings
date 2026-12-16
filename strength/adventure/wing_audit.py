"""Check receipts without running or importing the combat policy."""

from . import dens_grid as geometry
from . import dens_survey as survey
from . import grasp_audit as old
from . import grid_policy as grid
from . import perch_audit as first
from . import treasury_sight as sight
from .field_profiles import require
from .perch_audit import SPOT, B, D, G, H, W


def spell(before, rank):
    slots = before[:]
    slots[rank - 1] -= 1
    require(min(slots) >= 0, "unavailable slot")
    return slots


def memory(m, prior, policy):
    z = prior["probe"]
    out = prior["retreat"]
    if not out["seen"] or policy == "no-recall":
        return None
    moves = out["moves"]
    if not moves and policy != "glimpse":
        return None
    i = 16 if moves else 17
    time, receipt = moves[0][2:4] if moves else z["legs"][-1][1:3]
    grid.consistent(
        geometry.visible(m, survey.point(i, True), 1, survey.ENTRY, 120)
        and survey.central(i) == bool(moves),
        "insufficient view",
    )
    require(
        z["temp"] == 1
        and z["con"] == "Polymorph"
        and time < out["at"]
        and out["jump"]
        and out["where"] == "cove"
        and out["hp"] > 0
        and any(
            v[0:2] == [time, receipt] and v[-1] == geometry.ZONES[i]
            for v in z["actions"]
        ),
        "unearned mental image",
    )
    return {
        "owner": B,
        "kind": "clear" if moves else "glimpse",
        "place": SPOT,
        "seenAt": time,
        "event": receipt,
        "back": out["jump"]["id"],
    }


def trip(m, seed, q, r):
    world = q["world"]
    mode = world["situation"]["wing"]
    src = r["source"]
    t = r["trip"]
    out = src["retreat"]
    require(
        seed == world["seed"] == src["seed"]
        and "packet" not in world["situation"]
        and not world["survey"]
        and t["image"] == memory(m, src, mode["recall"]),
        "foreign information",
    )
    prior = t["before"]
    require(
        [x[0] for x in prior] == [W, H, B, G]
        and all(x[1] == "cove" and x[2] > 0 for x in prior)
        and t["when"] == out["at"]
        and prior[2][2:] == [out["hp"], out["after"], None, 0]
        and t["at"] < src["first"]["night"],
        "lost scout or restored party",
    )
    if not t["image"]:
        require(
            t["stage"] == ("insufficient" if out["seen"] else "no-sight")
            and t["at"] == t["when"]
            and t["after"] == prior
            and not any(
                t[x]
                for x in ("heals", "actions", "spells", "doors", "veil", "departure")
            )
            and r["visit"] is None,
            "free retry",
        )
        return
    steps = t["actions"]
    require(
        len({e[0] for e in steps}) == len(steps)
        and len({e[2] for e in t["spells"]}) == len(t["spells"]),
        "duplicate turn",
    )
    actions = iter(steps)
    pays = iter(t["spells"])
    slot = out["after"]
    now = t["when"]
    hp = out["hp"]

    def use(who, name, ch, *targets, rank=0, dt=0):
        nonlocal slot
        a = next(actions)
        require(
            a[1:6] == [who, name, ch, now, now + dt]
            and a[6:] == [*targets, *[None] * (3 - len(targets))],
            "bad action " + name,
        )
        if rank:
            left = spell(slot, rank)
            require(next(pays) == [a[0], who, now, True, slot, left], "unfunded spell")
            slot = left
        return a[0]

    use(G, "give", "free", None, H)
    require(t["gem"]["holder"] == H and t["gem"]["at"] == "cove", "first sapphire")
    now += 6
    use(B, "compare-sapphire", "main")
    way = list(sight.POINTS)
    for target in way[1:]:
        now += 6
        for who in (B, G):
            use(who, "move", "movement", target)
    now += 6
    if mode["veil"]:
        id_ = use(B, "west-veil", "main", None, G, rank=2)
        v = t["veil"]
        require(
            v["token"] == id_
            and v["second"]
            and v["who"] == B
            and v["to"] == G
            and v["at"] == now
            and v["until"] == now + 3600
            and not sight.sound(m, seed, way[-1], "recast")["heard"],
            "old concentration",
        )
    else:
        require(not t["veil"], "unpaid veil")
    count = 0
    for i in range(mode["wait"]):
        now += 6
        if i >= mode["casts"] or hp > 36:
            continue
        receipt = use(B, "wing-word", "bonus", rank=3)
        dice = [old.dice(seed, "wing/word", j + 1 + i * 6, 4) for j in range(6)]
        remain = min(73, hp + sum(dice) + 5)
        require(
            t["heals"][count]
            == {
                "id": receipt,
                "at": now,
                "dice": dice,
                "before": hp,
                "after": remain,
                "mod": 5,
                "voice": sight.sound(m, seed, way[-1], f"word/{i}"),
            },
            "unearned healing",
        )
        hp = remain
        count += 1
    require(len(t["heals"]) == count, "free recovery")
    site = mode["site"]
    for target in way[way.index(site) :][::-1][1:]:
        now += 6
        for who in (B, G):
            use(who, "move", "movement", target)
    now += 6 * int(site != way[-1])
    use(G, "offer-passage", "exclusive", B, dt=6)
    now += 6
    pos = sight.site(site)
    end = sight.TARGET
    distance = geometry.span(m, pos, end)
    arrival = distance <= 500
    if arrival:
        use(B, "cast:Dimension Door", "main", SPOT, None, G, rank=4)
        (jump,) = t["doors"]
        grid.consistent(
            (jump["origin"], jump["destination"], jump["offset"], jump["feet"])
            == (pos, end, geometry.delta(pos, end), distance),
            "wrong landing",
        )
        require(
            jump["outcome"] == "arrival"
            and jump["ids"] == [B, G]
            and t["departure"] == sight.sound(m, seed, site, "door"),
            "passenger or sound",
        )
    else:
        require(not t["doors"] and t["departure"] is None, "free out-of-range jump")
    require(
        (t["stage"] == "arrived") == arrival
        and t["stage"] in ("arrived", "no-jump")
        and now == t["at"]
        and next(actions, None) is None
        and next(pays, None) is None,
        "wrong moment",
    )
    place = SPOT if arrival else site
    require(
        t["after"]
        == [
            prior[0],
            prior[1],
            [B, place, hp, slot, "Invisibility" if mode["veil"] else None, 0],
            [G, place, *prior[3][2:]],
        ]
        and bool(r["visit"]) == arrival,
        "party rollback",
    )


def combat(m, seed, q, r):
    v = r["visit"]
    if not v:
        return
    z = v.get("first", v)
    p = z["prior"]
    last = p["last"]
    t = r["trip"]
    data = z["after"]
    require(
        p["next"] == t
        and p["seed"] == seed
        and p["night"] == r["source"]["first"]["night"],
        "lost arrival",
    )
    if t["departure"]["heard"] and t["halt"]:
        require(data is None and last["stage"] == "shore-alert", "ignored alarm")
        return
    require(
        last["stage"] == "hand-contact"
        and [x[2] for x in last["completed"]]
        == ["offer-passage", "inspect-hoard", "cast:Mage Hand"]
        and last["at"] == t["at"] + 12
        and last["reach"]["discovery"]["finding"] == "loose",
        "unknown loot",
    )
    people = data["initial"]["people"]
    require(
        [
            [k, at, hp, slots, con, temp]
            for k, at, hp, _, _, _, _, con, slots, temp in people
        ]
        == t["after"]
        and data["fire"] == last["party"]
        and data["initial"]["gems"] == last["places"][4:],
        "lost charges",
    )
    c = data["record"]["combat"]
    for group in c["order"]:
        role = group["role"]
        faces = [first.old.face(seed, role)]
        if role == "guide" and t["veil"]:
            faces.append(first.old.face(seed, "guide/advantage"))
        require(
            group["face"] == max(faces)
            and group["total"]
            == max(faces)
            + {"guide": 3, "pilot": 2, "Sablewing": 12, "Darkmantles": 3}[role]
            and (group.get("dice") == faces if len(faces) > 1 else "dice" not in group),
            "incorrect initiative",
        )
    if t["veil"]:
        first.fight(m, q, z)
    else:
        require(
            people[2][7] is None
            and last["at"]
            == data["initial"]["at"]
            == data["record"]["started"]["trigger"]
            and c["round"] <= 30,
            "invisible without payment",
        )
    first.paid(data)
    if data["stage"] == "installed":
        first.receipts(m, z)
    if "first" not in v:
        require(data["stage"] in ("installed", "lair", "split"), "missing continuation")
        return
    require(
        data["stage"] == "departed"
        and len(data["jumps"]) == 1
        and data["jumps"][0]["ids"] == [B, G]
        and data["jumps"][0]["destination"] == sight.HOME,
        "invalid return",
    )
    post = v["after"]
    caster = q["world"]["subject"].startswith("Wizard:")
    who, role = (W, "Wizard") if caster else (H, "Guard")
    key = (
        "field",
        "Wizard" if caster else "Ref",
        "guest" if caster else "guard",
        "step",
        seed,
    )
    old.previous.knowledge(m, ("field", False, "hand", "secure", seed), q, v)
    first.paid(
        {
            "actions": post["entries"],
            "debits": post["debits"],
            "initial": data["end"],
            "end": post["end"],
            "record": post,
        }
    )
    old.custody(data, post, who, role)
    briefing = post["briefing"]
    facts = briefing["facts"]
    pay = post["shore"]["people"]
    count = sum(pay[2][8][3:])
    require(
        count == 1
        and not facts["backup"]
        and briefing["recommended"] == who
        and briefing["at"] == post["shore"]["at"] + 6,
        "wrong payer",
    )
    eligible = (
        caster and sum(pay[0][8][3:]) >= 1 and q["world"]["situation"]["wing"]["share"]
    )
    loss = max([0] + [v[6] - v[7] for v in c["tape"] if v[2:4] == ["hit", B]])
    require(
        facts["canPay"] == eligible
        and facts["pilot"] == briefing["state"]["people"][2][2]
        and facts["loss"] == loss
        and facts["known"]
        and facts["room"]
        and facts["time"] == p["night"] - briefing["at"],
        "hidden cost",
    )
    style = q["world"]["situation"]["grasp"]["style"]
    advice = {
        "urgent": eligible,
        "careful": False,
        "usual": eligible and facts["pilot"] > loss,
    }
    require(
        briefing["advice"] == advice and bool(post["departed"]) == advice[style],
        "wrong departure",
    )
    if not post["departed"]:
        require(post["stage"] == "defer" and not post["back"], "missing hold")
        return
    # Only the Wizard can afford the return. Reconstruct the clock using
    # the already witnessed rounds and check the new carrier list here.
    ready = post["ready"]
    depart = post["departed"]
    defender = post["defender"]
    require(
        ready["willing"] == [B, W]
        and ready["carriers"] == [W]
        and ready["at"] == briefing["at"] + 6
        and depart["at"] == ready["at"] + 6
        and depart["rank"] == 5
        and depart["who"] == B,
        "missing partner",
    )
    access = {
        **post,
        "end": {
            "gems": [
                data["end"]["gems"][0],
                [
                    D,
                    data["end"]["gems"][1][1],
                    "vigil-custody/" + data["end"]["gems"][1][1],
                ],
            ]
        },
    }
    point = old.previous.guard(m, data, access)
    release = defender["release"]
    roll = first.old.face(seed, "second")
    extra = {"index": 4, "role": "second", "face": roll, "mod": 3, "total": roll + 3}
    order = sorted([*c["order"], extra], key=lambda x: (-x["total"], x["index"]))
    roles = [x["role"] for x in order]
    pilot = roles.index("pilot")
    require(
        release == {"order": order, "start": pilot, "dragon": roles.index("Sablewing")},
        "changed turn order",
    )
    (prep,) = [x for x in post["events"] if x["op"] == "ready"]
    require(
        prep["at"] == depart["at"] - 6 * (roles.index("second") > pilot)
        and prep["until"] == depart["at"],
        "invalid readied action",
    )
    old.consume(key, m, q, data, post, who, role)
    old.combat(m, key, data, post, point, who, role)
    if post["back"]:
        require(
            post["back"]["who"] == W and post["back"]["rank"] == 4, "unfunded return"
        )


def check(m, key, q, r):
    _, _role, _plan, seed = key
    trip(m, seed, q, r)
    combat(m, seed, q, r)
