"""A witnessed opening after voluntary separation. Stop before a second enemy turn.

The lane and occupant offsets are local, conditional placements. No decision uses a future save.
"""

import json
import sys
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.adventure import burden_sheets, inputs
from strength.adventure import grid_policy as grid
from strength.adventure import hollow_rulings as gate
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

PUBLIC = ROOT / "docs/work-notes/metalworks-20261226"
PINS = {
    "variantrules.json#/variantrule/117": "9d79cd468d7eb8a69cf04450e4948e0211f73c473f53b3c51115076780f085e4",
    "variantrules.json#/variantrule/187": "42dad22251e01985d0063e6df3e0d3febbc97df19c304fca5ecad7a57775d900",
    "variantrules.json#/variantrule/225": "ac5cc098dd8bea2f5acd3edc550e29843fe7586ceeac0ffe19d7dd3a88ddf01a",
    "conditionsdiseases.json#/condition/11": "6beebaff0701336bdd4ffdd4c9c4e0ab6f90218eb294df1f032d62559236fed5",
    "class/class-druid.json#/classFeature/22": "c0ba8b9af106fb51b136a35157c241d52c932d42d587a7b0ffe715b3fb3f03ea",
    "generated/gendata-spell-source-lookup.json#/xphb/protection from evil and good/class/XPHB": "f7e6bcd82c97ca2da72902504f2a7e47be262cacc376383209b4c9d2444be795",
    "items.json#/item/1056": "1904fdd03133488ac5ec27e5169290f20a3db905b2d5839d553b474aa4d1cce9",
    "adventure/adventure-jttrc.json#/adventureData/0/data/4/entries/9/entries/7/entries/1": "1f8aeb4fe65e9ef64468ddbc8b87082b65a32628a16618b1753d06ddf947d8f1",
    "bestiary/bestiary-mm.json#/monster/86": "e4e875a5bb8ce4a55b9ecf24a58513041846c1dd2cb9e4e6fc7dd74dc3486a96",
    "class/class-rogue.json#/classFeature/24": "409139985f008cc1dfc0ad9dbc8f567eb6b473742085035e8906313f54f33ff7",
    "class/class-rogue.json#/classFeature/29": "333ce603ff07f93b5ca911d297be4f56f7444a3788877f6ad6355ccd8118d047",
    "class/class-fighter.json#/classFeature/26": "266174ae28d2d904954871247add780cc6ea2891955175948e3da99821285d7a",
    "spells/spells-xphb.json#/spell/216": "2f279cbeb120b134c4a29ad92ccc97a127cf933dd1cef433423d4b9503d85bab",
    "spells/spells-xphb.json#/spell/220": "19c86b31f5a77b3bc93232c82e4f4df9377ce76b4247654be2f4618c0fc5c81d",
    "items-base.json#/baseitem/115": "cc4ae7b7035614ec1b462d91df49cad93adeebc3b61396f323fe11595df078f2",
    "items-base.json#/baseitem/177": "b24452deecf7c5a3da9d44e1fc16a4e6f76f749ee33ded7861871ecb3496dd4b",
}
TROOP = ("Druid", "Fighter", "Rogue", "Wizard")
SON = "Serapio"
FOE = "Fiend"
ROUNDS = 2
SEEDS = tuple(k + i for k in (45698000, 45761000) for i in range(256))


@lru_cache(None)
def crew():
    gate.spells()
    for k, h in PINS.items():
        require(digest(read(*k.split("#"))) == h, "check " + k)
    rows = {}
    with inputs.full_vocabulary():
        for role in TROOP:
            p = options(role, 4, 0, 0)[0][1][0]
            inv = burden_sheets.kit(role, 4)["items"]
            if role in ("Rogue", "Fighter"):
                weapon = "Longbow" if role == "Fighter" else "Shortbow"
                require(
                    {weapon, "Arrows (20)"} <= {t[0] for t in inv}
                    and p["pb"] == 2
                    and p["atts"] == 1,
                    "missing ranged kit",
                )
            if role == "Druid":
                require(
                    {"Lesser Restoration", "Entangle"} <= set(p["known"])
                    and p["slots"][1] > 0
                    and p["ac"] == 15,
                    "no spell",
                )
            if role == "Wizard":
                require(
                    {"Magic Missile", "Mage Armor"} <= set(p["known"])
                    and p["slots"][0] >= 1
                    and p["slots"][1] >= 2,
                    "no spell",
                )
            rows[role] = {
                "hp": p["hp"],
                "dex": p["stat"][1],
                "con": p["save"][2],
                "slots": list(p["slots"]),
                "card": digest(p),
                "kit": digest(inv),
            }
    return rows


