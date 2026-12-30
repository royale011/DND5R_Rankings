"""Independent per-hit threshold and distribution checks, including the two fighter surges."""

from collections import Counter
from fractions import Fraction
from functools import cache

from . import grid_policy as grid
from . import pursuit_audit as review
from . import shelter_breach as combat
from .decision_trials import table
from .field_profiles import require
from .passage_audit import slot
from .shelter_draws import face as roll_face

# Signed equipment and printed ability modifiers for the selected second seats.
MODS = {"Cleric": -1, "Wizard": 3, "Barbarian": 5, "Fighter": 5, "Paladin": 5, "Ref": 1}


@cache
def pools(count, size):
    a = Counter({0: 1})
    for _ in range(count):
        b = Counter()
        for v, multiplicity in a.items():
            for die in range(1, size + 1):
                b[v + die] += multiplicity
        a = b
    return a


@cache
def single(who, brutal=False, rapier=False, duel=False, archery=None):
    require(not rapier or who in combat.SHOP, "wrong equipment")
    size = 8 if rapier else combat.GEAR[who][3]
    advantage = who == "Barbarian" and not brutal
    modifier = 2 if rapier and who == "Ref" else MODS[who]
    bonus = modifier + (6 if who != "Ref" else 0)
    if archery:
        require(who == "Fighter" and not rapier and not duel, "incompatible loadout")
        size = 8
        bonus += 2
    out = Counter()
    for d in range(1, 21):
        p = Fraction(2 * d - 1, 400) if advantage else Fraction(1, 20)
        if archery == "bow-near":
            p = Fraction(41 - 2 * d, 400)
        if d == 1 or (d != 20 and d + bonus < 17):
            out[0] += p
            continue
        copies = 2 if d == 20 else 1
        for v, n in pools(copies, size).items():
            extra = 2 * copies if brutal else copies if who == "Paladin" else 0
            die = 10 if brutal else 8
            for amount, k in pools(extra, die).items():
                harm = v + amount + modifier + 4 * int(who == "Barbarian") + 2 * duel
                out[harm if harm >= 10 else 0] += p * Fraction(
                    n * k, size**copies * die**extra
                )
    require(sum(out.values()) == 1, "incomplete attack law")
    return out


@cache
def chance(who, rounds, extra=True, rapier=False, style="neutral"):
    # One uninterrupted, upright striker with the same adjacency on each
    # turn. No contribution from an ally, no damage carried from a trial.
    require(
        style == "neutral"
        or (
            who == "Fighter"
            and style in ("duel", "finesse", "dual", "bow-near", "bow-clear")
        ),
        "undocumented style",
    )
    hp = Counter({80: Fraction(1)})
    for t in range(rounds):
        n = combat.GEAR[who][4] * (1 + int(who == "Fighter" and t < 2 and extra))
        for j in range(n + int(style == "dual")):
            hits = single(
                who,
                who == "Barbarian" and j == 0 and extra,
                rapier or style == "finesse",
                style in ("duel", "finesse"),
                style if style.startswith("bow-") else None,
            )
            after = Counter()
            for left, mass in hp.items():
                for damage, p in hits.items():
                    after[max(0, left - damage)] += mass * p
            hp = after
    require(sum(hp.values()) == 1, "incomplete column law")
    return hp[0]


def odds():
    rows = [["class", "turns", "technique", "numerator", "denominator", "probability"]]
    for who in combat.GEAR:
        for rounds in (1, 2, 3, 4):
            for use in (True, False) if who in ("Barbarian", "Fighter") else (True,):
                p = chance(who, rounds, use)
                rows.append(
                    [
                        who,
                        rounds,
                        "full" if use else "no-extra",
                        p.numerator,
                        p.denominator,
                        f"{float(p):.9f}",
                    ]
                )
            if who in combat.SHOP:
                p = chance(who, rounds, True, True)
                rows.append(
                    [
                        who,
                        rounds,
                        "rapier",
                        p.numerator,
                        p.denominator,
                        f"{float(p):.9f}",
                    ]
                )
            if who == "Fighter":
                for style in ("duel", "finesse", "dual", "bow-near", "bow-clear"):
                    p = chance(who, rounds, style=style)
                    rows.append(
                        [
                            who,
                            rounds,
                            style,
                            p.numerator,
                            p.denominator,
                            f"{float(p):.9f}",
                        ]
                    )
    return table(rows)


