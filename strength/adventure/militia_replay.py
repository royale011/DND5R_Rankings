"""Seed-matched variations of one assault and the first possible responses."""

import json
import sys
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import militia_positions as geometry
from .abveku import GUARD, Encounter, Plan, tape
from .chain_catalog import require
from .chapter_hands import helpers
from .landro_return import Stream, weights
from .militia_aid import Response, Triage
from .militia_hands import Aid, load
from .militia_pressure import advance
from .militia_saves import reserve
from .validation import digest

SIGNATURE = "f7b900e1e64ffbc9570387372f114158b48f535e375da1f2ae89f3fa767efe0e"
BATCHES = (912011, 912013)
COUNT = 128


@dataclass(frozen=True)
class Arm:
    plan: Plan = field(default_factory=Plan)
    triage: Response = field(default_factory=Response)
    follow: bool = False
    counter: bool = True
    stun: bool = False
    first_pair: bool = False
    hold: bool = False
    budget: int = 2
    coordinate: bool = True
    intervention: str = "normal"

    def __post_init__(self):
        require(
            type(self.budget) is int and 0 <= self.budget <= 2 and type(self.coordinate) is bool,
            "invalid communication or daily budget",
        )
        require(
            not (self.follow and self.first_pair) and (not self.hold or self.first_pair),
            "one turn per monster",
        )
        if self.first_pair:
            require(
                self.plan.board == "packed-" + ("distant" if self.hold else "closed"),
                "different placement after moving",
            )


MAIN = Arm()
WAVE = replace(MAIN, follow=True)
LINE = Plan(board="packed-left")
CROWD = Plan(board="packed-both")
AGGRESSIVE = replace(CROWD, risk="accept")
ARMS = {
    "old": Arm(Plan(shift=False, continue_swings=False)),
    "continue": Arm(Plan(shift=False)),
    "react": MAIN,
    "guideOnly": Arm(Plan(signal=6)),
    "noSigns": Arm(Plan(signal=0)),
    "last": Arm(Plan(order="after")),
    "staged": Arm(Plan(approach="look")),
    "noStep": Arm(Plan(approach="look", allow_move=False)),
    "exposed": Arm(Plan(board="exposed-distant")),
    "spread": Arm(Plan(board="spread-distant")),
    "left": Arm(LINE),
    "leftRisk": Arm(replace(LINE, risk="accept")),
    "crowd": Arm(CROWD),
    "crowdRisk": Arm(AGGRESSIVE),
    "resist": Arm(replace(AGGRESSIVE, magic=True)),
    "wave": WAVE,
    "waveFixed": Arm(Plan(shift=False), follow=True),
    "waveSpent": replace(WAVE, intervention="spent"),
    "waveSelf": replace(WAVE, intervention="self"),
    "waveSpellSpent": replace(WAVE, stun=True, intervention="spent"),
    "waveSpellSelf": replace(WAVE, stun=True, intervention="self"),
    "waveNoSigns": Arm(Plan(signal=0), follow=True),
    "waveLast": Arm(Plan(order="after"), follow=True),
    "waveLate": replace(WAVE, triage=Response(order=(1, 2, 3, 0))),
    "waveNoAid": replace(WAVE, triage=Response(aid=False)),
    "waveCrowd": Arm(CROWD, follow=True),
    "waveRisk": Arm(AGGRESSIVE, follow=True),
    "waveConserve": replace(WAVE, budget=0),
    "waveOne": replace(WAVE, stun=True, budget=1),
    "waveSilent": replace(WAVE, stun=True, coordinate=False),
    "waveSpell": replace(WAVE, stun=True),
    "waveSpellBlind": Arm(Plan(signal=0), follow=True, stun=True),
    "noCounter": replace(WAVE, stun=True, counter=False),
    "waveSpellLast": Arm(Plan(order="after"), follow=True, stun=True),
    "waveSpellRisk": Arm(AGGRESSIVE, follow=True, stun=True),
    "earlyClaws": Arm(Plan(board="packed-closed"), first_pair=True),
    "earlyRisk": Arm(Plan(board="packed-closed", risk="accept"), first_pair=True),
    "warned": Arm(first_pair=True, hold=True),
    "warnedNoCounter": Arm(first_pair=True, hold=True, counter=False),
}


