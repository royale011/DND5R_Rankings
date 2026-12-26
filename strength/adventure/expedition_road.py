"""Physical loadouts for additional L13 careers. Distinguish spare ammunition from a paid action."""

import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import opening_review as prior
from strength.adventure.chain_catalog import require
from strength.adventure.fort_units import DANCER, G
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import expedition_stock as gear
else:
    import expedition_stock as gear

FIELD = gear.kit.forge.day.AIR
BRANCHES = ("legacy", "packed", "action")
FIELDS = (
    "issued",
    "used",
    "empty",
    "rite",
    "cost",
    "hits",
    "raw",
    "reduced",
    "rider",
    "punch",
    "contact",
)


def rules(cls):
    return BRANCHES if cls in (gear.BLOOD, gear.FISTS) else BRANCHES[:2]


def rite_hit(name, kind, amount):
    require(
        name in (DANCER, *G)
        and kind in ("fire", "radiant")
        and type(amount) is int
        and 1 <= amount <= 16,
        "no resistance proof",
    )
    return amount // 2 if kind == "fire" else amount


@contextmanager
def deploy(key, slot, who, policy, out):
    form = who.kit.apply().hand.cls
    require(policy in rules(form), "unpriced ability")
    start = FIELD.play
    take = FIELD.weapon
    strike = FIELD.strike
    rider = FIELD.on_hit
    fight = FIELD.offensive_turn
    ledger = None
    focus = "Longbow" if who.far.name == "Longbow" else "Rapier"

    def begin(g):
        nonlocal ledger
        ledger = Counter()
        out.append(ledger)
        p = g.party[slot]
        old = 20 if who.far.name == "Longbow" else 1
        require(
            p.card == who and p.stock["ammo"] == old and p.level(form) == 13,
            "claimed wrong loadout",
        )
        count = old if policy == "legacy" else 40 if who.far.name == "Longbow" else 6
        ledger["issued"] = count
        p.stock["ammo"] = count
        p.crimson = None
        try:
            return start(g)
        finally:
            ledger["empty"] = int(not p.stock["ammo"])
            require(count - p.stock["ammo"] == ledger["used"], "unrecorded use")

    def shoot(g, p, q, weapon, tag, *, reaction=False):
        if p.i != slot:
            return take(g, p, q, weapon, tag, reaction=reaction)
        existing = p.stock["ammo"]
        if (
            policy == "action"
            and form == gear.BLOOD
            and not p.crimson
            and not reaction
            and p.bonus
            and p.awake
            and p.hp > 8
            and weapon.name == focus
            and g.owner == slot
            and g.dist(p, q) <= weapon.limit
            and g.sight(p, q, weapon.limit)
            and (weapon.limit == 5 or existing)
            and not p.focus
        ):
            # The main weapon is already in hand at this point. Pay the
            # bonus action before a hit is known. Never enchant a spare.
            p.bonus = False
            roll = g.roll("crimson-cost", 8)
            before = p.hp
            p.life.harm(roll)
            require(p.hp == before - roll and p.awake, "cost was reduced")
            ledger["cost"] += roll
            ledger["rite"] += 1
            p.crimson = (
                "radiant"
                if key.startswith("Blood Hunter/Order of the Ghostslayer/")
                else "fire"
            )
        actual = take(g, p, q, weapon, tag, reaction=reaction)
        ledger["used"] += existing - p.stock["ammo"]
        return actual

    def damage(g, p, q, tag, weapon, double, dmg, extra):
        delta = rider(g, p, q, tag, weapon, double, dmg, extra)
        if p.i == slot and p.crimson and weapon and weapon.name == focus:
            raw = g.total(tag + "/rite", 2 if double else 1, 8)
            actual = rite_hit(q.i, p.crimson, raw)
            ledger.update(hits=1, raw=raw, reduced=raw - actual, rider=actual)
            return delta + actual
        return delta

    def brawl(g, p):
        done = fight(g, p)
        if (
            p.i == slot
            and policy == "action"
            and form == gear.FISTS
            and p.bonus
            and p.awake
            and g.owner == slot
        ):
            foe = next(
                (
                    a
                    for a in g.order_targets(p)
                    if g.dist(p, a) <= 5 and g.sight(p, a, 5)
                ),
                None,
            )
            if foe:
                p.bonus = False
                fist = p.card.close._replace(name="Unarmed Strike")
                ledger["punch"] += 1
                hit = take(g, p, foe, fist, "fisticuffs/bonus")
                ledger["contact"] += int(bool(hit))
        return done

    def check(g, p, tag):
        if p.i == slot and not p.stock.get("ammo", 0):
            require(ledger["used"] == ledger["issued"], "refill")
        return strike(g, p, tag)

    with (
        patch.object(FIELD, "play", begin),
        patch.object(FIELD, "weapon", shoot),
        patch.object(FIELD, "strike", check),
        patch.object(FIELD, "on_hit", damage),
        patch.object(FIELD, "offensive_turn", brawl),
    ):
        yield


def trials(deck, j):
    case = prior.probe.draws()[j]
    for i, (k, hands) in enumerate(deck):
        ix = prior.probe.choice(hands, case[0], case[1].index(0))
        item = hands[ix][0]
        for mode in rules(item.kit.apply().hand.cls):
            yield i, ix, mode


def simulate(settings, j):
    cfg = settings
    deck = cfg[0]
    seed, seats, _ = prior.probe.draws()[j]
    slot = seats.index(0)
    rows = []
    for i, h, mode in trials(deck, j):
        k, hands = deck[i]
        active = hands[h][0]
        events = []
        with deploy(k[0], slot, active, mode, events):
            row = prior.probe.attempt((j, i, h, False, "base"), cfg)
        require(len(events) == 2 and row[1:3] == [seed, slot], "extra activation")
        rows.append(
            [i, h, mode, [[d[k] for k in FIELDS] for d in events], row[3], row[4]]
        )
    return [seed, slot, rows]


def run(src, out, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2200,
        )
        for i in range(n)
    ]
    errors = []
    for t in run_jobs(jobs, n):
        if t.exitcode or t.error or t.timed_out:
            errors.append([t.key, t.stderr.decode()[-840:]])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "lost records")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        stock, cfg = gear.config(src)
        pin = digest(stock)
        for j in range(int(sys.argv[4]), 572, n):
            row = simulate(cfg, j)
            (out / f"{j}.json").write_bytes(encode([pin, row]))
