"""Retry only an uncompleted exchange, in the saved room after the real battle and care."""

import json
import lzma
import sys
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure import afterguard_finish as secure
from strength.adventure import afterguard_path as way
from strength.adventure import afterguard_policy as safety
from strength.adventure import (
    choice_station,
    lane_position,
    sortie_access,
    sortie_guard,
)
from strength.adventure import station_shortfalls as saved
from strength.adventure.abveku import Dice
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/stone-handoff-20261226"
BASE = saved.trial
MODELS = {"open": ("step",), "blocked": ("ask", "force", "tool")}
SOURCE = "6959d76d18c6f6dc7c664e3c8db59d633918b62bc55a057b65430f7fa27fbc0d"


def rows():
    with lzma.open(saved.PUBLIC / saved.TAPE) as tape:
        for raw in tape:
            job, kind, entries = json.loads(raw)
            if kind != "after":
                continue
            ((_, z, report, _, facts),) = entries
            h = report[-1][1] if report[-1] else None
            if h and h["norHP"] and h["up"]:
                yield job, z, report, "open"
            if facts and facts[1] and any(p[4] for p in facts[-1]):
                require(facts[4] and not h, "unclassified delivery")
                yield job, z, report, "blocked"


@contextmanager
def observe(points, logs):
    stage = BASE.st
    initial = choice_station.Delivery.assessment
    later = sortie_access.attempt
    original = stage.trace.track

    @contextmanager
    def record():
        with original() as series:
            yield series
            logs.extend(series)

    def take(g, who):
        outcome = initial(g, who)
        if g.finished == "cleared" and g.soldiers[0].hp and not outcome:
            live = deepcopy(g)
            live.departed_ids = set()
            if not hasattr(live.room, "shots"):
                live.room.shots = Counter(getattr(live.room, "issued", {}))
            require(sum(live.room.shots.values()) == live.room.bolts, "lost arrows")
            sortie_guard.bridge(live, "opening")
            points.append(live)
        return outcome

    def step(g, who):
        outcome = later(g, who)
        if outcome is None and g.finished == "cleared" and g.soldiers[0].hp:
            points.append(deepcopy(g))
        return outcome

    with (
        patch.object(choice_station.Delivery, "assessment", take),
        patch.object(sortie_access, "attempt", step),
        patch.object(stage.trace, "track", record),
        patch.object(lane_position.Field, "audit", lane_position.audit),
    ):
        yield


def door(g, method, actions, seed, part):
    tape = Dice(seed)
    base = f"fort/stone/{part}"
    require(
        g.room.gate.blocked and g.soldiers[0].hp and g.finished == "cleared",
        "uncleared hall",
    )
    caller = g.party[g.courier]
    route = way.route(g, caller, (2, 8))
    require(route and caller.awake, "no approach")
    way.go(g, caller, route)
    g.tick += 1
    actions.append(["request", caller.i, route, g.tick])
    # One additional action for the acknowledged barricade. No key assumed.
    g.tick += 1
    if method == "ask":
        return False
    if method == "force":
        leader = g.party[g.boss]
        officer = read("bestiary/bestiary-xmm.json", "/monster/463")
        require(
            digest(officer) == SOURCE
            and officer["skill"]["athletics"] == "+9"
            and leader.awake,
            "unavailable commander",
        )
        inside = way.route(g, leader, (4, 9))
        require(inside and (4, 9) in way.board.interior(), "no inside access")
        way.go(g, leader, inside)
        for i in range(100):
            g.tick += 1
            face = tape.d(f"{base}/nor/{i}")
            actions.append(["force", leader.i, face, g.tick])
            if face + 9 >= 25:
                g.room.gate.blocked = False
                g.room.gate.method = "inside"
                break
    else:
        require(method == "tool", "unknown method")
        # One real blow per turn. A conservative alternative with explicit
        # permission to break the door. No bonus from missing property tags.
        p = caller
        weapon = p.card.close
        require(
            weapon.name in ("Mace", "Club", "Quarterstaff")
            and g.sight_at(p.pos, 1, (2, 8), 1, 5),
            "no approved weapon",
        )
        for i in range(100):
            g.tick += 1
            key = f"{base}/strike/{p.i}/{i}"
            face = tape.d(key)
            impact = 0
            if face != 1 and (face == 20 or face + weapon.hit >= 17):
                impact = max(
                    0,
                    tape.damage(
                        key + "/amount",
                        weapon.count * (1 + int(face == 20)),
                        weapon.faces,
                    )
                    + weapon.flat,
                )
            hp = g.room.gate.hp
            g.room.gate.apply(impact, g.tick, "approved-melee")
            actions.append(
                [
                    "strike",
                    p.i,
                    face,
                    weapon.hit,
                    weapon.count,
                    weapon.faces,
                    weapon.flat,
                    impact,
                    hp,
                    g.room.gate.hp,
                    g.tick,
                ]
            )
            if not g.room.gate.blocked:
                break
    if g.room.gate.blocked:
        return False
    g.open_passage()
    return True


