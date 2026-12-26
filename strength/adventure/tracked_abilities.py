"""Probe three apparently identical pairs with real triggers, resources and visible targets."""

import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import opening_pilot as pilot
from strength.adventure.chain_catalog import read, require
from strength.adventure.fort_aid import footprint
from strength.adventure.fort_attack import Attacks
from strength.adventure.fort_field import Field
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

JOBS = {
    "Barbarian/Path of the Wild Heart/XPHB": ("base", "bear", "wolf"),
    "Paladin/Oath of the Ancients/XPHB": ("base", "ward"),
    "Monk/Warrior of the Elements/XPHB": ("base", "burst"),
}
AIR = pilot.day.AIR
KEYS = (
    "awake",
    "rage",
    "opportunity",
    "prevention",
    "wolf",
    "patrol",
    "clear",
    "burst",
    "targets",
    "passed",
    "paid",
    "damage",
    "reach",
    "area",
)
DEFENSE = {
    "bear": {"acid", "cold", "fire", "lightning", "poison", "thunder"},
    "ward": {"necrotic", "psychic", "radiant"},
}


def evidence():
    x = {}
    for cls, source, n, feature, need in (
        (
            "barbarian",
            "subclassFeature",
            91,
            "Rage of the Wilds",
            (
                "Bear",
                "Force, Necrotic, Psychic, and Radiant",
                "Wolf",
                "allies",
                "attack rolls",
                "within 5 feet",
            ),
        ),
        (
            "paladin",
            "classFeature",
            35,
            "Aura of Protection",
            ("10-foot", "Incapacitated"),
        ),
        (
            "paladin",
            "subclassFeature",
            100,
            "Aura of Warding",
            ("Necrotic, Psychic, and Radiant", "allies"),
        ),
        (
            "monk",
            "subclassFeature",
            80,
            "Elemental Burst",
            (
                "2 Focus Points",
                "20-foot",
                "120 feet",
                "Thunder",
                "three rolls",
                "Dexterity",
                "half",
            ),
        ),
    ):
        item = read(f"class/class-{cls}.json", f"/{source}/{n}")
        require(
            item["name"] == feature
            and item["source"] == "XPHB"
            and all(t in str(item["entries"]) for t in need),
            "different ability " + feature,
        )
        x[feature] = digest(item)
    for book, i in (("aud", 0), ("xmm", 207)):
        t = read(f"bestiary/bestiary-{book}.json", f"/monster/{i}")
        require(
            "thunder" not in t["resist"] + t["immune"]
            and any(
                a["name"] == "Magic Resistance"
                and "magical effects" in str(a["entries"])
                for a in t["trait"]
            ),
            "other targets",
        )
        x[t["name"]] = digest(t)
    return x


