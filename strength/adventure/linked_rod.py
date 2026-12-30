"""Before running away, can the active carrier afford an action to join the two pieces?"""

import sys
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure import (
    assignment_entry,
    choice_giant,
    exit_masks,
    rod_movement,
    same_origin,
)
from strength.adventure import style_trials as trial
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

POSITIONS = ("first", "clear", "relay", "press", "nimble")
FIELDS = (
    "engine",
    "acquired",
    "pieceOut",
    "missingSecond",
    "missingStores",
    "atDoor",
    "delivered",
    "crossed",
    "dead",
    "paid",
    "arrived",
    "totalSlots",
    "lastExit",
)
NORMAL = choice_giant.finish
HALL = trial.test.bridge.site.engine


def stamp():
    rod = read("items.json", "/item/1933")
    gate = read("spells/spells-xphb.json", "/spell/13")
    fragment = rod["entries"][2]
    chapter = read("adventure/adventure-veor.json", "/adventureData/0/data/4/entries")
    oval = chapter[6]["entries"][3]["entries"][2]
    require(
        rod["source"] == "VEoR"
        and "assembled" in str(fragment)
        and "requiring an action" in str(fragment)
        and gate["name"] == "Arcane Gate"
        and "two Large, unoccupied" in str(gate)
        and "second piece" in str(oval),
        "unverified combination",
    )
    return {
        "source": digest([fragment, gate, oval, chapter[9]]),
        "prior": same_origin.stamp(),
        "code": sha(Path(__file__).read_bytes()),
        "masks": sha(Path(exit_masks.__file__).read_bytes()),
        "movement": [
            sha(Path(rod_movement.__file__).read_bytes()),
            rod_movement.authority(),
        ],
    }


def first_action(g, p, rule, initial):
    if (
        g.combined
        or rule == "relay"
        or not initial
        or not p.main
        or not p.awake
        or p.i != g.second
        or g.holding != p.i
        or g.loose
        or not p.carry
        or p.pos[2] != 85
    ):
        return False
    if any(
        not t.hp and not t.life.dead and t.active and g.sight(p, t, 60) for t in g.party
    ):
        return False
    threatened = any(g.sight(u, p, 10) for u in g.guards)
    if threatened and rule == "clear":
        return False
    p.main = False
    g.combined = True
    g.orders.append([g.turn, p.i, "combine", list(p.pos), int(threatened)])
    return True


@contextmanager
def policy(g, rule):
    g.combined = False
    g.orders = []
    take, begin, move = g.take, g.begin, g.move

    def pickup(p):
        dropped = g.loose
        before = g.holding
        take(p)
        if g.combined and dropped and not g.loose:
            require(
                g.holding == p.i and p.carry and before == g.second,
                "disconnected piece",
            )
            g.second = p.i
            g.orders.append([g.turn, p.i, "recover", list(p.pos), before])

    def walk(p):
        used = []

        def prepare(t):
            require(t is p, "unbound action")
            initial = not g.loose and t.carry and t.i == g.second == g.holding
            who = g.second
            # The old pickup policy only acts on a stable or dead body.
            # It may cost the main action after a free grab of the third piece.
            if rule == "relay":
                with patch.object(g, "condition", "relay"):
                    ready = begin(t)
                if g.second != who:
                    require(
                        ready and g.second == p.i and not g.combined, "wrong handoff"
                    )
                    g.orders.append(
                        [g.turn, p.i, "relay", list(p.pos), int(not p.main)]
                    )
            else:
                ready = begin(t)
            if ready and first_action(g, t, rule, initial) and g.orders[-1][-1]:
                used.append((p.path, p.life.prone))
            return ready

        with patch.object(g, "begin", prepare):
            move(p)
        if used and rule in ("press", "nimble"):
            [(start, prone)] = used
            require(p.path == start and not p.main, "active carrier already moved")
            rod_movement.continue_move(g, p, prone, rule == "nimble")

    with patch.object(g, "take", pickup), patch.object(g, "move", walk):
        yield


def end(g):
    report = dict(zip(choice_giant.METRICS, NORMAL(g), strict=True))
    seen = exit_masks.census(g, report)
    if g.combined:
        require(g.second == g.holding, "one artifact in two packs")
    return [[report[q] for q in FIELDS], seen, g.orders]


@contextmanager
def follow():
    actual = choice_giant.finish
    appearances = []

    def finish(g):
        seal = assignment_entry.entrance(g)
        suffix = []
        if g.steps["engine"]:
            # Every policy sees the same entrance. Never choose using the later collapse.
            for arm in POSITIONS:
                h = deepcopy(g)
                with policy(h, arm):
                    suffix.append(end(h))
        result = actual(g)
        statuses = dict(zip(choice_giant.METRICS, result, strict=True))
        old = [statuses[q] for q in FIELDS]
        record = exit_masks.census(g, statuses)
        for values, after, log in suffix:
            require(
                values[:2] == old[:2] and (log or values == old and after == record),
                "unpaid change",
            )
        appearances.append([g.condition, seal, old, record, suffix])
        return result

    with patch.object(choice_giant, "finish", finish):
        yield appearances


def play(cfg, j, case):
    profiles = []
    for title, spec in (("original", trial.positions), ("farmer", same_origin.archers)):
        for style, tag, idx, key, team, slot, plan in spec(cfg, case):
            for grid in trial.test.GRIDS:
                scope = (
                    trial.try_role(style, slot, tag)
                    if style != "reserve"
                    else nullcontext()
                )
                try:
                    with scope, trial.test.pilot.supply.charges(), follow() as log:
                        result = HALL.scenario(
                            case,
                            idx,
                            key,
                            team,
                            slot,
                            cfg[0][3],
                            cfg[1],
                            grid,
                            plan,
                            survey=True,
                        )
                except Exception as exc:
                    raise ValueError((j, title, style, tag, grid)) from exc
                profiles.append([title, style, tag, grid, digest(result), log])
    return [case[0], case[1].index(0), profiles]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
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
            x.stderr.decode()[-1501:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = trial.test.bridge.setup(src)
        for j, case in enumerate(trial.cases()):
            if j % n == int(sys.argv[4]):
                (out / f"{j}.json").write_bytes(encode(play(cfg, j, case)))
