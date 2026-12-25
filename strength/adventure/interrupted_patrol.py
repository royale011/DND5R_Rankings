"""Observe the native stop before trying to close an ongoing rescue.

Only the predeclared one-mount condition has an independent turn. Do not
turn the presence of a Paladin on the roster into a successful intervention.
"""

import json
import lzma
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import steed_account as prior
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

steed = prior.play
trace = steed.trace
ARMS = ("ground", "first", "alone")


def selected(crews, seat):
    owners = steed.owners(crews, seat)
    return owners[0] if owners else None


def point(g):
    require(
        g.finished == "incapacitated"
        and all(not p.hp and (p.life.stable or p.life.dead) for p in g.party),
        "still fighting",
    )

    def mask(test):
        return sum(1 << p.i for p in g.party if test(p))

    return [
        g.tick,
        mask(lambda p: p.life.stable),
        mask(lambda p: p.life.dead),
        mask(lambda p: p.burn),
        mask(lambda p: p.vanish is not None),
        mask(lambda p: p.focus is not None),
        int(g.held_spell is not None),
        [q.i for q in g.live() if q.awake],
        list(g.queue),
        [list(q.pos) for q in g.party],
        [list(p) for p in sorted({z for q in g.present() for z in q.tiles})],
    ]


def check(g, holder):
    if holder is None:
        return "not-deployed"
    if g.steed[0]:
        return "interference"
    if g.party[holder].life.dead:
        return "vanished"
    if g.steed[2]:
        return "spent"
    # The ground role requires a legal outward and return move and a known
    # position. A failed search under those constraints is not a global proof.
    h = g.party[holder]
    if not h.active or h.vanish is not None:
        return "location"
    occupied = frozenset(z for unit in g.present() for z in unit.tiles)
    if not steed.path(g.mode, h.pos, occupied):
        return "movement"
    return "due"


def resume(g):
    """Continue at the next initiative position. Never give back the missed turn."""
    g.finished = None
    for tick in range(g.tick + 1, 61):
        g.tick = tick
        g.assigned.clear()
        g.unplayed = set(range(7))
        for uid in g.queue:
            g.round_turn(uid)
            if not any(t.active and t.hp for t in g.enemy.values()):
                g.finished = "cleared"
                break
        g.audit()
        if not g.finished and not any(p.hp or p.life.dying for p in g.party):
            g.finished = "incapacitated"
        if g.finished:
            break
    if not g.finished:
        g.finished = "window"
    g.record["fighting"] = g.tick
    if g.finished == "cleared":
        g.rescue()
    g.audit()
    return g.finished


def observe(args, holder, mode):
    history = []
    original = steed.AIR.play
    notes = []

    def watch(g):
        ending = original(g)
        if ending != "incapacitated":
            return ending
        initial = point(g)
        category = check(g, holder)
        notes.append([initial, category])
        if category != "due":
            return ending
        require(g.steed[2] is None, "second use")
        result = resume(g)
        if result == "incapacitated":
            initial.append(point(g))
        return result

    # The old overlay must call watch, so install the observer first.
    with (
        patch.object(steed.AIR, "play", watch),
        steed.overlay(holder, mode, history) if holder is not None else nullcontext(),
    ):
        receipt = trace.intercept(args)
    if holder is not None:
        require(len(history) == 1, "changed deployment")
    require(len(notes) == 1, "not a terminal encounter")
    sheet = history[0] if holder is not None else None
    return [*notes[0], sheet, receipt[0][:11], receipt[1:]]


def forks():
    with (
        lzma.open(prior.PUBLIC / prior.TAPE) as animals,
        lzma.open(prior.base.PUBLIC / prior.base.TAPE) as details,
    ):
        for j, case in enumerate(trace.replay.model.fresh()):
            seed, probes = json.loads(next(animals))
            tag, rows = json.loads(next(details))
            require(seed == tag == case[0], "lost scenario")
            riders = {
                (i, g, owner): (hand, variants)
                for i, hand, g, owner, variants in probes
            }
            hero = case[1].index(0)
            ally = next(
                (case[1].index(k + 1) for k, x in enumerate(case[2]) if x == "Paladin"),
                None,
            )
            jobs = []
            for i, h, g, b, record, *frame in rows:
                if b != "respond":
                    continue
                if frame[1][0] == "incapacitated":
                    jobs.append((i, h, g, "ground", None, record[:11], frame))
                slots = [
                    x for x in (ally, hero) if x is not None and (i, g, x) in riders
                ]
                if not slots:
                    continue
                person = slots[0]
                hand, variants = riders[i, g, person]
                require(h == hand, "changed hand")
                for mode, _cost, reg, events in variants:
                    if mode != "check" and events[1][0] == "incapacitated":
                        jobs.append((i, h, g, mode, person, reg, events))
            yield j, case, jobs
        require(not animals.read(1) and not details.read(1), "extra evidence")


def worker(src, out, n, i):
    data = trace.replay.led
    setup, _, cfg = data.prepare(src)
    deck = data.bundles(setup)
    jobs, opt, panels, cost = cfg
    for j, case, requests in forks():
        if j % n != i:
            continue
        seed = case[0]
        path = out / f"{seed}.json"
        if path.exists():
            tag, done = json.loads(path.read_bytes())
            require(
                tag == seed
                and all(
                    a[:5] == list(b[:5]) for a, b in zip(done, requests, strict=True)
                ),
                "bad checkpoint",
            )
            continue
        team, slot = trace.replay.base.groups.crew(case, opt)
        issued = list(data.assigned(case, deck))
        records = []
        for ix, h, g, mode, who, status, frame in requests:
            key, idx, pack = issued[ix]
            team[slot] = jobs[key][h][0]
            require(
                idx == h and (mode == "ground" or who == selected(team, slot)),
                "different operator",
            )
            args = (tuple(team), slot, seed, g, key, cost, panels[g], pack, "respond")
            try:
                info = observe(args, who, mode)
                pt, kind, _actor, revised, after = info
                require(
                    pt[0] == frame[1][1][0]
                    and (pt[1] >> 4, pt[2] >> 4) == tuple(frame[1][1][2:4]),
                    "original checkpoint lost",
                )
                if kind != "due":
                    require(
                        digest([status, frame]) == digest([revised, after]),
                        "movement before assistance",
                    )
                records.append([ix, h, g, mode, who, *info])
            except Exception as exc:
                raise ValueError((seed, ix, h, g, mode, str(exc))) from exc
        temp = path.with_suffix(".partial")
        temp.write_bytes(encode([seed, records]))
        temp.replace(path)


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir(exist_ok=True)
    pin = out / "inputs.txt"
    token = encode(
        [
            sha(Path(__file__).read_bytes()),
            steed.rules(),
            sha((prior.PUBLIC / "evidence.json").read_bytes()),
        ]
    )
    if not pin.exists():
        require(not list(out.glob("*.json")), "missing revision")
        pin.write_bytes(token)
    require(pin.read_bytes() == token, "changed program")
    tasks = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2700,
        )
        for i in range(n)
    ]
    errors = []
    for x in run_jobs(tasks, n):
        if x.exitcode or x.timed_out or x.error:
            errors.append([x.key, x.stderr.decode()[-852:]])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "missing group")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
