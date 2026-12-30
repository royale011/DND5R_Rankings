"""Document resource-bearing original-party endpoints, without inventing the post-blast map."""

import json
import lzma
import sys
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure import blast_corridor as passage
from strength.adventure import (
    choice_giant,
    exit_masks,
    origin_results,
    style_report,
)
from strength.adventure import linked_rod as rod
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

SPELLS = {"Teleport": 7, "Dimension Door": 4, "Misty Step": 2, "Fly": 3}


def stamp():
    source = read(
        "adventure/adventure-veor.json",
        "/adventureData/0/data/4/entries/8/entries/6/entries/8",
    )
    require("18d10" in str(source) and "nonmagical" in str(source), "reread terrain")
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(passage.__file__).read_bytes()),
        digest(source),
        digest(read("spells/spells-xphb.json", "/spell/133")),
        rod.stamp(),
    ]


def cases():
    with (
        lzma.open(style_report.PUBLIC / style_report.read.TAPE) as first,
        lzma.open(origin_results.PUBLIC / origin_results.TAPE) as second,
    ):
        for j, (case, a, b) in enumerate(
            zip(rod.trial.cases(), first, second, strict=True)
        ):
            chosen = []
            for source, group in (
                ("original", json.loads(a)),
                ("farmer", json.loads(b)),
            ):
                require(group[:2] == [case[0], case[1].index(0)], "other party")
                for style, tag, _, _, rows in group[2]:
                    for g, _, paths, _, _, seals in rows:
                        modes = [
                            kind
                            for kind, x in zip(
                                ("same", "fast"),
                                rod.assignment_entry.outcomes(paths),
                                strict=True,
                            )
                            if x["acquired"] and (not x["delivered"] or x["blast"])
                        ]
                        if modes:
                            chosen.append((source, style, tag, g, paths, seals, modes))
            yield j, case, chosen


def last(g):
    # Spent on the preceding turn does not prove the absence of a slot.
    # Observe stock only. This does not grant a new turn or target.
    actors = []
    for p in g.party:
        zone = "absent" if p.i in g.absent else "outside" if p.i in g.out else "inside"
        budget = [
            next((i for i, n in enumerate(p.slots, 1) if i >= k and n), 0)
            if name in p.available
            else 0
            for name, k in SPELLS.items()
        ]
        actors.append(
            [
                p.i,
                zone,
                p.hp,
                p.awake,
                p.life.stable,
                p.life.dead,
                list(p.pos),
                p.carry,
                p.life.passed,
                p.life.failed,
                budget,
            ]
        )
    point = list(g.dropped) if g.loose else []
    require(bool(point) == bool(g.loose), "unknown item")
    return [g.tick, g.second, g.holding, point, actors]


def gravity(g, previous):
    """Only unsupported climbers inside a verified vertical lane. No inference from z=85 at the rim."""
    entries = []
    for p in g.party:
        if p.i in g.absent or p.i in g.out or not 0 < p.pos[2] < 85 or p.hp:
            continue
        x, y, z = p.pos
        require(
            previous
            and previous[p.i] > 0
            and p.active
            and (p.climbing or p.i == g.line)
            and not p.flying
            and not p.floating
            and (x, y) in ((0, 0), (5, 0))
            and z % 5 == 0,
            "unsupported timing or flight",
        )
        below = [
            t.i
            for t in g.party
            if t.active
            and t.i not in g.absent
            and list(t.pos[:2]) == [x, y]
            and t.pos[2] < z
        ]
        require(not below, "occupied landing")
        helpers = [
            q.i
            for q in g.party
            if q.awake
            and q.react
            and g.sight(q, p, 60)
            and "Feather Fall" in q.available
            and any(q.slots)
        ]
        require(not helpers, "review feasible Feather Fall")
        p.pos = [x, y, 0]
        p.life.prone = True
        injury = g.rng.dice(f"collapse/fall/{p.i}", min(20, z // 10), 6)
        before = [p.life.failed, p.life.dead]
        if not p.life.dead:
            p.life.harm(injury)
        entries.append(
            [p.i, x, z, p.i == g.line, injury, before, p.life.failed, p.life.dead]
        )
    dropped = []
    if g.loose and 0 < g.dropped[2] < 85:
        dropped = list(g.dropped)
        require(tuple(dropped[:2]) in ((0, 0), (5, 0)), "missing floor")
        g.dropped = (*dropped[:2], 0)
    return entries, dropped


def uncovered(g):
    """No original actor outside to dispatch. Observe only unaided saves at ground level."""
    records = []
    for p in g.party:
        if p.i in g.absent or p.pos[2]:
            continue
        require(not p.hp, "available original survivor")
        faces = []
        for j in range(5):
            if not p.life.dying:
                break
            face = g.roll(f"collapse/unaided/{p.i}/{j}")
            p.life.death_save(face)
            faces.append(face)
        require(not p.life.dying, "incomplete saves")
        records.append([p.i, faces, p.hp, p.life.stable, p.life.dead])
    return records


@contextmanager
def audit(modes):
    ordinary = choice_giant.finish
    records = []

    def capture(g):
        before = rod.assignment_entry.entrance(g)
        prior = g.deadline
        prior_hp = []
        occupants = []

        def blast():
            prior_hp.append([p.hp for p in g.party])
            occupants.append(sum(p.active and not p.life.dead for p in g.party))
            return prior()

        with patch.object(g, "deadline", blast):
            res = ordinary(g)
        if g.condition in modes:
            summary = dict(zip(choice_giant.METRICS, res, strict=True))
            require(
                summary["acquired"]
                and len(prior_hp) == 1
                and summary["blast"] == occupants[0],
                "changed delivery",
            )
            state = last(g)
            post = deepcopy(g)
            correction = gravity(post, prior_hp[0])
            updated = last(post)
            extra = lonely = None
            if not summary["delivered"] and passage.eligible(updated):
                if post.out:
                    extra = passage.follow(post)
                else:
                    lonely = uncovered(post)
            records.append(
                [
                    g.condition,
                    before,
                    exit_masks.census(g, summary),
                    state,
                    extra,
                    correction,
                    lonely,
                ]
            )
        return res

    with patch.object(choice_giant, "finish", capture):
        yield records


def check(cfg, case, todo):
    if not todo:
        return []
    assignments = {
        (k, role, tag): (crew, slot, key, i, load)
        for k, factory in (
            ("original", rod.trial.positions),
            ("farmer", rod.same_origin.archers),
        )
        for role, tag, i, key, crew, slot, load in factory(cfg, case)
    }
    rows = []
    for source, style, tag, grid, paths, proof, modes in todo:
        crew, slot, key, i, plan = assignments[source, style, tag]
        with (
            rod.trial.try_role(style, slot, tag)
            if style != "reserve"
            else nullcontext(),
            rod.trial.test.pilot.supply.charges(),
            audit(modes) as records,
        ):
            values = rod.HALL.scenario(
                case, i, key, crew, slot, cfg[0][3], cfg[1], grid, plan, survey=True
            )
        require(
            values == paths
            and [t[0] for t in records] == modes
            and all(
                any(p[0] == name and p[1] == stamp for p in proof)
                for name, stamp, *_ in records
            ),
            "unmatched baseline",
        )
        rows.append([source, style, tag, grid, records])
    return rows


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
            x.stderr.decode()[-1240:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = rod.trial.test.bridge.setup(src)
        for j, case, items in cases():
            if j % n == int(sys.argv[4]):
                (out / f"{j}.json").write_bytes(
                    encode([case[0], check(cfg, case, items)])
                )
