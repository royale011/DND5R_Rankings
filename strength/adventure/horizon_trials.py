"""Within-party pressure checks, exact partial bounds, no population estimates."""

from __future__ import annotations

import argparse
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor, as_completed
from fractions import Fraction as F
from pathlib import Path

from . import horizon_edition as edition, cove_trials as cove, decision_days as days
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, sha, write
from .marginal import contrast
from .validation import encode, digest, verify_bundle

DRIVER = HERE / "horizon_run.mjs"
FIRST = (853661, 975721)
SIZE = 16


def cases(seed):
    def case(
        label,
        *,
        survey=False,
        study="coordinate",
        opening="standard",
        book="carried",
        intent="save-book",
        corridor="screened",
        scouting="none",
        rest=True,
        fire="enter",
        buy=True,
        rain=True,
        **world,
    ):
        return dict(
            label=label,
            world=dict(
                seed=seed,
                field=dict(book=book, opening=opening, study=study),
                survey=survey,
                corridor=corridor,
                **world,
            ),
            policy=dict(
                intent=intent,
                scouting=scouting,
                caster="available",
                rest=rest,
                firePlan=fire,
                buy=buy,
                rain=rain,
            ),
        )

    def known(label, **kw):
        return case(label, survey=True, opening="locks", **kw)

    def meet(label, **kw):
        return case(label, scouting="meet", **kw)

    return [
        known("old", study="survey", intent="same"),
        known("protect-pact", study="survey", intent="save-pact"),
        known("protect-wizard", study="survey"),
        known("retain-knock"),
        known("book-at-home", study="survey", intent="save-pact", book="lodging"),
        known("occupied", landing="rockfall"),
        case("explore"),
        case("solo-preparation", opening="locks"),
        case("book-missing", book="lodging"),
        case("blind-skip", rest=False),
        case("routine-eye", opening="recon", rest=False),
        case("no-trace", study="keep"),
        case("observed", corridor="exposed"),
        case("response", corridor="investigate"),
        case("unclear", corridor="unmeasured"),
        case("barrier", corridor="blocked"),
        case("landslide", landing="rockfall"),
        case("guards", entrance="exposed"),
        case("hoard", b13Cover="three-quarters"),
        case("doorway", sideDoor="exposed"),
        case("village", scouting="report"),
        case("village-no-rest", scouting="report", opening="recon", rest=False),
        meet("road", safeSeconds=3606),
        meet("short", safeSeconds=3605),
        meet("original"),
        meet("report-lock", safeSeconds=3606, study="report", survey=True),
        case(
            "keep-quiet",
            scouting="quiet",
            safeSeconds=3606,
            study="report",
            survey=True,
        ),
        case("purchase", tools=False, cash=2500),
        case("small-purse", tools=False, cash=2499),
        case("pass-shop", tools=False, cash=2500, buy=False),
        case("shop-late", tools=False, cash=2500, shoppingSeconds=32400),
        case(
            "disclosed",
            survey=True,
            tools=False,
            cash=2499,
            study="report",
            scouting="meet",
            safeSeconds=3606,
        ),
        case(
            "withheld",
            survey=True,
            tools=False,
            cash=2499,
            study="report",
            scouting="quiet",
            safeSeconds=3606,
        ),
        case("book-later", opening="recon", book="lodging", rest=False),
        case("shorter", opening="recon", scouting="report", rest=True),
        case("door-only", scouting="meet", safeSeconds=3606, study="report"),
        case("road-before", scouting="quiet", safeSeconds=3606, study="report"),
        case("rain-long", prepareWater=True, fire="outside", collapseRound=10),
        case(
            "rain-held-long",
            prepareWater=True,
            fire="outside",
            collapseRound=10,
            rain=False,
        ),
        case("rain-team", prepareWater=True, fire="support"),
        case("rain-team-held", prepareWater=True, fire="support", rain=False),
        case("no-crew", fire="support", helperResponse=False),
        case("support", fire="support"),
        case("outside", fire="outside"),
        case("rain", prepareWater=True, fire="outside"),
        case("rain-held", prepareWater=True, fire="outside", rain=False),
        case("hurry", collapseRound=2),
        case("hurry-outside", collapseRound=2, fire="outside"),
        case("later", collapseRound=4),
        case("later-outside", collapseRound=4, fire="outside"),
        case("long", collapseRound=10),
        case("long-outside", collapseRound=10, fire="outside"),
    ]