def investigate(g, policy, seed, part):
    game = deepcopy(g)
    start = game.tick
    stock = secure.supplies(game)
    proof = safety.inspect(game)
    require(
        proof.safe(start, need_observer=True)
        and game.party[game.boss].awake
        and game.party[game.courier].awake,
        "not secured",
    )
    actor = game.party[game.courier]
    point = actor.pos
    old = game.room.gate.blocked
    visible = game.sight(actor, game.party[game.boss], 5)
    actions = []
    if old:
        opened = door(game, policy, actions, seed, part)
    else:
        require(policy == "step" and not visible, "not an interrupted approach")
        opened = True
    receipt = None
    if opened:
        route = way.route(game, actor, game.party[game.boss].pos)
        if route:
            who, source, at, handed = secure.deliver(game)
            require(
                who == actor.i
                and source == "own"
                and at == game.tick
                and proof.accepts(game.tick)
                and game.sight(actor, game.party[game.boss], 5),
                "invalid exchange",
            )
            receipt = [who, route, at, handed]
    require(secure.supplies(game) == stock, "free recovery")
    return [
        start,
        list(point),
        game.courier,
        game.boss,
        old,
        visible,
        actions,
        game.tick,
        receipt,
    ]


def collect(src):
    cfg = BASE.test.bridge.setup(src)
    cases = BASE.trial.cases()
    for job, z, receipt, mode in rows():
        idx = job[0]
        args = saved.make(cfg, cases[idx], job)
        points = []
        logs = []
        with observe(points, logs):
            check = saved.one(args, job, "prior")
        require(
            points and encode(check[1:3]) == encode([z, receipt]),
            "changed earlier play",
        )
        watches = BASE.st.watch_receipts(logs)
        require(
            not z[1][1][BASE.st.RESULT.index("woke")] or watches, "unproved recovery"
        )
        trials = []
        for option in MODELS[mode]:
            reruns = [investigate(g, option, cases[idx][0], job[-1]) for g in points]
            require(
                all(q == reruns[0] for q in reruns),
                "same case reconstructed differently",
            )
            trials.append([option, reruns[0]])
        yield [job, mode, watches, trials]


