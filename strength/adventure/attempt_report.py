"""Authoritative attempt scores for the two replay studies, kept out of formal rankings."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import attempt_coverage as coverage
from . import attempt_evidence as coast
from . import attempt_hall as hall
from . import attempt_score as score
from . import contest_report as old
from . import grid_policy as grid
from . import joined_limits as prior
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode

PUBLIC = prior.PUBLIC.parent / "attempt-20261215"


def join(day, runs):
    rows = []
    pairs = {}
    groups = defaultdict(Counter)
    for (mode, cohort, seed, choice, control), award, details in runs:
        label = mode, cohort, choice, seed
        require(
            award.day == day
            and type(control) is bool
            and (*label, control) not in pairs,
            "duplicate outcome",
        )
        require(
            mode in grid.MODES
            and award.extended[0]
            == award.attempt[0]
            <= award.attempt[1]
            <= award.extended[1],
            "unearned result",
        )
        record = {
            "grid": mode,
            "panel": cohort,
            "choice": choice,
            "seed": seed,
            "ref": int(control),
            "state": award.state,
            "main": award.settled,
            "low": award.attempt[0],
            "high": award.attempt[1],
            "longHigh": award.extended[1],
            "survivalLow": award.survival[0],
            "survivalHigh": award.survival[1],
        }
        for name, lo, hi, longest in award.components:
            record[name] = lo
            record[name + "High"] = hi
        rows.append({**record, **details})
        pairs[*label, control] = award, details
        stats = groups[mode, cohort, choice, details["seat"]]
        stats.update(
            n=1,
            closedByLoss=award.state == "lost-control",
            partyDead=award.state == "party-dead",
            gap=award.state == "unobserved",
            stillActing=award.state == "active",
            waiting=award.state == "wait",
            uncertain=award.settled is None,
            changed=award.attempt != award.extended,
            low=award.attempt[0],
            high=award.attempt[1],
            longHigh=award.extended[1],
            survivalLow=award.survival[0],
            survivalHigh=award.survival[1],
        )
        if day == "4A":
            stats.update(
                outsideThreat=details["splitStable"] > 0, withWatch=details["quiet"]
            )
        else:
            stats.update(
                piratesLow=details["pirLow"],
                piratesHigh=details["pirHigh"],
                outsiders=details["outside"] > 0,
                splitStillActive=details["condition"] == "stable"
                and details["active"] > 0,
                extension=details["extended"],
                delivered=details["delivered"],
                survivorReturn=details["partial"],
                onRoad=details["enRoute"] > 0,
                noCaster=award.settled is None
                and award.state == "active"
                and details["coveDoors"] == -1,
                short=award.settled is None
                and award.state == "active"
                and 0 <= details["coveDoors"] <= 1,
                reserve=award.settled is None
                and award.state == "active"
                and details["coveDoors"] >= 2,
                inHand=award.settled is None and details["coveGems"] == 2,
                extraJumps=details["jumps"],
                heals=details["heals"],
            )
    net = defaultdict(Counter)
    for (mode, panel, choice, seed, ref), (subject, one) in pairs.items():
        if ref:
            continue
        require((mode, panel, choice, seed, True) in pairs, "missing replacement")
        comparison, two = pairs[mode, panel, choice, seed, True]
        points = score.pair(subject, comparison)
        s = net[mode, panel, choice]
        s.update(
            n=1,
            unresolved=points["attempt"][0] != points["attempt"][1],
            low=points["attempt"][0],
            high=points["attempt"][1],
            longLow=points["extended"][0],
            longHigh=points["extended"][1],
            survivalLow=points["survival"][0],
            survivalHigh=points["survival"][1],
        )
        if day == "4A":
            s.update(quiet=one["quiet"] - two["quiet"])
        else:
            s.update(
                piratesLow=one["pirLow"] - two["pirHigh"],
                piratesHigh=one["pirHigh"] - two["pirLow"],
            )
    count = {"replication": 128, "repeat": 64, "previous": 64, "fresh": 64}
    require(
        bool(rows)
        and sum(v["n"] for v in net.values()) * 2 == len(rows)
        and all(count[p] == v["n"] for (_, p, _), v in net.items()),
        "unpaired or omitted cases",
    )
    if day == "4A":
        checked = 0
        for expected in prior.rows(prior.PUBLIC / "contrasts.csv"):
            k = expected["grid"], expected["panel"], expected["variant"]
            if k not in net:
                continue
            s = net[k]
            require(
                all(
                    s[x] == F(expected[y])
                    for x, y in (
                        ("n", "n"),
                        ("low", "attemptLow"),
                        ("high", "attemptHigh"),
                        ("longLow", "lower"),
                        ("longHigh", "upper"),
                        ("quiet", "conditionalNet"),
                    )
                ),
                "changed agreed result",
            )
            checked += 1
        require(checked == len(net), "untested adoption")
    means = []
    for (m, p, c), data in sorted(net.items()):
        average = {
            k: v / data["n"] if isinstance(v, F) else F(v, data["n"])
            for k, v in data.items()
            if k not in ("n", "unresolved")
        }
        means.append(
            dict(
                grid=m,
                panel=p,
                choice=c,
                n=data["n"],
                unresolved=data["unresolved"],
                **average,
            )
        )
    return {
        **({"decisions.csv": coast.compare.outcomes(rows)} if day == "2D" else {}),
        day + "-cases.csv": csv(rows),
        day
        + "-groups.csv": csv(
            [
                dict(grid=m, panel=p, choice=c, seat=s, **v)
                for (m, p, c, s), v in sorted(groups.items())
            ]
        ),
        day + "-net.csv": csv(means),
    }, len(rows)


def render(index, series):
    data = {**old.collect(series), "inputs.json": encode(index)}
    controls = {}
    data["screen.csv"], controls["coverage"] = coverage.render()

    def plays():
        for q, a, d, choice, draws in coast.cases(index, series):
            if "selection" not in controls:
                controls.update(selection=choice, draws=draws)
            yield q, a, d

    for day, run in (("2D", plays()), ("4A", hall.cases())):
        parts, n = join(day, run)
        data.update(parts)
        controls[day] = n
    data["summary.json"] = encode(
        {
            "scope": "continuous-attempt-v1",
            "adopted": True,
            "rankEligible": False,
            "parents": {
                p.name: sha((p / "summary.json").read_bytes())
                for p in (
                    hall.hall.PUBLIC,
                    hall.tail.PUBLIC,
                    prior.PUBLIC,
                    coast.dice.PUBLIC,
                )
            },
            "controls": controls,
            "files": {name: sha(b) for name, b in data.items()},
            "checks": {
                name: sha((HERE / name).read_bytes())
                for name in (
                    "attempt_score.py",
                    "attempt_coverage.py",
                    "attempt_compare.py",
                    "attempt_coast.py",
                    "attempt_hall.py",
                    "attempt_evidence.py",
                    "attempt_receipts.py",
                    "attempt_report.py",
                    "passage_targets.json",
                    "contest_audit.py",
                    "split_audit.py",
                    "grid_policy.py",
                )
            },
        }
    )
    return data


def verify(path=PUBLIC):
    result = render(json.loads((path / "inputs.json").read_bytes()), old.restore(path))
    require(
        set(result) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == b for k, b in result.items()),
        "changed assessment",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=5)
    a = p.parse_args()
    if a.generate:
        work, extension, village, study, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external destination required",
        )
        files = render(*coast.raw(work, extension, village, study))
        for name, b in files.items():
            write(out / name, b)
        meta = json.loads(files["summary.json"])
    else:
        meta = verify()
    print({k: v for k, v in meta["controls"].items() if k != "coverage"})
