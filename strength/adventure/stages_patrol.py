"""Re-read actual patrol identities on both sides of the pass. No policy sees any award."""

from __future__ import annotations

import json
import lzma
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import afterguard_path as watch
from strength.adventure import afterguard_policy as safety
from strength.adventure import afterguard_trace as trace
from strength.adventure import afterguard_word as word
from strength.adventure import lane_position as lane
from strength.adventure import pyarados as book
from strength.adventure import relay_station
from strength.adventure import sortie_guard as guard
from strength.adventure import station_events as fort
from strength.adventure import volunteer_rescue as play
from strength.adventure import volunteer_rescue_check as archived
from strength.adventure.chain_catalog import require
from strength.adventure.fort_map import S4_DOOR
from strength.adventure.relay_rescue import Moment
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

FIRST = play.led.crew.base.post
POST = play.led.crew.later
AUDIENCE = POST.trial.return_trip.sortie_access
AIR = play.talk.Mind
MODES = play.base.tr.MODES
RESULT = play.led.crew.METRICS
DETAIL = play.base.DETAIL


# The S4 stair landing is registered by Pursuit.arrivals only if the exit
# is occupied after a complete descent. Reopening S3 must preserve S4.
LANDING = (-5, 3)
OPEN = guard.Garrison.open_passage


def reopen(g):
    keep = LANDING in g.floor and LANDING not in g.base_floor
    if keep:
        require(g.record["insideTower"] and S4_DOOR in g.base_floor, "unverified tower")
        g.base_floor = g.base_floor | {LANDING}
    OPEN(g)
    if keep:
        require(LANDING in g.floor, "lost S4")
        g.record["retainedLanding"] += 1


def census(game):
    """Only named people at the relevant checkpoint. No borrowing saved flags from the approach."""
    entries = {game.patrol[p.i]: p for p in game.escorts}
    require(
        len(entries) == len(game.escorts) and set(entries) <= set(book.TRAIL),
        "unidentified escort",
    )
    team = game.station
    fallen = {k for k, h in entries.items() if h.life.dead}
    active = {
        k for k, h in entries.items() if not h.life.dead and (h.hp or h.life.stable)
    }
    safe = (team.trail_alive - set(entries)) | active
    dead = team.trail_dead | fallen
    require(not safe & dead and safe | dead <= set(book.TRAIL), "duplicate patrol")

    def bits(ids):
        return sum(1 << j for j, n in enumerate(book.TRAIL) if n in ids)

    return [bits(entries), bits(safe), bits(dead), bits(fallen)]


FIRST_WATCH = watch.first


def free_watcher(g, people, goal):
    # A round trip can't end on a still occupied origin. Other helpers can
    # still reach the same patient. Keep everyone in occupancy calculations.
    independent = [p for p in people if not lane.occupants(g, p)]
    return FIRST_WATCH(g, independent, goal)


def watch_receipts(captures):
    rows = []
    for note in captures:
        _, g, rolls = note
        if g.finished != "cleared" or getattr(g, "departed_ids", ()) or not rolls:
            continue
        if not hasattr(g, "office"):
            tally = getattr(g.room, "issued", Counter())
            require(sum(tally.values()) == g.room.bolts, "lost ammunition")
            g.room.shots = tally.copy()
        # The prior encounter records unavoidable co-occupancy on a stopped
        # move. Keep exactly that whitelist in the post-fight recheck.
        with patch.object(lane.Field, "audit", lane.audit):
            room, events = trace.before_wait(note)
        proof = safety.inspect(room)
        with patch.object(watch, "first", free_watcher):
            trip = (
                watch.watch(room, events)
                if proof.safe(room.tick, need_observer=True)
                else None
            )
        remaining = min((t - room.tick for _, _, t in events.values()), default=0)
        require(trip is not None and 0 <= sum(trip.values()) < remaining, "unsafe wait")
        rows.append(
            [
                room.tick,
                proof.observers,
                len(events),
                remaining,
                sum(trip.values()),
                len(word.quiet(room, events)),
                len(getattr(room, "_stops", ())),
            ]
        )
    return rows


