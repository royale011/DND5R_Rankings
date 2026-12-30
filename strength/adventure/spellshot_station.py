"""Same road policies, identical station choices for a given public position, actual remaining resources."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import stages_report as day
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import spellshot_patrol as early
else:
    import spellshot_patrol as early

play = day.play
game = early.game
pilot = game.pilot
SITE = play.FIRST.Delivery


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        early.signature(),
        day.metadata()["programs"],
    ]


def continue_day(j, rows, info, cfg):
    seed = pilot.draws()[j][0]
    cases = []
    for ix, h, arm, mode, before, history, first in rows:
        if arm != "ordinary":
            continue
        deck, opt, panels, cost = cfg[arm]
        name, hands = deck[ix]
        crew, slot, bags = pilot.assign(pilot.draws()[j], opt)
        require(
            name[0] == early.NAME and pilot.choice(hands, seed, slot) == h,
            "different opening",
        )
        crew[slot], _, bags[slot] = hands[h]
        supplies = pilot.forge.kits.provision(tuple(bags))
        earlier = play.play.field
        groups = []
        for (g, _init, _hash, prior, _frame, _count), uses, ledger in zip(
            first, before, history, strict=True
        ):
            args = (
                tuple(crew),
                slot,
                seed,
                g,
                name,
                cost,
                panels[g],
                supplies,
                "respond",
            )
            carried = []
            firstlog = []
            fort = []
            arrived = []
            original = SITE.attach

            def road(
                *a,
                member=slot,
                gear=info[ix, h, arm],
                prev=earlier,
                record=carried,
                track=firstlog,
                policy=mode,
                **kw,
            ):
                with (
                    game.act(member, gear, record),
                    early.routine(member, policy, track),
                ):
                    return prev(*a, **kw)

            def attach(
                room,
                last,
                *a,
                slot=slot,
                arrived=arrived,
                uses=uses,
                original=original,
                **kw,
            ):
                original(room, last, *a, **kw)
                entry = room.party[slot]
                require(
                    last.party[slot].stock["ammo"]
                    == entry.stock["ammo"]
                    == uses[game.FIELDS.index("left")],
                    "replaced supply",
                )
                arrived.append(
                    [
                        room.committed.elapsed,
                        entry.hp,
                        int(entry.active),
                        list(entry.slots),
                        list(entry.used),
                    ]
                )

            try:
                with (
                    patch.object(play.play, "field", road),
                    pilot.supply.charges(),
                    patch.object(SITE, "attach", attach),
                    game.act(slot, info[ix, h, arm], fort, area=SITE, arriving=carried),
                ):
                    z = play.trial(args, "prior")
                require(
                    z[0] == prior
                    and carried
                    and len(carried) == len(firstlog)
                    and all([r[k] for k in game.FIELDS] == uses for r in carried)
                    and all([v[k] for k in early.FIELDS] == ledger for v in firstlog),
                    "unmatched receipt",
                )
                require(
                    len(arrived) == len(fort)
                    and all(v == arrived[0] for v in arrived)
                    and all(v == fort[0] for v in fort),
                    "re-entry changed",
                )
                groups.append(
                    [
                        g,
                        arrived[0] if arrived else [],
                        [fort[0][k] for k in game.FIELDS] if fort else [],
                        z,
                    ]
                )
            except Exception as exc:
                raise ValueError((seed, g, mode, str(exc))) from exc
        cases.append([mode, groups])
    return [seed, cases]


if __name__ == "__main__":
    src, raw, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    if len(sys.argv) == 5:
        out.mkdir()
        sig = stamp()
        require(
            json.loads((raw / "inputs.txt").read_bytes()) == sig[1],
            "changed controller",
        )
        (out / "inputs.txt").write_bytes(encode(sig))
        jobs = [
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    __file__,
                    str(src),
                    str(raw),
                    str(out),
                    str(n),
                    str(i),
                ],
                timeout=3000,
            )
            for i in range(n)
        ]
        errors = []
        for z in run_jobs(jobs, n):
            if z.exitcode or z.timed_out or z.error:
                errors.append(z.stderr.decode()[-1100:])
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        v, settings = game.inventory.config(src)
        pin = digest(v)
        info = {(i, h, a): d for i, h, k, a, m, d in v}
        for j in range(int(sys.argv[5]), 572, n):
            prior, (seed, who, rows) = json.loads((raw / f"{j}.json").read_bytes())
            require(
                prior == pin
                and seed == pilot.draws()[j][0]
                and who == pilot.draws()[j][1].index(0),
                "different scene",
            )
            (out / f"{j}.json").write_bytes(
                encode(continue_day(j, rows, info, settings))
            )
