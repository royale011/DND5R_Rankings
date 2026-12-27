"""Conditional low flight on the clear west and south aisles of JttRC 4.2.
No party member can see the fiend's exact HP, defenses, or future recharges.
The unsolved portion after losing the three inside remains explicitly open.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from functools import cache
from itertools import pairwise, product
from pathlib import Path

from strength.adventure import burden_sheets
from strength.adventure import foundry_window as start
from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode

if __package__:
    from . import foundry_landing as prior
    from . import foundry_wind as wind_grid
else:
    import foundry_landing as prior
    import foundry_wind as wind_grid

INSIDE = ("Fighter", "Rogue", "Wizard")
ENEMY = "Fiend"
POSTS = {"Fighter": (2, 9), "Wizard": (1, 3), "Rogue": (6, 9)}
CENTRE = (1, 9)
PUBLIC = ROOT / "docs/work-notes/hollow-duel-20261227"
SCENES = (
    "normal",
    "waiting",
    "tired",
    "readyTired",
    "noCover",
    "preHeal",
    "spread",
    "reserve",
    "readSpell",
    "allReady",
    "guarded",
)
SPREAD = {"Fighter": (2, 10), "Rogue": (1, 4), "Wizard": (6, 9)}
# In both positions allies have clear paths via the two aisles. No one is
# compelled to stand in a row with another ranged attacker.


@cache
def verified():
    q = start.crew()
    for cls, gear, ac in [
        ("Fighter", ["Scimitar", "Shortsword", "Longbow", "Arrows (20)"], 16),
        ("Rogue", ["Shortsword", "Shortbow", "Arrows (20)"], 15),
        ("Wizard", ["Dagger"], 13),
    ]:
        pack = burden_sheets.kit(cls, 4)
        require(
            pack["baseAC"] == ac and set(gear) <= {x[0] for x in pack["items"]},
            "equipment",
        )
    with start.inputs.full_vocabulary():
        for n in (*INSIDE, "Druid"):
            c = start.options(n, 4, 0, 0)[0][1][0]
            require(digest(c) == q[n]["card"], "party")
            if n == "Wizard":
                require(
                    {"Feather Fall", "Magic Missile", "Shield", "Mage Armor"}
                    <= set(c["known"]),
                    "unavailable spell",
                )
            if n == "Druid":
                require(
                    c["skills"][7] >= 3 and "Lesser Restoration" in c["known"],
                    "unknown intervention",
                )
    require(
        read("class/class-fighter.json", "/class/1/classTableGroups/0/rows/3/0") == "3",
        "wind",
    )
    return q


def distance(a, b, m):
    return start.distance(m, a, b)


def valid_lane(t):
    x, y = t
    return (x in (0, 1) and 3 <= y <= 10) or (y in (9, 10) and 0 <= x <= 6)


@cache
def path(m, origin, target, avoid):
    # Orthogonal aisle steps, not through another actor. An occupied
    # endpoint need only be reached to within melee distance.
    queue = [(origin,)]
    seen = {origin}
    for row in queue:
        if distance(row[-1], target, m) <= 5:
            return row
        u, v = row[-1]
        for t in ((u, v + 1), (u + 1, v), (u - 1, v), (u, v - 1)):
            if t not in seen and valid_lane(t) and t not in avoid:
                seen.add(t)
                queue.append((*row, t))
    return ()


def audit(mode, key, route):
    grid.consistent(
        route[0] == key[0]
        and valid_lane(key[1])
        and all(valid_lane(t) and t not in key[2] for t in route),
        "invalid square",
    )
    grid.consistent(
        all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in pairwise(route)),
        "unpaid step",
    )
    grid.consistent(
        max(abs(u - v) for u, v in zip(key[1], route[-1], strict=True)) == 1,
        "not within reach",
    )


@cache
def reserve_card():
    with start.inputs.full_vocabulary():
        c = start.options("Ref", 4, 0, 0)[0][1][0]
    kit = burden_sheets.kit("Ref", 4)
    require(
        digest(c) == "ed0f98cc62dd5df99c69a9babfc0f6f0f9bcadfa1cde324e88f2cb49490565a3"
        and kit["baseAC"] == c["ac"] == 16
        and c["hp"] == 26
        and c["atts"] == 1
        and c["stat"][1] == c["save"][2] == c["pb"] == c["skills"][12] == 2
        and c["speed"] == 30
        and {"Shortbow", "Arrows (20)", "Dagger"} <= {i[0] for i in kit["items"]}
        and kit["load100"] <= kit["normal100"],
        "ordinary substitute",
    )
    return c


@dataclass(frozen=True)
class Calmed:
    """Cooperative descent in the one-minute opening. No prior knockout."""

    seconds: int
    wind: int
    replacement: bool
    spread: bool
    new_order: bool

    def __post_init__(self):
        require(
            type(self.seconds) is int
            and 0 < self.seconds < 60
            and self.seconds % 6 == 0
            and all(
                type(x) is bool for x in (self.replacement, self.spread, self.new_order)
            )
            and type(self.wind) is int
            and 0 <= self.wind <= (0 if self.replacement else 3),
            "peaceful entry",
        )


def run(seed, mode, hp, policy, lanes, *, entry=None, on_victory=None, calmed=None):
    team = verified()
    substitute = False
    if calmed is not None:
        require(
            isinstance(calmed, Calmed)
            and entry is None
            and policy == "normal"
            and hp == 78,
            "incompatible arrivals",
        )
        substitute = calmed.replacement
        if substitute:
            c = reserve_card()
            team = team | {
                "Fighter": {"hp": c["hp"], "dex": c["stat"][1], "con": c["save"][2]}
            }
    require(hp in (1, 78) and policy in SCENES and mode in grid.MODES, "cohort")
    stream = Stream(seed)
    shifted = policy in ("spread", "reserve", "allReady", "guarded")
    spots = SPREAD if shifted or (calmed and calmed.spread) else POSTS
    forecast = policy in ("reserve", "readSpell", "allReady", "guarded")
    ability = {p: team[p]["dex"] for p in (*INSIDE, "Druid")} | {ENEMY: 3}
    order = sorted(
        ability,
        key=lambda p: (
            -ability[p] - stream.number("start/" + p, 20),
            stream.number("tie/" + p, 2**32),
        ),
    )
    at = order.index("Druid")
    if calmed and calmed.new_order:
        order.remove("Druid")
    else:
        order = (order[at:] + order[:at])[1:]
    require(
        team["Druid"]["slots"][:2] == [4, 3] and team["Wizard"]["slots"][:2] == [4, 3],
        "entry",
    )
    tired = policy in ("tired", "readyTired", "preHeal", "spread", "reserve", "guarded")
    # Armor before entry. Feather Fall only follows an actual knockout.
    slots = [
        team["Wizard"]["slots"][0] - 1 - int(calmed is None),
        team["Wizard"]["slots"][1],
    ]
    if tired:
        slots[0] -= 2
        slots[1] -= 2
    if entry is not None:
        entry.check(seed, order)
        require(
            policy in ("normal", "waiting", "preHeal", "spread", "reserve", "allReady"),
            "unmapped response",
        )
        slots = list(entry.mage)
    available = sum(slots)
    bodies = {
        p: Casualty(
            team[p]["hp"],
            team[p]["hp"] // 2 if tired else team[p]["hp"],
            False,
            character=True,
        )
        for p in INSIDE
    }
    sick = set()
    surge = not tired
    wind = 0 if tired else 3
    if calmed:
        surge = not substitute
        wind = calmed.wind
    arrows = {"Rogue": 20, "Fighter": 20}
    breath = True
    shield = False
    ready = policy not in ("normal", "tired", "noCover")
    pos = CENTRE
    count = Counter()
    critical = 2
    reaction = True
    spent1 = team["Druid"]["slots"][0]
    spent2 = team["Druid"]["slots"][1] - 1
    if entry is not None:
        for p, remaining in zip(INSIDE, entry.hp, strict=True):
            require(0 <= remaining <= bodies[p].maximum, "invalid handoff")
            if remaining:
                bodies[p].hp = remaining
            else:
                del bodies[p]
        wind = entry.wind
        surge = entry.surge
        sick = set(entry.suppressed)
        spent1, spent2 = entry.healer[0], entry.healer[1] - 1
    spots = {k: v for k, v in spots.items() if k in bodies}
    atStart = (spent1 + spent2, surge, wind)
    # Four 1st-level and three 2nd-level slots. Reserve the last second
    # level for Lesser Restoration; six available actions before separation.
    # Suppressed patients can survive but cannot recover HP in this indoor test.
    if policy in ("preHeal", "spread", "reserve"):
        for turn in range(6):
            patients = [
                z for z in bodies if z not in sick and bodies[z].hp < bodies[z].maximum
            ]
            if not patients or not (spent1 or spent2):
                break
            z = max(patients, key=lambda z: bodies[z].maximum - bodies[z].hp)
            rank = 2 if spent2 else 1
            if rank == 2:
                spent2 -= 1
            else:
                spent1 -= 1
            bodies[z].heal(4 + stream.dice("prep/" + z + "/" + str(turn), 2 * rank, 4))
            count["pre"] += 1
    require(spent1 >= 0 and spent2 >= 0, "no earlier resource")
    count["beforeHP"] = sum(y.hp for y in bodies.values())
    # Two minutes for the west door, descent via the south ladder, doffing
    # the shield and getting the clear sight lines in this test. Everyone
    # initially has time to position; the door stays open until transfer.
    # Existing initiative gives a full prior round for any readied attacks.
    setup = calmed.seconds if calmed else 120 + count["pre"] * 6 + 6 * int(ready)
    if entry is not None:
        setup += entry.field_seconds
        # Keep the enemy's previous state too. The final Ready round, if
        # any, does not create a second copy of the breath weapon.
        breath = entry.breath
        for tick in range(max(0, setup // 6 - 1)):
            if breath:
                break
            breath = stream.number("recovery/recharge/" + str(tick), 6) >= 5
    require(
        setup < 3600
        and prior.terms.Attempt(prior.LR, True, True).resolve(possession=False)
        == "separate-300",
        "lost timing",
    )
    require(set(order) == {*INSIDE, ENEMY}, "turn order")
    if forecast:
        require(slots[1] > 0, "no ready payment")
        slots[1] -= 1
        count["reserved"] = 1

    def weapon(p, tag, held=False, light=False, moved=False):
        nonlocal hp
        close = distance(spots[p], pos, mode) <= 5
        if not close and arrows[p] <= 0:
            return
        if not close:
            arrows[p] -= 1
        rogue = p == "Rogue"
        # Draw a finesse blade when engaged. Steady Aim applies only on
        # the Rogue's actual unmoving turn, never to the prepared shot.
        has_edge = rogue and not held and not moved
        poisoned = p in sick
        a, b = [stream.number(tag + "/attack/" + str(i), 20) for i in (0, 1)]
        roll = a if has_edge == poisoned else max(a, b) if has_edge else min(a, b)
        cover = 0 if close or policy == "noCover" else 2
        ordinary = substitute and p == "Fighter"
        hit = roll == 20 or roll != 1 and roll + (4 if ordinary else 6) >= 13 + cover
        if not hit:
            return
        k = critical if roll == 20 else 1
        if ordinary:
            power = stream.dice(tag + "/weapon", k, 4 if close else 6) + 2
        else:
            power = stream.dice(tag + "/weapon", k, 6 if close or rogue else 8) + (
                0 if light else 4
            )
        adjacent = any(
            x != p and y.hp > 0 and distance(pos, spots[x], mode) <= 5
            for x, y in bodies.items()
        )
        if rogue and (
            (has_edge and not poisoned) or (adjacent and (not poisoned or has_edge))
        ):
            power += stream.dice(tag + "/precision", 2 * k, 6)
        hp -= power
        count["hit"] += 1

    if ready:
        # Only unspent reactions after an actual intervening turn.
        for p in order:
            if p in ("Fighter", "Rogue") and hp > 0 and p in bodies:
                weapon(p, "ready/" + p, True)
            if p == "Wizard" and forecast and hp > 0:
                # Real cast before the trigger, release only after the
                # hostile, separate creature is seen; no recharge of Shield.
                hp -= 4 * (1 + stream.number("ready/Wizard/missile", 4))
                reaction = False
                count["released"] = 1
    count["beforeTurn"] = int(hp <= 0)
    # Each cycle runs from just after the Druid's cast until just before
    # their next turn. Preserve the observed cycle, including a ready kill.
    cycles = 0
    last = None
    for rd in range(50):
        if hp <= 0 or not any(x.hp for x in bodies.values()):
            break
        cycles += 1
        for p in order:
            if hp <= 0:
                break
            last = p
            label = f"{rd}/{p}"
            live = tuple(k for k, v in bodies.items() if v.hp)
            if p == ENEMY:
                if not live:
                    break
                count["enemyTurns"] += 1
                if not breath:
                    breath = stream.number(label + "/recharge", 6) >= 5
                close = [n for n in live if distance(spots[n], pos, mode) <= 5]
                # Avoid arbitrary credit for a line through empty space.
                choices = wind_grid.targets(pos, tuple(spots.items()))
                victims = max(
                    choices,
                    key=lambda v: (
                        sum(n in live for n in v),
                        stream.number(label + "/" + "/".join(v), 2**32),
                    ),
                )
                if breath and (not close or sum(n in live for n in victims) > 1):
                    breath = False
                    count["wind"] += 1
                    damage = stream.dice(label + "/wind", 4, 12)
                    for n in victims:
                        y = bodies[n]
                        if y.dead:
                            continue
                        face = stream.number(label + "/save/" + n, 20)
                        if face + team[n]["con"] < 13:
                            y.harm(damage)
                            sick.add(n)
                    continue
                chosen = min(
                    close or live,
                    key=lambda n: (
                        distance(pos, spots[n], mode),
                        stream.number(label + "/target/" + n, 1000000),
                    ),
                )
                if not close:
                    mask = tuple(spots.values())
                    route = path(mode, pos, spots[chosen], mask)
                    require(route, "blocked aisle")
                    lanes[mode][pos, spots[chosen], mask] = route
                    pos = route[min(len(route) - 1, 6)]
                    if distance(pos, spots[chosen], mode) > 5:
                        continue
                for j in range(2):
                    if not bodies[chosen].hp:
                        left = [
                            z
                            for z in bodies
                            if bodies[z].hp and distance(pos, spots[z], mode) <= 5
                        ]
                        if not left:
                            break
                        chosen = min(
                            left,
                            key=lambda n: stream.number(label + "/next/" + n, 1000000),
                        )
                    attack = label + "/talon/" + str(j) + "/" + chosen
                    die = stream.number(attack, 20)
                    victim = bodies[chosen]
                    ac = {"Rogue": 15, "Fighter": 16, "Wizard": 16}[chosen] + (
                        5 if chosen == "Wizard" and shield else 0
                    )
                    if (
                        chosen == "Wizard"
                        and not shield
                        and reaction
                        and die != 1
                        and die + 6 >= ac
                        and any(slots)
                    ):
                        slot = 0 if slots[0] else 1
                        slots[slot] -= 1
                        shield = True
                        reaction = False
                        count["shield"] += 1
                        ac += 5
                    if die != 1 and (die == 20 or die + 6 >= ac):
                        dmg = (
                            stream.dice(attack + "/damage", 8 if die == 20 else 4, 8)
                            + 3
                        )
                        victim.harm(dmg)
                continue
            if p not in bodies:
                continue
            a = bodies[p]
            if p == "Wizard":
                shield = False
                reaction = True
            if a.dying:
                roll = stream.number(label + "/death", 20)
                a.death_save(19 if roll == 20 and p in sick else roll)
            if not a.hp:
                continue
            moved = a.prone
            if a.prone:
                a.prone = False
            if p == "Wizard":
                if any(slots):
                    slot = 1 if slots[1] else 0
                    slots[slot] -= 1
                    n = 3 + slot
                    hp -= n * (1 + stream.number(label + "/missile", 4))
                    count["magic"] += 1
                elif distance(spots[p], pos, mode) <= 5:
                    die = stream.number(label + "/dagger", 20)
                    if p in sick:
                        die = min(die, stream.number(label + "/dagger2", 20))
                    if die != 1 and die + 5 >= 13:
                        hp -= 3 + stream.dice(
                            label + "/pierce", 2 if die == 20 else 1, 4
                        )
                continue
            heal = p == "Fighter" and wind and 2 * a.hp <= a.maximum and p not in sick
            if heal:
                a.heal(4 + stream.number(label + "/heal", 10))
                wind -= 1
            weapon(p, label, moved=moved)
            if p == "Fighter" and not substitute and hp > 0:
                if surge:
                    surge = False
                    weapon(p, label + "/surge")
                if not heal and distance(spots[p], pos, mode) <= 5:
                    weapon(p, label + "/light", light=True)
    win = hp <= 0
    require(
        available == sum(slots) + count["reserved"] + count["shield"] + count["magic"]
        and min(slots) >= 0,
        "unexpected use",
    )
    require(count["pre"] + spent1 + spent2 == atStart[0], "unpaid treatment")
    if win and on_victory is not None:
        # Continue after the actual finishing turn, never from a fresh round.
        import copy

        cut = order.index(last) + 1 if last is not None else 0
        on_victory(
            tuple(order[cut:] + order[:cut]),
            copy.deepcopy(bodies),
            spots.copy(),
            frozenset(sick),
            cycles,
        )
    return {
        "victory": int(win),
        "victoryCycle": cycles if win else 0,
        "secondsBefore": setup,
        "leftMageSlots": sum(slots),
        "leftHealingSlots": spent1 + spent2,
        "surgeUsed": int(atStart[1] and not surge),
        "windUsed": atStart[2] - wind,
        "pre": count["pre"],
        "beforeHP": count["beforeHP"],
        "reserved": count["reserved"],
        "released": count["released"],
        "open": int(not win),
        "wind": count["wind"],
        "early": int(win and not count["enemyTurns"]),
        "ready": count["beforeTurn"],
        "enemyTurns": count["enemyTurns"],
        "dead": sum(t.dead for t in bodies.values()),
        "zero": sum(not t.hp and not t.dead for t in bodies.values()),
        "magic": count["magic"],
        "shield": count["shield"],
        "remaining": max(hp, 0),
        "spent": 40 - sum(arrows.values()),
        "last": int(not win and any(t.hp for t in bodies.values())),
    }


def entrance(mode):
    # Ground witnesses. At the moment of casting the door is open, the caster
    # touches the host, and the fiend emerges on the indoor side of the host.
    # This is a placement control, not a choice that the caster may impose.
    take = ((-1, 9), (-1, 10), (-1, 11), (-1, 12))
    son = ((0, 9), *take[:-1])
    grid.consistent(
        distance(take[0], son[0], mode) == 5 and distance(take[0], CENTRE, mode) > 5,
        "no free departure if threatened",
    )
    cost = 0
    for j, p in enumerate(take):
        grid.consistent(distance(p, son[j], mode) == 5 and p != son[j], "broken grip")
        if j:
            cost += 2 * distance(take[j - 1], p, mode)
    grid.consistent(
        cost == 30 and son[1][0] < 0 and take[1][0] < 0, "clear the door before closing"
    )
    return {
        "mode": mode,
        "paidFeet": cost,
        "spellRank": 2,
        "exitX": son[-1][0],
        "exitY": son[-1][1],
        "rankEligible": False,
    }


SEEDS = tuple(start.SEEDS) + tuple(47155000 + i for i in range(512))


def study():
    timelines = []
    scores = []
    lanes = {m: {} for m in grid.MODES}
    require(len(set(SEEDS)) == 1024, "reused start")
    for plan, m in product(SCENES, grid.MODES):
        groups = {}
        for i, s in enumerate(SEEDS):
            endings = [run(s, m, h, plan, lanes) for h in (1, 78)]
            a, b = endings
            require(
                all(a[k] == b[k] for k in ("pre", "beforeHP", "reserved")),
                "read hidden HP",
            )
            for h, v in zip((1, 78), endings, strict=True):
                require(
                    v["victory"] + v["open"] == 1
                    and v["early"] <= v["victory"]
                    and v["released"] <= v["reserved"] <= 1
                    and v["pre"] <= 6
                    and v["zero"] + v["dead"] <= 3
                    and v["enemyTurns"] <= 50
                    and v["wind"] <= v["enemyTurns"],
                    "bad outcome",
                )
                for block in (i // 512, 2):
                    g = groups.setdefault((h, block), Counter())
                    g.update(v)
                    g["n"] += 1
                    g["sameWin"] += int(a["victory"] and b["victory"])
                    g["sameEnd"] += int(a["victory"] == b["victory"])
            timelines.append(
                dict(
                    policy=plan,
                    mode=m,
                    seed=s,
                    batch=i // 512,
                    **{"low_" + k: t for k, t in a.items()},
                    **{"full_" + k: t for k, t in b.items()},
                    rankEligible=False,
                )
            )
        for (h, b), vals in sorted(groups.items()):
            scores.append(
                {
                    "policy": plan,
                    "mode": m,
                    "startHP": h,
                    "batch": b,
                    **vals,
                    "rankEligible": False,
                }
            )
    # Validate complete paths under both metrics. Observed frequencies may
    # differ; exercise every visited path key on the other ruler as well.
    locations = []
    complete = {m: {} for m in grid.MODES}
    for m, key in product(
        grid.MODES, sorted(set.union(*(set(k) for k in lanes.values())))
    ):
        v = path(m, *key)
        complete[m][key] = v
        locations.append(
            {
                "mode": m,
                "start": str(key[0]),
                "target": str(key[1]),
                "actors": str(key[2]),
                "used": key in lanes[m],
                "route": str(v),
                "feet": 5 * (len(v) - 1),
                "rankEligible": False,
            }
        )
    audit_result = grid.choose(complete, audit)
    zones = set()
    for formation in (POSTS, SPREAD):
        check = tuple(formation.items())
        for pt in {CENTRE} | {
            q
            for m in grid.MODES
            for k, path_ in complete[m].items()
            if k[2] == tuple(formation.values())
            for q in path_
            if q not in k[2]
        }:
            zones.add((pt, check))
    checked = sum(wind_grid.audit(p, crew) for p, crew in sorted(zones))
    return {"grid": audit_result, "tests": checked, "states": len(zones)}, {
        "entry": [entrance(m) for m in grid.MODES],
        "lanes": locations,
        "totals": scores,
        "turns": timelines,
    }


def inputs():
    prior.verify()
    pins = {
        ("actions.json", "/action/35"),
        ("actions.json", "/action/46"),
        ("items-base.json", "/baseitem/175"),
        ("conditionsdiseases.json", "/condition/11"),
        ("variantrules.json", "/variantrule/145"),
        ("class/class-rogue.json", "/classFeature/24"),
        ("class/class-fighter.json", "/classFeature/24"),
        ("spells/spells-xphb.json", "/spell/304"),
        ("spells/spells-xphb.json", "/spell/180"),
    }
    for n in (169, 179, 49):
        pins.add(("items-base.json", f"/baseitem/{n}"))
    return {
        "rankEligible": False,
        "previous": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "team": digest(verified()),
        "refs": {f + "#" + k: digest(read(f, k)) for f, k in sorted(pins)},
        "code": {
            Path(p).name: sha(Path(p).read_bytes())
            for p in (__file__, wind_grid.__file__, start.__file__)
        },
    }


def build(out=None):
    meta = inputs()
    validation, tables = study()
    meta["validation"] = validation
    if out is not None:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "new external destination",
        )
        out.mkdir()
        meta["tables"] = [
            save(out, k, u, compress=k == "turns") for k, u in tables.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
    else:
        header = json.loads((PUBLIC / "evidence.json").read_bytes())
        summary = header.pop("tables")
        require(header == meta, "different evidence")
        for (key, rows), (file, n, h) in zip(tables.items(), summary, strict=True):
            require(
                file == key + (".csv.gz" if key == "turns" else ".csv")
                and len(rows) == n
                and sha((PUBLIC / file).read_bytes()) == h
                and data(PUBLIC / file)
                == [{k: str(x) for k, x in u.items()} for u in rows],
                "wrong replay",
            )
    return validation


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
