"""Rebuild terminal identities from continuous play. Do not change any earlier attack or objective."""

import sys
from contextlib import nullcontext
from pathlib import Path

from strength.adventure import ability_trials as core
from strength.adventure import assignment_entry, exit_masks, same_origin
from strength.adventure import longsword_control as blade
from strength.adventure import spear_pair as spear
from strength.adventure import style_trials as styles
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

pilot = core.pilot
SCOPES = ("cards", "blades", "spears", "rotations", "archers")


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(exit_masks.__file__).read_bytes()),
        core.stamp(),
        same_origin.stamp(),
        SCOPES,
    ]


def groups(cfg, case, first):
    if first:
        deck, opt, _, _ = cfg[0]
        team, slot, bags = pilot.assign(case, opt)
        for tag, idx, arms in core.assignments(deck):
            key, hands = deck[idx]
            h = pilot.choice(hands, case[0], slot)
            team[slot], _, bags[slot] = hands[h]
            mix = pilot.forge.kits.provision(tuple(bags))
            for arm in arms:
                yield "cards", tag, arm, (tuple(team), slot, key, idx, mix)
        jobs = blade.material(cfg, case)
        for arm in blade.ARMS:
            yield "blades", arm, "", jobs[arm]
        for arm, job in zip(
            ("parent", "disabled", "enabled"), spear.jobs(cfg, case), strict=True
        ):
            yield "spears", arm, "", job
    else:
        for series, build in (
            ("rotations", styles.positions),
            ("archers", same_origin.archers),
        ):
            for style, tag, i, key, team, slot, plan in build(cfg, case):
                yield series, style, tag, (team, slot, key, i, plan)


def apply(dataset, who, arm, slot):
    if who == "reserve":
        return nullcontext()
    if dataset == "cards":
        return core.rules.measure(who, slot, arm)
    if dataset == "blades":
        return blade.use(slot, who == "mastery")
    if dataset == "spears":
        return spear.play(slot, who == "enabled")
    return styles.try_role(who, slot, arm)


def replay(cfg, j, case, first):
    out = []
    for title, who, arm, (team, slot, key, i, plan) in groups(cfg, case, first):
        for g in core.GRIDS:
            try:
                with (
                    exit_masks.collect() as masks,
                    apply(title, who, arm, slot),
                    pilot.supply.charges(),
                ):
                    result = core.bridge.site.engine.scenario(
                        case,
                        i,
                        key,
                        team,
                        slot,
                        cfg[0][3],
                        cfg[1],
                        g,
                        plan,
                        survey=True,
                    )
                require(
                    [r[0] for r in masks] == list(core.paired.STYLES),
                    "different assignments",
                )
                cells = [r[1] for r in masks]
                for state, x in zip(
                    cells, assignment_entry.outcomes(result), strict=True
                ):
                    exit_masks.verify(state, slot, x)
            except Exception as e:
                raise ValueError((j, title, who, arm, g)) from e
            out.append([title, who, arm, g, result, cells])
    return [case[0], case[1].index(0), out]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "external directory",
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
            x.stderr.decode()[-1482:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = core.bridge.setup(src)
        for j, (prior, other) in enumerate(
            zip(pilot.draws(), styles.cases(), strict=True)
        ):
            if j % n == int(sys.argv[4]):
                result = [replay(cfg, j, prior, True), replay(cfg, j, other, False)]
                (out / f"{j}.json").write_bytes(encode(result))
