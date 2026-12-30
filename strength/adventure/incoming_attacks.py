"""Inspect which attackers choose the monk. Declining Deflect Attacks is a separate replay."""

import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import visible_movement as chosen
else:
    import visible_movement as chosen
base = chosen.base
room = base.old
ARMS = ("standard", "approach", "front")
FIELDS = (
    "target",
    "friend",
    "hitSelf",
    "hitFriend",
    "deflect",
    "incoming",
    "others",
    "fallen",
    "friendsDown",
    "unhurt",
    "short",
    "danger",
    "gaze",
    "gazeOther",
)


def observe(cfg, j):
    settings, maps = cfg
    deck, opt, _, cost = settings
    case = base.pilot.draws()[j]
    party, slot, bags = base.pilot.assign(case, opt)
    i = next(ix for ix, (k, _) in enumerate(deck) if k[0] == chosen.NAME)
    key, hands = deck[i]
    h = base.pilot.choice(hands, case[0], slot)
    party[slot], _, bags[slot] = hands[h]
    pack = base.pilot.forge.kits.provision(tuple(bags))
    out = []
    attack = room.attack
    dice = room.roll
    save = room.save
    damage = room.damage
    route = chosen.prior.P.route
    paid = False

    def shot(g, p, q, code, *args, **kw):
        nonlocal paid
        if p.i not in g.enemy or q.i not in range(4):
            return attack(g, p, q, code, *args, **kw)
        hero = q.i == slot
        events["target" if hero else "friend"] += 1
        events["short"] += int(hero and g.dist(p, q) <= 5)
        health = q.hp
        paid = False
        suppress = hero and not enabled and q.react and q.awake
        if suppress:
            require(
                q.level("Monk") == 13 and "Shield" not in q.available and not q.parry,
                "another reaction",
            )
            q.react = False
        try:
            hit = attack(g, p, q, code, *args, **kw)
        finally:
            if suppress:
                q.react = True
        events["hitSelf" if hero else "hitFriend"] += int(bool(hit))
        if hero and paid:
            require(enabled and hit, "unsupported prevention")
            events["unhurt"] += int(health == q.hp)
        return hit

    def roll(g, name, n=20):
        nonlocal paid
        face = dice(g, name, n)
        if name.endswith("/deflect") and g.frame and g.frame[1].i == slot:
            require(enabled and not paid and n == 10, "duplicate reaction")
            events["deflect"] += 1
            paid = True
        return face

    def harm(g, p, amount, source, kind, **kw):
        before = p.hp
        result = damage(g, p, amount, source, kind, **kw)
        if p.i in range(4):
            events["incoming" if p.i == slot else "others"] += max(0, before - p.hp)
            events["fallen" if p.i == slot else "friendsDown"] += int(
                before > 0 and p.hp == 0
            )
            if p.i == slot and source == "snare":
                events["danger"] += 1
        return result

    def glance(g, p, stat, dc, name, **kw):
        if name.startswith("glare/"):
            events["gaze" if p.i == slot else "gazeOther"] += 1
        return save(g, p, stat, dc, name, **kw)

    def approach(g, p, q, reach, avoid=False):
        if (
            mode == "front"
            and p.i == slot
            and not q.card
            and reach == 5
            and g.elements(p)
            and g.sight(p, q)
            and g.owner == slot
        ):
            path = super(chosen.prior.P, g).route(p, q, 5, avoid)
            ready = bool(path and path[1] <= p.move and p.can_move)
            if (
                chosen.decision(
                    "front",
                    reachable=ready,
                    healthy=bool(2 * p.hp >= p.life.maximum),
                    danger=bool(ready and chosen.visible_danger(g, p, path[0])),
                    needs_help=True,
                )
                == "advances"
            ):
                return path
        if (
            mode == "approach"
            and p.i == slot
            and not q.card
            and reach == 5
            and g.elements(p)
        ):
            return super(chosen.prior.P, g).route(p, q, 5, avoid)
        return route(g, p, q, reach, avoid)

    for mode in ARMS:
        for enabled in (True, False):
            results = []
            for g in chosen.prior.FIELDS:
                events = Counter()
                with (
                    base.apply(chosen.NAME, slot, Counter()),
                    base.pilot.supply.charges(),
                    patch.object(chosen.prior.P, "route", approach),
                    patch.object(room, "attack", shot),
                    patch.object(room, "damage", harm),
                    patch.object(room, "roll", roll),
                    patch.object(room, "save", glance),
                ):
                    paths = base.site.engine.scenario(
                        case,
                        i,
                        key,
                        tuple(party),
                        slot,
                        cost,
                        maps,
                        g,
                        pack,
                        survey=True,
                    )
                results.append([[events[x] for x in FIELDS], paths])
            out.append([mode, enabled, results])
    return [case[0], slot, out]


def pins():
    return [sha(Path(__file__).read_bytes()), chosen.pins()]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(pins()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=2400,
            )
            for i in range(n)
        ]
        errors = []
        for t in run_jobs(jobs, n):
            if t.exitcode or t.timed_out or t.error:
                errors.append(t.stderr.decode()[-914:])
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        cfg = base.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(observe(cfg, j)))
