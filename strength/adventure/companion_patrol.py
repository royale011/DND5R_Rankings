"""Conditional road observations for a specific Gunslinger or sidekick. No borrowed hands."""

import sys
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import opening_pilot as pilot
from strength.adventure.chain_catalog import require
from strength.adventure.fort_units import Casualty
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import companion_cards as inventory
else:
    import companion_cards as inventory

AIR = pilot.day.AIR
KITS = pilot.forge.kits
FIELDS = (
    "quick",
    "start",
    "fired",
    "left",
    "loaded",
    "reload",
    "blocked",
    "recoil",
    "melee",
    "close",
    "overkill",
    "radiant",
    "pack",
    "defend",
    "saved",
    "free",
    "noHands",
    "noBlade",
    "long",
)
ARMS = inventory.STYLES


def wolf_pack(plan):
    slot = next(
        i
        for i, p in enumerate(plan.equipment)
        if p.name == "Warrior Sidekick" and not p.load
    )
    margins = list(plan.headroom)
    margins[slot] = 0
    changed = plan._replace(headroom=tuple(margins))
    owners = changed.owners()
    require(owners is not None and slot not in owners, "hands needed")
    return changed


def eligible(old, hurt, maximum, used):
    return not used and 0 < old <= hurt < old + maximum


@contextmanager
def close_quarters(area, eligible):
    """Only cancel proximity. The archer's separate cover exception stays local."""
    original, cover = area.unhindered, area.cover
    in_cover = False

    def near(g, p, weapon):
        return (not in_cover and eligible(g, p, weapon)) or original(g, p, weapon)

    def obstruction(g, a, b):
        nonlocal in_cover
        prior = in_cover
        in_cover = True
        try:
            return cover(g, a, b)
        finally:
            in_cover = prior

    with (
        patch.object(area, "unhindered", near),
        patch.object(area, "cover", obstruction),
    ):
        yield


