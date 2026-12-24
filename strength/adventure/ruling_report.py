"""Evidence pack for the 1C carry and the cross-adventure rulings. No ranking writes."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import grid_policy as grid
from . import museum_attic as attic
from . import museum_egress as old
from . import museum_outfit as kit
from . import ruling_alert as alert
from . import ruling_audit as audit
from . import ruling_batch as batch
from . import ruling_dc as dc
from . import ruling_duct as duct
from . import ruling_examples as examples
from . import ruling_flight as air
from . import ruling_journey as trip
from . import ruling_pairs as compare
from . import ruling_retry as retry
from . import ruling_seat as seat
from . import ruling_study as study
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/rulings-20261224"
HERE = Path(__file__).parent
FILES = (
    "pairs.py",
    "seat.py",
    "retry.py",
    "dc.py",
    "duct.py",
    "alert.py",
    "audit.py",
    "report.py",
    "examples.py",
    "flight.py",
    "journey.py",
    "batch.py",
    "study.py",
    "camp.js.inc",
    "posts.js.inc",
    "secure.js.inc",
)
NAMES = (
    "bodies",
    "cases",
    "sight",
    "openings",
    "rest",
    "examples",
    "call",
    "access",
    "lines",
    "duct",
    "teams",
)
DRIVER = {"carry": digest(attic.driver()), "study": digest(study.driver())}


def header():
    return dict(
        version="special-rules-1",
        rankEligible=False,
        scoresWritten=False,
        parent=sha((old.PUBLIC / "evidence.json").read_bytes()),
        rules=examples.inputs(),
        cases=examples.verify(),
        runs=batch.RUNS,
        plans=list(batch.FULL),
        driver=DRIVER
        | {
            "walk": DRIVER["carry"],
            "seat": DRIVER["study"],
            "delay": DRIVER["study"],
            "again": DRIVER["study"],
        },
        edition={
            "carry": audit.EDITION,
            "study": audit.STUDY,
            "seat": audit.SEAT,
            "delay": audit.SEAT,
            "again": audit.SEAT,
            "walk": old.CODES["attic"],
        },
        source={name: sha((HERE / ("ruling_" + name)).read_bytes()) for name in FILES},
    )


def flight_checks(cards):
    groups = {mode: {} for mode in grid.MODES}
    scenarios = [q for q in batch.cases() if q["subject"] == "Rogue"]
    for mode, items in groups.items():
        alt = mode == "alternating"
        for q in scenarios:
            for i in range(batch.RUNS):
                for name, plan in air.PLANS.items():
                    t = air.contest(q["seed"], i, plan, alt)
                    items[q["seed"], i, name] = t
                    if name in ("free", "care"):
                        old_method = "appear" if name == "free" else name
                        prior = air.flight.contest(q, i, cards, old_method, alt)
                        require(
                            all(
                                t[x] == prior[x]
                                for x in ("location", "feet", "stop", "at")
                            ),
                            "lost historical comparison",
                        )
    ruling = grid.choose(groups, audit.movement)
    rows = []
    for mode, runs in groups.items():
        for name, plan in air.PLANS.items():
            for side in (29, 30):
                g = [
                    runs[q["seed"], i, name]
                    for q in scenarios
                    if q["seed"] // 1000000 == side
                    for i in range(batch.RUNS)
                ]
                cnt = Counter(t["stop"] for t in g)
                require(len(g) == 512, "incomplete comparison")
                rows.append(
                    dict(
                        plan=name,
                        mode=mode,
                        batch=side,
                        openings=4,
                        visits=len(g),
                        failedGrip=cnt["need-another-carrier"],
                        held=cnt["held-in-V13"],
                        gallery=cnt["dropped-in-V13"],
                        aperture=cnt["dropped-in-V12"],
                        hall=cnt["dropped-in-hall"],
                        unseen=cnt["sight-pending"],
                        street=cnt["street"]
                        if plan.grab != "blocked" and not cnt["sight-pending"]
                        else None,
                        ready=sum(
                            any(z[1] == "watch-stand" for z in t["events"]) for t in g
                        ),
                        throws=sum(z[1] == "spear" for t in g for z in t["events"]),
                        far=sum(
                            z[1] == "spear" and z[6] > 20
                            for t in g
                            for z in t["events"]
                        ),
                        slotsLeft=2 - len(plan.targets)
                        if plan.grab != "blocked"
                        else None,
                    )
                )
    return ruling, rows


def replay(get, cards, spell):
    # Rebuild every omitted request from source and compare the complete packet hash.
    bodies = {}
    cases = []
    results = {}
    checks = []
    rests = []
    sample = set()
    for tag, stream in [
        ("carry", batch.packets(cards, spell)),
        ("study", study.requests(cards, spell)),
    ]:
        for q in stream:
            v = get(tag, q)
            h = audit.validate(q, v, cards, DRIVER[tag])
            e = q["expedition"]
            mode = grid.MODES[int(q["alternate"])]
            name = q["method"]
            seat = q["subject"]
            detail = (seat, mode, q["seed"], q["repeat"], name)
            body = {k: w for k, w in v.items() if k != "q"}
            serial = encode(body)
            code = bodies.setdefault(serial, len(bodies))
            points = v["award"]["handoff"]
            option = q.get("control", e.get("study", {}).get("name", ""))
            row = dict(
                kind=tag,
                seat=seat,
                mode=mode,
                seed=q["seed"],
                repeat=q["repeat"],
                plan=name,
                option=option,
                body=code,
                stop=e["stop"],
                heldBy=h,
                receipt=points,
                at=v["at"],
                slots=v["body"][1][3][0],
            )
            cases.append(row)
            if tag == "study":
                x = e["study"]
                yes = v["gate"]["study"]["used"]
                rests.append(
                    dict(
                        seat=seat,
                        mode=mode,
                        seed=q["seed"],
                        plan=name,
                        book=x["holder"],
                        window=option,
                        start=x["start"],
                        end=x["end"],
                        finished=x["start"] + 3600 if yes else None,
                        paid=len(e["targets"]),
                        recovered=int(yes),
                        slots=row["slots"],
                        handoff=points,
                    )
                )
                continue
            if option:
                require(points is None, "paid an incomplete receipt")
            elif seat in ("Rogue", "Ref") and name in batch.FULL:
                require(detail not in results, "double counting")
                results[detail] = points == 75
            key = (tag, mode, name, seat, e["stop"], option)
            if key not in sample:
                sample.add(key)
                checks.append(row | dict(trace=e["trace"], key=digest(q)))
    opens = []
    for seed in sorted({q["seed"] for q in batch.cases()}):
        for mode in grid.MODES:
            for name in batch.FULL:
                paired = []
                for i in range(batch.RUNS):
                    paired.append(
                        tuple(results[s, mode, seed, i, name] for s in ("Rogue", "Ref"))
                    )
                x, y = map(sum, zip(*paired, strict=True))
                opens.append(
                    dict(
                        seed=seed,
                        mode=mode,
                        plan=name,
                        pairs=len(paired),
                        rogue=x,
                        reference=y,
                        net=x - y,
                        rogueOnly=paired.count((True, False)),
                        refOnly=paired.count((False, True)),
                    )
                )
    require(
        len(cases) == 26120
        and len(results) == 24576
        and len(opens) == 96
        and len(rests) == 576,
        "coverage",
    )
    teams = list(compare.fourth(get, cards, spell, DRIVER, bodies, cases))
    require(len(cases) == 33432 and len(teams) == 16, "missing followup")
    return [
        [dict(id=idx, payload=b.decode()) for b, idx in bodies.items()],
        cases,
        opens,
        rests,
        checks,
        list(alert.scenarios(results, grid.MODES, batch.RUNS)),
        list(dc.challenge(results, grid.MODES, batch.RUNS, batch.FULL)),
        teams,
    ]


def derive(get):
    parent = json.loads((old.PUBLIC / "evidence.json").read_bytes())
    cards, spell = parent["roles"], parent["spell"]
    require(
        parent["version"] == "museum-egress-v1"
        and all(parent[k] == v for k, v in old.contract(cards, spell).items()),
        "stale parent",
    )
    current = header()
    current["grid"], cells = flight_checks(cards)
    raw, cases, opens, rests, checks, calls, access, teams = replay(get, cards, spell)
    require(not current["grid"]["quarantined"], "inspect quarantine before publishing")
    lines, shaft = duct.pilot(sorted({q["seed"] for q in batch.cases()}), batch.RUNS)
    return current, [
        raw,
        cases,
        cells,
        opens,
        rests,
        checks,
        calls,
        access,
        lines,
        shaft,
        teams,
    ]


def publish(root, out):
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "fresh external output",
    )
    require(
        trip.build(root).name == audit.EDITION
        and study.build(root).name == audit.STUDY
        and seat.build(root).name == audit.SEAT,
        "wrong edition",
    )
    parent = json.loads((old.PUBLIC / "evidence.json").read_bytes())
    require(
        kit.profiles(root) == parent["roles"] and kit.summon(root) == parent["spell"],
        "different caster",
    )

    def get(tag, q):
        p = root / tag / (digest(q) + ".json")
        raw = p.read_bytes()
        v = json.loads(raw)
        require(
            encode(v) == raw
            and b"/home/" not in raw
            and b"/tmp/" not in raw
            and len(raw) < 65536,
            "unexpected native output",
        )
        return v

    h, rows = derive(get)
    out.mkdir(parents=True)
    h["tables"] = [
        save(out, n, r, compress=n in ("bodies", "cases"))
        for n, r in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(h) + b"\n")
    return h["tables"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    manifest = info.pop("tables")
    require(
        [t[0] for t in manifest]
        == [x + ".csv" + (".gz" if x in ("bodies", "cases") else "") for x in NAMES],
        "unexpected tables",
    )
    tables = []
    for name, count, stamp in manifest:
        file = folder / name
        require(sha(file.read_bytes()) == stamp, "changed table " + name)
        table = data(file)
        require(len(table) == count, "lost rows")
        tables.append(table)
    bodies, ids = tables[:2]
    cursor = iter(ids)

    def get(tag, q):
        r = next(cursor, None)
        require(r and r["kind"] == tag, "missing trial")
        return json.loads(bodies[int(r["body"])]["payload"]) | {"q": q}

    h, rows = derive(get)
    require(h == info and next(cursor, None) is None, "missing or stale evidence")
    for name, observed, expected in zip(NAMES, tables, rows, strict=True):
        require(
            observed
            == [
                {k: str(x) if x is not None else "" for k, x in z.items()}
                for z in expected
            ],
            "changed cells " + name,
        )
    return manifest


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--publish", type=Path, nargs=2, metavar=("WORK", "OUT"))
    p.add_argument("--verify", type=Path, default=PUBLIC)
    p.add_argument("--run", type=Path)
    p.add_argument("--workers", type=int, default=12)
    a = p.parse_args()
    if a.run:
        batch.run(a.run, a.workers)
        study.run(a.run, a.workers)
        seat.run(a.run, a.workers)
        retry.run(a.run, a.workers)
        retry.follow(a.run, a.workers)
    elif a.publish:
        print(publish(*a.publish))
    else:
        print(verify(a.verify))
