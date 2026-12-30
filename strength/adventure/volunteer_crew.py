"""The same seat with or without an implemented option. Never change the purchased sheet."""

from collections import Counter
from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure import fort_heroes, roles_engine, roles_loadout
from strength.adventure.chain_catalog import require

if __package__:
    from . import volunteer_named as named
    from . import volunteer_post as later
    from . import volunteer_trios as base
else:
    import volunteer_named as named
    import volunteer_post as later
    import volunteer_trios as base

kits = base.kits
NORMAL = fort_heroes.Heroes.spell_attack
ORIGINAL = roles_engine.Room.__init__
METRICS = (
    "opportunity",
    "shot",
    "melee",
    "noShot",
    "lightDisabled",
    "delivery",
    "after",
    "woke",
    "recipient",
    "returned",
    "switch",
    "generated",
)


def registry(src):
    jobs, opt, panels, cost = base.timing.load(
        [src / n for n in base.tr.NAMES], src / "health", "whole"
    )
    choices = [(k, h) for k, h in jobs if k[0] in roles_loadout.SUBS or k[1] == "build"]
    require(len(choices) == 27, "different screen")
    special, receipt = named.attach(src, jobs)
    paths, geo = base.end.full.verify_geometry()
    require(
        not geo["quarantined"] and set(paths) == set(panels) == set(base.tr.MODES),
        "review geometry",
    )
    return choices, opt, panels, cost, paths, special, receipt


def extra(g, p, e, ledger):
    cast = NORMAL(g, p, e)
    if not cast or not (roles_loadout.uses(p, "Valor") and p.card.agonizing):
        return cast
    require(
        p.card.trick == "Eldritch Blast"
        and p.level("Bard") >= 6
        and p.card.attacks == 2
        and p.card.far.name in ("Light Crossbow", "Pistol"),
        "unbound bonus attack",
    )
    # The cantrip used the first attack. The last weapon attack and the spell
    # belong to this one Attack action. Recheck sight after each ray.
    ledger["opportunity"] += 1
    before = p.stock["ammo"]
    done = p.awake and bool(g.order_targets(p)) and g.strike(p, "attack/1")
    delta = before - p.stock["ammo"]
    require(delta in (0, 1) and (not delta or done), "ammunition")
    ledger["shot" if delta else "melee" if done else "noShot"] += 1
    return cast


@contextmanager
def configure(key, actor, forms, hero, policy, ledger):
    name = key[0].split("：")[-1]

    def initialize(g, team, was, *args):
        require(not any(was) and actor == team[hero], "wrong party")
        ORIGINAL(g, team, forms, *args)

    def wear(p, i, pos, entry=None):
        kits.prepaid(p, i, pos, entry)
        if i != hero or entry is None or entry != actor:
            return
        if name == named.PLATFORM:
            # The generic user interface tests for a shot. This sentinel
            # is the capacity to generate a bolt, never twenty free bolts.
            p.stock["ammo"] = 1
        if name in named.SHIELDS and entry.far and entry.far.name == "Light Crossbow":
            p.stock["ammo"] = 0
            ledger["lightDisabled"] = 1

    debit = kits.fort_units.Body.debit

    def charge(p, k, n=1):
        if name == named.PLATFORM and p.i == hero and p.card == actor and k == "ammo":
            require(
                n == 1
                and p.card.far.name == "Hand Crossbow"
                and "Repeating Shot (hand crossbow)" in p.aid.hand.gear,
                "unpowered weapon",
            )
            # One bolt materializes at the time of firing. No player stock.
            require(p.stock["ammo"] == 1, "normal ammunition on magic crossbow")
            ledger["generated"] += 1
            return
        return debit(p, k, n)

    def cast(g, p, e):
        return (
            extra(g, p, e, ledger)
            if policy == "live" and p.i == hero and p.card == actor
            else NORMAL(g, p, e)
        )

    with (
        patch.object(roles_engine.Room, "__init__", initialize),
        patch.object(kits.fort_units.Body, "__init__", wear),
        patch.object(fort_heroes.Heroes, "spell_attack", cast),
        patch.object(kits.fort_units.Body, "debit", charge),
    ):
        yield


def probe(key, crew, hero, seed, mode, board, cost, paths, day, shipment, policy):
    counts = Counter()
    arm = "area" if day == "colossus" else "space"
    forms = [""] * 4
    if policy != "without":
        forms[hero] = roles_loadout.choose(key[0], crew[hero])
    with configure(key, crew[hero], forms, hero, policy, counts), kits.travel(shipment):
        with base.tr.policy(arm, seed, Counter()):
            v = base.expedition(crew, hero, seed, mode, board, cost, paths, day, forms)
        after = None
        # Never overwrite an earned delivery or let incoming assistance
        # replace these four. A second run must confirm the same stopping state.
        counts["delivery"] = v["task"]
        if day == "station" and v["arrived"] and not v["task"]:
            local = Counter(counts)
            after = later.play(crew, hero, seed, mode, board, cost, v, forms)
            counts.clear()
            counts.update(local)
            if after[2]:
                status = after[2].get("fork", after[2]["wait"])
                counts.update(
                    delivery=status["met"],
                    after=1,
                    woke=status["woke"],
                    recipient=status["deliveredBy"] + 1,
                    returned=status["back"],
                    switch=status["recovered"],
                )
                v["confirmed"] = status["safe"]
                v["loss"] = status["dead"]
                v["safe"] = v["confirmed"].bit_count()
                v["dead"] = v["loss"].bit_count()
                v["open"] = 4 - v["safe"] - v["dead"]
    base.Status.reconcile(15, v["confirmed"], v["loss"])
    return [[v[k] for k in base.DETAIL], [counts[k] for k in METRICS], after]


def play(case, registry):
    choices, opt, panels, cost, paths, special, _ = registry
    seed = case[0]
    team, hero = base.groups.crew(case, opt)
    outcomes = []
    for key, hands in choices:
        h = team[hero] = base.timing.base.Stream(seed).hand(hands, hero)
        n = next(i for i, (x, w) in enumerate(hands) if x == h)
        name = key[0]
        form = roles_loadout.choose(name, h)
        private = special[key] if key in special else named.single(name, h)
        cargo = kits.provision(
            tuple(
                private if i == hero else kits.kit(card) for i, card in enumerate(team)
            )
        )
        require(cargo.owners() is not None, "adjust supplies")
        for day in base.tr.DAYS:
            for mode in base.tr.MODES:
                try:

                    def line(
                        rule,
                        crew=tuple(team),
                        day=day,
                        mode=mode,
                        shipment=cargo,
                        key=key,
                    ):
                        return probe(
                            key,
                            crew,
                            hero,
                            seed,
                            mode,
                            panels[mode],
                            cost,
                            paths[mode],
                            day,
                            shipment,
                            rule,
                        )

                    active = line("live")
                    removed = line("without") if form else None
                    former = (
                        line("separate") if form == "Valor" and h.agonizing else None
                    )
                    outcomes.append([key, n, day, mode, active, removed, former])
                except Exception as error:
                    raise ValueError((seed, key, day, mode)) from error
    return outcomes
