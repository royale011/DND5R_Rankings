"""Level 13. Run both registered days from every actual opening. Evidence only."""

from __future__ import annotations

import gzip
import hashlib
import inspect
import json
import multiprocessing
import os
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import rotate13 as driver
from strength.adventure import (
    fort_heroes,
    roles_loadout,
    light_patrol,
    rescue_targets,
    timely_colossus,
    volunteer_post,
    volunteer_rescue,
)
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus

from linked13 import ROLES, roster

ACTIVE = None
MODES = ("same", "linked", "care")
PILOT = [0, 3, 26, 57, 104, 299, 406, 531, 571]


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def instrument(entry, changes, **hooks):
    scope = {**entry.__globals__, **hooks}
    text = inspect.getsource(entry)
    for before, after in changes:
        require(text.count(before) == 1, ("moved code", entry.__name__, before))
        text = text.replace(before, after)
    exec(compile(text, "<selected family and episode>", "exec"), scope)
    return scope[entry.__name__]


class Recorder:
    def __init__(self):
        self.slots = []
        self.phase = "closed"
        self.tracking = False

    def begin(self, identity, slot):
        self.phase = "road" if identity[-1] == "station" else "giant"
        self.tracking = True
        self.slots.append([identity, slot, []])

    def keep(self, *data):
        if self.tracking:
            self.slots[-1][-1].append([self.phase, *data])

    @contextmanager
    def observe(self):
        prior = volunteer_post.recover
        field = volunteer_rescue.field
        mark = roles_loadout.Member.__init__
        hit = rescue_targets.Casualty.harm
        heal = rescue_targets.Casualty.heal
        start = fort_heroes.Heroes.player_turn
        leave = timely_colossus.Gate.act

        def identify(p, *a, **kw):
            mark(p, *a, **kw)
            if p.card and type(p.i) is int and 0 <= p.i < 4:
                p.life.audit_actor = p.i
                self.keep("begin", p.i, p.name, p.life.maximum)

        def wound(q, *a, **kw):
            before = q.hp
            result = hit(q, *a, **kw)
            if self.tracking and before and not q.hp and hasattr(q, "audit_actor"):
                self.keep("fell", q.audit_actor, before, q.dead)
            return result

        def clinic(q, *a, **kw):
            before = q.hp
            result = heal(q, *a, **kw)
            if self.tracking and not before and q.hp and hasattr(q, "audit_actor"):
                self.keep("up", q.audit_actor, q.hp)
            return result

        def turn(g, p):
            if self.tracking and p.awake and p.i in range(4):
                self.keep("turn", p.i)
            return start(g, p)

        def window(g, p):
            if self.tracking and p.awake and p.i in range(4):
                self.keep("turn", p.i)
            return leave(g, p)

        def passage(*a, **kw):
            result = field(*a, **kw)
            if self.tracking:
                self.phase = "fort"
            return result

        def compare(*a, **kw):
            prev = self.tracking
            self.tracking = False
            try:
                return prior(*a, **kw)
            finally:
                self.tracking = prev

        def focus(tag, options):
            self.tracking = tag == ("fork" if "fork" in options else "wait")
            self.phase = tag

        loop = "    for tag, direct in options.items():"
        revised = instrument(
            volunteer_post.continue_trial,
            [(loop, loop + "\n        _focus(tag,options)")],
            _focus=focus,
        )

        def future(*a, **kw):
            prev = self.tracking
            try:
                return revised(*a, **kw)
            finally:
                self.tracking = prev

        with ExitStack() as scope:
            for cls, key, fn in (
                (volunteer_rescue, "field", passage),
                (volunteer_post, "recover", compare),
                (volunteer_post, "continue_trial", future),
                (roles_loadout.Member, "__init__", identify),
                (rescue_targets.Casualty, "harm", wound),
                (rescue_targets.Casualty, "heal", clinic),
                (fort_heroes.Heroes, "player_turn", turn),
                (timely_colossus.Gate, "act", window),
            ):
                scope.enter_context(patch.object(cls, key, fn))
            yield


