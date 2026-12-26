"""Which changes come from the shared line and which from reading a cue?
Re-execute every normal posting and retain all other openings unchanged.
"""

import json
import sys
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .rally_handoff import Rescue
from .rally_trials import (
    ARMS,
    FIELDS,
    SUPPLIES,
    basecases,
    checked,
    contact,
    people,
    replay,
    trace,
)
from .station_trials import dispatch
from .validation import digest

CONTROLS = (
    "reserved",
    "sequential",
    "wait",
    "clash",
    "call",
    "lip",
    "sightSound",
    "soundCall",
    "shout",
    "distress",
    "quietCall",
    "watch",
)
RECHECK = ("ordinary", "common", "rehearsed", "inspect", "oneSecret", "surprised", "bold", "independent")
OBS = (
    "heard",
    "requestedHelp",
    "passedLip",
    "gotFirst",
    "noInterference",
    "charged",
    "sawAt",
    "alarmAt",
    "extraCue",
    "finalDown",
)


def cue(control, turn, *, heard, requested):
    """A heave is perceptible to everyone inside. Neither hearing a blow
    nor hearing nothing tells the listener who is conscious on the floor."""
    require(control in CONTROLS and turn >= 1, "unknown cue")
    if turn >= 2 or control in ("reserved", "sequential", "lip"):
        return True
    return (heard and control in ("clash", "call", "sightSound", "soundCall", "distress")) or (
        requested and control in ("call", "soundCall", "shout", "distress", "quietCall")
    )


def ask_for_help(*, awake, silenced, above, injured, checked, displaced, policy):
    if not awake or silenced or not above:
        return False
    if policy in ("quietCall", "distress"):
        # Still on the upper floor after an attempted descent, or
        # clearly hurt. Running out of movement at the lip alone is
        # not a failed attempt to climb.
        return injured or checked or not displaced
    return policy in ("shout", "call", "soundCall")


class Signal(Rescue):
    response = "reserved"
    noise = False
    call = False

    def start_escape(self):
        success = super().start_escape()
        if success and self.ready_below and self.response != "reserved":
            self.line = None
            self.holding_line = False
        return success

    def heard(self, source, volume, address):
        if self.track["arrived"] or self.saw_pass or self.track["turned"]:
            return False
        other = self.party[self.observer]
        if not other.awake or source.pos[2] != 85:
            return False
        # From the speaker's cell to the upper lip, 15 ft down the well
        # and 5 ft to the lookout on the L27 platform.
        distance = 20 + max(abs(source.pos[0] - other.pos[0]), abs(source.pos[1]))
        return distance <= self.rng.dice(f"relay/{address}", 2, 6) * volume

    def defenders(self):
        before = self.stats["attacks"]
        super().defenders()
        if (
            self.ready_below
            and self.stats["attacks"] > before
            and self.heard(self.party[self.lead], 10, "impact")
        ):
            self.noise = True
            self.track["heard"] = 1

    def move(self, p):
        if not self.ready_below:
            return super().move(p)
        attending = p.i == self.observer and not self.track["arrived"] and not self.track["turned"]
        if attending:
            if self.response != "reserved":
                demand = cue(self.response, self.turn, heard=self.noise, requested=self.call)
                self.alarm = self.turn if demand else self.turn + 1
                if self.knot and (demand or self.saw_pass):
                    if self.line is not None and self.party[self.line].pos[2] == 0:
                        self.line = None
                    if self.line is None:
                        self.line = p.i
                        self.holding_line = True
            if self.turn >= self.alarm and not self.saw_pass and not self.track["alarmAt"]:
                self.track["alarmAt"] = self.turn
            if (
                self.response
                in ("call", "clash", "sightSound", "soundCall", "shout", "distress", "quietCall", "watch")
                and self.turn == 1
                and self.alarm == 1
                and not self.saw_pass
            ):
                self.track["extraCue"] = 1
        prior = self.line
        original = tuple(p.pos)
        old = p.pos[2]
        attempts = self.steps["attemptClimb"]
        super().move(p)
        if self.response != "reserved" and self.knot:
            if p.i == self.lead and self.line == p.i:
                if old == 85 and p.pos[2] < 85:
                    self.track["gotFirst"] = 1
                if p.pos[2] in (85, 0) or p.i in self.out:
                    self.line = None
            # A failed or delayed approach cannot reserve the line
            # for the remainder of the round.
            if attending and not self.track["turned"] and not self.track["arrived"] and prior == p.i:
                self.line = None
                self.holding_line = False
        if p.i == self.lead:
            # A positive sighting in the open well is sufficient. No
            # reading of the collector's status through a solid ceiling.
            if (
                self.response in ("lip", "call", "sightSound", "distress", "quietCall", "watch")
                and not self.saw_pass
                and p.awake
                and 70 < p.pos[2] < 85
                and p.pos[1] == 0
                and self.party[self.observer].awake
                and not self.track["arrived"]
            ):
                self.saw_pass = True
                self.track["passedLip"] = 1
            # A short pre-agreed call is possible ON one's turn. Nobody
            # speaks after dropping; hearing the call is a second check.
            if ask_for_help(
                awake=p.awake,
                silenced=p.silenced,
                above=p.pos[2] == 85,
                injured=p.hp * 2 <= p.life.maximum,
                checked=self.steps["attemptClimb"] > attempts,
                displaced=tuple(p.pos) != original,
                policy=self.response,
            ) and self.heard(p, 50, "shout"):
                self.call = True
                self.track["requestedHelp"] = 1
        if self.saw_pass and not self.track["sawAt"]:
            self.track["sawAt"] = self.turn