@contextmanager
def act(slot, facts, out, *, area=AIR, arriving=None):
    species, role = facts["body"], facts["role"]
    wolf = species == "Wolf"
    gun = species == "Gunslinger"
    priest = species == "Priest Acolyte"
    pistol = role == "Pistolero"
    defender = role == "defender"
    far = facts["far"][0] if facts["far"] else ""
    wheel = far == "Revolver"
    play, die, attack, take, hit = (
        area.play,
        area.advantage,
        area.attack,
        area.weapon,
        area.on_hit,
    )
    reply, ready = area.opportunity, area.strike
    original = Casualty.harm
    inventory_before = KITS.provision
    log = None
    require(
        (area is AIR) == (arriving is None) and (arriving is None or gun),
        "unreviewed transfer",
    )
    cheater = None
    last = 0
    blade = False
    open_range = False

    def provision(team):
        plan = inventory_before(team)
        return wolf_pack(plan) if wolf else plan

    def start(g):
        nonlocal log, last, cheater, blade
        p = g.party[slot]
        origin = arriving[-1] if arriving else None
        log = Counter(start=facts["ammo"] if origin is None else origin["left"])
        out.append(log)
        last = 0
        cheater = p.life if gun and not (origin and origin["saved"]) else None
        blade = wolf or (
            not gun and not priest and p.card.far.name in ("Spear", "Javelin")
        )
        require(
            (p.awake or origin is not None)
            and p.ac >= facts["AC"]
            and p.speed == facts["speed"],
            "unverified creature",
        )
        if wolf:
            require(
                not p.card.far
                and not p.card.spells
                and not p.available
                and slot != g.owner_scroll,
                "speech or distant tool",
            )
        if gun:
            require(
                p.level("Gunslinger") == 13 and p.card.far.crit == 18, "wrong training"
            )
        if origin is not None:
            require(p.stock["ammo"] == origin["left"], "restocked in transit")
        else:
            require(p.ac == facts["AC"], "extra armor")
            p.stock["ammo"] = 1 if priest else facts["ammo"]
        chamber = (origin["loaded"] if origin is not None else 6) if wheel else 0
        log["loaded"] = chamber
        try:
            return play(g)
        finally:
            log["left"] = 0 if priest else p.stock["ammo"]
            require(
                log["start"] - log["left"] == log["fired"]
                and log["saved"] <= 1
                and (
                    not wheel
                    or 0 <= log["loaded"] <= 6
                    and log["loaded"]
                    == min(log["start"], chamber + 6 * log["reload"]) - log["fired"]
                ),
                "lost ammunition",
            )
            if wolf:
                require(
                    g.signal != slot
                    and slot != g.owner_scroll
                    and not any(v[2] == slot and v[3] != "reply" for v in g.messages),
                    "wolf speech",
                )

    def harm(life, damage, *, critical=False):
        if life is cheater and eligible(life.hp, damage, life.maximum, log["saved"]):
            life.hp = 1
            require(life.heal(13) and life.hp == 14, "unpaid recovery")
            log["saved"] += 1
            return
        return original(life, damage, critical=critical)

    def advantage(g, name, good=False, bad=False, faces=20):
        if gun and name == "init/" + str(slot):
            log["quick"] += 1
            good = True
        return die(g, name, good, bad, faces)

    def respond(g, p, q):
        if p.i == slot and not blade:
            log["noBlade"] += 1
            return
        return reply(g, p, q)

    def beyond(g, p, t):
        return p.i == slot and open_range and t == p.card.far

    def choose(g, p, key):
        if p.i == slot and gun and pistol and p.stock["ammo"]:
            candidates = g.order_targets(p)
            if (
                candidates
                and g.dist(p, candidates[0]) <= 5
                and (not wheel or log["loaded"] or p.bonus)
            ):
                g.weapon(p, candidates[0], p.card.far, key)
                return True
        return ready(g, p, key)

    def active(g, p, q, tool, key, *, reaction=False):
        nonlocal last, blade, open_range
        if p.i != slot:
            return take(g, p, q, tool, key, reaction=reaction)
        melee = tool.limit == 5
        require(not reaction or melee and blade, "absent weapon")
        distance = g.dist(p, q)
        if not g.sight(p, q, tool.limit):
            return False
        if melee:
            log["melee"] += 1
            blade = True
            z = take(g, p, q, tool, key, reaction=reaction)
            if p.card.spells or p.available:
                blade = False
            return z
        require(not wolf and not reaction and tool == p.card.far, "unavailable attack")
        if priest:
            require(tool.name == "Radiant Flame", "wrong action")
            log["free"] += 1
            return g.attack(
                p, q, key, tool.hit, 2, 6, 0, "radiant", melee=False, crit=20
            )
        if last == g.tick:
            if far in ("Musket", "Light Crossbow"):
                log["blocked"] += 1
                return False
            if wheel and distance > tool.reach:
                log["recoil"] += 1
                return False
        if not p.stock["ammo"]:
            return False
        if wheel and not log["loaded"]:
            if not p.bonus:
                log["blocked"] += 1
                return False
            p.bonus = False
            log["reload"] += 1
            log["loaded"] = min(6, p.stock["ammo"])
        prior = p.stock["ammo"]
        last = g.tick
        blade = False
        open_range = pistol and distance <= tool.reach
        log["long"] += int(distance > tool.reach)
        log["close"] += int(distance <= 5)
        try:
            result = take(g, p, q, tool, key, reaction=False)
        finally:
            open_range = False
        require(p.stock["ammo"] == prior - 1, "unpaid shot")
        log["fired"] += 1
        if wheel:
            log["loaded"] -= 1
        return result

    def effect(g, p, q, key, tool, double, dmg, rider):
        value = hit(g, p, q, key, tool, double, dmg, rider)
        if p.i == slot and tool:
            if tool.name == "Musket":
                bonus = g.total(key + "/overkill", 2 if double else 1, 8)
                log["overkill"] += bonus
                value += bonus
            if tool.name == "Mace":
                bonus = g.total(key + "/acolyte", 2 if double else 1, 4)
                log["radiant"] += bonus
                value += bonus
        return value

    def use(g, p, q, key, hit, n, size, flat, kind, **kw):
        hero = g.party[slot]
        if (
            defender
            and p.i in g.enemy
            and q.i != slot
            and isinstance(q.i, int)
            and hero.awake
            and hero.react
            and g.sight(hero, p, 5)
        ):
            hero.react = False
            log["defend"] += 1
            kw["weak"] = True
        tool = kw.get("tool")
        if p is hero and tool is not None:
            kind = (
                "slashing"
                if tool.name == "Longsword"
                else "bludgeoning"
                if tool.name == "Mace"
                else "piercing"
            )
            if wolf and any(
                h is not hero and h.awake and g.dist(h, q) <= 5 for h in g.party
            ):
                kw["edge"] = True
                log["pack"] += 1
        return attack(g, p, q, key, hit, n, size, flat, kind, **kw)

    def without(key, default=None):
        method = getattr(AIR, key)

        def check(g, p, *a, **kw):
            if p.i == slot:
                if log is not None:
                    log["noHands"] += 1
                return default
            return method(g, p, *a, **kw)

        return check

    communicate = AIR.contact

    def contact(g, p, q, *, gesture=False):
        if (p.i == slot or q.i == slot) and not gesture:
            return False
        return communicate(g, p, q, gesture=gesture)

    with ExitStack() as stack:
        for name, fn in (
            ("play", start),
            ("weapon", active),
            ("advantage", advantage),
            ("attack", use),
            ("on_hit", effect),
            ("opportunity", respond),
            ("strike", choose),
        ):
            stack.enter_context(patch.object(area, name, fn))
        if pistol:
            stack.enter_context(close_quarters(area, beyond))
        if gun:
            stack.enter_context(patch.object(Casualty, "harm", harm))
        if wolf:
            stack.enter_context(patch.object(KITS, "provision", provision))
            stack.enter_context(patch.object(AIR, "contact", contact))
            for method in (
                "ask",
                "option",
                "call",
                "tend",
                "aid_allies",
                "aid_allies_bonus",
                "dose",
                "restore",
                "aid_one",
            ):
                stack.enter_context(patch.object(AIR, method, without(method, False)))
        yield


