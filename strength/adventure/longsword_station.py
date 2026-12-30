"""Pay the same load and run all actual follow-ups under the same Sap choice."""

import json
import sys
from pathlib import Path

from strength.adventure import ability_station as repeated
from strength.adventure import longsword_control as sword
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs


def stamp():
    return [sha(Path(__file__).read_bytes()), sword.stamp(), repeated.stamp()]


def play(cfg, case, prior):
    seed, seat, mass, lines = prior
    require(seed == case[0], "wrong opening")
    _, _, boards, cost = cfg[0]
    jobs = sword.material(cfg, case)
    rows = []
    for grid, items in lines:
        require(items[1] == items[2], "disabled arm mismatch")
        for arm, (z, _, _) in zip(sword.ARMS, items, strict=True):
            # The duplicate disabled arm matches the paid Fighter exactly. Do not give it a vote.
            if (
                arm == "control"
                or not repeated.trial.day.assess(z[0], z[1], seat)["arrived"]
            ):
                continue
            crew, slot, key, _, mix = jobs[arm]
            require(slot == seat and list(sword.pilot.pack_info(mix)) == mass, "gear")
            args = crew, slot, seed, grid, key, cost, boards[grid], mix, "respond"
            # The generic replay's reserve switch suppresses its own patches.
            # The crew, key, weapon assignment and active mastery remain those of this arm.
            with sword.use(slot, arm == "mastery"):
                result = repeated.repeat(args, "reserve", "off", z, {})
            rows.append([grid, arm, result])
    return [seed, seat, rows]


if __name__ == "__main__":
    src, folder, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    require(
        1 <= n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (folder / "inputs.txt").read_bytes() == encode(sword.stamp()),
        "external scratch and paid arm",
    )
    if len(sys.argv) == 5:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    __file__,
                    str(src),
                    str(folder),
                    str(out),
                    str(n),
                    str(i),
                ],
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1500:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = sword.trial.bridge.setup(src)
        for j, case in enumerate(sword.pilot.draws()):
            if j % n == int(sys.argv[5]):
                data = json.loads((folder / f"{j}.json").read_bytes())
                (out / f"{j}.json").write_bytes(encode(play(cfg, case, data)))
