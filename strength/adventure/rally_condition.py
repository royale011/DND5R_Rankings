"""Rebuild the *pre-decision* condition of the two nominated people.
A responder knows their own injury and the tools they still have.
"""

import json
import sys
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .rally_knowledge import ETA, Brief, describe, partner, plan
from .rally_response import Signal
from .rally_trials import FIELDS, basecases, checked, people, replay, trace
from .reclaim_duty import KEYS, dispatch_team
from .station_trials import dispatch


def choice(healthy, independent, count, available):
    """Ablate only voluntary standby by a seriously hurt actor.
    Keep the existing party treatment if there is no healthy pair.
    """
    require(count >= 2 and 1 <= available <= count, "no collector")
    if healthy:
        return "quietCall"
    if available >= 2:
        return "fitGroup"
    return "solo" if independent else "together"


def assess(start, pre, prior):
    g = deepcopy(start)
    g.again = []
    g.waiting = False
    replay(g, pre)
    require(g.waiting, "no dispatch opportunity")
    active = [p for p in g.party if p.awake]
    ids = {p.i for p in active}
    (lead,) = ids - dispatch_team(active, "solo")
    members = tuple(map(describe, active))
    mate = partner(members, lead, "familiar", dict.fromkeys(ids, 0))
    volunteer = next(m for m in members if m.seat == lead)
    require(
        mate
        and plan(Brief(), members, lead, mate, ETA(mate, 0), confirmed=bool(g.steps["line"])) == "signal",
        "not the chosen role",
    )
    able = sum(m.tough for m in members)
    fallback = choice(mate.tough, volunteer.independent, len(active), able)
    # Decisions above have no access to a post-removal state.
    t = g.party[mate.seat]
    c = g.party[lead]
    receipt = [
        lead,
        mate.seat,
        c.hp,
        c.life.maximum,
        t.hp,
        t.life.maximum,
        int(volunteer.independent),
        int(mate.independent),
        len(active),
        able,
        fallback,
    ]
    variant = None
    if fallback == "fitGroup":
        # Start with exactly the healthy members in the room. The charge
        # for returning to L27 is identical to other physical assignments.
        q = deepcopy(g)
        team = frozenset(m.seat for m in members if m.tough)
        second = min(team - {lead})
        q.used_before = len(q.party[second].used)
        values, _ = trace(q, "pair", Brief(), q.hero, lead, second, 1, "pair", roster=team)
        variant = values[: len(KEYS)]
    g.used_before = len(t.used)
    record, _ = trace(g, "ordinary", Brief(), g.hero, lead, mate.seat, 1, "signal")
    require(record == prior and prior[FIELDS.index("posted")], "different checkpoint")
    return receipt, variant


def work(args):
    *folders, health, books, selection, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = checked()
    cases = {r[0]: r for r in basecases("six") + basecases("four")}
    rows = []
    for seed, k, m, records in json.loads(selection.read_bytes())[i::n]:
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        g = Signal(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        g.cautious = True
        g.enter()
        data = []
        for pre, group in records:
            if "ordinary" in dict(group):
                condition, action = assess(g, pre, dict(group)["ordinary"])
                data.append([pre, condition, action])
        if data:
            rows.append([seed, k, m, data])
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("rally_condition", sys.argv[1:-1], int(sys.argv[-1]))
