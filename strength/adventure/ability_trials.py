"""Paired contribution probes on the inherited parties. Raw worker outputs stay outside the checkout."""

import sys
from contextlib import nullcontext
from pathlib import Path

from strength.adventure import restored_actions as bridge
from strength.adventure import shared_actions_report as paired
from strength.adventure import stages_report as day
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import ability_window as rules
else:
    import ability_window as rules

pilot = bridge.pilot
GRIDS = bridge.site.road.GRIDS
SITES = ("trail", "station", "den", "overhang", "mouth", "exit-same", "exit-fast")


def stamp():
    modules = (
        Path(__file__),
        Path(rules.__file__),
        Path(bridge.__file__),
        Path(day.play.__file__),
        Path(bridge.site.engine.__file__),
    )
    return {
        "inputs": {p.name: sha(p.read_bytes()) for p in modules},
        "templates": rules.CARDS,
        "grids": GRIDS,
        "sites": SITES,
    }


def assignments(deck):
    keys = {z[0]: i for i, (z, _) in enumerate(deck)}
    require(
        len(pilot.draws()) == 572 and tuple(GRIDS) == ("square", "alternating"),
        "changed cohort",
    )
    for tag, (name, _, arms) in rules.CARDS.items():
        i = keys[name]
        key, hands = deck[i]
        for card, _, _ in hands:
            rules.verify_card(tag, key[0], card)
        yield tag, i, ("off", *arms)
    yield "reserve", keys["Ref"], ("off",)


def run(cfg, case, slot, crew, key, idx, grid, shipment, tag, arm):
    (_, _, boards, cost), maps = cfg
    args = crew, slot, case[0], grid, key, cost, boards[grid], shipment, "respond"
    scope = rules.measure(tag, slot, arm) if tag != "reserve" else nullcontext({})
    with scope as trace:
        with pilot.supply.charges():
            z = day.play.trial(args, "prior")
        t = day.assess(z[0], z[1], slot)
        require(bool(z[3]) == bool(t["finish"]), "unobserved final handoff")
        with pilot.supply.charges():
            paths = bridge.site.engine.scenario(
                case, idx, key, crew, slot, cost, maps, grid, shipment, survey=True
            )
        paired.validate_modes(paths)
        book = rules.consolidate(trace)
        if tag != "reserve":
            require({"trail", "den"} <= book.keys() <= set(SITES), "missing contact")
            require(not t["arrived"] or "station" in book, "no battle on arrival")
        return [z, paths, book]


def play(cfg, j):
    deck, opt, _, _ = cfg[0]
    case = pilot.draws()[j]
    team, slot, bags = pilot.assign(case, opt)
    output = []
    for tag, idx, arms in assignments(deck):
        key, hands = deck[idx]
        h = pilot.choice(hands, case[0], slot)
        team[slot], _, bags[slot] = hands[h]
        shipment = pilot.forge.kits.provision(tuple(bags))
        rows = []
        for grid in GRIDS:
            for arm in arms:
                try:
                    res = run(
                        cfg, case, slot, tuple(team), key, idx, grid, shipment, tag, arm
                    )
                except Exception as e:
                    raise ValueError((j, case[0], tag, grid, arm)) from e
                rows.append([grid, arm, *res])
        output.append([tag, idx, h, pilot.pack_info(shipment), rows])
    return [case[0], slot, output]


def collect(src, out, n, i):
    cfg = bridge.setup(src)
    for j in range(i, len(pilot.draws()), n):
        (out / f"{j}.json").write_bytes(encode(play(cfg, j)))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "external scratch",
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1600:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        collect(src, out, n, int(sys.argv[4]))
