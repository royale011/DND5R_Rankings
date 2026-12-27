"""Compact copies of the signed tax-station geometry. Keep all mutable game state."""

import json
import lzma
import sys
import time
from collections.abc import Mapping
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from unittest.mock import patch

from strength.adventure import all_arrivals as station
from strength.adventure import capacity_python as warm
from strength.adventure import score_spread, sortie_clock, volunteer_post
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode


@dataclass(frozen=True, slots=True)
class Sight:
    visible: int
    ranges: tuple
    choices: tuple

    @classmethod
    def read(cls, old):
        def freeze(q):
            return None if q is None else (tuple(q[0]), q[1])

        return cls(
            old.visible,
            tuple(old.ranges),
            tuple(freeze(old.burst(i)) for i in range(32)),
        )

    def burst(self, standing):
        require(0 <= standing < 32, "unexpected sixth guard")
        choice = self.choices[standing]
        return None if choice is None else (list(choice[0]), choice[1])


@dataclass(frozen=True, slots=True)
class Board(Mapping):
    entries: MappingProxyType

    def __getitem__(self, key):
        return self.entries[key]

    def __iter__(self):
        return iter(self.entries)

    def __len__(self):
        return len(self.entries)

    def __deepcopy__(self, memo):
        return self


def frozen(value):
    if isinstance(value, dict):
        return Board(MappingProxyType({k: frozen(v) for k, v in value.items()}))
    if isinstance(value, (list, tuple)):
        return tuple(map(frozen, value))
    require(
        value is None or type(value) in (str, float, int, bool), "dynamic map input"
    )
    return value


def prepare(board):
    row, panels = board
    return frozen(row), Board(
        MappingProxyType(
            {k: tuple(Sight.read(v) for v in group) for k, group in panels.items()}
        )
    )


@contextmanager
def lean(inputs):
    cards, pool, maps, cost = inputs
    panels = {key: prepare(b) for key, b in maps.items()}
    require(set(panels) == {"square", "alternating"}, "incomplete map comparison")
    # Bound to this single process and call. The table is immutable all
    # the way down. Rebuild any mutable fields, including hit points,
    # remaining actions, RNG counters, observable terrain and inventory.
    memo = {id(value): value for group in panels.values() for value in group}
    for _, table in panels.values():
        for section in table.values():
            memo.update({id(v): v for v in section})

    def snapshot(game):
        floor = game.floor
        if type(floor) is frozenset and id(floor) not in memo:
            require(
                all(type(p) is tuple and all(type(n) is int for n in p) for p in floor),
                "not fixed tiles",
            )
            memo[id(floor)] = floor
        return deepcopy(game, memo.copy())

    with (
        patch.object(sortie_clock, "deepcopy", snapshot),
        patch.object(volunteer_post, "deepcopy", snapshot),
    ):
        yield cards, pool, panels, cost


def load(src):
    warm.archive.verify()
    table = warm.patrol.model.fresh()
    deck, _, cfg = warm.patrol.led.prepare(src)
    with lzma.open(warm.archive.PUBLIC / warm.archive.TAPE) as tape:
        expected = {
            seed: encode([seed, rows]) for seed, rows, _, _ in map(json.loads, tape)
        }
    require(
        len(table) == len(expected) == 572
        and {case[0] for case in table} == expected.keys(),
        "incomplete road",
    )
    return cfg, warm.patrol.led.bundles(deck), table, expected


def measure(src):
    cfg, pool, table, expected = load(src)

    def play(c):
        actual = warm.patrol.play(c, config, pool, "respond")
        require(
            len(actual[1]) == 82 and encode(actual) == expected[c[0]],
            "different result " + str(c[0]),
        )
        return len(actual[1]), [c[0], digest(actual)]

    with lean(cfg) as config:
        report = warm.run("pyarados", table, play)
    return report


def revisit(src):
    # Reuse the original multi-encounter continuation including its keyed rolls.
    cfg, pool, _, _ = load(src)
    tape = score_spread.PUBLIC / score_spread.TAPE
    require(
        sha(tape.read_bytes())
        == json.loads((score_spread.PUBLIC / "evidence.json").read_bytes())["raw"],
        "changed contact archive",
    )
    with lzma.open(tape) as stream:
        truth = [row.strip() for row in stream]
    require(len(truth) == 572, "missing pairs")
    table = list(station.roles.inputs())

    def arrivals(record):
        idx, case, requests = record
        members, opts, boards, cost = config
        registered = station.roles.engine.play
        group, slot = registered.base.groups.crew(case, opts)
        poses = list(registered.led.assigned(case, pool))
        answers = []
        for item in requests:
            if item[8] is None:
                continue
            index, hand, grid = item[:3]
            key, h, supply = poses[index]
            require(hand == h, "changed selection")
            group[slot] = members[key][hand][0]
            args = (
                tuple(group),
                slot,
                case[0],
                grid,
                key,
                cost,
                boards[grid],
                supply,
                "respond",
            )
            answers.append(station.series(args, item))
        full = [case[0], answers]
        require(encode(full) == truth[idx], "changed repeats " + str(idx))
        return len(answers) * station.STEPS[-1], [idx, digest(full)]

    with lean(cfg) as config:
        return warm.run("station", table, arrivals)


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external results",
    )
    t = time.perf_counter()
    require(sys.argv[3:] in (["road"], ["station"]), "choose road or station")
    result = revisit(src) if sys.argv[3] == "station" else measure(src)
    out.write_bytes(encode(result))
    print(
        result["seconds"],
        sum(r["count"] for r in result["items"]),
        time.perf_counter() - t,
    )
