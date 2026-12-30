"""When can the party take its first action if the enemy sees a public commitment?
Stop on that turn. No free shot, no decisions about as-yet unplayed combat.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .chapter_trials import named
from .militia_aid import Response, Triage
from .militia_confirm import COUNT, NAMES, SEEDS
from .militia_pressure import advance
from .militia_replay import (
    ARMS,
    SIGNATURE,
    Encounter,
    draw,
    geometry,
    load,
    run,
    tape,
    tasks,
)
from .militia_saves import reserve
from .validation import digest


@dataclass(frozen=True)
class Opening:
    late: str = "waveSpell"
    early: str = "warned"
    ties: bool = True
    advocate: bool = False
    silent: bool = False
    slow: bool = False
    signals: int = 15
    spent: bool = False


CASES = {
    "coordinate": Opening(),
    "one": Opening("waveOne"),
    "pummel": Opening("wave"),
    "conserve": Opening("waveConserve"),
    "separate": Opening(silent=True),
    "charge": Opening(early="earlyClaws"),
    "accept": Opening(early="earlyRisk"),
    "noRead": Opening(signals=0),
    "front": Opening(signals=6),
    "allyTies": Opening(ties=False),
    "guideAdv": Opening(advocate=True),
    "surprised": Opening(slow=True),
    "spent": Opening(spent=True),
}


def sequence(cards, dice, rule):
    # Dex-only control for players. Each Glabrezu shares its group's roll.
    order = []
    for j, c in enumerate(cards):
        r = dice.d(f"initiative/{j}")
        if rule.advocate and j == 2:
            r = max(r, dice.d("initiative/guide"))
        if rule.slow:
            r = min(r, dice.d(f"surprise/{j}"))
        order.append((-(r + c.hand.dex), int(rule.ties), j))
    for i, b in ((4, 11), (5, 6)):
        order.append((-(dice.d(f"initiative/{i}") + b), int(not rule.ties), i))
    return tuple(k for n, p, k in sorted(order))


def world(board, name, rule):
    arm = ARMS[name]
    plan = replace(arm.plan, signal=rule.signals)
    return Encounter(board[plan.board], plan), replace(arm, plan=plan)


def trials(board):
    return {k: (v, world(board, v.late, v), world(board, v.early, v)) for k, v in CASES.items()}


def first(trial, cards, dice):
    rule, late, early = trial
    order = sequence(cards, dice, rule)
    speaker = next(j for j in order if j < 4)
    i, j = order.index(4), order.index(5)
    scene, arm = late if i < j else early
    team = tuple(c.hand for c in cards)
    s = scene.start(team)
    s.reserve = reserve(cards, "spent" if rule.spent else "normal")
    turns = Triage(s, cards, scene.board, dice, Response())
    lead = None
    missed = waves = 0
    casts = 0
    for seat in order:
        if seat == 4:
            scene.run(team, dice, started=s)
            waves += 1
        elif seat == 5:
            # A melee-first pair uses the checked approach from 'distant'
            # and arrives before the dancer. Holding leaves both at range.
            pressure = advance(
                scene,
                cards,
                s,
                dice,
                prefer_spell=arm.stun,
                hold=arm.hold,
                budget=arm.budget,
                coordinate=not rule.silent,
            )
            s.stunned = turns.stunned = pressure.stunned
            waves += 1
            casts = pressure.casts
        elif turns.begin(seat):
            lead = seat
            break
        else:
            missed += 1
            turns.end(seat)
            s.stunned = turns.stunned
            if missed == 4:
                break
    before = order.index(speaker)
    require((missed == 4) == (lead is None) and waves >= before, "skipped turn")
    return {
        "partyFirst": int(before == 0),
        "oneFirst": int(before == 1),
        "bothFirst": int(before == 2),
        "danceFirst": int(i < j and before == 2),
        "guideAlone": int(speaker == 2 and order[1:3] in ((4, 5), (5, 4))),
        "personal": int(lead == 0),
        "guard": int(lead == 1),
        "guide": int(lead == 2),
        "fourth": int(lead == 3),
        "withTurn": int(lead is not None),
        "misses": missed,
        "enemyGroups": waves,
        "none": int(lead is None),
        "noneBoth": int(lead is None and before == 2),
        "noneOne": int(lead is None and before == 1),
        "regained": int(lead is None and turns.disabled() != 15),
        "still": int(lead is None and turns.disabled() == 15),
        "casts": casts,
        "down": s.down().bit_count(),
        "downAll": int(s.down() == 15),
    }


def classify(team, panels, active, batch, n=COUNT):
    sets = {mode: trials(panels[mode]) for mode in active}
    stats = {(mode, k): Counter() for mode in sets for k in CASES}
    for i in range(n):
        seed = batch * 10000 + i
        cards = draw(team, seed)
        dice = tape(seed)
        for mode, choices in sets.items():
            for k, trial in choices.items():
                stats[mode, k].update(first(trial, cards, dice))
    return [
        {**named(team[0]), "grid": mode, "case": k, "batch": batch, "count": n, **values}
        for (mode, k), values in stats.items()
    ]


def edge(team, layouts):
    arm = ARMS["waveSpell"]
    arm = replace(arm, triage=replace(arm.triage, order=(0, 1, 3, 2)))
    scene = Encounter(layouts[arm.plan.board], arm.plan)
    out = []
    for b in SEEDS:
        for i in range(COUNT):
            seed = b * 10000 + i
            group = draw(team, seed)
            v = run(scene, arm, group, tape(seed), trace=True)
            if not v["noneReady"]:
                continue
            out.append(
                {
                    "seed": seed,
                    "hp": v["remaining"][0],
                    "wis": group[0].hand.entry.seat.wis_save,
                    "level": group[0].fighter,
                    "uses": len(v["interventions"]),
                    **{
                        k: tape(seed).d(k)
                        for k in ("dance/0", "indomitable/dance/0", "again/0", "indomitable/again/0")
                    },
                }
            )
    return out


def worker(args):
    root, body, casts, hands, prices, out = map(Path, args[:6])
    i, n = map(int, args[6:])
    cards = load(root, body, casts, hands, prices, SIGNATURE)
    panels, choice = geometry.build()
    active = [k for k in panels if k not in choice["quarantined"]]
    selected = [(t, b) for t in tasks(cards) if t[0][0] in NAMES for b in SEEDS]
    rows = [v for t, b in selected[i::n] for v in classify(t, panels, active, b)]
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")
    if not i:
        fighter = next(t for t, b in selected if t[0][0] == "Fighter" and t[0][-1] == "Ref")
        (out / "edge.json").write_text(json.dumps(edge(fighter, panels[choice["primary"]])), encoding="utf8")


def execute(files, n):
    out = Path(files[-1])
    require(not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external work only")
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (sys.executable, "-B", "-m", "strength.adventure.militia_order", "part", *files, str(i), str(n)),
            timeout=1500,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(not r.exitcode, str(r.stderr[-800:]))
    data = sorted(
        (t for i in range(n) for t in json.loads((out / f"{i}.json").read_bytes())),
        key=lambda t: (t["identity"], t["anchor"], t["grid"], t["case"], t["batch"]),
    )
    (out / "order.json").write_text(json.dumps(data), encoding="utf8")
    print(len(data), digest([data, json.loads((out / "edge.json").read_bytes())]))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(sys.argv[1:7], int(sys.argv[7]))