def work(index, out, core, positions, tag, seal):
    os.sched_setaffinity(0, {core})
    env, actors, partners, paths, cases, meta = ACTIVE
    record = Recorder()
    edits = [
        (
            "events.clear()",
            "_begin(identity,slot)\n                        events.clear()",
        )
    ]
    lookup = actors if tag == "same" else partners
    edits.append(
        (
            "for card, weight, bag in choices[name]:",
            "for card, weight, bag in _choices[name]:",
        )
    )
    start = time.monotonic_ns()
    seals = []
    with ExitStack() as stack:
        with_maps = stack.enter_context(light_patrol.lean(env))
        stack.enter_context(record.observe())
        if tag == "care":
            from support13 import support

            stack.enter_context(
                patch.object(
                    driver, "admitted", lambda journal: support(record.keep, journal)
                )
            )
        # instrument() captures a copy of the driver's globals.
        # Install the rule context first, then bind the call.
        play = instrument(driver.play, edits, _choices=lookup, _begin=record.begin)
        for j in positions:
            path = out / (str(j) + ".gz")
            record.slots.clear()
            raw = play(with_maps, actors, paths, cases[j], ROLES, "cleric", seal)[0]
            record.tracking = False
            require(
                len(raw) == len(record.slots) == 68
                and all(
                    tuple(r[:5]) == key and slot == cases[j][1].index(0)
                    for r, (key, slot, t) in zip(raw, record.slots, strict=True)
                ),
                "receipt ordering",
            )
            for key, slot, t in record.slots:
                tags = [item[2] for item in t if item[1] == "grant"]
                crew = [
                    item[2] for item in t if item[1] == "begin" and item[3] == "Cleric"
                ]
                require(
                    sorted(tags) == (sorted(crew) if tag == "care" else []),
                    "missing cleric action library",
                )
            data = [j, cases[j], raw, [t for key, slot, t in record.slots]]
            proof = digest(data)
            payload = encode(dict(batch=data, proof=proof))
            with path.with_suffix(".part").open("xb") as f:
                f.write(gzip.compress(payload, compresslevel=1, mtime=0))
                f.flush()
                os.fsync(f.fileno())
            require(
                gzip.decompress(path.with_suffix(".part").read_bytes()) == payload,
                "torn record",
            )
            path.with_suffix(".part").rename(path)
            seals.append([j, proof])
    return [index, time.monotonic_ns() - start, seals]


def run(src, root, out, tag, smoke):
    global ACTIVE
    require(
        __debug__
        and tag in MODES
        and not out.exists()
        and out.resolve().is_relative_to("/tmp"),
        "trial",
    )
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 8, "cores")
    out.mkdir()
    t = time.monotonic_ns()
    ACTIVE = roster(src, root)
    env, actors, partners, paths, cases, meta = ACTIVE
    if tag == "same":
        old = {role: tuple((card, w) for card, w, _ in actors[role]) for role in env[1]}
        ACTIVE = (env[0], old, env[2], env[3]), actors, partners, paths, cases, meta
    files = ["linked13.py", "support_trial.py"]
    extra = None
    if tag == "care":
        import support13

        extra = support13.bind()
        files.append("support13.py")
    fingerprint = {k: sha(Path(__file__).with_name(k)) for k in files}
    program = driver.inputs_seal(src)
    control = dict(
        cards=digest(meta), previous=program, files=fingerprint, extra=extra, arm=tag
    )
    seal = digest(control)
    (out / "binding.json").write_bytes(
        encode(dict(meta=meta, control=control, seal=seal))
    )
    ready = time.monotonic_ns()
    spots = PILOT if smoke else list(range(572))
    print(meta["effects"], tag, seal, flush=True)
    with multiprocessing.get_context("fork").Pool(len(cpus)) as pool:
        jobs = pool.starmap(
            work,
            [
                (i, out, cpu, spots[i :: len(cpus)], tag, seal)
                for i, cpu in enumerate(cpus)
            ],
        )
    require(
        sorted(i for _, _, items in jobs for i, _ in items) == sorted(spots),
        "missing work",
    )
    receipt = dict(
        eligible=False,
        seal=seal,
        jobs=jobs,
        smoke=smoke,
        setup=ready - t,
        wall=time.monotonic_ns() - t,
    )
    (out / "accepted.json").write_bytes(encode(receipt))
    print(digest(receipt), len(spots), flush=True)


if __name__ == "__main__":
    run(*(Path(k) for k in sys.argv[1:4]), sys.argv[4], "--sample" in sys.argv[5:])
