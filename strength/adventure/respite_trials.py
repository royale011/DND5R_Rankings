"""Current 2D task. Monitor limits never impose collapse, death or loss of a reward."""

import argparse
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor, as_completed
from fractions import Fraction as F
from pathlib import Path

from . import decision_days as days, respite_edition as edition
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, sha, write
from .marginal import contrast
from .validation import digest, encode, verify_bundle

FIRST = (1535011, 1643317)
SIZE = 16
DRIVER = HERE / "respite_run.mjs"


def cases(seed):
    def case(
        label,
        *,
        study="coordinate",
        book="carried",
        opening="standard",
        rain="save",
        water=False,
        formation="enter",
        intent="save-book",
        survey=False,
        scouting="none",
        corridor="screened",
        rest=True,
        decline=False,
        carrier="rogue",
        take=True,
        **settings,
    ):
        return dict(
            label=label,
            world=dict(
                seed=seed,
                field=dict(book=book, opening=opening, study=study),
                corridor=corridor,
                survey=survey,
                prepareWater=water,
                **settings,
            ),
            policy=dict(
                intent=intent,
                carrier=carrier,
                takeSecond=take,
                scouting=scouting,
                rest=rest,
                firePlan=formation,
                rain=rain,
                buy=True,
                caster="available",
                fire=dict(decline=decline),
            ),
        )

    return [
        case("cover-unknown", corridor="unmeasured"),
        case("screened"),
        case("ambush", corridor="exposed"),
        case("guards", entrance="exposed"),
        case("report", scouting="report"),
        case("road", scouting="meet", safeSeconds=3606),
        case("short-road", scouting="meet", safeSeconds=3600),
        case("book-missing", book="lodging"),
        case("early", opening="recon", rest=False),
        case("shopping", tools=False, cash=2500),
        case("short-cash", tools=False, cash=2499),
        case(
            "reserve-pact",
            opening="locks",
            survey=True,
            study="survey",
            intent="save-pact",
        ),
        case("reserve-wizard", opening="locks", survey=True, study="survey"),
        case("retain", opening="locks", survey=True),
        case("fallen-rock", opening="locks", survey=True, landing="rockfall"),
        case("outside", formation="outside", water=True),
        case("outside-early", formation="outside", water=True, rain="now"),
        case("outside-watch", formation="outside", water=True, rain="wait"),
        case("split", formation="split", water=True),
        case("split-early", formation="split", water=True, rain="now"),
        case("split-watch", formation="split", water=True, rain="wait"),
        case("one-load", formation="split", water=True, loadsPerFire=1),
        case("three-loads", formation="split", water=True, loadsPerFire=3),
        case("not-enough-time", observationRounds=1),
        case("no-helpers", formation="enter", helperResponse=False),
        case("declined", decline=True),
        case("refuse-passage", declines="rogue"),
        case("handoff", carrier="warlock"),
        case("first-only", take=False),
        case("picture-private", opening="locks", study="eye"),
        case(
            "quiet",
            scouting="quiet",
            safeSeconds=3606,
            study="report",
            survey=True,
            tools=False,
            cash=2499,
        ),
        case(
            "warned",
            scouting="meet",
            safeSeconds=3606,
            study="report",
            survey=True,
            tools=False,
            cash=2499,
        ),
    ]


def score(row):
    # Per-victim partial identification survives even if the coarse monitor
    # cannot yet close the whole rescue component.
    saved, lost, ready = (row[k] for k in ("saved", "lost", "vane"))
    require(
        type(saved) is int
        and type(lost) is int
        and saved >= 0
        and lost >= 0
        and saved + lost <= 3
        and (ready is None or type(ready) is bool),
        "invalid day components",
    )
    return (
        row["seed"],
        F(13 * saved, 60) + F(7, 20) * (ready is True),
        F(13 * (3 - lost), 60) + F(7, 20) * (ready is not False),
    )


def check(rows, seeds):
    require(
        len(seeds) == len(set(seeds)) > 0
        and len(seeds) % 2 == 0
        and [(r["seed"], r["label"]) for r in rows]
        == [(n, c["label"]) for n in seeds for c in cases(n)],
        "unmatched replays",
    )
    by = {k["label"]: [] for k in cases(0)}
    for row in rows:
        by[row["label"]].append(row)
        state = row["relief"]
        require(
            row["rankEligible"] is False
            and row["saved"]
            == len(state["rescued"])
            == sum(t is not None for t in row["arrived"])
            and row["lost"] == len(state["lost"])
            and sorted(state["lost"] + state["rescued"] + state["unresolved"])
            == ["kitchen", "pinned", "unconscious"],
            "unmatched rescue receipts",
        )
        if state["state"] != "clear":
            require(
                row["vane"] is None
                and row["brief"] is None
                and not row["purchased"]
                and not row["rest"],
                "unearned onward travel",
            )
        if row["vane"] is not None:
            require((None not in row["installed"]) == row["vane"], "incorrect delivery")
        if row["label"] == "declined":
            require(
                row["lost"] == 3 and not row["saved"], "missing refusal consequence"
            )
        else:
            require(row["lost"] == 0, "false casualty")
        if row["label"] == "not-enough-time":
            require(row["untilExit"] == 6, "clock drift")
        if (
            row["label"]
            in ("fallen-rock", "refuse-passage", "first-only", "picture-private")
            and row["vane"] is not None
        ):
            require(
                row["installed"][0] is not None
                and row["installed"][1] is None
                and row["vane"] is False,
                "failed to recover first gem or credited incomplete pair",
            )
        if row["label"] == "picture-private":
            require(
                all(e[1] != "Dimension Door" for e in row["spells"]),
                "transferred a private image",
            )
        if row["label"] == "short-road":
            require(row["rest"] is None, "unearned rest")
        if row["label"] == "short-cash":
            require(not row["purchased"], "unpaid purchase")
    for a, b, receipt in [
        ("retain", "fallen-rock", "firstPaid"),
        ("retain", "fallen-rock", "firstObserved"),
        ("screened", "ambush", "witness"),
    ]:
        for x, y in zip(by[a], by[b], strict=True):
            require(
                x[receipt] == y[receipt]
                and (x[receipt] is not None or x["witness"] == y["witness"]),
                "leaked hidden change",
            )
    return by


