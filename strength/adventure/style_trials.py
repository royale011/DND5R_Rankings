"""Cross the same six L13 seats with two explicit, paid roles. No results enter the choice set."""

import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import ability_station as station
from strength.adventure import (
    assignment_entry,
    rotation_scoring,
    spear_trials,
    volunteer_confirm,
)
from strength.adventure import spear_pair as close
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

test = station.trial
rules = test.rules
blade = close.blade
CLASSES = ("fighter", "viking", "brute", "neko", "dungeon", "breaker")
STYLES = ("archer", "front")
NAMES = {"fighter": "Fighter"} | {k: rules.CARDS[k][0] for k in CLASSES[1:]}
METRICS = (
    "first",
    "losses",
    "unresolved",
    "arrived",
    "finish",
    "selfSafe",
    "friends",
    "dead",
    "open",
)
MEASURE = rules.measure
WAVES = (362083, 362103)


def cases():
    with patch.object(volunteer_confirm, "WAVES", WAVES):
        trials = volunteer_confirm.fresh()
    starts = tuple(rotation_scoring.Start(*c) for c in trials)
    rotation_scoring.Rotation(
        (starts[:286], starts[286:]), tuple(c[0] for c in test.pilot.draws())
    )
    return trials


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(assignment_entry.__file__).read_bytes()),
        spear_trials.stamp(),
        NAMES,
        STYLES,
        METRICS,
        WAVES,
    ]


def positions(cfg, case):
    cost = cfg[0][3]
    crew, slot, bags = test.pilot.assign(case, cfg[0][1])
    ref, [(p, _, supply)] = cfg[0][0][0]
    require(ref[0] == "Ref", "reserve")
    crew[slot] = p
    bags[slot] = supply
    yield (
        "reserve",
        "off",
        0,
        ref,
        tuple(crew),
        slot,
        test.pilot.forge.kits.provision(tuple(bags)),
    )
    profiles = {}
    for i, (key, hands) in enumerate(cfg[0][0]):
        if key[0] in NAMES.values():
            [(p, _, bag)] = hands
            profiles[key[0]] = (i, key, p, bag)
    _, _, base, gear = profiles["Fighter"]
    for label in CLASSES:
        _, key, card, bag = profiles[NAMES[label]]
        if label != "fighter":
            rules.verify_card(label, key[0], card)
        require(
            card._replace(school="") == base
            and gear == bag
            and cost[close.relay_profile.key(card)]
            == cost[close.relay_profile.key(base)],
            "different initial build",
        )
    archer = blade.material(cfg, case)["short"]
    front = close.jobs(cfg, case)[0]
    for style, (party, slot, _, _, load) in zip(STYLES, (archer, front), strict=True):
        before = party[slot]
        for label in CLASSES:
            i, key, card, _ = profiles[NAMES[label]]
            active = before._replace(school=card.school)
            template = cost[close.relay_profile.key(before)]
            require(
                cost.setdefault(close.relay_profile.key(active), template) == template,
                "Hit Dice changed",
            )
            yield (
                style,
                label,
                i,
                key,
                party[:slot] + (active,) + party[slot + 1 :],
                slot,
                load,
            )


def assert_front(tag, identity, p):
    name, school, _ = rules.CARDS[tag]
    h = p.kit.apply().hand
    require(
        tag in CLASSES[2:]
        and identity == name
        and p.school == school
        and p.training == (("Fighter", 13),)
        and p.stats == close.scores()
        and h.hp == 160
        and h.armor == 19
        and not h.nine_lives
        and p.close == close.SWORD
        and p.far == close.SPEAR,
        "unverified Strength build",
    )


@contextmanager
def try_role(style, seat, tag):
    require(style in STYLES and tag in CLASSES, "role")
    primary = (
        close.play(seat, tag == "viking")
        if style == "front"
        else blade.use(seat, False)
    )
    with primary as stock:
        if tag in CLASSES[:2]:
            # The archer brings a shortsword and bow to an attack. The spare longsword is packed.
            yield stock
            return
        ability = rules.CARDS[tag][2][-1]
        if style == "front":
            with (
                patch.object(rules, "verify_card", assert_front),
                patch.object(rules, "WEAPONS", {"Longsword", "Spear"}),
                MEASURE(tag, seat, ability) as trace,
            ):
                yield trace
        else:
            with MEASURE(tag, seat, ability) as trace:
                yield trace


def run(cfg, j, case):
    seed = case[0]
    _, _, boards, cost = cfg[0]
    observed = []
    with patch.object(rules, "measure", try_role):
        for style, tag, i, key, crew, slot, plan in positions(cfg, case):
            trials = []
            for g in test.GRIDS:
                try:
                    with assignment_entry.capture() as seals:
                        data, giant, trace = test.run(
                            cfg, case, slot, crew, key, i, g, plan, style, tag
                        )
                    initial = test.day.assess(data[0], data[1], slot)
                    history = []
                    if initial["arrived"]:
                        args = (
                            crew,
                            slot,
                            seed,
                            g,
                            key,
                            cost,
                            boards[g],
                            plan,
                            "respond",
                        )
                        history = station.repeat(args, style, tag, data, trace)
                    trials.append([g, data, giant, trace, history, seals])
                except Exception as exc:
                    raise ValueError((j, style, tag, g)) from exc
            observed.append([style, tag, i, test.pilot.pack_info(plan), trials])
    return [seed, slot, observed]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1450:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = test.bridge.setup(src)
        for j, case in enumerate(cases()):
            if j % n == int(sys.argv[4]):
                row = run(cfg, j, case)
                (out / f"{j}.json").write_bytes(encode(row))