def run_group(manifest, cfg, j):
    seed, order, _ = pilot.draws()[j]
    slot = order.index(0)
    result = []
    for ix, (k, cards) in enumerate(cfg["ordinary"][0]):
        h = pilot.choice(cards, seed, slot)
        for label in ARMS:
            facts = manifest[ix, h, label]
            if label == "contrast" and facts["body"] not in ("Gunslinger", "Wolf"):
                continue
            require(
                h == pilot.choice(cfg[label][0][ix][1], seed, slot), "moved probability"
            )
            log = []
            try:
                with act(slot, facts, log):
                    z = pilot.attempt((j, ix, h, False, "base"), cfg[label])
            except Exception as e:
                raise ValueError((seed, k, h, label, str(e))) from e
            require(len(log) == 2 and z[1:3] == [seed, slot], "changed borrower")
            result.append(
                [ix, h, label, [[v[k] for k in FIELDS] for v in log], z[3], z[4]]
            )
    return [seed, slot, result]


def signature():
    return {
        p.name: sha(p.read_bytes())
        for p in map(Path, (__file__, inventory.__file__, pilot.__file__))
    }


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "outside only",
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(signature()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=2600,
            )
            for i in range(n)
        ]
        failures = []
        for x in run_jobs(jobs, n):
            if x.exitcode or x.error or x.timed_out:
                failures.append(x.stderr.decode()[-986:])
        require(
            not failures and len(list(out.glob("*.json"))) == 572, str(failures[:1])
        )
    else:
        v, settings = inventory.config(src)
        info = {(i, h, a): d for i, h, k, a, m, d in v}
        for idx in range(int(sys.argv[4]), 572, n):
            (out / f"{idx}.json").write_bytes(
                encode([digest(v), run_group(info, settings, idx)])
            )