def check(seed, pack):
    require(
        [(r["seed"], r["label"]) for r in pack]
        == [(seed, j["label"]) for j in cases(seed)],
        "changed row order",
    )
    d = {r["label"]: r for r in pack}
    require(len(d) == len(pack), "non-unique case")
    for a, b, prefix in [
        ("retain-knock", "occupied", "untilCast"),
        ("explore", "barrier", "beforeObstacle"),
        ("explore", "observed", "witness"),
        ("explore", "response", "beforeObservers"),
        ("explore", "unclear", "beforeObservers"),
        ("explore", "landslide", "untilPicture"),
        ("rain", "rain-long", "firePrefix"),
        ("rain-held", "rain-held-long", "firePrefix"),
        ("outside", "long-outside", "firePrefix"),
        ("explore", "long", "firePrefix"),
    ]:
        if d[a][prefix] is None:
            require(
                d[a]["witness"] == d[b]["witness"],
                "divergence before missing checkpoint",
            )
        require(
            d[a][prefix] == d[b][prefix], "unobserved world changed decisions: " + b
        )
    require(
        d["rain"]["extinguished"]
        and d["rain-long"]["extinguished"]
        and not d["rain-held"]["extinguished"]
        and not d["rain-held-long"]["extinguished"],
        "wet and dry clocks cannot be compared",
    )
    for label, r in d.items():
        require(r["rankEligible"] is False and 0 <= r["saved"] <= 3, "bad result")
        if label in ("small-purse", "pass-shop", "purchase"):
            require(not r["bought"] or label == "purchase", "free purchase")
        if label in (
            "blind-skip",
            "original",
            "short",
            "routine-eye",
            "village-no-rest",
        ):
            require(
                r["rest"] is None and not any(x[0] == "short-rest" for x in r["swaps"]),
                "free short rest",
            )
        if label == "keep-quiet":
            require(not r["report"] and not r["swaps"], "unheard report")
        if label in (
            "solo-preparation",
            "book-missing",
            "blind-skip",
            "no-trace",
            "original",
            "short",
        ):
            require(not r["steps"] and not r["spell"], "impossible travel")
        if (
            label
            in ("observed", "explore", "response", "unclear", "barrier", "landslide")
            and r["status"]
        ):
            if label in ("observed", "explore"):
                require(
                    r["status"] == "visualized"
                    and r["steps"] == 33
                    and r["feet"] == 742
                    and bool(r["observed"]) == (label == "observed"),
                    "trace drift",
                )
            else:
                require(
                    not r["spell"]
                    and r["status"]
                    in (
                        "solid-barrier",
                        "observed-blockage",
                        "unknown-cover",
                        "response-unknown",
                    ),
                    "unseen destination",
                )
        if (
            label
            in (
                "retain-knock",
                "protect-pact",
                "protect-wizard",
                "book-at-home",
                "occupied",
                "old",
            )
            and r["spell"]
        ):
            require(
                r["spell"]
                == ("wizard" if label in ("old", "protect-pact") else "warlock"),
                "wrong volunteer",
            )
        if label == "retain-knock":
            require(
                not any(x[0] == "short-rest" for x in r["swaps"]), "unnecessary swap"
            )
        if label == "report-lock" and r["rest"] is not None:
            require(
                r["report"] == "rest-stop"
                and len(r["swaps"]) == 1
                and r["swaps"][0][2] == "Knock",
                "lost report",
            )
    return d


def interval(row):
    n = row["saved"]
    require(
        type(n) is int
        and 0 <= n <= 3
        and (row["vane"] is None or type(row["vane"]) is bool),
        "invalid score",
    )
    base = F(13 * n, 60)
    return (
        row["seed"],
        base + F(7, 20) * (row["vane"] is True),
        base + F(7, 20) * (row["vane"] is not False),
    )