@contextmanager
def hooks(condition, events):
    prior = AIR.play
    dispatch = relay_station.resume
    attach = FIRST.Delivery.attach
    answer = POST.Battle.answer
    receive = FIRST.retrieve
    follow = AUDIENCE.attempt
    report = fort.Station.report
    complete = FIRST.finish
    late = POST.trial.tally
    records = {}
    contacts = []

    def intervene(g):
        if condition == "missed":
            # The relief party can first engage at the end of the third
            # unopposed round. This is an external exposure, never a policy
            # that deliberately waits for someone to die. No free PC turns.
            virtual = book.trail(3, joined=False)
            for j, p in enumerate(g.men):
                require(virtual[book.TRAIL[j]] == 0 and p.i == j + 4, "wrong victim")
                p.life.kill("unopposed")
                g.fallen[p.i] = Moment(0 if j == 2 else -1, 9)
        result = prior(g)
        if condition == "missed":
            require(all(q.life.dead for q in g.men), "unexpected recovery")
        return result

    def march(game, *args, **kwargs):
        if condition == "defend":
            kwargs["order"] = "assist"
        return dispatch(game, *args, **kwargs)

    def arrival(g, game, departure, order, flight):
        attach(g, game, departure, order, flight)
        g.courier = g.keeper
        g.patrol_start = census(g)
        require(
            order == ("assist" if condition == "defend" else "cover"), "wrong order"
        )
        require(
            (condition != "missed" or g.patrol_start == [0, 0, 7, 0]), "lost casualties"
        )
        contacts.append(g)

    def shot(room, who, *a):
        before = room.bolts
        z = answer(room, who, *a)
        if not hasattr(room, "issued"):
            room.issued = Counter()
        room.issued[who] += room.bolts - before
        return z

    def end(g, p):
        if hasattr(g, "courier") and p.card and not p.hp and word.affected(p):
            word.constitution(g, p, g.tick, "stun-end")
        return word.END(g, p)

    def hand(g):
        out = receive(g)
        if out is not None:
            records[id(g.station)] = (g, g.keeper, out[-1], "initial")
        return out

    def retrieve(g, owner):
        p = follow(g, owner)
        if p is not None:
            records[id(g.station)] = (g, owner, p.i, "continued")
        return p

    def decision(s, **kw):
        outcome = report(s, **kw)
        if outcome["handed"] and id(s) in records:
            g, holder, delegate, phase = records.pop(id(s))
            people = [
                x
                for x in fort.DEFENDERS
                if x != book.NOR and (s.roster[x].hp or s.roster[x].stable)
            ]
            entry = census(g)
            require(
                s.aid_at is not None
                and not s.active
                and s.defeated == fort.ENEMIES
                and s.roster[book.NOR].hp
                and (people or entry[1])
                and g.party[delegate].awake,
                "false meeting",
            )
            events["hand"].append(
                [
                    phase,
                    holder,
                    delegate,
                    s.roster[book.NOR].hp,
                    people,
                    entry,
                    sorted(s.withdrawn),
                ]
            )
        return outcome

    def station(g, *args, **kw):
        # Account for the earlier passage of time on the way to the keep,
        # without changing the identities of the party's actual combat dice.
        if condition == "missed":
            g.tick += 3
        z = complete(g, *args, **kw)
        events["clock"].append(g.tick)
        return z

    def tail(g, split, v, met):
        out = late(g, split, v, met)
        events["tail"].append(
            [census(g), g.finished, g.tick, bool(met), g.record["retainedLanding"]]
        )
        return out

    with (
        patch.object(guard.Garrison, "open_passage", reopen),
        patch.object(AIR, "play", intervene),
        patch.object(relay_station, "resume", march),
        patch.object(FIRST.Delivery, "attach", arrival),
        patch.object(POST.Battle, "answer", shot),
        patch.object(lane, "TURN_END", end),
        patch.object(FIRST, "retrieve", hand),
        patch.object(AUDIENCE, "attempt", retrieve),
        patch.object(fort.Station, "report", decision),
        patch.object(FIRST, "finish", station),
        patch.object(POST.trial, "tally", tail),
    ):
        yield contacts