def positions(where):
    require(where in ("inline", "aside"), "unreviewed floor")
    # Coordinates in 5-foot squares on a clear portion of the 60-by-90 floor.
    # The Druid remains within 5 feet of the willing patient in both cases.
    return {
        FOE: (3, 4),
        "Druid": (4, 4),
        SON: (4, 5) if where == "inline" else (3, 5),
        "Wizard": (8, 5),
        "Fighter": (10, 4),
        "Rogue": (1, 8),
    }


def distance(mode, a, b):
    require(mode in grid.MODES, "unsupported grid")
    x, y = sorted(abs(j - i) for i, j in zip(a, b, strict=True))
    return 5 * (y + (x // 2 if mode == "alternating" else 0))


def geometry(mode, k, site):
    grid.consistent(
        len(set(site.values())) == 6
        and all(0 <= a < 18 and 0 <= b < 12 for a, b in site.values()),
        "overlap or outside",
    )
    grid.consistent(
        distance(mode, site[FOE], site[SON]) == 5
        and distance(mode, site["Druid"], site[SON]) == 5,
        "separation",
    )
    for role, reach in (("Rogue", 80), ("Fighter", 150), ("Wizard", 120)):
        d = distance(mode, site[FOE], site[role])
        grid.consistent(
            5 < d <= reach and d == distance(mode, site[role], site[FOE]),
            "invalid attack",
        )
    for i in range(3):
        at = {
            SON: (site[SON][0], site[SON][1] + i),
            "Wizard": (8, 5 + i),
            "Fighter": (10, 4 - i),
        }
        grid.consistent(
            not set(at.values()) & {site["Rogue"], site[FOE], site["Druid"]}, "blocked"
        )


# A bounded set of ten-foot-wide lanes. The two cardinal offsets use
# either forward corner. A diagonal starts at the forward corner.
ANGLES = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1))


@lru_cache(None)
def in_path(mode, origin, point, direction, offset):
    dx, dy = direction
    a, b = point[0] - origin[0], point[1] - origin[1]
    if distance(mode, origin, point) > 60:
        return False
    if dx * dy:
        x, y = a * dx, b * dy
        return x + y > 1 and abs(x - y) <= 1
    forward = dx * a + dy * b
    side = b if dx else a
    return forward > 0 and offset <= side < offset + 2


def aim(mode, site, lives, spare, stream, broad, sheltered=False):
    choices = {}

    def add(hit, angle, offset):
        if sheltered:
            hit = [k for k in hit if k != SON]
        targets = sum(k in TROOP and bool(lives[k].hp) for k in hit)
        if targets:
            # Treat a set of occupants once even when many rays cover it.
            label = "line/" + "/".join(sorted(hit))
            choices.setdefault(
                label,
                (
                    targets,
                    int(spare and SON not in hit),
                    stream.number(label, 2**32),
                    angle,
                    offset,
                    hit,
                ),
            )

    for i, angle in enumerate(ANGLES if broad else ANGLES[:1]):
        for offset in (-1, 0) if i < 4 else (0,):
            add(
                [
                    k
                    for k, pt in site.items()
                    if k != FOE
                    and not lives[k].dead
                    and in_path(mode, site[FOE], pt, angle, offset)
                ],
                i,
                offset,
            )
    if broad:
        # Also consider aiming through each visible PC's centre, including
        # oblique shots. Point-to-ray distance <= half the printed width.
        for j, pc in enumerate(TROOP):
            if not lives[pc].hp:
                continue
            dx, dy = site[pc][0] - 3, site[pc][1] - 4
            hits = []
            for k, (a, b) in site.items():
                if k == FOE or lives[k].dead:
                    continue
                x, y = a - 3, b - 4
                if (
                    x * dx + y * dy > 0
                    and (dy * x - dx * y) ** 2 <= dx * dx + dy * dy
                    and distance(mode, site[FOE], (a, b)) <= 60
                ):
                    hits.append(k)
            add(hits, j + 8, 0)
    require(choices, "no line")
    return max(choices.values())[-3:]


