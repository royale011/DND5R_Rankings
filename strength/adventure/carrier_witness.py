"""Small, readable witnesses for the two first-initiative examples. No additional sample weights."""

import json
import lzma
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import carrier_control as fresh
from strength.adventure import carrier_line as engine
from strength.adventure import carrier_outcomes as groups
from strength.adventure import carrier_yield as pair
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/2026-12-26-line-witness.json"


def source(folder, j):
    with lzma.open(folder) as lines:
        return json.loads(next(v for i, v in enumerate(lines) if i == j))


def disputed(cfg, j=8):
    case = fresh.roster()[j]
    t = fresh.T
    seed, seat, rows = source(groups.PUBLIC / groups.TAPE, j)
    [(_, idx, h, stock, records)] = [r for r in rows if r[0] == "Fighter"]
    crew, k, gear = t.pilot.assign(case, cfg[0][1])
    name, deck = cfg[0][0][idx]
    crew[seat], _, gear[seat] = deck[h]
    pack = t.pilot.forge.kits.provision(tuple(gear))
    require(
        seed == case[0]
        and seat == k
        and t.pilot.pack_info(pack) == tuple(stock)
        and name[0] == "Fighter",
        "wrong caster",
    )
    for policy, (payload, _) in zip(
        ("original", "give"), records[1][1][:2], strict=True
    ):
        args = (
            cfg,
            case,
            idx,
            name,
            tuple(crew),
            seat,
            records[1][0],
            pack,
            "reserve",
            0,
        )
        yield args, policy, "same", payload


def archer(cfg, j=92):
    seed, rows = source(pair.PUBLIC / pair.TAPE, j)
    index = engine.T.pilot.draws()[j][1].index(0)
    [(_, arms)] = [
        v for v in rows if v[0][0] == "draw" and v[0][3] == "square" and v[0][4]
    ]
    [(_, args)] = [
        v
        for v in engine.inputs(cfg, j)
        if v[0][0] == "draw" and v[0][3] == "square" and v[0][4]
    ]
    require(seed == args[1][0] and index == args[5], "wrong archer")
    for policy, record in zip(("give", "share"), arms, strict=True):
        yield args, policy, "fast", record[0]


def witness(args, policy, task, record):
    ordinary = engine.walk
    events = []
    actual = engine.ENGINE.FinalRoom

    def strike(g, p, amount, key, kind):
        old = p.hp
        answer = actual.wound(g, p, amount, key, kind)
        if g.condition == task and kind == "fist":
            events.append([g.turn, "hit", key, p.i, old, p.hp])
        return answer

    class Active(actual):
        wound = strike

    def wrap(*a, **kw):
        hook = kw.get("trace")

        def trace(g, b, *people):
            if hook:
                hook(g, b, *people)
            if g.condition == task:
                if b == "order":
                    events.append(
                        [
                            g.turn,
                            "queue",
                            g.holding,
                            list(g.queue),
                            [p.name for p in g.party],
                        ]
                    )
                else:
                    events.append(
                        [
                            g.turn,
                            b,
                            people[0].i if people else -1,
                            g.line,
                            [[p.hp, list(p.pos), int(p.carry)] for p in g.party],
                        ]
                    )

        return ordinary(*a, **dict(kw, trace=trace))

    with (
        patch.object(engine.ENGINE, "FinalRoom", Active),
        patch.object(engine, "walk", wrap),
    ):
        if policy == "original":
            choice = fresh.base_case(args, "original")
            comments = []
        else:
            choice, notes = fresh.grasp.try_case(
                args, "carrier" if policy == "share" else "original"
            )
            comments = notes.get(task, [])
    require(encode(choice) == encode(record), "different history")
    state = choice[2][int(task == "fast")]
    require(state[0] == task and events, "wrong variant")
    return {
        "seed": args[1][0],
        "grid": args[6],
        "scenario": task,
        "order": policy,
        "events": events,
        "shifts": comments,
        "terminal": state[1],
        "rankEligible": False,
    }


def collect(src):
    cfg = fresh.T.core.bridge.setup(src)
    return [witness(*q) for group in (disputed, archer) for q in group(cfg)]


def facts(folder):
    return [
        sha(Path(__file__).read_bytes()),
        sha((groups.PUBLIC / groups.TAPE).read_bytes()),
        sha((pair.PUBLIC / pair.TAPE).read_bytes()),
    ]


def check(path=PUBLIC, roles=None):
    raw = json.loads(path.read_bytes())
    require(
        raw["version"] == facts(path) and raw["rankEligible"] is False,
        "new intervention",
    )
    records = raw["routes"]
    if roles:
        require(encode(records) == encode(collect(roles)), "changed witness")
    require(
        [(r["seed"], r["order"], r["terminal"][3], r["terminal"][4]) for r in records]
        == [
            (3621910008, "original", 0, 15),
            (3621910008, "give", 8, 0),
            (3620410092, "give", 8, 0),
            (3620410092, "share", 0, 15),
        ],
        "different crew",
    )
    for r in records:
        hits = [t for t in r["events"] if t[1] == "hit"]
        require(
            hits
            and all(
                v[2].startswith(("sentinel/", "following/")) and 0 <= v[-1] <= v[-2]
                for v in hits
            ),
            "not a defender",
        )
    return len(records)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        roles, file = args
        require(
            not file.exists() and not file.resolve().is_relative_to(ROOT.resolve()),
            "external",
        )
        file.write_bytes(
            encode(
                {
                    "version": facts(file),
                    "rankEligible": False,
                    "routes": collect(roles),
                }
            )
            + b"\n"
        )
        print(check(file))
    else:
        print(check(roles=args[0] if args else None))