def summary(rows, seeds):
    by_case = {c["label"]: [] for c in cases(0)}
    require(
        seeds
        and len(seeds) % 2 == 0
        and len(seeds) == len(set(seeds))
        and len(rows) == len(by_case) * len(seeds),
        "partial schedule",
    )
    for i, n in enumerate(seeds):
        chunk = rows[i * len(by_case) : (i + 1) * len(by_case)]
        for key, row in check(n, chunk).items():
            by_case[key].append(row)

    def stats(sample):
        n = len(sample)
        _, low, high = zip(*(interval(r) for r in sample))
        return dict(
            n=n,
            saved=sum(r["saved"] for r in sample),
            allThree=sum(r["saved"] == 3 for r in sample),
            physicallyInstalled=sum(r["installed"] for r in sample),
            success=sum(r["vane"] is True for r in sample),
            unresolved=sum(r["vane"] is None for r in sample),
            shortRest=sum(r["rest"] is not None for r in sample),
            bought=sum(r["bought"] for r in sample),
            looked=sum(r["steps"] > 0 for r in sample),
            paid={
                who: sum(p[0] == who for r in sample for p in r["paid"])
                for who in ["cleric", "warlock", "wizard"]
            },
            low=str(sum(low) / n),
            high=str(sum(high) / n),
        )

    half = len(seeds) // 2
    results = {
        k: dict(total=stats(v), batches=[stats(v[:half]), stats(v[half:])])
        for k, v in by_case.items()
    }
    differences = {}
    for l, r in [
        ("protect-pact", "protect-wizard"),
        ("old", "retain-knock"),
        ("village", "road"),
        ("original", "road"),
        ("report-lock", "keep-quiet"),
        ("blind-skip", "routine-eye"),
        ("blind-skip", "explore"),
        ("pass-shop", "purchase"),
        ("small-purse", "purchase"),
        ("explore", "observed"),
        ("explore", "response"),
        ("explore", "support"),
        ("rain-held", "rain"),
        ("rain-held-long", "rain-long"),
        ("rain-held", "rain-long"),
        ("rain-team-held", "rain-team"),
        ("shorter", "village-no-rest"),
        ("withheld", "disclosed"),
        ("road-before", "door-only"),
        ("door-only", "road"),
        ("hurry", "hurry-outside"),
        ("explore", "outside"),
        ("later", "later-outside"),
        ("long", "long-outside"),
    ]:
        diff = contrast(*[map(interval, by_case[k]) for k in [l, r]])
        differences[l + "->" + r] = {
            k: str(v) if type(v) is F else v for k, v in diff.items()
        }
    return dict(results=results, differences=differences)


def one(folder, jobs):
    return days.execute([DRIVER, folder, encode(jobs).decode()])


def run(work, base, workers, *, seeds=None):
    work = Path(work).resolve()
    require(
        not work.exists() and not work.is_relative_to(ROOT),
        "use a new external directory",
    )
    cpu = physical_set(workers)
    folder = edition.build(work, base)
    probe = seeds is not None
    if not probe:
        seeds = [start + i for start in FIRST for i in range(SIZE)]
    plan = dict(
        edition=folder.name,
        native=cove.NATIVE,
        parent=edition.PARENT,
        probe=probe,
        seeds=seeds,
        cases=cases(0),
        rankEligible=False,
        program={
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                Path(edition.__file__),
                HERE / "horizon_play.mjs",
                DRIVER,
                HERE / "marginal.py",
                *(HERE / m for m in edition.MODULES),
            )
        },
    )
    write(work / "plan.json", encode(plan))
    jobs = [cases(n)[i : i + 4] for n in seeds for i in range(0, len(cases(0)), 4)]
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(cpu,),
    ) as pool:
        pending = {pool.submit(one, folder, j): i for i, j in enumerate(jobs)}
        for task in as_completed(pending):
            i = pending[task]
            part = task.result()
            require(
                [r["label"] for r in part] == [j["label"] for j in jobs[i]],
                "missing trial",
            )
            write(work / f"runs/{i}.json", encode(part))
    rows = [
        r
        for i in range(len(jobs))
        for r in json.loads((work / f"runs/{i}.json").read_bytes())
    ]
    verify_bundle(folder, folder.name)
    verify_bundle(work / cove.NATIVE, cove.NATIVE)
    require(
        all(sha((HERE / k).read_bytes()) == v for k, v in plan["program"].items()),
        "code changed during run",
    )
    data = dict(plan=plan, observations=digest(rows), **summary(rows, seeds))
    write(work / "horizon.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    write(work / "horizon.json", encode(data))
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()
    print(
        run(a.work, a.base, a.workers, seeds=[622392, 737324] if a.probe else None)[
            "observations"
        ]
    )
