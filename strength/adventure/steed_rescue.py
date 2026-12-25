"""A rear-guard Celestial mount may act after a downed Paladin. Never a free fifth adventurer."""

import heapq
import json
import lzma
import sys
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

from strength.adventure import fort_aid
from strength.adventure import fort_map as cells
from strength.adventure import lifeline_map as nav
from strength.adventure import road_safety as gate
from strength.adventure import road_verdict as trace
from strength.adventure import watch_trail as trail
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

REAR = (-1, trail.ZERO - 4)
SHAPE = frozenset(cells.cells(REAR, 2))
AIR = trace.replay.talk.Mind
TARGETS = ("Paladin", "Paladin/Oath of Devotion/XPHB", "Paladin/Oath of Vengeance/XPHB")
ARMS = ("check", "first", "alone")


@lru_cache(None)
def rules():
    summon = read("spells/spells-xphb.json", "/spell/136")
    grant = read("class/class-paladin.json", "/classFeature/34")
    ally = read("bestiary/bestiary-xphb.json", "/monster/13")
    require(
        grant["name"] == "Faithful Steed"
        and "once without expending" in str(grant)
        and summon["name"] == "Find Steed"
        and summon["level"] == 2
        and summon["time"] == [{"number": 1, "unit": "action"}]
        and all(
            t in str(summon)
            for t in ("immediately after yours", "acts independently", "if you die")
        )
        and ally["name"] == "Otherworldly Steed"
        and ally["size"] == ["L"]
        and ally["speed"]["walk"] == 60
        and "2d8 + summonSpellLevel" in str(ally["bonus"])
        and "Celestial Only" in str(ally["bonus"])
        and "Recharges after a Long Rest" in str(ally["bonus"])
        and SHAPE <= trail.TRACK,
        "unverified mount",
    )
    return digest([summon, grant, ally])


@lru_cache(32768)
def path(mode, goal, occupied):
    """Disengage, touch owner, get back. No squeeze, flight, ally or foe overlap."""
    if not SHAPE.isdisjoint(occupied) or not nav.view(mode, REAR, 2, goal, 1, 60):
        return None
    queue = [(0, REAR, 0, (REAR,))]
    best = {(REAR, 0): 0}
    while queue:
        used, a, phase, route = heapq.heappop(queue)
        if used != best[a, phase]:
            continue
        if nav.view(mode, a, 2, goal, 1, 5):
            complete = route + route[-2::-1]
            price, end = cells.travel(mode, complete, 2, floor=trail.TRACK)
            if price <= 60:
                return complete, price, end
        for point, _, _, swept in cells.neighbours(a, 2, trail.TRACK):
            if not occupied.isdisjoint(swept):
                continue
            amount, end = cells.travel(mode, (a, point), 2, phase, floor=trail.TRACK)
            cost = used + amount
            if cost <= 30 and cost < best.get((point, end), 31):
                best[point, end] = cost
                heapq.heappush(queue, (cost, point, end, (*route, point)))
    return None


def owners(crew, seat):
    # Only one reserved rear position. Keep the original companions first.
    # A second condition separately tests giving the same area to the newcomer.
    initial = tuple(
        i for i, h in enumerate(crew) if i != seat and h.levels("Paladin") == 13
    )
    require(len(initial) <= 1, "repeated ally class")
    return initial + ((seat,) if crew[seat].levels("Paladin") == 13 else ())


