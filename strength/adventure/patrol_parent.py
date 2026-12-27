"""An opportunity can invalidate an earlier run even if the final scores agree.

This diagnostic is restricted to the signed L13 patrol. It shares only
the measured return from attempt(), never a party state for a later quest.
"""

import json
import sys
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import capacity_python as warm
from strength.adventure import light_patrol as light
from strength.adventure import (
    relay_profile,
    roles_actions,
    roles_defence,
    roles_loadout,
)
from strength.adventure import volunteer_rescue as patrol
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

SELECTED = {
    "Monk/Warrior of the Open Hand/XPHB": "Monk",
    "Ranger/Hunter/XPHB": "Ranger",
    "Fighter/Champion/XPHB": "Fighter",
}
EMPTY = "closed"
HERE = Path(patrol.__file__).parent
SOURCE_NAMES = (
    "roles_loadout",
    "roles_defence",
    "roles_actions",
    "roles_engine",
    "volunteer_crew",
    "volunteer_rescue",
    "volunteer_post",
    "volunteer_ledger",
    "relay_profile",
    "secure_features",
    "roles_rescue",
    "sortie_snapshot",
    "light_patrol",
)


def scope():
    return {n: sha((HERE / (n + ".py")).read_bytes()) for n in SOURCE_NAMES}


def compatible(left, right, cost, a, b):
    return (
        left._replace(school="") == right._replace(school="")
        and a == b
        and cost[relay_profile.key(left)] == cost[relay_profile.key(right)]
    )


def rule(key, same, events):
    if key not in SELECTED:
        return "unreviewed"
    if not same:
        return "card"
    if key == "Fighter/Champion/XPHB":
        return "initiative"
    if not events or events.get("observed") != 1:
        return "unmeasured"
    if key == "Monk/Warrior of the Open Hand/XPHB":
        # An unused healing resource is still part of a fort's handoff
        # digest. Never transplant the parent inventory or its counters.
        if events.get("fort"):
            return "custody"
        return "heal" if events.get("heal") else EMPTY
    if key == "Ranger/Hunter/XPHB":
        if events.get("defence"):
            return "defence"
        if events.get("slay"):
            return "slay"
        return EMPTY
    return "unreviewed"


@contextmanager
def track(slot):
    score = Counter()
    turn0 = roles_actions.Actions.player_turn
    strike0 = roles_actions.Actions.on_hit
    defence0 = roles_defence.Defence.resolved

    def turn(g, p):
        if p.i == slot and roles_loadout.is_pc(p):
            score["turn"] += 1
            if p.awake and p.bonus and p.hp * 2 <= p.life.maximum:
                score["heal"] += 1
        return turn0(g, p)

    def strike(g, p, q, key, tool, *rest, **kwargs):
        if p.i == slot and roles_loadout.is_pc(p) and tool and q.hp < q.life.maximum:
            score["slay"] += 1
        return strike0(g, p, q, key, tool, *rest, **kwargs)

    def resolved(g, p, q, key, tool, face, hit):
        if q.i == slot and hit and roles_loadout.is_pc(q):
            score["defence"] += 1
        return defence0(g, p, q, key, tool, face, hit)

    with (
        patch.object(roles_actions.Actions, "player_turn", turn),
        patch.object(roles_actions.Actions, "on_hit", strike),
        patch.object(roles_defence.Defence, "resolved", resolved),
    ):
        yield score


def measure(src, output):
    require(
        digest(scope())
        == "819573b3487b3be5e34c0e073757c0f6c77f6d7422be1e99eed33fbe3454275c",
        "review activation rules again",
    )
    require(
        not output.exists() and not output.resolve().is_relative_to(ROOT.resolve()),
        "empty external destination",
    )
    output.mkdir(parents=True)
    cfg, pool, table, expected = light.load(src)
    indices = {key[0]: i for i, key in enumerate(cfg[0])}
    require(len({table[i][0] for i in range(572)}) == 572, "missing starts")

    def run(case):
        seed = case[0]
        jobs, opt, panels, cost = config
        crew, slot = patrol.base.groups.crew(case, opt)
        hands = list(patrol.led.assigned(case, pool))
        now = time.process_time

        def play(idx, mode):
            key, h, pack = hands[idx]
            crew[slot] = jobs[key][h][0]
            return patrol.attempt(
                tuple(crew), slot, seed, mode, key, cost, panels[mode], pack, "respond"
            )

        decisions = []
        # Do not use the archived children to make any replay decision.
        for role, parent in SELECTED.items():
            ix = indices[role]
            base = indices[parent]
            key, x, left = hands[ix]
            owner, y, right = hands[base]
            require(key[0] == role and owner[0] == parent, "changed slots")
            a = jobs[key][x][0]
            b = jobs[owner][y][0]
            require(
                roles_loadout.choose(role, a) == roles_loadout.SUBS[role],
                "unknown form",
            )
            for m, mode in enumerate(sorted(panels)):
                prep = now()
                with track(slot) as seen:
                    old = play(base, mode)
                if old[1] and old[1][2] is not None:
                    seen["fort"] += 1
                seen["observed"] = 1
                prep = now() - prep

                def lookup(
                    a=a,
                    b=b,
                    left=left,
                    right=right,
                    role=role,
                    seen=seen,
                    old=old,
                    ix=ix,
                    mode=mode,
                ):
                    start = now()
                    same = compatible(a, b, cost, left, right)
                    label = rule(role, same, seen)
                    result = old if label == EMPTY else play(ix, mode)
                    return same, label, result, now() - start

                def fresh(ix=ix, mode=mode):
                    start = now()
                    direct = play(ix, mode)
                    return direct, now() - start

                if (seed + m) % 2:
                    same, label, result, fast = lookup()
                    direct, cold = fresh()
                else:
                    direct, cold = fresh()
                    same, label, result, fast = lookup()
                decisions.append(
                    (
                        ix,
                        base,
                        m,
                        x,
                        y,
                        mode,
                        role,
                        same,
                        label,
                        old,
                        result,
                        direct,
                        dict(seen),
                        [round(x * 1e6) for x in (prep, fast, cold)],
                    )
                )
        # Reference outcomes are unsealed only after every classification.
        before, archive = json.loads(expected[seed])
        require(seed == before, "crossed seeds")
        rows = []
        for (
            ix,
            base,
            m,
            x,
            y,
            mode,
            role,
            same,
            label,
            old,
            result,
            direct,
            seen,
            times,
        ) in decisions:
            require(
                encode([y, mode, old]) == encode(archive[2 * base + m]),
                "unexpected parent",
            )
            require(
                encode([x, mode, direct]) == encode(archive[2 * ix + m]),
                "changed child",
            )
            require(
                encode(result) == encode(direct),
                f"failed reuse {role} {seed} {mode} {label}",
            )
            rows.append(
                [
                    role,
                    mode,
                    label,
                    seen,
                    same,
                    digest(old),
                    digest(direct),
                    digest(result),
                    times,
                ]
            )
        (output / f"{seed}.json").write_bytes(encode(rows))
        return len(rows), [seed, digest([r[:-1] for r in rows])]

    with light.lean(cfg) as config:
        report = warm.run("probe", table, run)
    print(report["seconds"], sum(t["count"] for t in report["items"]), flush=True)
    (output / "proof.json").write_bytes(encode(report))


if __name__ == "__main__":
    measure(Path(sys.argv[1]), Path(sys.argv[2]))