def trial(args, condition):
    events = {"hand": [], "clock": [], "tail": []}
    with trace.track() as logs, hooks(condition, events) as contacts:
        status, answer = play.attempt(*args)
    if answer is None:
        require(not contacts and not events["hand"], "paid trip before fort")
        return [status[:11], None, None, [], [], []]
    details, ledger, continued = answer
    x = dict(zip(DETAIL, details, strict=True))
    result = dict(zip(RESULT, ledger, strict=True))
    require(x["patrol"] == status[0].bit_count(), "unmatched patrol")
    if not x["arrived"]:
        require(not contacts and not result["delivery"], "unobserved site")
    left = None
    if contacts:
        g = contacts[0]
        left = census(g)
        require(g.patrol_start[1:3] == status[:2], "roster drift")
        require(
            all(t.patrol_start == g.patrol_start for t in contacts),
            "different re-entry",
        )
    if continued and continued[2]:
        suffix = continued[2]
        pos = 1 if "fork" in suffix else 0
        left = events["tail"][pos][0]
        require(
            events["tail"][pos][3] == bool(result["delivery"]),
            "wrong defender continuation",
        )
    if result["delivery"]:
        hand = [
            t
            for t in events["hand"]
            if t[0] == ("initial" if x["task"] else "continued") and t[5] == left
        ]
        require(hand, "stone not handed")
        if not x["task"]:
            require(hand[0][2] + 1 == result["recipient"], "wrong messenger")
        log = watch_receipts(logs)
        require(not result["woke"] or log, "missing observation")
    else:
        hand = []
        log = []
    require(len(set(events["clock"])) == 1, "different march time")
    return [
        status[:11],
        answer[:2],
        left,
        hand[:1],
        log,
        [events["clock"][0], max([t[4] for t in events["tail"]], default=0)],
    ]


def extract(dest):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "outside")
    archived.verify()
    dest.mkdir()
    with lzma.open(archived.PUBLIC / archived.TAPE) as tape:
        for seed, actual, stand, review in map(json.loads, tape):
            amendments = {(m, i, grid): rec for m, i, grid, rec in review}
            cases = []
            for method, rows in (("respond", actual), ("stand", stand)):
                for j, (h, mode, q) in enumerate(rows):
                    found = archived.apply_guard(
                        Counter(), q, amendments, (method, j // 2, mode)
                    )
                    if found[1] and found[1][0][DETAIL.index("arrived")]:
                        cases.append(
                            (method, j // 2, h, mode, [found[0][:11], found[1][:2]])
                        )
            require(not amendments, "missed result")
            (dest / f"{seed}.json").write_bytes(encode(cases))


def rows(case, config, deck, condition, previous=None):
    seed = case[0]
    jobs, opt, panels, cost = config
    group, slot = play.base.groups.crew(case, opt)
    entries = list(play.led.assigned(case, deck))
    if condition == "prior":
        requests = json.loads((previous / f"{seed}.json").read_bytes())
    else:
        requests = [
            ("stand", ix, n, mode, None)
            for ix, (_, n, _) in enumerate(entries)
            for mode in MODES
        ]
    data = []
    for method, index, hand, mode, past in requests:
        k, n, plan = entries[index]
        require(n == hand, "different actor")
        group[slot] = jobs[k][n][0]
        try:
            result = trial(
                (tuple(group), slot, seed, mode, k, cost, panels[mode], plan, method),
                condition,
            )
            if past is not None:
                require(encode(result[:2]) == encode(past), "old trajectory changed")
            if condition == "missed":
                require(result[0][:2] == [0, 7], "unexpected life")
        except Exception as e:
            raise ValueError((seed, method, index, k, mode)) from e
        data.append([method, index, n, mode, result])
    return [seed, data]


def dispatch(src, dest, n, condition, previous):
    require(
        not dest.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16
        and condition in ("prior", "missed", "defend"),
        "external storage",
    )
    dest.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(dest),
                str(n),
                condition,
                str(previous),
                str(i),
            ),
            timeout=4200,
        )
        for i in range(n)
    ]
    failures = []
    for row in run_jobs(jobs, n):
        if row.exitcode:
            print(row.stderr.decode()[-1150:], flush=True)
            failures.append(row.key)
    require(not failures and len(list(dest.glob("*.json"))) == 572, "missing test")


if __name__ == "__main__":
    if sys.argv[1] == "--extract":
        extract(Path(sys.argv[2]))
    else:
        src, dest = map(Path, sys.argv[1:3])
        n = int(sys.argv[3])
        condition = sys.argv[4]
        previous = Path(sys.argv[5])
        if len(sys.argv) == 6:
            dispatch(src, dest, n, condition, previous)
        else:
            data, _, config = play.led.prepare(src)
            lookup = play.led.bundles(data)
            for case in play.model.fresh()[int(sys.argv[6]) :: n]:
                result = rows(case, config, lookup, condition, previous)
                (dest / f"{case[0]}.json").write_bytes(encode(result))
