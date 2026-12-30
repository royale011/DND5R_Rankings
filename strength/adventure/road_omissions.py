"""Replay the four persistent signals. Disable choices without refunding any alternative selection."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import opening_review as prior
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

FOCUS = {
    "Cleric/Tempest Domain/PHB": (
        ("Shatter",),
        ("Fireball", "Vitriolic Sphere", "Wall of Force"),
    ),
    "Druid/Circle of Wildfire/TCE": (
        ("Cure Wounds", "Mass Cure Wounds", "Revivify"),
        ("Fireball", "Shatter", "Vitriolic Sphere", "Wall of Force"),
    ),
    "Sorcerer/Skinshifter/HelianasGuidetoMonsterHunting": (
        ("Teleport",),
        ("Counterspell",),
    ),
    "Wizard/Theurgy/Knowledge Domain/FRHoF": (("Synaptic Static",), ("Counterspell",)),
}
NAMES = tuple(
    sorted({t for choices in FOCUS.values() for group in choices for t in group})
)
ROSTER = prior.probe.forge.day.AIR
STEPS = ("none", "first", "second", "both")


def choices(key, hands):
    a, b = FOCUS[key]
    group = [set(), set(a), set(b), set(a + b)]
    for i, (p, m, _) in enumerate(hands):
        has = set(NAMES) & (set(p.spells) | set(p.kit.apply().hand.spells))
        require(m > 0 and "Mage Armor" not in has, "bound growth")
        yield i, tuple(sorted(has)), [tuple(sorted(g & has)) for g in group]


def banner(deck):
    cases = []
    for j, (key, hands) in enumerate(deck):
        subject = next((s for s in FOCUS if key[0] in (s, s.split("/")[0])), None)
        if subject:
            for h, selected, arms in choices(subject, hands):
                cases.append((j, h, key[0], subject, selected, tuple(arms)))
    require(len({q[0] for q in cases}) == 8, "missing career")
    return cases


@contextmanager
def omit(slot, hero, known, blocked, evidence):
    prepare = ROSTER.prepare
    play = ROSTER.play

    def before(g, method):
        p = g.party[slot]
        require(
            p.card == hero
            and tuple(sorted(set(NAMES) & p.available)) == known
            and set(blocked) <= set(known),
            "wrong selection",
        )
        p.available.difference_update(blocked)
        if "Counterspell" in blocked:
            p.aid = p.aid._replace(counter=None)
        return prepare(g, method)

    def record(g):
        p = g.party[slot]
        require(not set(blocked) & p.available, "prohibited spell returned")
        try:
            return play(g)
        finally:
            totals = Counter(k for k, _ in p.used)
            require(all(totals[x] == 0 for x in blocked), "ignored restriction")
            evidence.append([totals[n] for n in NAMES])

    with patch.object(ROSTER, "prepare", before), patch.object(ROSTER, "play", record):
        yield


def work(j, cfg, plan):
    deck = cfg[0]
    seed, order, _ = prior.probe.draws()[j]
    seat = order.index(0)
    entries = []
    for ix, h, _, _, known, arms in plan:
        hero = deck[ix][1][h][0]
        for blocked in dict.fromkeys(arms):
            events = []
            with omit(seat, hero, known, blocked, events):
                item = prior.probe.attempt((j, ix, h, False, "base"), cfg)
            require(len(events) == 2, "wrong ruler")
            entries.append([ix, h, list(blocked), events, item[3], item[4]])
    return [seed, seat, entries]


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir(exist_ok=True)
    pin = out / "run.txt"
    manifest = encode([sha(Path(__file__).read_bytes()), prior.test.signature()])
    if not pin.exists():
        require(not list(out.glob("*.json")), "unregistered run")
        pin.write_bytes(manifest)
    require(pin.read_bytes() == manifest, "different edition")
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=3600,
        )
        for i in range(n)
    ]
    errors = []
    for item in run_jobs(jobs, n):
        if item.exitcode or item.error or item.timed_out:
            errors.append([item.key, item.stderr.decode()[-1090:]])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "missing result")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        stock, cfg = prior.supply.deck(src)
        plan = banner(cfg[0])
        stamp = digest([stock, plan])
        if sys.argv[4] == "0":
            (out / "selection.txt").write_bytes(encode(plan))
        for j in range(int(sys.argv[4]), 572, n):
            path = out / f"{j}.json"
            if path.exists():
                tag, (seed, slot, observed) = json.loads(path.read_bytes())
                case = prior.probe.draws()[j]
                require(
                    tag == stamp
                    and seed == case[0]
                    and slot == case[1].index(0)
                    and len(observed) == sum(len(set(v[-1])) for v in plan),
                    "bad checkpoint",
                )
                continue
            result = work(j, cfg, plan)
            temp = path.with_suffix(".partial")
            temp.write_bytes(encode([stamp, result]))
            temp.replace(path)