def same_entrance(b, old):
    if b["q"].get("style") != "dual":
        return b["epoch"] == old["epoch"] and b["prefix"] == old["prefix"]
    p = b["prefix"]
    ctrl = old["prefix"]
    mark = ctrl["timeline"][-2][0]
    return (
        b["epoch"] == old["epoch"] + 6
        and b["initialEquipment"][1]["hands"] == 1
        and p["actions"][:-2] == ctrl["actions"][:-1]
        and p["actions"][-2][:2] == [mark, "cleric"]
        and p["actions"][-2][3:] == ["inventory:hold", "cleric-5"]
        and p["actions"][-1][0] == mark + 12
        and p["actions"][-1][3] == "lamp"
        and p["timeline"][:-1] == ctrl["timeline"][:-1]
        and p["doors"][:-1] == ctrl["doors"][:-1]
        and p["spells"] == ctrl["spells"]
        and p["shard"] == ctrl["shard"]
    )


def audit(b, draws):
    q = b["q"]
    who = q["who"]
    _, weapon, _, size, count, _, _ = combat.GEAR[who]
    mod = MODS[who]
    if q.get("shopping") == "rapier":
        require(
            who in combat.SHOP
            and b["initialEquipment"][1]["mass"]
            == (8022 if who == "Fighter" else 8670),
            "missing storage",
        )
        weapon = "Rapier"
        size = 8
        mod = 2 if who == "Ref" else 5
    ammo = 20
    bow = q.get("bow", False)
    if bow:
        require(
            who in combat.SHOP and "style" not in q and not q.get("shopping"),
            "crossed build",
        )
        weapon, size, mod = (
            ("Longbow", 8, 5) if who == "Fighter" else ("Shortbow", 6, 2)
        )
    keys = {r[2]: r for r in b["orders"]}
    hp = 80
    crack = None
    charges = 2
    seen = set()
    drew = False
    events = [e for e in b["effects"] if e["type"] == "smash"]
    declared = [v for v in b["orders"] if v[3] in ("break-pillar", "repeat-pillar")]
    require(
        [e["action"] for e in events] == [o[2] for o in declared], "unrecorded attack"
    )
    for e in events:
        order = keys[e["action"]]
        t = e["round"]
        burst = e["burst"]
        if not drew:
            require(
                any(
                    o[1] == "cleric" and o[3] == "inventory:hold"
                    for o in b["orders"][: b["orders"].index(order)]
                ),
                "weapon was not drawn",
            )
            drew = True
        require(
            order
            == [
                t,
                "cleric",
                e["action"],
                "repeat-pillar" if burst else "break-pillar",
                "pillar-west",
                0,
            ]
            and (t, burst) not in seen
            and e["weapon"] == weapon
            and e["hand"] == q["item"]
            and e["mod"] == mod
            and e["prof"] == 6 * int(who != "Ref")
            and e["reckless"] == (who == "Barbarian" and q["reckless"])
            and q["hold"] <= t < q["limit"] - 1,
            "wrong person, weapon, turn or permission",
        )
        require(
            not e["rage"]
            or any(z["type"] == "rage" and z["round"] <= t for z in b["effects"]),
            "unpaid rage",
        )
        if burst:
            require(
                who == "Fighter"
                and (t, False) in seen
                and e["pay"] == charges > 0
                and e["remaining"] == charges - 1,
                "invented surge",
            )
            charges -= 1
        seen.add((t, burst))
        style = q.get("style")
        nick = style == "dual" and not burst
        if style:
            require(
                e["style"] == ("Two-Weapon Fighting" if style == "dual" else "Dueling")
                and e["nick"] == nick
                and who == "Fighter"
                and ("shopping" in q) == (style == "finesse"),
                "changed style",
            )
        require(0 < len(e["hits"]) <= count + nick, "unearned attack count")
        if bow:
            ammo -= len(e["hits"])
            require(
                e["stock"] == ammo >= 0
                and e["accuracy"] == 2 * int(who == "Fighter")
                and e["near"] == (e["distanceToFoe"] <= 5 and e["inSight"]),
                "free arrow, feat or hidden foe",
            )
        for j, h in enumerate(e["hits"]):
            ix = 6 if j == 3 else j + int(burst) * count
            if style:
                require(
                    h["blade"]
                    == ("Shortsword" if j == 0 and style == "dual" else weapon),
                    "wrong light weapon",
                )
            brutal = bool(e["reckless"] and j == 0)
            require(
                hp > 0
                and h["prior"] == hp
                and h["index"] == ix
                and len(h["faces"])
                == 1 + int(e["reckless"] and not brutal or bow and e["near"]),
                "duplicate or unknown attack",
            )
            face = (min if bow and e["near"] else max)(h["faces"])
            total = (
                face + mod + (0 if who == "Ref" else 6) + (e["accuracy"] if bow else 0)
            )
            hit = face == 20 or face != 1 and total >= 17
            copies = int(hit) * (1 + int(face == 20))
            require(
                h["hit"] == hit
                and h["natural"] == face
                and h["total"] == total
                and h["crit"] == (face == 20),
                "invalid contact",
            )
            for field, n, die in [
                ("faces", len(h["faces"]), 20),
                ("base", copies, size),
                ("extra", 2 * copies if brutal else 0, 10),
                ("light", copies if who == "Paladin" else 0, 8),
            ]:
                require(len(h[field]) == n, "lost or doubled component")
                for a, v in enumerate(h[field]):
                    addr = (q["seed"], t, ix, field, a, die)
                    require(
                        1 <= v <= die
                        and draws.setdefault(addr, v) == v
                        and v
                        == roll_face(
                            q["seed"],
                            t,
                            ix,
                            {
                                "faces": "aim",
                                "base": "weapon",
                                "extra": "brutal",
                                "light": "radiant",
                            }[field],
                            a,
                            die,
                        ),
                        "changed face",
                    )
            dmg = (
                max(
                    0,
                    sum(h["base"] + h["extra"] + h["light"])
                    + mod
                    + 4 * int(e["rage"])
                    + 2 * int(style in ("duel", "finesse")),
                )
                if hit
                else 0
            )
            hp = max(0, hp - (dmg if dmg >= 10 else 0))
            require(h["damage"] == dmg and h["after"] == hp, "incorrect threshold")
            if hp == 0:
                crack = t * 6
        require(len(e["hits"]) == count + nick or not hp, "stale pillar")
    if bow and b["end"][1][2] and not any(d[0] == "cleric" for d in b["dropped"]):
        require(
            b["endingEquipment"][1]["mass"]
            == b["initialEquipment"][1]["mass"] - 5 * (20 - ammo),
            "unaccounted ammunition",
        )
    pillar = b["pillars"][0]
    require(
        pillar["hp"] == hp
        and pillar["ac"] == 17
        and pillar["threshold"] == 10
        and all(p["hp"] == 80 for p in b["pillars"][1:]),
        "unexplained pillar damage",
    )
    good = [z["at"] for z in b["checks"] if z["success"]]
    require(
        not (crack is not None and good) and (not q["physical"] or not b["checks"]),
        "two solutions counted",
    )
    stop = crack if crack is not None else min(good, default=None)
    require(
        b["withdrawal"]["workshopDisabledAt"] == stop
        and b["goal"]["disabled"] == (stop is not None and stop < 30),
        "wrong task endpoint",
    )
    if crack is None:
        review.clock(b)
    else:
        facts = review.origins(b["orders"], b["effects"])
        require(
            b["watch"] == {k: v + b["epoch"] for k, v in facts.items()}
            and facts["deadline"] == 30
            and b["goal"]["at"] == min(b["at"], 30),
            "earlier clock hidden",
        )
        for i, v in enumerate(
            e for e in b["effects"] if e["type"] == "initiative-dice"
        ):
            r, p = divmod(i, 6)
            require(
                v["id"] == q["initiative"][p]
                and v["slot"] == slot(q["seed"], r, v["id"])
                and v["at"] == r * 6,
                "different opening",
            )
    review.expenses(b)
    return crack


def range_check(b):
    review.geometry(b["q"]["grid"], None, b)
    for e in b["effects"]:
        if e["type"] == "smash":
            moves = [
                o
                for o in b["orders"][
                    : next(i for i, o in enumerate(b["orders"]) if o[2] == e["action"])
                ]
                if o[1] == "cleric" and o[3] in ("cross-door", "withdraw-walk")
            ]
            grid.consistent(
                [o[3] for o in moves] == ["cross-door"]
                and b["q"]["pillar"] == "pillar-west",
                "attacking out of reach",
            )
