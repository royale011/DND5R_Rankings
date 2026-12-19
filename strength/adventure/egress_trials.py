"""Replay only signed posts. All other openings remain in each job's denominator."""

import json
import sys
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .egress_field import Policy, Relief, boards
from .rally_knowledge import Brief
from .rally_response import CONTROLS
from .rally_trials import FIELDS, basecases, people, replay, trace
from .station_trials import dispatch
from .validation import digest

CUES = ("distress", "quietCall")
POLICIES = {
    "prior": Policy(legacy=True),
    "floor": Policy(),
    "openFloor": Policy(exposed=True),
    "tenth": Policy(80, "safe", "regular", deadline=10),
    "spare": Policy(leave="safe"),
    "press": Policy(leave="risk"),
    "low": Policy(75, "safe"),
    "high": Policy(80, "safe"),
    "expose": Policy(80, "safe", exposed=True),
    "exposedCheck": Policy(80, "safe", "regular", exposed=True),
    "lowOpen": Policy(75, "safe", exposed=True),
    "stay": Policy(80, "hold"),
    "highPress": Policy(80, "risk"),
    "check": Policy(80, "safe", "regular"),
    "safeOnly": Policy(80, "safe", "limit"),
    "checkGround": Policy(0, "safe", "regular"),
}
OUTPUT = (
    "delivered",
    "returned",
    "acquired",
    "outside",
    "dead",
    "passed",
    "totalSlots",
    "firstLift",
    "sawDown",
    "couldAct",
    "rescued",
    "actedAfter",
    "postDeath",
    "postSafe",
    "leadLost",
    "buddyLost",
    "leadSafe",
    "buddySafe",
    "earlyEnemy",
    "beforeMove",
    "paidAid",
    "slipped",
    "missedClimb",
    "turned",
)
OBS = (
    "initialHP",
    "hurt",
    "hadRope",
    "climbSpeed",
    "feather",
    "slots",
    "stageTry",
    "staged",
    "failedStage",
    "noRoom",
    "planned",
    "now",
    "immediate",
    "free",
    "margin",
    "spare",
    "haveFeather",
    "injured",
    "cue",
    "decisionTurn",
    "declined",
    "up",
    "upTurn",
    "needsCare",
    "left",
    "noAction",
    "noMove",
    "obstruction",
    "disengage",
    "exposedExit",
    "attemptLeave",
    "jump",
    "failedReturn",
    "sameTurn",
    "opportunity",
    "oaHit",
    "oaDown",
    "shield",
    "windows",
    "afterCare",
    "rungRisk",
    "fell",
    "caughtFall",
    "dropped",
    "hitRounds",
    "damage",
    "lowerAid",
    "leadFell",
    "forcedOverlap",
    "recoverBeforeLeave",
    "dropAfter",
    "ownOutTurn",
    "leadOutTurn",
    "returnedAfterAid",
    "bothOut",
    "wasHelper",
    "aidRank",
    "featherCost",
    "postBoth",
)
KEYS = (*OUTPUT, *OBS)


def select(folder, out):
    pins = json.loads(Path(__file__).with_name("rally_sources.json").read_bytes())
    data = json.loads((folder / "response/sums.json").read_bytes())
    require(
        not out.exists() and digest(data) == pins["runs"]["response"], "unexpected panel or existing target"
    )
    clean = []
    for seed, k, m, series in data:
        chosen = []
        for pre, arms in series:
            obs = dict(arms).get("ordinary")
            if obs:
                v = [obs[CONTROLS.index(c)][0] for c in CUES]
                require(all(x[-1] == 1 and x[-3:] == v[0][-3:] for x in v), "nonuniform posting")
                chosen.append([pre, *v])
        if chosen:
            clean.append([seed, k, m, chosen])
    out.write_text(json.dumps(clean, separators=(",", ":")))
    print(len(clean), digest(clean))


class Run(Relief):
    def move(self, p):
        super().move(p)
        if p.i in self.out:
            self.exit["ownOutTurn" if p.i == self.observer else "leadOutTurn"] = self.turn

    def escape_run(self):
        require(self.plan_name == "walk", "not a physical exit")
        if self.rule_set.deadline == 10:
            self.plan_name = "tenth"
        return super().escape_run()


def readout(g, v, used):
    result = dict(zip(FIELDS, v, strict=True))
    helper = g.party[g.observer]
    record = g.exit
    record["recoverBeforeLeave"] = int(bool(record["first"] and record["sameTurn"]))
    record["dropAfter"] = int(bool(record["dropped"] and result["rescued"]))
    record["bothOut"] = result["buddySafe"] * result["leadSafe"]
    record["postBoth"] = record["bothOut"] * int(result["rescued"] > 0)
    record["returnedAfterAid"] = result["buddySafe"] * int(result["rescued"] > 0)
    record["wasHelper"] = int(g.observer == g.hero)
    record["aidRank"] = sum(
        n
        for name, n in helper.used[used:]
        if name in ("Healing Word", "Cure Wounds", "Mass Healing Word", "Heal")
    )
    record["featherCost"] = sum(1 for name, n in helper.used[used:] if name == "Feather Fall")
    require(
        result["posted"] and not result["portal"] and record["slots"] >= sum(helper.slots), "unexpected aid"
    )
    return [result[key] for key in OUTPUT] + [record[key] for key in OBS]


def run(game, pre, observations, policies=POLICIES):
    base = deepcopy(game)
    base.again = []
    base.waiting = False
    replay(base, pre)
    require(base.waiting, "missing pre-removal decision")
    first, second = observations
    i, j = first[-3] - 1, first[-2] - 1
    require(i != j and i >= 0 and j >= 0 and first[-3:] == second[-3:], "unknown responder")
    fixed = [base.shaft, base.mouth, *[x for p in base.party for x in (p.card, p.profile, p.h, p.aid)]]
    output = []
    for cue, prior in zip(CUES, observations, strict=True):
        arms = []
        for name, rule in policies.items():
            q = deepcopy(base, {id(x): x for x in fixed})
            q.used_before = len(q.party[j].used)
            q.response = cue
            q.rule_set = rule
            values, events = trace(q, "ordinary", Brief(), q.hero, i, j, 1, "signal")
            if name == "prior":
                require(
                    values == prior,
                    "original result changed: "
                    + str([(key, v, p) for key, v, p in zip(FIELDS, values, prior, strict=True) if v != p]),
                )
            subset = readout(q, values, q.used_before)
            log = (
                [q.diary, events]
                if name in ("prior", "floor", "high", "check", "press", "expose", "safeOnly") and q.diary
                else []
            )
            arms.append([subset, log])
        output.append(arms)
    return [pre, i, j, output]


def work(args):
    study = args[0]
    *folders, health, books, source, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    cases = {r[0]: r for r in basecases("six") + basecases("four")}
    samples = json.loads(source.read_bytes())
    if study == "pilot":
        samples = samples[::71]
    else:
        require(study == "all", "unknown sample")
    result = []
    for seed, k, m, records in samples[i::n]:
        if m not in maps:
            continue
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        g = Run(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        g.cautious = True
        g.enter()
        try:
            result.append([seed, k, m, [run(g, pre, prior) for pre, *prior in records]])
        except Exception as error:
            raise ValueError((seed, k, m, str(error))) from error
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    elif sys.argv[1] == "select":
        select(*map(Path, sys.argv[2:]))
    else:
        dispatch("egress_trials", sys.argv[1:-1], int(sys.argv[-1]))
