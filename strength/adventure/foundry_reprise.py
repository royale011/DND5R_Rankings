"""Carry only witnessed two-phase starts. A missing recovery is not a death."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from itertools import product
from pathlib import Path

from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode

if __package__:
    from . import foundry_duel as after
else:
    import foundry_duel as after

PUBLIC = ROOT / "docs/work-notes/hollow-both-20261227"
MARTIAL = ("Fighter", "Rogue")
BASE = after.INSIDE
OPP = after.ENEMY
# Three occupied, mutually adjacent squares at the edge of the southern
# catwalk. The creature is flying above clear floor. The two casters are
# below, outside the horizontal line, with sight beneath the western edge.
SQUARES = {
    "Fighter": (1, 11, 2),
    "Rogue": (2, 11, 2),
    "Wizard": (2, 9, 0),
    "Druid": (0, 8, 0),
    OPP: (1, 10, 2),
}


@dataclass(frozen=True)
class Link:
    seed: int
    order: tuple
    hp: tuple
    suppressed: tuple
    mage: tuple
    healer: tuple
    wind: int
    surge: bool
    turns: int
    breath: bool
    field_seconds: int

    def check(self, seed, order):
        require(
            self.seed == seed
            and self.order == tuple(order)
            and 0 < self.turns <= 12
            and type(self.breath) is bool
            and 0 <= self.field_seconds <= 120
            and len(self.hp) == 3
            and sum(x > 0 for x in self.hp) >= 2
            and self.hp[-1] > 0
            and 0 <= self.wind <= 3
            and type(self.surge) is bool
            and set(self.suppressed) <= set(MARTIAL)
            and self.mage[0] == 2
            and self.mage[1] in (1, 2, 3)
            and self.healer[1] >= 1
            and self.healer[0] >= 0,
            "incomplete earlier encounter",
        )


def layout(mode, key, site):
    require(key == "south" and site == SQUARES, "unknown platform")

    def distance(a, b):
        diff = sorted(abs(i - j) for i, j in zip(site[a], site[b], strict=True))
        return 5 * (diff[2] + (diff[1] // 2 if mode == "alternating" else 0))

    grid.consistent(
        all(distance(k, OPP) == 5 for k in MARTIAL)
        and distance("Wizard", OPP) == 10
        and all(
            distance("Druid", k) == (15 if mode == "square" else 20) <= 60
            for k in MARTIAL
        ),
        "reach",
    )
    grid.consistent(site[OPP][2] * 5 == 10 and site[OPP][1] < 11, "unsupported fall")
    # From the southeast vertex of the monster's square the 10 ft line
    # due south covers both guards' complete 5 ft squares, not the Druid.
    for who in (*MARTIAL, "Wizard", "Druid"):
        x, y, z = site[who]
        grid.consistent(
            (1 <= x <= 2 and 11 <= y <= 22 and z == 2) == (who in MARTIAL),
            "wrong wind footprint",
        )


def approach(seed, action):
    require(action in ("shielded", "ranged", "leave"), "condition")
    team = after.verified()
    stream = Stream(seed)
    mod = {p: team[p]["dex"] for p in (*BASE, "Druid")} | {OPP: 3}
    cycle = sorted(
        mod,
        key=lambda p: (
            -mod[p] - stream.number("start/" + p, 20),
            stream.number("tie/" + p, 2**32),
        ),
    )
    people = {
        k: Casualty(team[k]["hp"], team[k]["hp"], False, character=True) for k in BASE
    }
    below = set()
    wind = 3
    surge = True
    breath = True
    hp = 78
    mage = [3, 3]
    healer = [4, 3]
    stats = Counter()

    def attack(who, tag, second=False):
        nonlocal hp
        other = "Fighter" if who == "Rogue" else "Rogue"
        rogue = who == "Rogue"
        # Both started the turn already in place. No bonus action while
        # unconscious. A revived combatant must use movement to stand up.
        moving = people[who].prone
        edge = rogue and not moving
        a, b = (stream.number(tag + "/" + str(j), 20) for j in (0, 1))
        dis = who in below
        roll = a if edge == dis else max(a, b) if edge else min(a, b)
        if roll == 1 or roll + 6 < 13:
            return
        n = 2 if roll == 20 else 1
        dmg = (0 if second else 4) + stream.dice(tag + "/weapon", n, 6)
        if rogue and (
            (edge and not dis) or (people[other].hp > 0 and (not dis or edge))
        ):
            dmg += stream.dice(tag + "/sneak", 2 * n, 6)
        if dmg >= hp:
            stats["asleep"] = 1
            hp = 1
        else:
            hp -= dmg

    def tend(label):
        # No attempt to heal through a known Plague Winds prohibition.
        choices = [
            k
            for k in MARTIAL
            if k not in below
            and not people[k].dead
            and 2 * people[k].hp <= people[k].maximum
        ]
        if not choices or not (healer[0] or healer[1] > 1):
            return
        who = min(choices, key=lambda p: (people[p].hp, p))
        rank = 1 if healer[0] else 2
        healer[rank - 1] -= 1
        people[who].heal(4 + stream.dice(label + "/word", 2 * rank, 4))

    stop = False
    for round_ in range(1, 13):
        for p in cycle:
            label = f"ledge/{round_}/{p}"
            if p == "Druid":
                tend(label)
            elif p == "Wizard":
                # Only in a control with a public Bloodied condition.
                # Retain Feather Fall on the striker’s turn. Do not cast
                # on a weakened host and do not fire blind at the true HP.
                if action == "ranged" and hp > 39 and mage[1] > 1:
                    mage[1] -= 1
                    hp -= 4 * (1 + stream.number(label + "/dart", 4))
                    require(hp > 0, "host killed")
            elif p == OPP:
                if action == "leave" and hp <= 39:
                    stats["withdrew"] = 1
                    stop = True
                    break
                living = [z for z in MARTIAL if people[z].hp > 0]
                if not living:
                    stats["noFront"] = 1
                    stop = True
                    break
                if not breath:
                    breath = stream.number(label + "/recharge", 6) >= 5
                if breath and len(living) > 1:
                    stats["cloud"] += 1
                    breath = False
                    dmg = stream.dice(label + "/chill", 4, 12)
                    for z in living:
                        if (
                            stream.number(label + "/save/" + z, 20) + team[z]["con"]
                            < 13
                        ):
                            below.add(z)
                            people[z].harm(dmg)
                else:
                    for j in range(2):
                        standing = [z for z in living if people[z].hp > 0]
                        if not standing:
                            break
                        z = min(
                            standing,
                            key=lambda q: stream.number(
                                label + "/focus/" + str(j) + q, 2**32
                            ),
                        )
                        tag = label + "/" + z + "/" + str(j)
                        roll = stream.number(tag, 20)
                        if roll + 6 >= (16 if z == "Fighter" else 15):
                            people[z].harm(
                                3
                                + stream.dice(
                                    tag + "/injury", 8 if roll == 20 else 4, 8
                                )
                            )
            else:
                actor = people[p]
                if actor.dying:
                    roll = stream.number(label + "/save", 20)
                    actor.death_save(19 if roll == 20 and p in below else roll)
                if actor.hp <= 0:
                    continue
                self_aid = (
                    p == "Fighter"
                    and wind > 0
                    and p not in below
                    and 2 * actor.hp <= actor.maximum
                )
                if self_aid:
                    actor.heal(4 + stream.number(label + "/heal", 10))
                    wind -= 1
                attack(p, label)
                if p == "Fighter" and not stats["asleep"] and surge:
                    surge = False
                    attack(p, label + "/surge")
                if p == "Fighter" and not stats["asleep"] and not self_aid:
                    attack(p, label + "/light", True)
                actor.prone = False
            if stats["asleep"]:
                stop = True
                break
        if stop:
            break
    if stats["asleep"]:
        require(hp == 1 and mage[0] > 0, "no secure descent")
        mage[0] -= 1
        stats["fall"] = 1
        # The knockout was on a martial's own turn. Continue from the
        # next turn, keeping the saves already made. The caster below can
        # speak, but cannot reach a poisoned companion with a touch.
        stats["present"] = int(all(t.hp for t in people.values()))
        position = cycle.index(p)
        turns = cycle[position + 1 :] + cycle[: position + 1]
        striker = p
        for n in range(6):
            if not any(u.dying for u in people.values()):
                break
            for who in turns:
                wounded = next((q for q, t in people.items() if t.dying), None)
                if not wounded:
                    break
                if who == wounded:
                    roll = stream.number("rescue/" + who + "/" + str(n), 20)
                    people[who].death_save(19 if roll == 20 and who in below else roll)
                elif who == "Druid":
                    tend("rescue/" + str(n))
                elif who == striker and (
                    stream.number("medicine/" + str(n), 20)
                    + (2 if who == "Fighter" else 1)
                    >= 10
                ):
                    people[wounded].stabilize()
        require(not any(t.dying for t in people.values()), "rescue still open")
        if any(t.stable and k not in below for k, t in people.items()):
            tend("later-care")
        # This continuation is conditional on paid casualty extraction via
        # the clear ladder. It grants no HP to someone left with the escort.
        stats["sidelined"] = sum(t.stable for t in people.values())
        stats["complete"] = int(all(t.hp for t in people.values()))
        stats["carry"] = int(stats["sidelined"] > 0)
        stats["handoffSeconds"] = 6 * (n + 1) + 60 * int(stats["carry"])
    stats.update(
        {
            "rounds": round_,
            "lost": sum(t.dead for t in people.values()),
            "spentMage": 7 - sum(mage),
            "spentCare": 7 - sum(healer),
            "windSpent": 3 - wind,
            "surgeSpent": int(not surge),
            "poisoned": len(below),
            "outside": int(not stop),
        }
    )
    stats["atRisk"] = sum(t.dying for t in people.values())
    detail = {
        k: stats[k]
        for k in (
            "asleep",
            "handoffSeconds",
            "present",
            "sidelined",
            "complete",
            "carry",
            "fall",
            "withdrew",
            "noFront",
            "cloud",
            "rounds",
            "lost",
            "atRisk",
            "spentMage",
            "spentCare",
            "windSpent",
            "surgeSpent",
            "poisoned",
            "outside",
        )
    }
    link = None
    if stats["asleep"]:
        order = cycle[cycle.index("Druid") + 1 :] + cycle[: cycle.index("Druid")]
        link = Link(
            seed,
            tuple(order),
            tuple(people[z].hp for z in BASE),
            tuple(sorted(below)),
            tuple(mage),
            tuple(healer),
            wind,
            surge,
            round_,
            breath,
            stats["handoffSeconds"],
        )
        link.check(seed, order)
    return detail, link


FIRST = ("shielded", "ranged", "leave")
PLANS = ("normal", "waiting", "spread", "reserve")
RULINGS = (("separate", 78), ("wounded", 1))


def summary():
    checks = grid.choose({m: {"south": SQUARES} for m in grid.MODES}, layout)
    links = []
    combat = []
    tables = []
    joint = []
    lanes = {m: {} for m in grid.MODES}
    for entry in FIRST:
        stats = {}
        for n, seed in enumerate(after.SEEDS):
            first, link = approach(seed, entry)
            require(
                first["asleep"]
                + first["withdrew"]
                + first["noFront"]
                + first["outside"]
                == 1
                and first["fall"] == first["asleep"] == int(link is not None),
                "lost initial branch",
            )
            batch = n // 512
            links.append(
                dict(
                    entry=entry,
                    batch=batch,
                    seed=seed,
                    **first,
                    joined=digest(link.__dict__) if link is not None else "",
                    rankEligible=False,
                )
            )
            if not link:
                continue
            require(
                not first["atRisk"]
                and first["complete"] + first["sidelined"] + first["lost"] == 1
                and first["spentMage"] + sum(link.mage) == 7
                and first["spentCare"] + sum(link.healer) == 7
                and first["surgeSpent"] + link.surge == 1
                and first["windSpent"] + link.wind == 3,
                "unavailable ally or resource",
            )
            for m, p in product(grid.MODES, PLANS):
                records = {}
                for arm, health in RULINGS:
                    v = after.run(seed, m, health, p, lanes, entry=link)
                    require(
                        v["windUsed"] <= link.wind
                        and v["surgeUsed"] <= int(link.surge)
                        and v["reserved"]
                        + v["magic"]
                        + v["shield"]
                        + v["leftMageSlots"]
                        == sum(link.mage)
                        and v["pre"] + 1 + v["leftHealingSlots"] == sum(link.healer)
                        and v["dead"] + v["zero"] <= sum(x > 0 for x in link.hp)
                        and v["victory"] + v["open"] == 1
                        and v["secondsBefore"] < 3600,
                        "new resource or overrun",
                    )
                    records[arm] = v
                    for b in (batch, 2):
                        row = stats.setdefault((m, p, arm, b), Counter())
                        row.update(v)
                        row.update(
                            {
                                "reached": 1,
                                "three": first["complete"],
                                "firstDeaths": first["lost"],
                                "stable": first["sidelined"],
                                "deadBeforeLast": first["lost"] + v["dead"],
                                "threeWin": first["complete"] * v["victory"],
                                "twoWin": (1 - first["complete"]) * v["victory"],
                            }
                        )
                a, u = records.values()
                require(
                    all(
                        a[k] == u[k]
                        for k in ("pre", "beforeHP", "secondsBefore", "reserved")
                    ),
                    "changed pending declaration",
                )
                combat.append(
                    dict(
                        entry=entry,
                        batch=batch,
                        seed=seed,
                        mode=m,
                        policy=p,
                        joined=links[-1]["joined"],
                        **{
                            arm + "_" + k: y
                            for arm, g in records.items()
                            for k, y in g.items()
                        },
                        rankEligible=False,
                    )
                )
        for b in (0, 1, 2):
            incoming = [
                x for x in links if x["entry"] == entry and b in (x["batch"], 2)
            ]
            require(len(incoming) == (1024 if b == 2 else 512), "starts")
            base = {k: sum(x[k] for x in incoming) for k in first}
            tables.append(
                dict(entry=entry, batch=b, n=len(incoming), **base, rankEligible=False)
            )
            if entry == "leave":
                # The mobile foe is an open branch if it left our measured space.
                require(base["asleep"] == 0, "inspect a new intercepted target")
                continue
            for m, p, (arm, health) in product(grid.MODES, PLANS, RULINGS):
                status = stats[m, p, arm, b]
                require(
                    status["reached"] == base["asleep"]
                    and status["threeWin"] + status["twoWin"] == status["victory"],
                    "not a paired fight",
                )
                # Under the receipt of a confirmed transfer after victory,
                # count the successful events only. The remaining starts are
                # not failed. Giving up the second battle is separately displayed.
                settled = status["victory"]
                medical = base["asleep"] - base["complete"]
                joint.append(
                    dict(
                        entry=entry,
                        batch=b,
                        mode=m,
                        policy=p,
                        ruling=arm,
                        foe=health,
                        n=len(incoming),
                        **status,
                        outside=len(incoming) - status["reached"],
                        openAll=len(incoming) - settled,
                        escortOnly=base["asleep"],
                        escortWhenShort=medical,
                        pursueOnlyFull=status["threeWin"],
                        rankEligible=False,
                    )
                )
    routed = {}
    for mode in grid.MODES:
        routed[mode] = {}
        for key in sorted(set(lanes["square"]) | set(lanes["alternating"])):
            routed[mode][key] = after.path(mode, *key)
    require(grid.choose(routed, after.audit) == checks, "different route policy")
    zones = set()
    for layout_ in (after.POSTS, after.SPREAD):
        for masked in (None, *MARTIAL):
            team = {k: v for k, v in layout_.items() if k != masked}
            sites = {after.CENTRE}
            for m in grid.MODES:
                for k, turn in routed[m].items():
                    if k[2] == tuple(team.values()):
                        sites.update(turn)
            for pos in sites:
                zones.add((pos, tuple(team.items())))
    checks["templateCells"] = sum(after.wind_grid.audit(q, t) for q, t in sorted(zones))
    return checks, {
        "arrival": links,
        "summary": tables,
        "branch": joint,
        "paired": combat,
    }


def build(out=None, *, previous=after.PUBLIC):
    primary = previous / "evidence.json"
    require(primary.is_file(), "evidence")
    check, tables = summary()
    m = {
        "rankEligible": False,
        "grid": check,
        "fight": sha(Path(after.__file__).read_bytes()),
        "after": sha(primary.read_bytes()),
        "program": sha(Path(__file__).read_bytes()),
    }
    if out is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        rows = old.pop("tables")
        require(old == m, "different evidence")
        for (name, u), (k, n, h) in zip(tables.items(), rows, strict=True):
            require(
                k == name + (".csv.gz" if name in ("arrival", "paired") else ".csv")
                and n == len(u)
                and sha((PUBLIC / k).read_bytes()) == h
                and data(PUBLIC / k)
                == [{a: str(b) for a, b in row.items()} for row in u],
                "wrong trace",
            )
    else:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "new external workspace only",
        )
        out.mkdir()
        m["tables"] = [
            save(out, k, t, compress=k in ("arrival", "paired"))
            for k, t in tables.items()
        ]
        (out / "evidence.json").write_bytes(encode(m))
        print([len(v) for v in tables.values()])
    return check


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
