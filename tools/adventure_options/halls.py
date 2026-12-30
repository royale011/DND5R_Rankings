"""Paired L13 tests. Do not infer the use of a trait from the old policy's last roll."""

import inspect
import json
import lzma
import sys
import textwrap
import time
from collections import Counter
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import cohorts
import walk

from strength.adventure import ability_trials as trial
from strength.adventure import exit_masks, fort_heroes
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

ARCHIVE = ROOT / "docs/work-notes/ability-review-20261226/openings.jsonl.xz"
PIN = "ffeac455a1a41994b091fbffb25c3a7bc21ee30a43afa3053d742c88311ab552"
engine = trial.bridge.site.engine
pilot = trial.pilot
CALC = None
REFERENCE = None
TOTAL = Counter()
FIXED = {}


def read_old():
    require(checksum(ARCHIVE) == PIN, "different ability windows")
    with lzma.open(ARCHIVE) as h:
        rows = [json.loads(line) for line in h]
    require(len(rows) == 572, "missing entrants")
    return rows


def rigid(v):
    if type(v) in (int, str, bool, bytes, float, type(None)):
        return True
    if type(v) in (tuple, frozenset) or (
        isinstance(v, tuple)
        and getattr(type(v), "_fields", None)
        and getattr(type(v), "__slots__", None) == ()
        and not hasattr(v, "__dict__")
    ):
        return all(rigid(x) for x in v)
    return False


@contextmanager
def fork():
    # The canonical runner has precisely two continuations, with no reads of
    # start after the second. Keep live states separate until the final handoff.
    old = []

    def fork_once(g):
        require(isinstance(g, engine.FinalRoom), "foreign checkpoint")
        old.append(id(g))
        if len(old) == 2:
            require(old[0] == old[1], "different entry")
            return g
        require(len(old) == 1, "extra continuation")
        frozen = {}
        for v in [getattr(g, "floor", None), *(p.card for p in g.party)]:
            key = id(v)
            if key not in FIXED and len(FIXED) < 2048 and rigid(v):
                FIXED[key] = v
            if key in FIXED:
                frozen[key] = v
        return deepcopy(g, frozen)

    with patch.object(engine, "deepcopy", fork_once):
        yield
    require(len(old) == 2, "not a two-way comparison")


def reserve_rule():
    # A declared tactical alternative for the tested seat only. Under ordinary
    # pressure keep the last Second Wind for Nine Lives. Still heal at <=25%.
    require(
        checksum(Path(fort_heroes.__file__))
        == "37dcad101e8dba7f218315d6a0a5b5def5510295c1aae5a14b04ebd50d33a634",
        "unverified turn source",
    )
    fn = fort_heroes.Heroes.player_turn
    src = textwrap.dedent(inspect.getsource(fn))
    hit = 'p.bonus and p.stock["wind"] and p.hp * 2 <= p.life.maximum'
    require(
        src.count(hit) == 1 and "__class__" not in fn.__code__.co_freevars,
        "changed self-heal",
    )
    d = dict(fn.__globals__, keep_last=keep_last)
    exec(  # noqa: S102 -- pinned project turn method only
        compile(
            src.replace(hit, hit + " and not keep_last(self, p)"), "<one wind>", "exec"
        ),
        d,
    )
    return d["player_turn"]


def keep_last(game, p):
    if (
        getattr(game, "tag", None) != "neko"
        or p.i != game.seat
        or p.stock["wind"] != 1
        or p.hp * 4 <= p.life.maximum
    ):
        return False
    TOTAL["deferred"] += 1
    return True


@contextmanager
def track():
    obj = engine.base.end.full
    old = obj.finish
    entries = []

    def observe(g):
        row = old(g)
        stats = dict(zip(obj.METRICS, row, strict=True))
        roster = [[h.hp, h.stock.get("wind"), list(h.used)] for h in g.party]
        entries.append([g.condition, exit_masks.census(g, stats), g.tick, roster])
        return row

    with patch.object(obj, "finish", observe):
        yield entries


