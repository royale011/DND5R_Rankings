"""Audit volunteer transitions against the original garrison, not an invented safe waiting area."""

import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure import afterguard_path as walk
from strength.adventure import afterguard_policy as safety
from strength.adventure import afterguard_trace as clock
from strength.adventure import afterguard_word as word
from strength.adventure import lane_position as lane
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import volunteer_rescue as replay
else:
    import volunteer_rescue as replay


def recount(args, previous):
    attach = replay.led.crew.base.post.Delivery.attach

    def record(g, game, departure, order, flight):
        attach(g, game, departure, order, flight)
        g.courier = g.keeper

    checks = []
    office = replay.led.crew.later.Battle
    shoot = office.answer

    def remember(room, guard, *args):
        before = room.bolts
        result = shoot(room, guard, *args)
        if not hasattr(room, "observed_stock"):
            room.observed_stock = Counter()
        room.observed_stock[guard] += room.bolts - before
        return result

    def end(g, p):
        if hasattr(g, "courier") and p.card and not p.hp and word.affected(p):
            checks.append(word.constitution(g, p, g.tick, "stun-end"))
        return word.END(g, p)

    with (
        clock.track() as captures,
        patch.object(office, "answer", remember),
        patch.object(replay.led.crew.base.post.Delivery, "attach", record),
        patch.object(lane, "TURN_END", end),
    ):
        status, result = replay.attempt(*args)
    require(encode(status) == encode(previous[0]) and result, "same opening required")
    was = previous[1]
    same = was[:2] == result[:2]
    require(same or checks, "unexplained departure")
    r = dict(zip(replay.led.crew.METRICS, result[1], strict=True))
    logs = []
    if r["delivery"]:
        # A real trip was proved separately. Check a stable recovery before
        # any required waiting. Each positive receipt must have a safe board.
        for note in captures:
            _original, g, rolls = note
            if g.finished != "cleared":
                continue
            if hasattr(g, "departed_ids") and g.departed_ids:
                continue
            if not rolls:
                continue
            if not hasattr(g, "office"):
                counts = getattr(g.room, "observed_stock", Counter())
                require(sum(counts.values()) == g.room.bolts, "unaccounted reaction")
                g.room.shots = counts.copy()
            board, events = clock.before_wait(note)
            inspection = safety.inspect(board)
            watching = (
                walk.watch(board, events)
                if inspection.safe(board.tick, need_observer=True)
                else None
            )
            remaining = (
                min(t - board.tick for _, _, t in events.values()) if events else 0
            )
            logs.append(
                {
                    "gate": board.station.gate_held,
                    "observers": inspection.observers,
                    "standing": inspection.safe(board.tick),
                    "watch": None if watching is None else sum(watching.values()),
                    "remaining": remaining,
                    "events": len(events),
                    "earliest": board.tick,
                    "checks": len(word.quiet(board, events)),
                }
            )
    return {
        "known": was[1][replay.led.crew.METRICS.index("delivery")],
        "now": r["delivery"],
        "woke": r["woke"],
        "checks": checks,
        "same": same,
        "watch": logs,
        "changed": None if same else result,
    }


def bundle(src, root, out, i, n):
    deck, _, (jobs, opt, boards, cost) = replay.led.prepare(src)
    lookup = replay.led.bundles(deck)
    for c in replay.model.fresh()[i::n]:
        seed = c[0]
        group, slot = replay.base.groups.crew(c, opt)
        pack = []
        choices = list(replay.led.assigned(c, lookup))
        for method, folder in (("respond", "road"), ("stand", "stand")):
            s, rows = json.loads((root / folder / f"{seed}.json").read_bytes())
            require(s == seed, "wrong seed")
            for j, (index, mode, prior) in enumerate(rows):
                if (
                    prior[1] is None
                    or not prior[1][0][replay.base.DETAIL.index("arrived")]
                ):
                    continue
                key, idx, plan = choices[j // 2]
                require(index == idx, "different card")
                group[slot] = jobs[key][idx][0]
                try:
                    evidence = recount(
                        (
                            tuple(group),
                            slot,
                            seed,
                            mode,
                            key,
                            cost,
                            boards[mode],
                            plan,
                            method,
                        ),
                        prior,
                    )
                except Exception as e:
                    raise ValueError((seed, method, key, mode)) from e
                pack.append([method, j // 2, mode, evidence])
        (out / f"{seed}.json").write_text(
            json.dumps([seed, pack], separators=(",", ":"))
        )


if __name__ == "__main__":
    src, root, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    if len(sys.argv) == 5:
        require(
            1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
            "external path",
        )
        out.mkdir()
        jobs = [
            Job(
                str(i),
                (
                    sys.executable,
                    "-B",
                    __file__,
                    str(src),
                    str(root),
                    str(out),
                    str(n),
                    str(i),
                ),
                timeout=3200,
            )
            for i in range(n)
        ]
        failed = []
        for j in run_jobs(jobs, n):
            if j.exitcode:
                print(j.stderr.decode()[-1135:], flush=True)
                failed.append(j.key)
        require(
            not failed and len(list(out.glob("*.json"))) == 572, "failed intervention"
        )
    else:
        bundle(src, root, out, int(sys.argv[5]), n)