def stats(sample):
    _, lo, hi = zip(*(score(r) for r in sample))
    n = len(sample)
    return dict(
        n=n,
        saved=sum(r["saved"] for r in sample),
        lost=sum(r["lost"] for r in sample),
        after18=sum(t is not None and t >= 18 for r in sample for t in r["arrived"]),
        lateGroups=sum(
            any(t is not None and t >= 18 for t in r["arrived"]) for r in sample
        ),
        allThree=sum(r["saved"] == 3 for r in sample),
        vane=sum(r["vane"] is True for r in sample),
        open=sum(r["vane"] is None for r in sample),
        wet=sum(
            any(p[1] == "Create or Destroy Water" for p in r["spells"]) for r in sample
        ),
        earlyExit=sum(r["relief"]["state"] == "observation-stop" for r in sample),
        brief=sum(r["brief"] is not None for r in sample),
        low=str(sum(lo) / n),
        high=str(sum(hi) / n),
    )


def aggregate(rows, seeds):
    grouped = check(rows, seeds)
    half = len(seeds) // 2
    totals = {
        name: dict(total=stats(v), half=[stats(v[:half]), stats(v[half:])])
        for name, v in grouped.items()
    }
    paired = {}
    for a, b in [
        ("outside", "outside-early"),
        ("outside", "outside-watch"),
        ("split", "split-early"),
        ("split", "split-watch"),
        ("short-cash", "shopping"),
        ("short-road", "road"),
        ("report", "road"),
        ("reserve-pact", "reserve-wizard"),
        ("quiet", "warned"),
    ]:
        change = contrast(map(score, grouped[a]), map(score, grouped[b]))
        # Clock differences only for games in which both parties reached the meeting.
        times = [
            y["brief"] - x["brief"]
            for x, y in zip(grouped[a], grouped[b], strict=True)
            if x["brief"] is not None and y["brief"] is not None
        ]
        paired[a + "->" + b] = dict(
            delta={k: str(v) if type(v) is F else v for k, v in change.items()},
            timed=len(times),
            secondsToBriefing=str(F(sum(times), len(times))) if times else None,
        )
    return dict(results=totals, paired=paired)


def one(folder, jobs):
    return days.execute([DRIVER, folder, encode(jobs).decode()])


def run(work, base, workers, probe=False):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT),
        "new external directory required",
    )
    cpus = physical_set(workers)
    folder = edition.build(work, base)
    seeds = [622392, 737324] if probe else [n + i for n in FIRST for i in range(SIZE)]
    plan = dict(
        seeds=seeds,
        probe=probe,
        rankEligible=False,
        cases=cases(0),
        edition=folder.name,
        parent=edition.PARENT,
        program={
            p.name: sha(p.read_bytes())
            for p in [
                DRIVER,
                HERE / "respite_watch.mjs",
                edition.CARD,
                Path(__file__),
                Path(edition.__file__),
                HERE / "marginal.py",
            ]
        },
    )
    write(work / "plan.json", encode(plan))
    parts = [cases(n)[i : i + 4] for n in seeds for i in range(0, len(cases(0)), 4)]
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(cpus,),
    ) as pool:
        pending = {pool.submit(one, folder, p): i for i, p in enumerate(parts)}
        for f in as_completed(pending):
            write(work / f"runs/{pending[f]}.json", encode(f.result()))
    rows = [
        r
        for i in range(len(parts))
        for r in json.loads((work / f"runs/{i}.json").read_bytes())
    ]
    verify_bundle(folder, folder.name)
    verify_bundle(work / edition.parent.cove.NATIVE, edition.parent.cove.NATIVE)
    require(
        all(sha((HERE / n).read_bytes()) == v for n, v in plan["program"].items()),
        "program changed",
    )
    out = dict(plan=plan, observations=digest(rows), **aggregate(rows, seeds))
    write(work / "respite.json", encode(out))
    write(work / "respite.jsonl", b"".join(encode(r) + b"\n" for r in rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()
    run(a.work, a.base, a.workers, a.probe)