@contextmanager
def update(slot, key, mode, logs):
    begin = AIR.play
    attack = Attacks.attack
    injure = Field.damage
    offense = AIR.offensive_turn
    rage = AIR.rage_start
    cost = None
    activated = None

    def start(g):
        nonlocal cost, activated
        p = g.party[slot]
        require(p.level(key.split("/")[0]) == 13 and mode in JOBS[key], "not eligible")
        if mode == "ward":
            require(p.aura > 0, "aura not yet active")
        if mode == "burst":
            require(p.stock["focus"] == 13 and p.card.close.faces == 10, "wrong die")
        cost = Counter()
        logs.append(cost)
        activated = set()
        return begin(g)

    def first(g, p):
        if p.i == slot and p.rage and p.stock["rage"] not in activated:
            activated.add(p.stock["rage"])
            cost["rage"] += 1
        return rage(g, p)

    def hit(g, p, q, name, *args, **kw):
        hero = g.party[slot]
        if (
            mode == "wolf"
            and hero.awake
            and hero.rage
            and p is not hero
            and isinstance(p.i, int)
            and q.i in g.enemy
            and g.dist(hero, q) <= 5
        ):
            require(
                hero.stock["rage"] < 5 and p.active and q.active, "rage unavailable"
            )
            cost["wolf"] += 1
            cost["patrol"] += int(p.i >= 4)
            kw["edge"] = True
        return attack(g, p, q, name, *args, **kw)

    def harm(g, p, amount, source, kind, **kwargs):
        hero = g.party[slot]
        if mode in DEFENSE and isinstance(p.i, int) and not p.life.dead and amount > 0:
            applies = (
                (hero is p and hero.rage and hero.awake)
                if mode == "bear"
                else (hero.awake and g.sight(hero, p, 10))
            )
            if applies:
                cost["awake"] += 1
                if kind in DEFENSE[mode]:
                    require(
                        not (p.form == "Psi Warrior" and kind == "psychic")
                        if p.card and hasattr(p, "form")
                        else True,
                        "duplicate resistance",
                    )
                    cost["opportunity"] += 1
                    cost["prevention"] += amount - amount // 2
                    amount //= 2
        return injure(g, p, amount, source, kind, **kwargs)

    def choose(g, p):
        if (
            mode != "burst"
            or p.i != slot
            or not p.awake
            or p.stock["focus"] < 2
            or g.departed
        ):
            return offense(g, p)
        targets = g.order_targets(p)
        if len(targets) < 2 or any(g.dist(p, q) <= 5 for q in targets):
            return offense(g, p)
        cost["reach"] += 1
        plan = g.aim(p, targets, 20, 120)
        if not plan or len(plan[1]) < 2:
            return offense(g, p)
        centre, affected = plan
        if not g.sight_at(p.pos, p.size, centre, 1, 120):
            return offense(g, p)
        cost["clear"] += 1
        # One Magic action in this control. Avoid re-spending in a later
        # round; keep the remaining pool for the existing melee policy.
        if cost["burst"]:
            return offense(g, p)

        def region(t):
            return footprint(g.mode, t.tiles, 20, "ball", g.floor)

        if any(not a.life.dead and a.active and centre in region(a) for a in g.party):
            return offense(g, p)
        # Use the full opposing roster before applying a shared area roll.
        if {q.i for q in affected} != {a.i for a in g.live() if centre in region(a)}:
            return offense(g, p)
        require(
            g.owner == slot
            and p.card.close.name == "Unarmed"
            and len({q.i for q in affected}) >= 2,
            "unavailable burst",
        )
        p.debit("focus", 2)
        value = g.total("immediate-burst", 3, 10)
        cost.update(burst=1, paid=2, targets=len(affected), area=value)
        for target in affected:
            label = "element-save/" + str(target.i)
            passed = g.save(target, 1, 13 + p.card.stats[4], label, magic=True)
            cost["passed"] += int(passed)
            cost["damage"] += g.damage(
                target, value // 2 if passed else value, label, "thunder"
            )
        return True

    with (
        patch.object(AIR, "play", start),
        patch.object(AIR, "rage_start", first),
        patch.object(Attacks, "attack", hit),
        patch.object(Field, "damage", harm),
        patch.object(AIR, "offensive_turn", choose),
    ):
        yield


def selected(cfg):
    return [(i, k[0]) for i, (k, h) in enumerate(cfg[0]) if k[0] in JOBS]


def test(cfg, j):
    seed, seats, _ = pilot.draws()[j]
    slot = seats.index(0)
    rows = []
    for i, k in selected(cfg):
        h = pilot.choice(cfg[0][i][1], seed, slot)
        for arm in JOBS[k]:
            logs = []
            with update(slot, k, arm, logs):
                x = pilot.attempt((j, i, h, False, "base"), cfg)
            require(len(logs) == 2, "lost control")
            rows.append([i, h, arm, [[d[n] for n in KEYS] for d in logs], x[4]])
    return [seed, slot, rows]


def dispatch(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "external only",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(
        encode([sha(Path(__file__).read_bytes()), evidence()])
    )
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2700,
        )
        for i in range(n)
    ]
    failures = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.error or x.timed_out:
            failures.append(x.stderr.decode()[-900:])
    require(not failures and len(list(out.glob("*.json"))) == 572, str(failures[:1]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        dispatch(src, out, n)
    else:
        _, cfg = pilot.supply.deck(src)
        require(len(selected(cfg)) == 3, "changed pilot")
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(test(cfg, j)))