def solve(case, idx, key, team, slot, cost, maps, grid, shipment, tag, arm, *, fast):
    ctrl = (
        nullcontext({})
        if tag in ("reserve", "base")
        else trial.rules.measure(tag, slot, arm)
    )
    with (
        ctrl as trace,
        pilot.supply.charges(),
        track() as people,
        fork() if fast else nullcontext(),
    ):
        paths = engine.scenario(
            case, idx, key, tuple(team), slot, cost, maps, grid, shipment, survey=True
        )
    trial.paired.validate_modes(paths)
    book = trial.rules.consolidate(trace)
    require(len(paths) == len(people) == 2, "dispatch pair")
    for (actual, mask, *_), order, path in zip(
        people, ("same", "fast"), paths, strict=True
    ):
        require(actual == order, "mixed tasks")
        exit_masks.verify(mask, slot, dict(zip(engine.OUTPUT, path, strict=True)))
    return json.loads(encode([paths, book, people]))


def work(task):
    j, tag, idx, arm, kind = task
    t = time.process_time()
    (deck, opt, _, cost), maps = cohorts.DATA
    case = pilot.draws()[j]
    team, slot, bags = pilot.assign(case, opt)
    key, hands = deck[idx]
    h = pilot.choice(hands, case[0], slot)
    team[slot], _, bags[slot] = hands[h]
    shipment = pilot.forge.kits.provision(tuple(bags))
    seed, seat, prev = REFERENCE[j]
    row = next(r for r in prev if r[0] == tag)
    require(
        (seed, seat, idx, h) == (case[0], slot, row[1], row[2])
        and digest(pilot.pack_info(shipment)) == digest(row[3]),
        "different party",
    )
    answer = []
    TOTAL.clear()
    if CALC:
        CALC.counters.clear()
    for grid in trial.GRIDS:
        old = next(r for r in row[-1] if r[:2] == [grid, arm])
        value = solve(
            case,
            idx,
            key,
            team,
            slot,
            cost,
            maps,
            grid,
            shipment,
            tag,
            arm,
            fast=kind not in ("cold", "hold-cold"),
        )
        if not kind.startswith("hold"):
            expect = {k: v for k, v in old[4].items() if k not in {"trail", "station"}}
            require(
                value[:2] == [old[3], expect],
                ("different historical record", j, tag, arm, grid),
            )
        answer.append([grid, *value])
    if CALC:
        TOTAL.update(CALC.counters)
    return j, tag, arm, answer, dict(TOTAL), time.process_time() - t


def setup(src):
    global REFERENCE
    start = time.perf_counter()
    REFERENCE = read_old()
    deck = cohorts.decks(src)[0][0]
    arms = list(trial.assignments(deck))
    require(
        len(arms) == 8 and len(engine.OUTPUT) == len(set(engine.OUTPUT)),
        "different roster",
    )
    check = trial.rules.battle.verify_maps()
    require(not check["quarantined"], "review geometric discrepancy before reuse")
    return arms, time.perf_counter() - start


def execute(src, dest, stages, quick=False):
    global CALC
    cohorts.protect(dest)
    dest.mkdir()
    arms, building = setup(src)
    lib = walk.compile_library()
    for kind in stages:
        require(kind in ("cold", "fast", "audit", "hold", "hold-cold", "full"), "scope")
        CALC = (
            walk.Walk(lib, compare=kind == "audit")
            if kind not in ("cold", "hold-cold")
            else None
        )
        tasks = []
        for tag, idx, options in arms:
            if kind != "full" and tag != "neko":
                continue
            for arm in options:
                if kind.startswith("hold") and arm != "lives":
                    continue
                for j in range(4) if quick else cohorts.JOBS:
                    tasks.append((j, tag, idx, arm, kind))
        if kind in ("fast", "hold"):
            tasks.reverse()
        change = (
            patch.object(fort_heroes.Heroes, "player_turn", reserve_rule())
            if kind.startswith("hold")
            else nullcontext()
        )
        with (
            change,
            CALC.install() if CALC else nullcontext(),
            cohorts.pool() as workers,
        ):
            reports, wall = cohorts.measure(workers, work, tasks, kind)
        packed = [r[:4] for r in reports]
        stats = sum((Counter(r[4]) for r in reports), Counter())
        cpu = sum(r[5] for r in reports)
        meta = {
            "stamp": digest(packed),
            "seconds": wall,
            "setup": building,
            "cpu": cpu,
            "n": len(reports),
            "stats": stats,
            "rankEligible": False,
        }
        print(kind, meta, flush=True)
        (dest / (kind + ".xz")).write_bytes(lzma.compress(encode(packed), preset=2))
        (dest / (kind + ".json")).write_bytes(encode(meta))


if __name__ == "__main__":
    execute(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3].split(","),
        quick=len(sys.argv) > 4,
    )
