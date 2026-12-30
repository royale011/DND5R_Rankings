"""Carry the actual rescue, initiative and payments through the signed fort scenario."""

import json
import lzma
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import stages_report as day
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import patrol_episode_report as report
else:
    import patrol_episode_report as report

study = report.study
moves = study.moves
play = day.play
early = study.earlier


def signature(history):
    pin = json.loads((history / "evidence.json").read_bytes())
    require(
        all(pin[k] == v for k, v in report.meta(history).items()), "different patrol"
    )
    require(
        day.metadata()["programs"]
        == json.loads((day.OUTPUT / "evidence.json").read_bytes())["programs"],
        "different fort",
    )
    return [
        sha(Path(__file__).read_bytes()),
        sha((history / "evidence.json").read_bytes()),
        sha((day.OUTPUT / "evidence.json").read_bytes()),
    ]


def requests(rows):
    for ix, hand, mode, holder, choices in rows:
        for key, values in zip(study.ARMS, choices, strict=True):
            label, activity, snapshots, state, _trace = values
            require(label == key, "unknown condition")
            # No charge, no impact under the rear-guard assumption. A conflict
            # anywhere on the road already invalidates this trajectory.
            if activity[2] and not activity[0]:
                due = bool(snapshots and snapshots[0][1] == "due")
                yield [ix, hand, mode, holder, key, due], activity, state


def reach(args, holder, arm, due, activity, state):
    observed = []
    resumed = []
    base = moves.AIR.play

    def fight(g):
        stop = base(g)
        if (
            stop == "incapacitated"
            and not g.steed[0]
            and not g.party[holder].life.dead
            and not g.steed_gone
            and not g.steed[2]
            and moves.offer(g, holder, arm == "cross")
        ):
            resumed.append(g.tick)
            return early.resume(g)
        return stop

    # The horse serves only on the approach. It is left behind after the
    # rescue phase. No extra touch, movement, rider, AC or attack at the fort.
    with (
        patch.object(moves.AIR, "play", fight),
        moves.support(holder, arm == "cross", observed),
    ):
        end = play.trial(args, "prior")
    require(
        observed
        and all(encode(x) == encode(activity) for x in observed)
        and len(resumed) == int(due) * len(observed)
        and encode(end[0]) == encode(state),
        "unmatched initial position or charge",
    )
    return end


def cases(history):
    with lzma.open(history / report.TAPE) as source:
        for j, game in enumerate(play.play.model.fresh()):
            tag, _previous, traces = json.loads(next(source))
            require(tag == game[0], "unrelated battle")
            yield j, game, traces
        require(not source.read(1), "unused history")


def worker(src, history, out, n, i):
    data = play.play.led
    setup, _, cfg = data.prepare(src)
    deck = data.bundles(setup)
    jobs, opt, panels, cost = cfg
    for j, game, entries in cases(history):
        if j % n != i:
            continue
        seed = game[0]
        file = out / f"{seed}.json"
        if file.exists():
            tag, rows = json.loads(file.read_bytes())
            require(
                tag == seed
                and [row[0] for row in rows]
                == [choice for choice, *_ in requests(entries)],
                "incomplete restart",
            )
            continue
        team, slot = play.play.base.groups.crew(game, opt)
        poses = list(data.assigned(game, deck))
        rows = []
        for item, activity, state in requests(entries):
            ix, h, mode, who, arm, due = item
            key, hand, plan = poses[ix]
            team[slot] = jobs[key][h][0]
            require(hand == h and early.selected(team, slot) == who, "different hero")
            args = (
                tuple(team),
                slot,
                seed,
                mode,
                key,
                cost,
                panels[mode],
                plan,
                "respond",
            )
            try:
                result = reach(args, who, arm, due, activity, state)
                rows.append([item, digest(activity), result])
            except Exception as exc:
                raise ValueError((seed, item, str(exc))) from exc
        temp = file.with_suffix(".partial")
        temp.write_bytes(encode([seed, rows]))
        temp.replace(file)


def run(src, history, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir(exist_ok=True)
    marker = out / "inputs.txt"
    token = encode(signature(history))
    if not marker.exists():
        require(not list(out.glob("*.json")), "no input stamp")
        marker.write_bytes(token)
    require(marker.read_bytes() == token, "new source")
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(history),
                str(out),
                str(n),
                str(i),
            ],
            timeout=4000,
        )
        for i in range(n)
    ]
    errors = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.timed_out or x.error:
            errors.append([x.key, x.stderr.decode()[-1040:]])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "lost history")


if __name__ == "__main__":
    src, history, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    if len(sys.argv) == 5:
        run(src, history, out, n)
    else:
        worker(src, history, out, n, int(sys.argv[5]))