def tasks(cards):
    middle = tuple(map(Aid, helpers()))
    for (key, role, var, level), options in sorted(cards.items()):
        require(level == 13, "wrong level")
        for anchor in ("Ref", "Bard"):
            other = cards[anchor, "replacement" if anchor == "Ref" else "base", "", 13]
            yield (key, role, var, anchor), weights(options), middle, weights(other)


def draw(task, seed):
    _, choices, middle, others = task
    s = Stream(seed)
    return s.hand(choices, 0), *middle, s.hand(others, 3)


def run(scene, arm, team, dice, *, trace=False):
    party = tuple(c.hand for c in team)
    pressure = None
    started = scene.start(party)
    started.reserve = reserve(team, arm.intervention)
    if arm.first_pair:
        pressure = advance(
            scene,
            team,
            started,
            dice,
            allow_counter=arm.counter,
            prefer_spell=arm.stun,
            budget=arm.budget,
            coordinate=arm.coordinate,
            hold=arm.hold,
        )
        started.stunned = pressure.stunned
    already = started.down()
    state = scene.run(party, dice, started=started)
    claw_down = state.down() & ~already
    first = state.attacks[0].target if state.attacks else None
    after = state.frozen
    friends = state.friends
    if arm.follow:
        pressure = advance(
            scene,
            team,
            state,
            dice,
            allow_counter=arm.counter,
            prefer_spell=arm.stun,
            budget=arm.budget,
            coordinate=arm.coordinate,
        )
    stun = pressure.stunned if pressure else 0
    down = state.down()
    lost = (down | after | stun).bit_count()
    reaction = sum(not p.reaction for p in state.people)
    t = Triage(state, team, scene.board, dice, arm.triage, stun).play()
    pending = state.down()
    used = sum(len(p.uses) for p in state.people)
    for j, p in enumerate(state.people):
        require(p.pact + sum(p.slots) + len(p.uses) == p.h.pact + sum(p.h.slots), "double payment")
    vulnerable = not (already >> GUARD & 1) and not (after >> GUARD & 1) and bool(after & 13)
    interventions = state.reserve.events if state.reserve else ()
    out = {
        "rerolls": sum(x[0] == "reroll" for x in interventions),
        "flashes": sum(x[0] == "flash" for x in interventions),
        "allyFlash": sum(x[0] == "flash" and x[2] != 0 for x in interventions),
        "changedSave": sum(x[3] for x in interventions),
        "guardResistsOtherFails": int(vulnerable and arm.plan.order == "before"),
        "switchOnSave": int(
            first is not None
            and first != GUARD
            and vulnerable
            and arm.plan.order == "before"
            and after >> first & 1
        ),
        "changeOnFall": state.attacks_after_down,
        "firstHero": int(first == 0),
        "firstGuard": int(first == 1),
        "firstGuide": int(first == 2),
        "firstFourth": int(first == 3),
        "attacks": len(state.attacks),
        "crits": sum(x.critical for x in state.attacks),
        "step": sum(x.moved for x in state.attacks),
        "dancerDown": claw_down.bit_count(),
        "guardDown": claw_down >> 1 & 1,
        "dancerOwn": claw_down & 1,
        "dancerOthers": (claw_down & 14).bit_count(),
        "friendsHit": state.exposed.bit_count(),
        "friendsLost": friends.bit_count(),
        "down": down.bit_count(),
        "guardAfter": (down >> 1) & 1,
        "earlyDown": already.bit_count(),
        "alliesMiss": pressure.skipped if pressure else 0,
        "souls": pressure.soul_cost if pressure else 0,
        "leyline": pressure.free_casts if pressure else 0,
        "preStun": state.stunned.bit_count(),
        "own": down & 1,
        "others": (down & 14).bit_count(),
        "any": int(bool(down)),
        "alone": int(down.bit_count() == 3),
        "allDown": int(down == 15),
        "allDisabled": int(lost == 4),
        "acted": t.acted.bit_count(),
        "ownActed": t.acted & 1,
        "othersActed": (t.acted & 14).bit_count(),
        "recoveredAction": t.saved_actions.bit_count(),
        "revived": t.revived.bit_count(),
        "cured": t.restored.bit_count(),
        "pending": pending.bit_count(),
        "noActions": int(not t.acted),
        "readyAfter": 4 - t.disabled().bit_count(),
        "ownReady": int(not t.disabled() & 1),
        "noneReady": int(t.disabled() == 15),
        "missedButReady": int(not t.acted and t.disabled() != 15),
        "pummels": pressure.punches if pressure else 0,
        "slowed": pressure.slowed.bit_count() if pressure else 0,
        "lives": sum(9 - p.lives for p in state.people if p.h.nine_lives),
        "reaction": reaction,
        "slots": used,
        "pool": sum(c.pool - u for c, u in zip(team, t.lay, strict=True)),
        "origin": sum(c.initiate and not left for c, left in zip(team, t.initiate, strict=True)),
        "stunned": stun.bit_count(),
        "counter": pressure.attempts if pressure else 0,
        "prevented": pressure.blocked if pressure else 0,
        "pincers": len(pressure.strikes) if pressure else 0,
        "hostileSpells": pressure.casts if pressure else 0,
    }
    if trace:
        out.update(
            interventions=interventions,
            firstFrozen=after,
            attackLog=[list(x) for x in state.attacks],
            left=state.movement,
            afterDance=claw_down,
            injured=down,
            costs=[p.uses for p in state.people],
            stillStunned=t.stunned,
            stillFrozen=state.frozen,
            disabledAfter=t.disabled(),
            response=t.ops,
            actedMask=t.acted,
            remaining=[p.hp for p in state.people],
        )
    return out