@contextmanager
def overlay(actor, arm, events):
    original = AIR.round_turn
    aim = AIR.aim
    entry = AIR.entry_effects
    dance = AIR.dance
    run = AIR.play

    def begin(g):
        q = g.party[actor]
        require(
            q.level("Paladin") == 13
            and q.awake
            and g.floor == trail.TRACK
            and not g.tick
            and not any(SHAPE.intersection(t.tiles) for t in g.present()),
            "no departure",
        )
        g.steed = [None, [], None, 0, 0]
        events.append(g.steed)
        return run(g)

    def touch(g, reason):
        if g.steed[0] is None and not g.party[actor].life.dead and not g.departed:
            g.steed[0] = [reason, g.tick, g.owner]

    def watch(g, p, n, previous=None):
        if not g.departed and SHAPE.intersection(p.tiles):
            touch(g, "occupied")
        return entry(g, p, n, previous)

    def circle(g, p):
        value = dance(g, p)
        if value and nav.view(g.mode, p.pos, p.size, REAR, 2, 20):
            touch(g, "dance")
        return value

    def point(g, p, enemies, radius, reach, shape="ball"):
        ret = aim(g, p, enemies, radius, reach, shape)
        if ret and ret[0] in fort_aid.footprint(
            g.mode, tuple(sorted(SHAPE)), radius, shape, g.floor
        ):
            touch(g, "area")
        return ret

    def turn(g, uid):
        if not g.departed and uid == actor and g.steed[2] and g.party[actor].awake:
            g.steed[3] += 1
        original(g, uid)
        if g.departed or uid != actor or g.committed_trip or g.steed[2] or g.steed[0]:
            return
        h = g.party[actor]
        if h.life.dead or h.hp or not h.active or h.vanish is not None or not g.live():
            return
        someone = any(t is not h and t.awake for t in g.team)
        friendly = any(t is not h and t.awake for t in g.party)
        occupied = frozenset(z for unit in g.present() for z in unit.tiles)
        walk = path(g.mode, h.pos, occupied)
        offer = [
            g.tick,
            actor,
            g.queue.index(actor),
            int(h.life.stable),
            int(someone),
            int(friendly),
            h.pos,
            int(bool(walk)),
        ]
        g.steed[1].append(offer)
        if not walk or arm == "check" or (arm == "alone" and someone):
            return
        route, feet, end = walk
        require(
            route[0] == route[-1] == REAR
            and g.owner == actor
            and h.hp == 0
            and not h.life.dead,
            "wrong initiative",
        )
        # Healing Touch is the steed's own bonus action. No Lay on Hands,
        # Paladin slot, exit initiative or spellcasting notification is added.
        amount = g.total("steed-touch/" + str(actor), 2, 8) + 2
        before = list(h.slots)
        h.life.heal(amount)
        require(h.hp == amount and h.slots == before, "extra healing")
        g.steed[2] = [offer, route, feet, end, sorted(occupied), amount]
        g.steed[4] = int(h.awake)

    with (
        patch.object(AIR, "play", begin),
        patch.object(AIR, "entry_effects", watch),
        patch.object(AIR, "aim", point),
        patch.object(AIR, "dance", circle),
        patch.object(AIR, "round_turn", turn),
    ):
        yield


def worker(src, out, n, i):
    ledger = trace.replay.led
    start, _, cfg = ledger.prepare(src)
    deck = ledger.bundles(start)
    jobs, opt, panels, cost = cfg
    with lzma.open(gate.PUBLIC / gate.TAPE) as f:
        for j, case in enumerate(trace.replay.model.fresh()):
            line = next(f)
            if j % n != i:
                continue
            seed, events = json.loads(line)
            require(seed == case[0], "wrong team")
            crew, slot = trace.replay.base.groups.crew(case, opt)
            assigned = list(ledger.assigned(case, deck))
            rows = []
            for rec in events:
                ix, h, g, tag = rec[:4]
                if tag != "respond":
                    continue
                key, k, pack = assigned[ix]
                require(h == k, "other hand")
                crew[slot] = jobs[key][h][0]
                require(
                    (crew[slot].levels("Paladin") == 13) == (key[0] in TARGETS),
                    "unexpected Paladin",
                )
                for actor in owners(crew, slot):
                    args = (
                        tuple(crew),
                        slot,
                        seed,
                        g,
                        key,
                        cost,
                        panels[g],
                        pack,
                        "respond",
                    )
                    results = []
                    for mode in ARMS:
                        history = []
                        with overlay(actor, mode, history):
                            entry = trace.intercept(args)
                        require(
                            len(history) == 1
                            and (mode != "check" or digest(entry) == digest(rec[4:])),
                            "control changed",
                        )
                        results.append([mode, history[0], entry[0][:11], entry[1:]])
                    rows.append([ix, h, g, actor, results])
            (out / f"{j}.json").write_bytes(encode([seed, rows]))


def run(src, out, n):
    rules()
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=1800,
        )
        for i in range(n)
    ]
    errors = []
    for c in run_jobs(jobs, n):
        if c.exitcode or c.error or c.timed_out:
            errors.append([c.key, c.stderr.decode()[-903:]])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "lost members")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
