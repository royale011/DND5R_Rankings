"""Pair the same selected growth before testing the Spellguard's reaction spells on the mountain road."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

from strength.adventure import fort_units
from strength.adventure import opening_review as road
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

KEY = "Paladin/Oath of the Spellguard/XUA2026MysticSubclasses"
MAGIC = ("Shield", "Counterspell")
MODES = (
    "base",
    "paired",
    "native",
    "neither",
    "matched",
    "leave",
    "sword",
    "stow",
    "shield",
    "counter",
)
AIR = road.probe.forge.day.AIR
COLUMNS = (
    "draw",
    "throw",
    "sheathe",
    "interact",
    "lost",
    "recovered",
    "punch",
    "blade",
    "reaction",
    "stopped",
    "shield",
    "counter",
    "blocked",
)
UA = "5etools-unearthed-arcana/subclass/Unearthed Arcana 2026 - Mystic Subclasses.json"


@lru_cache(None)
def sources():
    book = json.loads((ROOT / UA).read_bytes())
    (oath,) = [t for t in book["subclass"] if t["name"] == "Oath of the Spellguard"]
    ready = oath["additionalSpells"][0]["prepared"]
    shield = read("spells/spells-xphb.json", "/spell/304")
    counter = read("spells/spells-xphb.json", "/spell/79")
    strike = read("class/class-paladin.json", "/classFeature/40")
    attack = read("actions.json", "/action/2")
    response = read("actions.json", "/action/31")
    kick = read("variantrules.json", "/variantrule/225")
    gear = road.supply.gear.kit("Paladin", 13)
    require(
        oath["source"] == KEY.split("/")[-1]
        and "Shield|XPHB" in ready["3"]
        and "Counterspell|XPHB" in ready["9"]
        and shield["name"] == "Shield"
        and shield["components"] == {"v": True, "s": True}
        and counter["name"] == "Counterspell"
        and counter["components"] == {"s": True}
        and all(
            t["source"] == "XPHB"
            for t in (attack, shield, counter, response, kick, strike)
        )
        and "Unarmed Strike" in str(strike)
        and "1d8" in str(strike)
        and "either equip or unequip" in str(attack)
        and "Unarmed Strike" in str(response)
        and "1 plus your Strength modifier" in str(kick)
        and {
            n: q for n, q, _ in gear["items"] if n in ("Longsword", "Javelin", "Shield")
        }
        == {"Longsword": 1, "Javelin": 6, "Shield": 1},
        "changed reactions",
    )
    return {
        UA: sha((ROOT / UA).read_bytes()),
        "price": digest(gear),
        "rules": digest([attack, shield, counter, response, kick, strike]),
    }


def permission(mode, drawn):
    require(mode in MODES and type(drawn) is bool, "unknown order")
    if mode == "native":
        return (True, True)
    return (
        not drawn and mode in ("stow", "shield", "sword", "leave"),
        not drawn and mode in ("stow", "counter", "sword", "leave"),
    )


@contextmanager
def hands(mode, slot, events):
    ledger = None
    # Same shield. Sword first or free hand first, chosen before initiative.
    begin, weapon, opp, damage, attack, cast, reset = (
        AIR.play,
        AIR.weapon,
        AIR.opportunity,
        AIR.damage,
        AIR.attack,
        AIR.cast,
        AIR.turn_start,
    )
    pay = fort_units.Body.pay
    active = mode not in ("native", "base", "paired")

    def hero(p):
        return p.i == slot and p.card is not None

    def set_hand(p, full):
        p.blade_out = full
        allow, can = permission(mode, full)
        if allow:
            p.available.add("Shield")
        else:
            p.available.discard("Shield")
        p.aid = p.aid._replace(counter=p.card.stats[5] if can else None)

    def start(g):
        nonlocal ledger
        ledger = Counter()
        events.append(ledger)
        p = g.party[slot]
        require(
            p.level("Paladin") == 13
            and p.card.attacks == 2
            and p.card.close.name == "Longsword"
            and p.card.far.name == "Javelin"
            and p.stock["ammo"] == 6
            and p.ac == 21
            and (
                (p.aid.counter == p.card.stats[5] and set(MAGIC) <= p.available)
                if mode not in ("base", "paired", "matched")
                else (p.aid.counter is None and not set(MAGIC) & p.available)
            ),
            "wrong equipment",
        )
        p.oath_testing = True
        p.sword_lost = False
        p.sheath_used = False
        if active:
            set_hand(p, mode in ("sword", "leave"))
        try:
            return begin(g)
        finally:
            p.oath_testing = False
            # The intervention belongs to this fight only. Keep all payments.
            # The later station uses the original policy for every comparison.
            if active and mode != "matched":
                p.available.add("Shield")
                p.aid = p.aid._replace(counter=p.card.stats[5])

    def turn(g, p):
        if hero(p):
            p.sheath_used = False
        return reset(g, p)

    def drop(g, p, *args, **kw):
        v = damage(g, p, *args, **kw)
        if active and hero(p) and not p.hp and p.blade_out:
            ledger["lost"] += 1
            p.sword_lost = True
            p.sword_cell = tuple(p.pos)
            set_hand(p, False)
        return v

    def debit(p, key, *args, **kw):
        paid = pay(p, key, *args, **kw)
        if hero(p) and paid and key in MAGIC and getattr(p, "oath_testing", False):
            require(
                mode == "native" or permission(mode, p.blade_out)[MAGIC.index(key)],
                "somatic component",
            )
            ledger["shield" if key == "Shield" else "counter"] += 1
        return paid

    def channel(g, p, name, *a, **kw):
        if (
            active
            and hero(p)
            and p.blade_out
            and name not in ("Shield", "Divine Smite")
            and g.owner == slot
        ):
            # This hand leaves the sword put away until a later attack. Never
            # grant the wielder a free object interaction in someone else's turn.
            require(
                not p.sheath_used and not getattr(p, "handled", False),
                "object interaction busy",
            )
            p.sheath_used = True
            p.handled = True
            ledger["interact"] += 1
            set_hand(p, False)
        return cast(g, p, name, *a, **kw)

    def kick(g, p, q, key, extra):
        ledger["punch"] += 1
        k = p.card.stats[0]
        return g.attack(
            p,
            q,
            key,
            k + 5,
            0,
            1,
            k + 1,
            "bludgeoning",
            melee=True,
            tool=p.card.close._replace(
                name="Unarmed Strike", count=0, faces=1, flat=k + 1
            ),
            extra=extra,
        )

    def opportunity(g, p, q):
        if not hero(p) or not active:
            return opp(g, p, q)
        if p.blade_out:
            ledger["blade"] += 1
            return opp(g, p, q)
        require(
            p.react and g.dist(p, q) <= 5 and g.sight(p, q, 5),
            "invalid unarmed opportunity",
        )
        p.react = False
        return kick(g, p, q, f"oa/{p.i}/{q.i}", True)

    def draw(g, p, q, tool, key, *, reaction=False):
        if not hero(p) or not active or reaction:
            return weapon(g, p, q, tool, key, reaction=reaction)
        require(
            g.owner == p.i
            and key in ("attack/0", "attack/1")
            and g.dist(p, q) <= tool.limit
            and g.sight(p, q, tool.limit),
            "unknown attack",
        )
        if tool.name == "Javelin":
            # Thrown property supplies the javelin draw. Stow a drawn
            # longsword before the attack. No spare sword is created.
            if p.blade_out:
                set_hand(p, False)
                ledger["sheathe"] += 1
            ledger["throw"] += 1
            return weapon(g, p, q, tool, key)
        require(tool.name == "Longsword", "wrong weapon")
        if p.sword_lost:
            if mode == "leave" or tuple(p.pos) != p.sword_cell:
                return kick(g, p, q, key, False)
            require(not p.blade_out, "duplicate weapon")
            p.sword_lost = False
            ledger["recovered"] += 1
        drew = not p.blade_out
        if drew:
            ledger["draw"] += 1
            set_hand(p, True)
        answer = weapon(g, p, q, tool, key)
        if (
            mode not in ("sword", "leave")
            and not drew
            and key == "attack/1"
            and p.blade_out
            and p.awake
        ):
            ledger["sheathe"] += 1
            set_hand(p, False)
        return answer

    def defend(g, p, q, key, *a, **kw):
        if not hero(q):
            return attack(g, p, q, key, *a, **kw)
        could = q.react and q.awake and not q.shield and q.slot(1)
        ac = q.shield
        hit = attack(g, p, q, key, *a, **kw)
        if could and not ac and q.shield:
            ledger["reaction"] += 1
            ledger["stopped"] += int(not hit)
        if active and could and q.blade_out and hit:
            ledger["blocked"] += 1
        return hit

    with (
        patch.object(AIR, "play", start),
        patch.object(AIR, "weapon", draw),
        patch.object(AIR, "opportunity", opportunity),
        patch.object(AIR, "cast", channel),
        patch.object(AIR, "turn_start", turn),
        patch.object(AIR, "attack", defend),
        patch.object(AIR, "damage", drop),
        patch.object(fort_units.Body, "pay", debit),
    ):
        yield


def prepares(src):
    sources()
    _, config = road.supply.deck(src)
    deck = config[0]
    group = {k[0]: i for i, (k, _) in enumerate(deck)}
    base = deck[group["Paladin"]][1]
    sub = deck[group[KEY]][1]
    align = []
    for p, m, b in sub:
        same = [
            i
            for i, (candidate, w, pack) in enumerate(base)
            if m == w
            and b == pack
            and p.stats == candidate.stats
            and p.saves == candidate.saves
            and p.close == candidate.close
            and p.far == candidate.far
            and p.kit.apply().hand.hp == candidate.kit.apply().hand.hp
            and set(p.spells) == set(candidate.spells) | set(MAGIC)
        ]
        require(len(same) == 1, "different growth")
        align.append(same[0])
    require(
        sorted(align) == list(range(len(base))) and len(align) == 3, "wrong weights"
    )
    return config, group["Paladin"], group[KEY], align


def run_one(j, setup):
    cfg, start, subclass, aligned = setup
    case = road.probe.draws()[j]
    slot = case[1].index(0)
    b, s = [road.probe.choice(cfg[0][ix][1], case[0], slot) for ix in (start, subclass)]
    out = []
    for mode in MODES:
        ix, h = (
            (start, b)
            if mode == "base"
            else (start, aligned[s])
            if mode in ("paired", "matched")
            else (subclass, s)
        )
        events = []
        with hands(mode, slot, events):
            row = road.probe.attempt((j, ix, h, False, "base"), cfg)
        require(len(events) == 2, "wrong grid")
        team, place, bags = road.probe.assign(case, cfg[1])
        key, deck = cfg[0][ix]
        hero, _, bag = deck[h]
        team[place] = hero
        bags[place] = bag
        shipment = road.probe.forge.kits.provision(tuple(bags))
        tail = []
        for pos, g in enumerate(road.GRIDS):
            notes = []
            args = (
                tuple(team),
                slot,
                case[0],
                g,
                key,
                cfg[3],
                cfg[2][g],
                shipment,
                "respond",
            )
            with hands(mode, slot, notes), road.supply.charges():
                receipt = road.probe.forge.day.trial(args, "prior")
            require(
                receipt[0] == row[4][pos][3]
                and notes
                and all(t == events[pos] for t in notes),
                "different approach",
            )
            tail.append(receipt[1:])
        out.append(
            [mode, [[ledger[k] for k in COLUMNS] for ledger in events], row[4], tail]
        )
    return [case[0], slot, b, s, aligned[s], out]


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=1800,
        )
        for i in range(n)
    ]
    for item in run_jobs(jobs, n):
        require(
            not item.exitcode and not item.error and not item.timed_out,
            str(item.stderr[-780:]),
        )
    require(len(list(out.glob("*.json"))) == 572, "missing openings")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        prep = prepares(src)
        for j in range(int(sys.argv[4]), 572, n):
            row = run_one(j, prep)
            (out / f"{j}.json").write_bytes(encode(row))