def setups(boards):
    # Reuse a result only after checking every cell and distance used by either policy.
    scenes = {}
    alias = {}
    for mode, layouts in boards.items():
        for key, arm in ARMS.items():
            name = mode + "/" + key
            board = layouts[arm.plan.board]
            if mode == "alternating" and "square" in boards and board == boards["square"][arm.plan.board]:
                alias[name] = "square/" + key
            else:
                scenes[name] = (Encounter(board, arm.plan), arm)
    return scenes, alias


def sample(task, scenes, count=COUNT):
    choices, alias = scenes
    results = []
    for b in BATCHES:
        sums = {k: Counter() for k in choices}
        for j in range(count):
            seed = b * 10000 + j
            team = draw(task, seed)
            dice = tape(seed)
            for name, (scene, arm) in choices.items():
                sums[name].update(run(scene, arm, team, dice))
        sums.update({k: sums[ref] for k, ref in alias.items()})
        results.append((b, sums))
    return task[0], results


def worker(args):
    root, body, casts, original, extra, folder = map(Path, args[:6])
    i, n = map(int, args[6:])
    data = load(root, body, casts, original, extra, SIGNATURE)
    panels, selected = geometry.build()
    scenes = setups({k: v for k, v in panels.items() if k not in selected["quarantined"]})
    work = list(tasks(data))[i::n]
    results = [sample(t, scenes) for t in work]
    (folder / f"{i}.json").write_text(json.dumps(results), encoding="utf8")


def execute(root, body, casts, original, extra, out, n):
    require(not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external work only")
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.militia_replay",
                "part",
                *map(str, (root, body, casts, original, extra, out, i, n)),
            ),
            timeout=2700,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-800:]))
        print(r.key, "ok", flush=True)
    result = sorted(x for j in range(n) for x in json.loads((out / f"{j}.json").read_bytes()))
    require(len(result) == len({tuple(x[0]) for x in result}) == 1096, "incomplete pairs")
    (out / "sums.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf8")
    print(digest(result))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(*map(Path, sys.argv[1:7]), int(sys.argv[7]))