def report(folder):
    results = []
    players = BASE.trial.cases()
    pairs = {}
    raw = json.loads((folder / "witness.json").read_bytes())
    for (job, mode, cared, branches), (actual, baseline, source, family) in zip(
        raw, rows(), strict=True
    ):
        require(
            job == actual
            and mode == family
            and [k for k, v in branches] == list(MODELS[mode])
            and not baseline[3],
            "unmatched handoff",
        )
        seed = players[job[0]][0]
        if baseline[1][1][BASE.st.RESULT.index("woke")]:
            require(
                cared and all(0 <= v[4] < v[3] and v[1] > 0 for v in cared),
                "unsafe recovery",
            )
        for policy, v in branches:
            tick, _pos, actor, leader, closed, visible, acts, stop, receipt = v
            require(
                closed == (mode == "blocked")
                and not visible
                and 0 <= actor < 4 <= leader
                and tick < stop,
                "wrong entry",
            )
            if source[-1][1]:
                require(
                    tick == source[-1][1]["tick"] and actor == source[-1][1]["courier"],
                    "unpaid approach",
                )
            after = tick
            if closed:
                call = acts[0]
                require(
                    call[:2] == ["request", actor] and call[3] == tick + call[2][0] + 1,
                    "unpaid approach",
                )
                after = call[3] + 1
            dice = Dice(seed)
            stem = f"fort/stone/{job[5]}"
            hp = 80
            for n, line in enumerate(acts[1:]):
                after += 1
                require(
                    line[-1] == after
                    and (n == 0 or (acts[n][2] < 16 if policy == "force" else hp > 0)),
                    "repeated after opening",
                )
                face = line[2]
                if policy == "force":
                    require(
                        line[:2] == [policy, leader]
                        and face == dice.d(f"{stem}/nor/{n}"),
                        "wrong commander",
                    )
                else:
                    key = f"{stem}/strike/{actor}/{n}"
                    require(
                        line[0] == "strike"
                        and line[1] == actor
                        and face == dice.d(key)
                        and line[8] == hp,
                        "wrong attack or actor",
                    )
                    hit, count, size, bonus = line[3:7]
                    loss = (
                        max(
                            0,
                            dice.damage(
                                key + "/amount", count * (1 + int(face == 20)), size
                            )
                            + bonus,
                        )
                        if face != 1 and (face == 20 or face + hit >= 17)
                        else 0
                    )
                    hp = max(0, hp - loss)
                    require([loss, hp] == [line[7], line[9]], "changed damage")
            if receipt:
                require(
                    not closed
                    or (
                        len(acts) > 1
                        and (acts[-1][2] >= 16 if policy == "force" else hp == 0)
                    ),
                    "closed door",
                )
                require(
                    receipt[0] == actor
                    and receipt[2] == stop == after + receipt[1][0] + 1
                    and receipt[3] is True,
                    "missing receipt",
                )
                if not closed:
                    require(receipt[1][1] == 5, "different corner")
            else:
                require(after == stop, "unrecorded waiting")
            if closed:
                rolls = [a[2] for a in acts[1:]]
                require(
                    pairs.setdefault((seed, job[-1], policy), rolls) == rolls,
                    "different rolls for identical acts",
                )
            results.append(
                {
                    "seed": seed,
                    "role": job[2],
                    "name": job[3],
                    "grid": job[4],
                    "repeat": job[5],
                    "plan": policy,
                    "priorTick": tick,
                    "attempts": max(0, len(acts) - 1),
                    "finalWalk": receipt[1][1] if receipt else "",
                    "cost": stop - tick,
                    "delivery": int(bool(receipt)),
                    "rankEligible": False,
                }
            )
    return results


def meta(folder):
    require(
        digest(read("bestiary/bestiary-xmm.json", "/monster/463")) == SOURCE,
        "check Nor",
    )
    return {
        "code": sha(Path(__file__).read_bytes()),
        "inputs": [
            sha(p.read_bytes())
            for p in (
                saved.PUBLIC / "evidence.json",
                saved.PUBLIC / saved.TAPE,
                folder / "witness.json",
            )
        ],
        "rankEligible": False,
    }


def publish(src, folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    receipts = list(collect(src))
    folder.mkdir()
    (folder / "witness.json").write_bytes(encode(receipts) + b"\n")
    table = save(folder, "handoff", report(folder))
    (folder / "evidence.json").write_bytes(
        encode(meta(folder) | {"table": table}) + b"\n"
    )


def verify(folder=PUBLIC):
    doc = json.loads((folder / "evidence.json").read_bytes())
    name, n, h = doc.pop("table")
    require(
        doc == meta(folder)
        and name == "handoff.csv"
        and sha((folder / name).read_bytes()) == h,
        "changed cohort",
    )
    values = report(folder)
    require(
        n == len(values)
        and data(folder / name) == [{k: str(v) for k, v in t.items()} for t in values],
        "changed result",
    )
    return n


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
