"""Re-enter the *same* clear-but-unmet S3 state. Keep alternatives disjoint."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import fort_company as company
from . import fort_trials as trial
from .chain_catalog import require
from .fort_map import STONE, shortest
from .landro_return import Stream
from .militia_replay import tasks
from .station_trials import dispatch

CAP = 100
METHODS = ("force", "ray", "strike", "key")
FIELDS = (
    "replayed",
    "noCommander",
    "noApproach",
    "closed",
    "noLocksmith",
    "testedLock",
    "readyForce",
    "spentLock",
    "hp",
    "force1",
    "force10",
    "firstTen",
    "fallback",
    "physical",
    "allOptions",
    "rayRank",
    "triedStrike",
    "firstAvailableRounds",
    *METHODS,
    *(k + "Rounds" for k in METHODS),
)


def test_force(game, choices):
    # After cooperation with S3. The remaining lock on this larger stone
    # door uses XDMG p.64. No Help, key or resources assumed.
    candidates = []
    for q, walk in choices:
        bonus = q.aid.hand.entry.seat.actor["Athletics"]
        if bonus.modifier + 20 >= 25:
            candidates.append((bonus.modifier, bonus.floor, -walk, -q.i))
    if not candidates:
        return False, 0, 0
    modifier, floor, move, who = max(candidates)
    for n in range(1, CAP + 1):
        if max(floor, game.roll(f"push/{-who}/{n}")) + modifier >= 25:
            return True, n, n - move
    return True, 0, 0


def test_ray(choices):
    # A separate branch from the same paid end state. One casting
    # actually consumes the slot here, never in the other approaches.
    for q, walk in sorted(choices, key=lambda pair: pair[1]):
        if q.rage or "Disintegrate" not in q.available:
            continue
        q.spent = False
        paid = q.pay("Disintegrate", 6)
        if paid:
            q.check()
            return paid, walk + 1
    return 0, 0


def test_strike(game, choices):
    # Permission to damage the building is an independent assumption.
    # Restrict the test to a held melee club, mace, or quarterstaff.
    viable = [(h, t) for h, t in choices if h.card.close.name in {"Club", "Mace", "Quarterstaff"}]
    if not viable:
        return False, 0
    h, walk = max(viable, key=lambda pair: (pair[0].card.close.hit, -pair[1]))
    left = game.room.gate.hp
    tool = h.card.close
    for n in range(1, CAP + 1):
        key = f"stone/{h.i}/{n}"
        face = game.roll(key)
        if face == 20 or face != 1 and face + tool.hit >= 17:
            left -= max(
                0, game.total(key + "/damage", tool.count * (1 + (face == 20)), tool.faces) + tool.flat
            )
            if left <= 0:
                return True, n + walk
    return True, 0


def examine(g, row):
    require(
        row["clear"] and not row["met"] and not g.station.active and g.station.defeated.issuperset(g.enemy),
        "not ready",
    )
    out = Counter(replayed=1)
    if not g.soldiers[0].hp:
        out["noCommander"] = 1
        return out
    # The bounded post-combat loop settles death saves. Do not freeze
    # someone still rolling them for a long access attempt.
    if any(h.life.dying for h in g.party) or any(t.dying for t in g.soldiers):
        out["noApproach"] = 1
        return out
    choices = []
    for h in g.party:
        if not h.awake:
            continue
        path = shortest(g.mode, h.pos, 1, STONE, 1, 5, limit=g.path_limit - 20, floor=g.floor)
        if path:
            choices.append((h, (path[1] + h.speed - 1) // h.speed + int(h.life.prone)))
    if not choices or not g.room.gate.blocked:
        out["noApproach"] = 1
        return out
    out["closed"] = 1
    out["hp"] = g.room.gate.hp
    tools = [h.aid.hand.entry.seat.lock() for h, _ in choices]
    out["noLocksmith"] = int(not any(tools))
    out["testedLock"] = int(bool(any(tools)))
    # Recover attempts even on a 10-roll failure. No new lock roll is granted.
    out["spentLock"] = sum("/lock/" in key for key, n in g.dice.cache if n == 20)
    g.owner = "access"
    ready, attempt, t_force = test_force(g, choices)
    out["readyForce"] = int(ready)
    out["force1"] = int(attempt == 1)
    out["force10"] = int(1 <= attempt <= 10)
    out["firstTen"] = int(1 <= attempt <= 10 and not out["spentLock"])
    hammer, t_strike = test_strike(g, choices)
    out["triedStrike"] = int(hammer)
    out["rayRank"], t_ray = test_ray(choices)
    # "key" assumes a cooperative insider has the key. Never infer
    # that premise from the act of taking away the barricade.
    granted = g.station.report(met=True, stone=g.rule.stone, offered=g.rule.stone)
    eligible = granted["state"] == "allied" and granted["handed"]
    for k, t in zip(METHODS, (t_force, t_ray, t_strike, 1), strict=True):
        if t and eligible:
            out[k] = 1
            out[k + "Rounds"] = t + 1
    out["physical"] = int(bool(out["force"] or out["strike"]))
    out["fallback"] = int(bool(out["force"] or out["ray"]))
    out["allOptions"] = int(bool(out["physical"] or out["ray"]))
    out["firstAvailableRounds"] = next((out[k + "Rounds"] for k in ("force", "ray", "strike") if out[k]), 0)
    return out


def instance(job, seed, name, mode, panel, case, extra, trace=False):
    team = trial.participants(job, seed)
    if name != "company":
        return trial.Encounter(team, seed, mode, panel, trial.OPTIONS[case], trace=trace)
    stream = Stream(seed)
    crew = team + tuple(stream.hand(extra[c], j) for j, c in enumerate(company.EXTRA, 4))
    return company.Company(crew[: company.PLANS[case][0]], seed, mode, panel, case, trace=trace)


def extensions(data):
    return {job[0][0]: job[1] for job in tasks(data) if job[0][0] in company.EXTRA and job[0][-1] == "Ref"}


def recover(name, opening, job, panel, extra):
    key, b, label, expected = opening
    mode, case = label.split("/")
    n = company.N if name == "company" else trial.COUNT[name]
    replay = Counter()
    samples = Counter(dict.fromkeys(FIELDS, 0))
    witnesses = {}
    for i in range(n):
        seed = b * 10000 + i
        f = instance(job, seed, name, mode, panel, case, extra)
        row = f.play()
        replay["stop-" + row.pop("stop")] += 1
        replay.update(row)
        if row["clear"] and not row["met"]:
            r = examine(f, row)
            samples.update(r)
            for tag in ("closed", "force", "ray", "strike", "noCommander", "noApproach"):
                if r[tag]:
                    witnesses.setdefault(tag, seed)
    require(all(replay[k] == expected.get(k, 0) for k in replay), "different combat before access")
    require(samples["replayed"] == expected["clear"] - expected["met"], "missed incident")
    return key, b, label, samples, witnesses


def cases(directory):
    for key, b, rows, _ in json.loads((directory / "sums.json").read_bytes()):
        for label, r in rows.items():
            if r["clear"] > r["met"]:
                yield key, b, label, r


def work(args):
    name = args[0]
    *paths, original, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    cards = trial.load(paths, trial.SIGNATURE)
    panels, _ = trial.fields()
    jobs = {j[0]: j for j in trial.roster(cards, "roster" if name == "company" else name)}
    extra = extensions(cards)
    selected = list(cases(original))
    rows = [recover(name, r, jobs[tuple(r[0])], panels[r[2].split("/")[0]], extra) for r in selected[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("fort_access", sys.argv[1:-1], int(sys.argv[-1]))