def drag(mode, kind, site, lives, guarded, stream, journal, counts):
    require(
        kind in ("short", "leave")
        and lives[SON].hp > 0
        and distance(mode, site["Druid"], site[SON]) <= 5,
        "not in reach",
    )
    # After separation only. The willing patient voluntarily fails the save.
    counts["rescue"] += 1
    actor = lives["Druid"]
    if kind == "leave":
        counts["reaction"] += 1
        d = stream.number("talon/hit", 20)
        if guarded:
            d = min(d, stream.number("talon/disadvantage", 20))
        hit = d != 1 and d + 6 >= 15
        amount = 0
        if hit:
            n = 2 if d == 20 else 1
            amount = (
                3
                + stream.dice("talon/weapon", n, 8)
                + stream.dice("talon/poison", 3 * n, 8)
            )
            actor.harm(amount, critical=d == 20)
            counts["hit"] += 1
            if guarded:
                saved = actor.hp > 0 and stream.number("talon/focus", 20) + 2 >= max(
                    10, amount // 2
                )
                counts["broken"] += int(not saved)
        journal.append(["talon", d, amount, actor.hp])
        if not actor.hp:
            counts["dropped"] += 1
            return
    moves = [(1, 1), (1, 1)] if kind == "leave" else [(0, 1)]
    for dx, dy in moves:
        for who in ("Druid", SON):
            a, b = site[who]
            site[who] = (a + dx, b + dy)
        require(
            len(set(site.values())) == 6
            and distance(mode, site["Druid"], site[SON]) == 5,
            "collision",
        )
    cost = 10 if kind == "short" else 20 if mode == "square" else 30
    require(
        cost <= 30
        and (distance(mode, site["Druid"], site[FOE]) > 5) == (kind == "leave"),
        "wrong reach",
    )
    counts["moved"] += 1
    journal.append(["moved", cost, site["Druid"], site[SON]])


