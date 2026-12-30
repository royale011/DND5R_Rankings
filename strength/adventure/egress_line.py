"""Can the same lookout occupy the same rung but free the shared line?
Keep both earlier treatments as controls and count actual retargeting.
"""

import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .egress_choice import Steps, Watch
from .egress_trials import (
    CUES,
    Brief,
    basecases,
    boards,
    people,
    readout,
    replay,
    trace,
)
from .station_trials import dispatch

ARMS = {
    "floor": Steps(inspect=False),
    "wait": Steps(watch=True),
    "yield": Steps(watch=True),
    "healOnly": Steps(ranged=True),
    "handover": Steps(ranged=True),
    "safeOnly": Steps(80, "safe", "limit", inspect=False),
}
EXTRA = (
    "opposed",
    "passed",
    "leadAttacks",
    "buddyAttacks",
    "leadRolls",
    "afterSight",
    "afterSwitch",
    "afterHeal",
    "onRope",
    "leadHarm",
    "buddyHarm",
    "sawMoving",
    "asked",
    "clash",
)


class Handoff(Watch):
    def start_escape(self):
        self.extra = Counter()
        self.recorded = []
        return super().start_escape()

    def attend(self, p):
        was = self.stationed
        super().attend(p)
        if was or not self.stationed or not p.awake:
            return
        self.extra["sawMoving"] = int(not self.exit["watchDown"])
        if not self.knot or self.line != p.i:
            return
        self.extra["opposed"] = 1
        if self.style not in ("yield", "handover"):
            return
        # Same square. A notched handhold instead of taking the whole
        # rope. No free second roll after a failure, no invented line.
        roll = self.roll(f"support/switch/{p.i}")
        c = p.h.entry.seat.actor["Athletics"]
        if max(roll, c.floor) + c.modifier >= 12:
            self.extra["passed"] = 1
            self.line = None
            self.holding_line = False
            p.climbing = True
        self.recorded.append([self.turn, "hold", roll, c.modifier, c.floor, self.extra["passed"]])

    def move(self, p):
        checks = self.steps["attemptClimb"]
        pos = p.pos
        if p.i == self.lead and self.stationed and p.awake and p.pos[2] == 85 and self.line == self.observer:
            self.extra["onRope"] += 1
        super().move(p)
        if p.i == self.lead and self.steps["attemptClimb"] > checks:
            self.extra["leadRolls"] += 1
            if self.stationed:
                self.extra["afterSight"] += 1
            if self.extra["passed"]:
                self.extra["afterSwitch"] += 1
        if self.stationed and p.i == self.lead and pos != p.pos:
            self.recorded.append([self.turn, "descent", pos, p.pos])

    def contest(self, p, q, key, tool, face, crit, score, hit):
        if self.ready_below and str(p.i).startswith("guard/") and key.startswith(("sentinel/", "following/")):
            self.extra["leadAttacks" if q.i == self.lead else "buddyAttacks"] += 1
            self.extra["afterHeal"] += int(self.track["rescued"] > 0)
        return super().contest(p, q, key, tool, face, crit, score, hit)

    def wound(self, p, harm, key, kind):
        hp = p.hp
        super().wound(p, harm, key, kind)
        if self.ready_below and kind == "fist":
            self.extra["leadHarm" if p.i == self.lead else "buddyHarm"] += hp - p.hp


def trial(game, pre, prior):
    base = deepcopy(game)
    base.again = []
    base.waiting = False
    replay(base, pre)
    require(base.waiting, "no decision")
    i, j = prior[0][-3] - 1, prior[0][-2] - 1
    fixed = [base.shaft, base.mouth, *[x for p in base.party for x in (p.card, p.profile, p.h, p.aid)]]
    result = []
    for cue in CUES:
        panel = []
        for tag, rules in ARMS.items():
            q = deepcopy(base, {id(x): x for x in fixed})
            q.used_before = len(q.party[j].used)
            q.response = cue
            q.style = tag
            q.rule_set = rules
            v, _ = trace(q, "ordinary", Brief(), q.hero, i, j, 1, "signal")
            keys = readout(q, v, q.used_before)
            q.extra["asked"] = int(q.call)
            q.extra["clash"] = int(q.noise)
            panel.append([keys, [q.extra[t] for t in EXTRA], q.recorded if q.extra["opposed"] else []])
        result.append(panel)
    return pre, i, j, result


def work(args):
    *folders, health, books, source, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    cases = {r[0]: r for r in basecases("six") + basecases("four")}
    result = []
    for seed, k, m, records in json.loads(source.read_bytes())[i::n]:
        if m not in maps:
            continue
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        game = Handoff(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        game.cautious = True
        game.enter()
        result.append([seed, k, m, [trial(game, pre, prior) for pre, *prior in records]])
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("egress_line", sys.argv[1:-1], int(sys.argv[-1]))
