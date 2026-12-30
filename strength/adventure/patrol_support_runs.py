"""Live check of independent turns on an ongoing rescue. Keep joint openings identical."""

import json
import lzma
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import interrupted_patrol as earlier
    from . import mount_passage as moves
else:
    import interrupted_patrol as earlier
    import mount_passage as moves

ARMS = ("cross", "stay")
AIR = moves.AIR
base = earlier.prior.base


def probe(args, owner, mode):
    begin = AIR.play
    logs = []
    health = []

    def play(g):
        stop = begin(g)
        if stop == "incapacitated":
            snap = earlier.point(g)
            if g.steed[0]:
                reason = "interference"
            elif g.party[owner].life.dead or g.steed_gone:
                reason = "vanished"
            elif g.steed[2]:
                reason = "spent"
            elif moves.offer(g, owner, mode == "cross"):
                reason = "due"
            else:
                reason = "movement"
            health.append([snap, reason])
            if reason == "due":
                stop = earlier.resume(g)
            if stop == "incapacitated":
                health.append(earlier.point(g))
        return stop

    with patch.object(AIR, "play", play), moves.support(owner, mode == "cross", logs):
        record = earlier.trace.intercept(args)
    require(len(logs) == 1, "deployment")
    return [mode, logs[0], health, record[0][:11], record[1:]]


def relevant():
    with lzma.open(earlier.prior.PUBLIC / earlier.prior.TAPE) as file:
        for j, case in enumerate(earlier.trace.replay.model.fresh()):
            seed, rows = json.loads(next(file))
            require(seed == case[0], "mispaired opening")
            selected = {}
            for ix, h, g, who, variants in rows:
                choice = (ix, h, g)
                # Existing ally gets the one staging position when both have a steed.
                if choice not in selected or who != case[1].index(0):
                    selected[choice] = (who, variants[0][2:])
            yield j, case, selected


def worker(src, folder, n, i):
    data = earlier.trace.replay.led
    setup, _, cfg = data.prepare(src)
    deck = data.bundles(setup)
    jobs, opt, panels, cost = cfg
    for j, case, requests in relevant():
        if j % n != i:
            continue
        seed = case[0]
        path = folder / f"{seed}.json"
        if path.is_file():
            check, rows = json.loads(path.read_bytes())
            require(
                check == seed
                and [(tuple(t[:3]), t[3]) for t in rows]
                == [(k, v[0]) for k, v in requests.items()],
                "incomplete restart",
            )
            continue
        team, slot = earlier.trace.replay.base.groups.crew(case, opt)
        assigned = list(data.assigned(case, deck))
        records = []
        for (ix, h, g), (who, control) in requests.items():
            key, k, pack = assigned[ix]
            team[slot] = jobs[key][h][0]
            require(
                h == k and earlier.selected(team, slot) == who, "different operator"
            )
            args = (tuple(team), slot, seed, g, key, cost, panels[g], pack, "respond")
            cases = []
            for mode in ARMS:
                try:
                    x = probe(args, who, mode)
                    if not x[1][2] and digest(x[3:]) != digest(control):
                        raise ValueError("change without charge")
                    cases.append(x)
                except Exception as exc:
                    raise ValueError((seed, ix, g, mode, str(exc))) from exc
            records.append([ix, h, g, who, cases])
        temp = path.with_suffix(".partial")
        temp.write_bytes(encode([seed, records]))
        temp.replace(path)


def signature():
    return {
        p.name: sha(p.read_bytes())
        for p in map(
            Path, (__file__, moves.__file__, earlier.__file__, earlier.steed.__file__)
        )
    }


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir(exist_ok=True)
    pin = out / "inputs.json"
    token = encode(
        [
            signature(),
            earlier.steed.rules(),
            sha((earlier.prior.PUBLIC / "evidence.json").read_bytes()),
        ]
    )
    if not pin.exists():
        require(not list(out.glob("*.json")), "missing revision")
        pin.write_bytes(token)
    require(pin.read_bytes() == token, "changed program")
    tasks = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2800,
        )
        for i in range(n)
    ]
    errors = []
    for x in run_jobs(tasks, n):
        if x.exitcode or x.timed_out or x.error:
            errors.append([x.key, x.stderr.decode()[-740:]])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 573, "missing opening")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