def select(folder, out):
    require(not out.exists(), "new output required")
    result = []
    choices = [(tag, ARMS.index(tag)) for tag in RECHECK]
    for source in ("six", "four"):
        data = json.loads((folder / source / "sums.json").read_bytes())
        for seed, rows in data:
            for k, m, panels in rows:
                use = []
                for name, (vals, events) in zip(SUPPLIES, panels, strict=True):
                    chosen = [
                        (tag, vals[pick]) for tag, pick in choices if vals[pick][FIELDS.index("posted")]
                    ]
                    if chosen:
                        use.append([name, chosen])
                if use:
                    result.append([seed, k, m, use])
        del data
    out.write_text(json.dumps(result, separators=(",", ":")))
    print(len(result), digest(result))


def response(g, plan, jobs):
    base = deepcopy(g)
    base.again = []
    base.waiting = False
    replay(base, plan)
    require(base.waiting, "missing staging")
    immutable = [base.shaft, base.mouth, *[x for p in base.party for x in (p.card, p.profile, p.h, p.aid)]]
    active = tuple(p.i for p in base.party if p.awake)
    series = []
    cache = {}
    for tag, prior in jobs:
        row = dict(zip(FIELDS, prior, strict=True))
        i, j = row["leader"] - 1, row["helper"] - 1
        require(i != j and i >= 0 and j >= 0 and row["eta"] == 1, "invalid posting")
        info = contact(tag, active, bool(row["hollow"]))
        outcomes = []
        for control in CONTROLS if tag == "ordinary" else ("reserved", "distress"):
            identity = (control, tag if tag in ("oneSecret", "surprised", "inspect") else "", i, j)
            if identity not in cache:
                q = deepcopy(base, {id(x): x for x in immutable})
                q.used_before = len(q.party[j].used)
                q.response = control
                values, actions = trace(q, tag, info, q.hero, i, j, 1, "signal")
                require(q.track["posted"], "lost a person")
                q.track["noInterference"] = int(not q.track["arrived"] and q.track["turned"] > 0)
                q.track["charged"] = int(q.track["arrived"] > 0)
                q.track["finalDown"] = int(q.stats["fallen"] >> i & 1)
                cache[identity] = (values, [q.track[x] for x in OBS], actions)
            values, flags, actions = cache[identity]
            if control == "reserved":
                require(prior == values, "changed baseline")
            if tag == "ordinary" or control == "distress":
                outcomes.append(
                    [
                        values,
                        flags,
                        actions if tag == "ordinary" and control in ("reserved", "call", "distress") else [],
                    ]
                )
        series.append([tag, outcomes])
    return series


def work(args):
    *folders, health, books, selection, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = checked()
    cases = {r[0]: r for r in basecases("six") + basecases("four")}
    records = []
    for seed, k, m, selected in json.loads(selection.read_bytes())[i::n]:
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        g = Signal(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        g.cautious = True
        g.enter()
        try:
            changed = [[name, response(g, name, prior)] for name, prior in selected]
        except Exception as exc:
            raise ValueError((seed, k, m, str(exc))) from exc
        records.append([seed, k, m, changed])
    (out / f"{i}.json").write_text(json.dumps(records, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    elif sys.argv[1] == "select":
        select(*map(Path, sys.argv[2:]))
    else:
        dispatch("rally_response", sys.argv[1:-1], int(sys.argv[-1]))