def volley(
    seed,
    mode,
    where,
    *,
    spread=True,
    spare=False,
    shared=True,
    broad=True,
    help_mode="wait",
    guarded=False,
    preposition=False,
    scripted_shelter=False,
    full_move=True,
    midturn=False,
):
    profile = crew()
    require(type(full_move) is bool, "invalid escape")
    require(
        type(seed) is int and type(spread) is type(spare) is type(shared) is bool,
        "bad opening",
    )
    stream = Stream(seed)
    site = positions(where)
    require(type(preposition) is type(scripted_shelter) is bool, "wrong control")
    if preposition:
        site["Wizard"] = (8, 7)
        site["Fighter"] = (10, 2)
    lives = {
        p: Casualty(z["hp"], z["hp"], False, character=True) for p, z in profile.items()
    }
    lives[SON] = Casualty(4, 4, True)
    dex = {**{k: t["dex"] for k, t in profile.items()}, FOE: 3, SON: 0}
    order = sorted(
        dex,
        key=lambda p: (
            -dex[p] - stream.number("start/" + p, 20),
            stream.number("tie/" + p, 2**32),
        ),
    )
    require(type(midturn) is bool, "invalid initiative window")
    if midturn:
        # Preserve pending turns in an already running initiative. This is the
        # casting turn: bonus action just spent, no other action or movement yet.
        index = order.index("Druid")
        order = order[index:] + order[:index]
    require(
        help_mode in ("wait", "short", "leave")
        and type(guarded) is type(broad) is bool,
        "wrong retreat",
    )
    hp = 78
    journal = []
    count = Counter()
    sick = set()
    slots = {k: list(v["slots"]) for k, v in profile.items()}
    slots["Wizard"][0] -= 1  # actual armor before entry
    slots["Druid"][1] -= 1  # actual touch and spell before hostilities
    require(
        gate.Attempt("Lesser Restoration", True, True).resolve(possession=False)
        == "separate-300",
        "not separated",
    )
    if guarded:
        require(
            gate.Attempt(gate.WARD, True, True, True, True, True, elapsed=12).resolve(
                possession=True
            )
            == "ward-only",
            "unpaid ward",
        )
        slots["Druid"][0] -= 1
        journal.append(["ward", "Druid", "replace-Entangle", "Holy Water", 25])
    arrows = {"Fighter": 20, "Rogue": 20}
    surge = True
    left = False
    first = True
    stop = 0
    # The enemy considers visible targets in a bounded set of lanes.
    # Scripted shelter is a separate narrative control, not an action.
    for turn, p in enumerate(order * ROUNDS):
        r = turn // len(order) + 1
        if hp <= 0:
            break
        label = f"{r}/{p}/"
        if p == FOE:
            if not first:
                break
            first = False
            i, off, hit = aim(mode, site, lives, spare, stream, broad, scripted_shelter)
            journal.append(["aim", i, off])
            damage = stream.dice("wind", 4, 12)
            journal.append([r, p, hit, damage])
            count["wind"] += 1
            for who in hit:
                face = stream.number("wind/" + who, 20)
                if who == SON:
                    count["caught"] += 1
                mod = 0 if who == SON else profile[who]["con"]
                if face + mod < 13:
                    sick.add(who)
                    lives[who].harm(damage)
                    if guarded and who == "Druid" and not count["broken"]:
                        count["broken"] += int(
                            not lives[who].hp
                            or stream.number("wind/focus", 20) + 2
                            < max(10, damage // 2)
                        )
                    journal.append(
                        [r, "failed", who, face, lives[who].hp, lives[who].dead]
                    )
            continue
        stop = r
        if lives[p].dying:
            d = stream.number(label + "save", 20)
            # The wind prevents HP recovery. Retain a successful save
            # as a success but do not stand a poisoned actor back up.
            lives[p].death_save(19 if d == 20 and p in sick else d)
            journal.append([r, p, "save", d, lives[p].hp])
        if not lives[p].hp:
            continue
        if p == SON:
            if not left:
                # Disengage, leave the exposed strip, stay out of the fight.
                start = site[p]
                site[p] = (start[0], min(start[1] + 6, 11) if full_move else 7)
                require(
                    distance(mode, start, site[p]) <= 30
                    and len(set(site.values())) == 6,
                    "patient movement",
                )
                left = True
                journal.append([r, p, "disengage", site[p]])
            continue
        if p == "Druid":
            if r == 1 and first and not left and help_mode != "wait":
                drag(mode, help_mode, site, lives, guarded, stream, journal, count)
                continue
            # Keep an action for the commoner. No prevention from mere willingness.
            if (
                lives[SON].dying
                and distance(mode, site[p], site[SON]) <= 5
                and stream.number(label + "medicine", 20) + 4 >= 10
            ):
                lives[SON].stabilize()
            continue
        if not preposition and spread and r == 1 and p in ("Fighter", "Wizard"):
            site[p] = (10, 2) if p == "Fighter" else (8, 7)
            require(distance(mode, site[FOE], site[p]) <= 120, "left lane")
        if p == "Wizard":
            slots[p][1] -= 1
            require(slots[p][1] >= 0, "no slot")
            total = 4 + sum(
                stream.number(label + "dart/" + str(0 if shared else j), 4)
                for j in range(4)
            )
            hp -= total
            journal.append([r, p, "missile", total, hp])
            continue
        for j in range(2 if p == "Fighter" and surge else 1):
            if hp <= 0:
                break
            if j:
                require(surge, "another surge")
                surge = False
            rogue = p == "Rogue"
            # A straight shot down the original row crosses the Druid's square.
            # On the spread lane, use conservative half cover for the Fighter too.
            cover = 0 if rogue else 2
            require(
                arrows[p] > 0
                and 5 < distance(mode, site[FOE], site[p]) <= (80 if rogue else 150),
                "no shot",
            )
            arrows[p] -= 1
            a, b = [stream.number(label + f"shot/{j}/{s}", 20) for s in (0, 1)]
            poisoned = p in sick
            face = (
                (a if poisoned else max(a, b))
                if rogue
                else (min(a, b) if poisoned else a)
            )
            hit = face != 1 and (
                face == 20 or face + profile[p]["dex"] + 2 >= 13 + cover
            )
            damage = 0
            if hit:
                critical = 2 if face == 20 else 1
                damage = (
                    stream.dice(label + f"damage/{j}", critical, 6 if rogue else 8)
                    + profile[p]["dex"]
                )
                # Steady Aim cancels Poisoned disadvantage. Without advantage,
                # Sneak Attack still needs a conscious adjacent ally.
                if rogue and (
                    not poisoned
                    or lives["Druid"].hp
                    and distance(mode, site["Druid"], site[FOE]) <= 5
                ):
                    damage += stream.dice(label + "sneak", 2 * critical, 6)
                hp -= damage
            journal.append([r, p, j, face, damage, hp])
    alive = not lives[SON].dead
    confirmed = gate.separation(
        "Lesser Restoration",
        0,
        6 * max(1, stop) if hp <= 0 else None,
        outside_confirmed=True,
        host_alive=alive,
    )
    return {
        "seed": seed,
        "active": midturn,
        "order": order,
        **{
            k: count[k]
            for k in ("moved", "reaction", "hit", "dropped", "broken", "rescue")
        },
        "wind": bool(count["wind"]),
        "caught": bool(count["caught"]),
        "dead": not alive,
        "poisoned": SON in sick,
        "defeated": hp <= 0,
        "protected": bool(confirmed and lives[SON].hp > 0),
        "preempted": bool(hp <= 0 and first),
        "standing": sum(lives[k].hp > 0 for k in TROOP),
        "helperDown": not lives["Druid"].hp,
        "hp": hp,
        "slots": slots,
        "shots": arrows,
        "events": journal,
        "rankEligible": False,
    }


def run():
    batches = {
        m: {place: positions(place) for place in ("inline", "aside")}
        for m in grid.MODES
    }
    gridresult = grid.choose(batches, geometry)
    totals = []
    samples = {}
    for mode, position, (rule, params) in product(
        grid.MODES,
        ("inline", "aside"),
        (
            ("horizontal", {"broad": False}),
            ("spread", {}),
            ("stop-early", {"help_mode": "leave", "full_move": False}),
            (
                "stop-early-ward",
                {"help_mode": "leave", "full_move": False, "guarded": True},
            ),
            ("short", {"help_mode": "short"}),
            ("leave", {"help_mode": "leave"}),
            ("leave-ward", {"help_mode": "leave", "guarded": True}),
            ("wait-ward", {"guarded": True}),
            ("short-ward", {"guarded": True, "help_mode": "short"}),
            ("early-spread", {"preposition": True}),
            ("early-short", {"preposition": True, "help_mode": "short"}),
            ("midturn", {"midturn": True}),
            ("mid-short", {"midturn": True, "help_mode": "short"}),
            ("mid-leave", {"midturn": True, "help_mode": "leave"}),
            ("mid-ward", {"midturn": True, "help_mode": "leave", "guarded": True}),
            ("written-as-safe", {"scripted_shelter": True}),
            ("together", {"spread": False}),
            ("spare-tie", {"spare": True}),
            ("separate-darts", {"shared": False}),
        ),
    ):
        blocks = [Counter() for _ in range(3)]
        for index, seed in enumerate(SEEDS):
            row = volley(seed, mode, position, **params)
            fields = (
                "wind",
                "caught",
                "dead",
                "poisoned",
                "defeated",
                "protected",
                "preempted",
                "helperDown",
                "rescue",
                "moved",
                "reaction",
                "hit",
                "dropped",
                "broken",
            )
            for block in (blocks[0], blocks[1 + int(index >= len(SEEDS) // 2)]):
                block.update({k: int(row[k]) for k in fields})
            key = (mode, rule, position, row["dead"], row["protected"])
            samples.setdefault(key, row)
            require(
                not row["protected"] or row["defeated"] and not row["dead"],
                "unverified defeat",
            )
        for wave, count in zip(("all", "a", "b"), blocks, strict=True):
            totals.append(
                dict(
                    grid=mode,
                    position=position,
                    decision=rule,
                    wave=wave,
                    starts=len(SEEDS) if wave == "all" else len(SEEDS) // 2,
                    **dict(count),
                    rankEligible=False,
                )
            )
    return gridresult, totals, [[*key, row] for key, row in samples.items()]


def build(out=None):
    actors = crew()
    policy, table, proof = run()
    meta = {
        "rankEligible": False,
        "grid": policy,
        "pins": PINS,
        "source": sha(Path(__file__).read_bytes()),
        "actors": actors,
        "draws": digest(SEEDS),
        "conditions": sha((gate.PUBLIC / "evidence.json").read_bytes()),
        "rows": digest(proof),
    }
    if out is not None:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "external only",
        )
        out.mkdir()
        meta["table"] = save(out, "contact", table)
        (out / "samples.json").write_bytes(encode(proof))
        (out / "evidence.json").write_bytes(encode(meta))
    else:
        v = json.loads((PUBLIC / "evidence.json").read_bytes())
        name, n, h = v.pop("table")
        require(
            meta == v
            and n == len(table)
            and name == "contact.csv"
            and h == sha((PUBLIC / name).read_bytes())
            and gate.jobs.data(PUBLIC / name)
            == [{k: str(y) for k, y in line.items()} for line in table]
            and encode(proof) == (PUBLIC / "samples.json").read_bytes(),
            "other fight",
        )


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
