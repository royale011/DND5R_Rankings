"""Paired checks on movement, prevention and optional use. Reuse the same actual opposition."""

import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import restored_actions as base
else:
    import restored_actions as base

P = base.abilities.Powers
ORDERS = {
    "Long Death": ("standard", "off", "reserve3", "reserve6"),
    "Elements": ("standard", "approach"),
    "Soulknife": ("standard", "unassisted"),
    "Inquisitive": ("standard", "study"),
}
COLUMNS = (
    "near",
    "reach",
    "hit",
    "paid",
    "absorbed",
    "one",
    "declared",
    "boosted",
    "spent",
    "strike",
    "alt",
    "massive",
    "insight",
    "success",
    "extra",
)
FIELDS = base.site.road.GRIDS


def pins():
    return [sha(Path(__file__).read_bytes()), base.signature()]


@contextmanager
def test(hero, identity, option, log):
    original = P.route
    offense = P.offensive_turn
    damage = P.damage
    strike = P.attack
    read = P.read_foe
    contest = P.contest
    seen = P.resolved
    powers = base.forms.Member.debit

    def path(g, p, q, reach, avoid=False):
        if (
            p.i == hero
            and option == "approach"
            and g.elements(p)
            and not q.card
            and reach == 5
        ):
            log["alt"] += 1
            return super(P, g).route(p, q, reach, avoid)
        return original(g, p, q, reach, avoid)

    def order(g, p):
        n = (
            min(p.stock["focus"], {"reserve3": 3, "reserve6": 6}.get(option, 0))
            if p.i == hero
            else 0
        )
        p.stock["focus"] -= n
        try:
            return offense(g, p)
        finally:
            p.stock["focus"] += n

    def paid(p, what, n=1):
        if p.i == hero and what == "focus":
            log["paid"] += n
        return powers(p, what, n)

    def absorb(g, p, amount, source, kind, **kw):
        if p.i != hero or p.form != "Long Death":
            return damage(g, p, amount, source, kind, **kw)
        if option == "off":
            return super(P, g).damage(p, amount, source, kind, **kw)
        budget = p.stock["focus"]
        old = p.hp
        guard = p.temp
        result = damage(g, p, amount, source, kind, **kw)
        if budget != p.stock["focus"]:
            require(
                budget == 1 + p.stock["focus"]
                and old > 0
                and amount >= old + guard
                and p.hp == 1
                and not p.life.dead,
                "invalid death prevention",
            )
            log.update(
                absorbed=1,
                one=int(old == 1),
                massive=int(amount - guard - old >= p.life.maximum),
            )
        return result

    def measure(g, p, q, key, *args, **kwargs):
        if p.i == hero:
            tool = kwargs.get("tool")
            if tool and tool.name == "Unarmed" and g.elements(p):
                d = g.dist(p, q)
                require(d <= 15, "extended reach")
                log.update(reach=int(d > 5), near=int(d <= 5))
            if tool and tool.name == "Psychic Blade":
                log["strike"] += 1
        before = q.hp
        value = strike(g, p, q, key, *args, **kwargs)
        if p.i == hero and q.hp < before:
            log["hit"] += 1
        return value

    def improve(g, p, q, key, tool, face, crit, score, hit):
        if (
            p.i == hero
            and p.form == "Soulknife"
            and tool
            and tool.name == "Psychic Blade"
            and not hit
            and face != 1
            and p.stock["soul"]
        ):
            log["declared"] += 1
            if option == "unassisted":
                return super(P, g).contest(p, q, key, tool, face, crit, score, hit)
        return contest(g, p, q, key, tool, face, crit, score, hit)

    def finish(g, p, q, key, tool, face, hit):
        before = p.stock.get("soul", 0)
        tried = bool(p.i == hero and tool and tool.name == "Psychic Blade" and p.homing)
        result = seen(g, p, q, key, tool, face, hit)
        if tried:
            require(before - p.stock["soul"] == int(hit), "paid missed homing")
            log.update(boosted=1, spent=int(hit))
        return result

    def study(g, p, q):
        if p.i != hero or option != "study":
            return read(g, p, q)
        if p.pattern and p.pattern[0] == q.i and p.pattern[1] > g.tick:
            return
        if not (p.bonus and q.awake and g.sight(p, q)) or any(
            h.i != p.i and h.awake and g.dist(h, q) <= 5 for h in g.party
        ):
            return
        p.bonus = False
        skill = p.aid.hand.entry.seat.actor["Insight"]
        value = max(skill.floor, g.roll("insight")) + skill.modifier
        passed = value > g.roll("deceive/" + q.i) + base.local_deception(q.i)
        if passed:
            p.pattern = q.i, g.tick + 10
        log.update(insight=1, success=int(passed))

    def event(g, p, name, target=None, value=1):
        if p.i == hero and name == "newSneak":
            log["extra"] += 1
        return normal(g, p, name, target, value)

    from strength.adventure.roles_defence import Defence

    normal = Defence.event
    with (
        base.apply(identity, hero, Counter()),
        patch.object(P, "route", path),
        patch.object(P, "offensive_turn", order),
        patch.object(base.forms.Member, "debit", paid),
        patch.object(P, "damage", absorb),
        patch.object(P, "attack", measure),
        patch.object(P, "contest", improve),
        patch.object(P, "resolved", finish),
        patch.object(P, "read_foe", study),
        patch.object(Defence, "event", event),
    ):
        yield


def observations(cfg, j):
    settings, maps = cfg
    deck, opt, _panels, cost = settings
    case = base.pilot.draws()[j]
    team, slot, bags = base.pilot.assign(case, opt)
    result = []
    for ix, (key, hands) in enumerate(deck):
        kind = base.abilities.PACKAGES.get(key[0])
        if kind not in ORDERS:
            continue
        pick = base.pilot.choice(hands, case[0], slot)
        team[slot], _, bags[slot] = hands[pick]
        pack = base.pilot.forge.kits.provision(tuple(bags))
        for option in ORDERS[kind]:
            log = Counter()
            try:
                with test(slot, key[0], option, log):
                    road = base.pilot.attempt((j, ix, pick, False, "base"), settings)
                    rows = [[[log[k] for k in COLUMNS], road[4]]]
                    for g in FIELDS:
                        log.clear()
                        with base.pilot.supply.charges():
                            steps = base.site.engine.scenario(
                                case,
                                ix,
                                key,
                                tuple(team),
                                slot,
                                cost,
                                maps,
                                g,
                                pack,
                                survey=True,
                            )
                        rows.append([[log[k] for k in COLUMNS], steps])
            except Exception as e:
                raise ValueError((case[0], key[0], option, str(e))) from e
            result.append([ix, pick, option, rows])
    return [case[0], slot, result]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(pins()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=3100,
            )
            for i in range(n)
        ]
        errors = []
        for x in run_jobs(jobs, n):
            if x.exitcode or x.error or x.timed_out:
                errors.append(x.stderr.decode()[-1150:])
                if len(errors) == 1:
                    print(errors[0], flush=True)
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        setup = base.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(observations(setup, j)))
