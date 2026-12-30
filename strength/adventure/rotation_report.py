"""Paired diagnostic for one seat, not a full-edition score or a new weighting rule."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import gunner_results as guns
from strength.adventure import opening_review as pilot
from strength.adventure import point_measurement as pistols
from strength.adventure import repeated_scoring as scoring
from strength.adventure import rotation_reference as control
from strength.adventure import shared_actions_report as earlier
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import rotation_scoring as trial
else:
    import rotation_scoring as trial

PUBLIC = ROOT / "docs/work-notes/rotation-pairs-20261226"
TAPE = "reserve.jsonl.xz"
N = control.STEPS[-1]
DESIGN = scoring.Design((scoring.Site.repeat("station", N),))
KEYS = ("selfSafe", "friends", "dead", "open")


def point(row, tag):
    # This test can show confirmed gains. Keep every unfinished handoff
    # unresolved here, rather than declaring every unplayed option lost.
    return scoring.Leaf(tag, F(row["lower"], 12), F(row["upper"], 12))


def fort(evidence, stamp, tag):
    require(
        evidence
        and all(
            v["first"] == evidence[0]["first"]
            and v["arrived"] == evidence[0]["arrived"]
            for v in evidence
        ),
        "rolled road",
    )
    if not evidence[0]["arrived"]:
        require(
            not stamp and all(z == evidence[0] for z in evidence), "fabricated revisit"
        )
        return point(evidence[0], tag)
    require(stamp and len(evidence) == N, "missing arrival evidence")
    return scoring.Node(
        "station",
        tuple(
            scoring.Edge(i, stamp, point(x, tag + "/" + str(i)))
            for i, x in enumerate(evidence)
        ),
    )


def reference(source, slot, arm):
    name, pin, history = source
    require(
        len(history) in (1, N)
        and bool(pin) == (len(history) == N)
        and all(v[0] == arm[1] for v in history),
        "unmatched control",
    )
    values = []
    for raw in history:
        stats = control.day.assess(*raw[:2], slot)
        require(bool(stats["finish"]) == bool(raw[3]), "false receipt")
        values.append(stats)
    if not pin:
        values *= N
    return values, fort(values, pin, name + "/ref")


def room(z, tag):
    # Only a delivered piece is credited. The other endings are kept
    # open, not recoded as lost or killed, in the broad bound.
    return scoring.Leaf(tag, z["delivered"], 1)


def add_life(cost, key, rows, control):
    for n, k in enumerate((rows, control)):
        for x in k:
            for field in KEYS:
                cost[key][field] += x[field] * (-1 if n else 1)


def compute(folder):
    people = tuple(trial.Start(*r) for r in control.pilot.draws())
    rotation = trial.Rotation((people[:286], people[286:]))
    samples = defaultdict(list)
    reserve = defaultdict(list)
    lives = defaultdict(Counter)
    known = {
        (v["grid"], v["pace"], v["choice"], v["batch"]): v
        for v in data(guns.PUBLIC / "arms.csv")
        if v["repeat"] == str(N)
    }
    with (
        lzma.open(folder / TAPE) as ref,
        lzma.open(guns.PUBLIC / guns.TAPE) as road,
        lzma.open(pilot.PUBLIC / pilot.TAPE) as previous,
        lzma.open(earlier.PUBLIC / earlier.TAPE) as second,
        lzma.open(pistols.PUBLIC / pistols.TAPE) as gun,
    ):
        next(previous)
        info = json.loads(next(second))
        require(info[0][2] == "Ref", "wrong parent")
        for j, person in enumerate(people):
            seed = person.seed
            a, i, bag, hist = json.loads(next(ref))
            b, seat, rows = json.loads(next(road))
            d, panel, *_ = json.loads(next(previous))
            e, other, matches, *_ = json.loads(next(second))
            f, last, cases = json.loads(next(gun))
            (plan, mass, evidence) = panel[0]
            (ix, h, bundle, vault) = matches[0]
            require(
                seed == a == b == d == e == f
                and i == seat == other == last == person.order.index(0)
                and plan == [j, 0, 0, False, "base"]
                and ix == h == 0
                and bag == mass == bundle
                and [k[0] for k in hist] == list(pilot.GRIDS),
                "different prior",
            )
            tag = "a" if j < 286 else "b"
            for ig, grid in enumerate(pilot.GRIDS):
                base, tree = reference(hist[ig], seat, evidence[ig])
                reserve[grid, "road"].append((person, tree))
                old = earlier.validate_modes(vault[ig])
                for plan, record in zip(earlier.STYLES, old, strict=True):
                    reserve[grid, plan].append(
                        (person, room(record, "giant/ref/" + str(seed)))
                    )
                for ip, pace in enumerate(pistols.action.control.VIEWS):
                    idx = 2 * ig + ip
                    for who, ((_, policy), (_, trial_runs)) in enumerate(
                        zip(guns.action.PLANS, rows, strict=True)
                    ):
                        original, jobs = trial_runs[idx]
                        _, turns = guns.validate(original, seat, jobs)
                        log = grid, pace, policy
                        token = f"{seed}/{who}/{pace}/{grid}"
                        samples[grid, "road", pace, policy].append(
                            (person, fort(turns, jobs[0][0] if jobs else None, token))
                        )
                        for batch in ("all", tag):
                            add_life(lives, (*log, batch), turns, base)
                        choice = cases[(0, 3, 4)[who]]
                        raw, _, _ = choice[1][idx]
                        for plan, value in zip(
                            earlier.STYLES, earlier.validate_modes(raw[0]), strict=True
                        ):
                            samples[grid, plan, pace, policy].append(
                                (person, room(value, "giant/" + token))
                            )
        require(not any(z.read(1) for z in (ref, road, second, gun)), "unclaimed seed")
    scores = []
    crew = []
    for (grid, phase, pace, policy), bundle in sorted(samples.items()):
        paired = rotation.compare(DESIGN, bundle, reserve[grid, phase])
        for name, obs in (("a", paired[:286]), ("b", paired[286:]), ("all", paired)):
            x = trial.summarize(obs)
            if phase == "road":
                key = grid, pace, policy, name
                v = known[key]
                z = lives[key]
                require(
                    x["confirmed"] == F(int(v["score12"]), int(v["scale"]))
                    and sum(z.values()) == 0,
                    "incorrect numerator",
                )
                crew.append(
                    dict(
                        grid=grid,
                        pace=pace,
                        choice=policy,
                        batch=name,
                        n=len(obs),
                        repeat=N,
                        **z,
                        rankEligible=False,
                    )
                )
            scores.append(
                dict(
                    grid=grid, mission=phase, pace=pace, choice=policy, batch=name, **x
                )
            )
    require(len(scores) == 108 and len(crew) == 36, "incomplete")
    return {"pairs": scores, "survival": crew}


def meta(out):
    return {
        "rankEligible": False,
        "version": trial.VERSION,
        "programs": control.stamp(),
        "inputs": [
            sha((v.PUBLIC / v.TAPE).read_bytes())
            for v in (guns, earlier, pistols, pilot)
        ],
        "code": [
            sha(Path(v).read_bytes())
            for v in (__file__, trial.__file__, scoring.__file__)
        ],
        "openings": digest(control.pilot.draws()),
        "raw": sha((out / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(control.stamp()),
        "wrong programme",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    items = compute(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in items.items()]})
        + b"\n"
    )


def verify(out=PUBLIC):
    state = json.loads((out / "evidence.json").read_bytes())
    tables = state.pop("tables")
    require(encode(state) == encode(meta(out)), "source mismatch")
    for (k, v), (name, n, pin) in zip(compute(out).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((out / name).read_bytes()) == pin
            and data(out / name) == [{s: str(q) for s, q in z.items()} for z in v],
            "changed ending",
        )
    return sum(z[1] for z in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
