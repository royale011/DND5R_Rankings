"""Spellslinger already chose Wizard cantrips. Exercise a real replacement during Attack."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import inputs
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.resources.cold_cards import options

if __package__:
    from . import companion_patrol as game
else:
    import companion_patrol as game

AIR = game.AIR
pilot = game.pilot
NAME = "Gunslinger/Spellslinger/ValdaGunslinger"
MODES = ("original", "weapon", "spellshot", "guided")
FIELDS = (
    "offense",
    "missiles",
    "spent",
    "countered",
    "bolt",
    "guided",
    "strike",
    "radiant",
    "rates",
    "reserve",
)


def evidence():
    p = ROOT / game.inventory.origins()["Gunslinger"]["file"]
    b = json.loads(p.read_text(encoding="utf-8-sig"))
    ability = b["subclassFeature"][21]
    spells = b["subclassFeature"][20]
    require(
        ability["name"] == "Spellshot"
        and ability["subclassShortName"] == "Spellslinger"
        and "one of the attacks" in str(ability)
        and "Wizard cantrips" in str(ability)
        and "Intelligence" in str(spells),
        "wrong feature",
    )
    result = [digest(ability), digest(spells)]
    for spell, i in (("Fire Bolt", 140), ("True Strike", 366), ("Magic Missile", 220)):
        rule = read("spells/spells-xphb.json", f"/spell/{i}")
        require(
            rule["source"] == "XPHB"
            and rule["name"] == spell
            and rule["time"] == [{"number": 1, "unit": "action"}],
            "wrong timing",
        )
        result.append(digest(rule))
    with inputs.full_vocabulary():
        actual = options(NAME, 13, 0, 0)
        require(len(actual) == 2, "changed loadouts")
        for w, (card,) in actual:
            names = {"True Strike", "Fire Bolt"}
            require(
                w == 0.5
                and names <= set(card["publication"]["cantrip"])
                and (names | {"Magic Missile"}) <= set(card["known"])
                and tuple(card["slots"]) == (4, 3, 2, 0)
                and card["dc"] == 13 + card["stat"][3],
                "absent cantrip",
            )
            result.append(digest([card["stat"], card["known"], card["dc"]]))
    return result


@contextmanager
def routine(slot, policy, output):
    play = AIR.play
    spell = AIR.cast
    offense = AIR.offense
    strike = AIR.strike
    attack = AIR.attack
    hit = AIR.on_hit
    counts = None
    ticket = None
    aiming = False

    def start(g):
        nonlocal counts, ticket
        ticket = None
        c = g.party[slot]
        require(
            c.card.dc == 13 + c.card.stats[3]
            and "Magic Missile" in c.available
            and c.card.attacks == 2
            and c.card.school == "Spellslinger",
            "foreign sheet",
        )
        counts = Counter()
        output.append(counts)
        if policy in ("spellshot", "guided"):
            c.available.update({"Fire Bolt", "True Strike"})
        try:
            return play(g)
        finally:
            counts["reserve"] = sum(c.slots)

    def use(g, p, name, rank, *args, **kw):
        v = spell(g, p, name, rank, *args, **kw)
        if p.i == slot:
            if rank and v > 0:
                counts["spent"] += 1
            if v < 0:
                counts["countered"] += 1
            if name == "Magic Missile" and v > 0:
                counts.update(missiles=1, rates=v)
        return v

    def decide(g, p, targets):
        if p.i == slot:
            counts["offense"] += 1
            if (
                policy != "original"
                and targets
                and (
                    g.sight(p, targets[0], 5)
                    or p.stock["ammo"]
                    and g.sight(p, targets[0], p.card.far.limit)
                )
            ):
                return False
        return offense(g, p, targets)

    def choose(g, p, key):
        nonlocal ticket, aiming
        if (
            p.i != slot
            or policy not in ("spellshot", "guided")
            or key not in ("attack/0", "attack/1")
            or ticket == g.tick
        ):
            return strike(g, p, key)
        targets = g.order_targets(p)
        if not targets:
            return False
        q = targets[0]
        if not g.sight(p, q, 120) or g.dist(p, q) <= 5:
            return strike(g, p, key)
        # Replace only a real attack. With a Musket the first ordinary shot
        # consumes Loading, so the other attack can be a Fire Bolt, not a
        # second shot. A Revolver can instead use True Strike as its first.
        far = p.card.far
        if key == "attack/0":
            if (
                policy != "guided"
                or far.name != "Revolver"
                or g.dist(p, q) > far.reach
                or not p.stock["ammo"]
            ):
                return strike(g, p, key)
            # Reload on an earlier turn or let the ordinary firing routine
            # pay for this one. Do not make an unpaid casting on an empty gun.
            if not p.bonus:
                return strike(g, p, key)
            ticket = g.tick
            cast = g.cast(p, "True Strike", 0, "guided")
            require(cast, "unprepared replacement")
            if cast > 0:
                counts["guided"] += 1
                aiming = True
                prior = p.stock["ammo"]
                try:
                    g.weapon(p, q, far, key)
                finally:
                    aiming = False
                require(prior == p.stock["ammo"] + 1, "missing shot")
            return True
        ticket = g.tick
        cast = g.cast(p, "Fire Bolt", 0, "substitute-bolt")
        require(cast, "unprepared bolt")
        if cast > 0:
            counts["bolt"] += 1
            g.attack(p, q, "substitute-bolt", p.card.dc - 8, 3, 10, 0, "fire")
        return True

    def fire(g, p, q, key, mod, n, size, flat, kind, **kw):
        if aiming and p.i == slot:
            require(
                key == "attack/0"
                and kw["tool"].name == "Revolver"
                and g.tick == ticket,
                "wrong weapon",
            )
            mod = p.card.dc - 8 + 2
            flat = p.card.stats[3]
            counts["strike"] += 1
        return attack(g, p, q, key, mod, n, size, flat, kind, **kw)

    def extra(g, p, q, key, tool, critical, base, rider):
        value = hit(g, p, q, key, tool, critical, base, rider)
        if aiming and p.i == slot:
            require(q.i in ("abveku", "glabrezu-a", "glabrezu-b"), "other resistance")
            add = g.total(key + "/true-strike", 4 if critical else 2, 6)
            value += add
            counts["radiant"] += add
        return value

    with (
        patch.object(AIR, "play", start),
        patch.object(AIR, "cast", use),
        patch.object(AIR, "offense", decide),
        patch.object(AIR, "strike", choose),
        patch.object(AIR, "attack", fire),
        patch.object(AIR, "on_hit", extra),
    ):
        yield


def one(settings, info, j):
    s, order, _ = pilot.draws()[j]
    slot = order.index(0)
    results = []
    for arm, cfg in settings.items():
        ix = next(i for i, (key, _) in enumerate(cfg[0]) if key[0] == NAME)
        hands = cfg[0][ix][1]
        h = pilot.choice(hands, s, slot)
        for mode in MODES:
            # The two spellshot controls would be identical for the Musket.
            if mode == "guided" and arm == "contrast":
                continue
            cost = []
            paid = []
            with game.act(slot, info[ix, h, arm], cost), routine(slot, mode, paid):
                z = pilot.attempt((j, ix, h, False, "base"), cfg)
            require(len(cost) == len(paid) == 2, "lost seat")
            results.append(
                [
                    ix,
                    h,
                    arm,
                    mode,
                    [[x[k] for k in game.FIELDS] for x in cost],
                    [[v[k] for k in FIELDS] for v in paid],
                    z[4],
                ]
            )
    return [s, slot, results]


def signature():
    return [sha(Path(__file__).read_bytes()), game.signature(), evidence()]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(signature()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=2560,
            )
            for i in range(n)
        ]
        errors = []
        for t in run_jobs(jobs, n):
            if t.exitcode or t.error or t.timed_out:
                errors.append(t.stderr.decode()[-1022:])
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        v, settings = game.inventory.config(src)
        info = {(i, h, a): d for i, h, k, a, m, d in v}
        for idx in range(int(sys.argv[4]), 572, n):
            (out / f"{idx}.json").write_bytes(
                encode([digest(v), one(settings, info, idx)])
            )
