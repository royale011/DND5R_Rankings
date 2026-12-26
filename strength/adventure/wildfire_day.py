"""Trace the paid road intervention into the fort. Keep the remaining lifetime on a single clock."""

import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import relay_march as march
from strength.adventure import stages_patrol as day
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import wildfire_bond as fire
else:
    import wildfire_bond as fire

STATION = day.FIRST.Delivery
CASES = ("base", "plain", "cauterize", "road", "across")
EVIDENCE = (
    "road",
    "arrival",
    "available",
    "medical",
    "medicalExtra",
    "fort",
    "fortExtra",
    "area",
    "fireExtra",
    "flat",
    "last",
    "longest",
    "over",
)
PAIR = {
    "base": "plain",
    "plain": "plain",
    "cauterize": "cauterize",
    "road": "both",
    "across": "both",
}


@contextmanager
def transfer(slot, arm, logs):
    begin = day.AIR.play
    resume = day.relay_station.assemble
    arrive = STATION.attach
    attack = STATION.cast
    roll = STATION.total
    heal = STATION.heal
    strength = fire.staging(PAIR[arm])["duration"]
    current = None

    def start(g):
        nonlocal current
        current = Counter()
        logs.append(current)
        return begin(g)

    def eligible(when, alive):
        require(when > 0, "unpaid time")
        return arm == "across" and alive and when <= strength

    def service(g, departure, seed, policy):
        require(g.fires["duration"] == strength, "different light")
        current["road"] = g.tick
        usable = not (g.fires["summonEnd"] or g.party[slot].life.dead)
        before = g.tick + departure.rounds
        regular = march.Rest.ordinary

        def ordinary(s):
            dice = s.rng.dice

            def take(name, n, sides):
                raw = dice(name, n, sides)
                parts = name.split("/")
                if (
                    len(parts) == 4
                    and parts[0] == "after"
                    and parts[1] in ("Cure Wounds", "Healing Word")
                    and parts[3] == str(slot)
                ):
                    h = next(p for p in s.crew if p.i == slot)
                    t = before + s.rounds + 1
                    require(h.awake and h.used[-1][0] == parts[1], "unpaid recovery")
                    if eligible(t, usable):
                        extra = s.rng.number(name + "/enhanced-bond", 8)
                        current.update(medical=1, medicalExtra=extra)
                        current["last"] = max(t, current["last"])
                        return raw + extra
                return raw

            with patch.object(s.rng, "dice", take):
                return regular(s)

        with patch.object(march.Rest, "ordinary", ordinary):
            return resume(g, departure, seed, policy)

    def attach(g, source, *args, **kwargs):
        arrive(g, source, *args, **kwargs)
        current["arrival"] = g.committed.elapsed
        require(current["arrival"] >= source.tick, "time reversal")
        g.bond_live = not (source.fires["summonEnd"] or source.party[slot].life.dead)
        g.bond_area = None
        current["available"] = int(
            g.party[slot].active and eligible(current["arrival"] + 1, g.bond_live)
        )

    def allowed(g, p):
        when = g.committed.elapsed + max(1, g.tick - g.start)
        require(when >= current["arrival"], "early spell")
        current["longest"] = max(when, current["longest"])
        if p.life.dead:
            g.bond_live = False
        ok = eligible(when, g.bond_live) and p.awake
        if ok:
            current["last"] = max(when, current["last"])
        if arm == "across" and when > strength:
            current["over"] += 1
        return ok

    def casting(g, p, name, *args, **kw):
        paid = attack(g, p, name, *args, **kw)
        if paid > 0 and p.i == slot and name == "Fireball":
            g.bond_area = (g.tick, g.owner, p)
        return paid

    def total(g, event, n, faces):
        value = roll(g, event, n, faces)
        if event == "area" and getattr(g, "bond_area", None):
            tick, owner, p = g.bond_area
            require(g.tick == tick and g.owner == owner == slot, "wrong area spell")
            g.bond_area = None
            if allowed(g, p):
                bonus = g.roll("field-bond/fire", 8)
                current.update(area=1, fireExtra=bonus)
                return value + bonus
        return value

    def aid(g, p, q, amount, name):
        if p.i == slot and name in ("word", "touch", "mass", "heal"):
            if name == "heal":
                current["flat"] += 1
            else:
                require(name != "mass", "shared roll")
                if allowed(g, p):
                    bonus = g.roll("field-bond/" + name, 8)
                    current.update(fort=1, fortExtra=bonus)
                    amount += bonus
        return heal(g, p, q, amount, name)

    with (
        patch.object(day.AIR, "play", start),
        patch.object(day.relay_station, "assemble", service),
        patch.object(STATION, "attach", attach),
        patch.object(STATION, "total", total),
        patch.object(STATION, "cast", casting),
        patch.object(STATION, "heal", aid),
    ):
        yield


@contextmanager
def use(slot, arm, logs):
    if arm != "base":
        with fire.activate(slot, PAIR[arm], logs):
            yield
        return
    base = day.AIR.play

    def begin(g):
        require(
            g.party[slot].level("Druid") == 13
            and g.party[slot].card.school != "Wildfire",
            "wrong parent",
        )
        g.fires = fire.staging("plain")
        logs.append(g.fires)
        return base(g)

    with patch.object(day.AIR, "play", begin):
        yield


def opening(j, ix, cfg):
    deck, opt, panels, cost = cfg
    base = next(i for i, (k, _) in enumerate(deck) if k[0] == "Druid")
    case = fire.prior.probe.draws()[j]
    crew, slot, packs = fire.prior.probe.assign(case, opt)
    cases = []
    for arm in CASES:
        i = base if arm == "base" else ix
        key, hands = deck[i]
        require(len(hands) == 4, "different choices")
        for h, (p, _m, bag) in enumerate(hands):
            crew[slot] = p
            packs[slot] = bag
            supply = fire.prior.probe.forge.kits.provision(tuple(packs))
            for grid in day.MODES:
                counts = []
                measured = []
                params = (
                    tuple(crew),
                    slot,
                    case[0],
                    grid,
                    key,
                    cost,
                    panels[grid],
                    supply,
                    "respond",
                )
                with (
                    use(slot, arm, counts),
                    transfer(slot, arm, measured),
                ):
                    value = day.trial(params, "prior")
                require(
                    len(counts) == len(measured) > 0
                    and all(m == counts[0] for m in counts),
                    "different arrival",
                )
                initial = measured[0]
                keep = ("arrival", "available", "medical", "medicalExtra")
                require(
                    all(
                        [a[k] for k in keep] == [initial[k] for k in keep]
                        for a in measured
                    ),
                    "different care",
                )
                cases.append(
                    [
                        arm,
                        h,
                        grid,
                        [counts[0][k] for k in fire.COLUMNS],
                        [initial[k] for k in EVIDENCE],
                        value,
                    ]
                )
    return [case[0], slot, cases]


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=4200,
        )
        for i in range(n)
    ]
    errors = []
    for t in run_jobs(jobs, n):
        if t.exitcode or t.error or t.timed_out:
            errors.append((t.key, t.stderr.decode()[-562:]))
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        stamp, cfg, ix = fire.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode([stamp, ix, opening(j, ix, cfg)]))
