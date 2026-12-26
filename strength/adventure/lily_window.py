"""Read-only time cuts in a single confrontation. A dispelled curse does not certify physical safety."""

import json
import shutil
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_route as route
from strength.adventure import lily_tower as tower
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-window-20261226"
TIMES = (0, 30, 60, 120, 180, 300, 600, 1800, 3600)
LEADS = {"short": 18, "spoken": 126}
TERMS = ("lost", "equal", "all")


def instrument(out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external copy",
    )
    out.mkdir()
    for f in (
        "lily_recovery.mjs",
        "lily_panel.mjs",
        "lily_visit.mjs",
        "rest.mjs",
        "outpost_gate.mjs",
    ):
        shutil.copyfile(HERE / f, out / f)
    original = (HERE / "lily_engagement.mjs").read_text("utf8")
    pos = "result.conditionalAll = paid.day.all;"
    require(original.count(pos) == 1, "recheck observation point")
    path = out / "lily_engagement.mjs"
    path.write_text(
        original.replace(
            pos, pos + "\n    if(capture)capture({hand,site,postAt:accountedAt});"
        ),
        "utf8",
    )
    return path


def inputs():
    return {
        "rankEligible": False,
        "tower": route.audit(),
        "timing": LEADS,
        "code": {
            q.name: sha(q.read_bytes())
            for q in (
                Path(__file__),
                HERE / "lily_window.mjs",
                HERE / "lily_confirmation.mjs",
                HERE / "lily_engagement.mjs",
            )
        },
    }


def evaluate(folder):
    orig = {
        (v["identity"], int(v["wave"]), v["part"]): int(v["value"])
        for v in data(route.PUBLIC / "confirmation.csv")
    }
    seen = set()
    prior = Counter()
    totals = Counter()
    for b in (1, 2):
        for rep in range(route.REPEATS):
            body = json.loads((folder / f"{b}-{rep}").read_bytes())
            require(
                body["b"] == b
                and body["rep"] == rep
                and body["lead"] == LEADS
                and tuple(body["horizons"]) == TIMES
                and tuple(body["sample"]) == route.CONFIRM,
                "unmatched condition",
            )
            require(len(body["rows"]) == 286, "lost opening")
            for t, (seed, row) in enumerate(body["rows"]):
                require(
                    seed == 53000000 + b * 100000 + 1000 * rep + t
                    and seed not in seen
                    and len(row) == len(route.CONFIRM),
                    "bad replay",
                )
                seen.add(seed)
                for name, (record, windows) in zip(route.CONFIRM, row, strict=True):
                    for label, value in zip(
                        (
                            *TERMS,
                            "withdrawLost",
                            "withdrawEqual",
                            "withdrawAll",
                            "departed",
                            "started",
                        ),
                        record,
                        strict=True,
                    ):
                        prior[name, b, label] += value
                    if windows is None:
                        continue
                    require(
                        record[-2] == 1
                        and record[-1] == 0
                        and not any(record[:3])
                        and len(windows) == 2,
                        "not an escaped messenger",
                    )
                    prior[name, b, "eligible"] += 1
                    for method, trace in zip(LEADS, windows, strict=True):
                        last = [0, 0, 0]
                        for at, point in zip(TIMES, trace, strict=True):
                            require(
                                len(point) == 3
                                and all(
                                    type(k) is int and x <= k
                                    for x, k in zip(last, point, strict=True)
                                )
                                and 0 <= point[0] <= 12
                                and 0 <= point[1] <= 12
                                and point[1] % 3 == 0
                                and point[0] == 8 * int(point[1] > 0) + point[1] // 3
                                and point[2] == int(point[1] == 12)
                                and (at > LEADS[method] + 6 or not any(point)),
                                "impossible prefix",
                            )
                            last = point
                            for k, score in zip(TERMS, point, strict=True):
                                totals[name, b, method, at, k] += score
    for coordinate, value in orig.items():
        if coordinate[-1] in (
            *TERMS,
            "withdrawLost",
            "withdrawEqual",
            "withdrawAll",
            "departed",
            "started",
        ):
            require(
                value
                == (
                    prior[coordinate]
                    if coordinate[1]
                    else sum(
                        prior[coordinate[0], batch, coordinate[2]] for batch in (1, 2)
                    )
                ),
                "not identical to the confirmed exposure " + str(coordinate),
            )
    for b in (1, 2, 0):
        waves = (b,) if b else (1, 2)
        n = 286 * route.REPEATS * len(waves)
        for method in LEADS:
            for at in TIMES:
                for name in route.CONFIRM:
                    for term, unit in zip(TERMS, (12, 12, 1), strict=True):
                        subjects = []
                        for side in (name, "Ref"):
                            old = sum(prior[side, batch, term] for batch in waves)
                            extra = sum(
                                totals[side, batch, method, at, term] for batch in waves
                            )
                            subjects.append((old, extra))
                        (base, more), (ref, added) = subjects
                        yield {
                            "identity": name,
                            "wave": b,
                            "seconds": at,
                            "approach": method,
                            "part": term,
                            "units": unit,
                            "n": n,
                            "gone": sum(prior[name, q, "departed"] for q in waves),
                            "awake": sum(prior[name, q, "eligible"] for q in waves),
                            "confirmed": base,
                            "reserve": ref,
                            "removed": more,
                            "reserveRemoved": added,
                            "observedNet": float(F(base - ref, n * unit)),
                            "conditionalNet": float(
                                F(base + more - ref - added, n * unit)
                            ),
                            "rankEligible": False,
                        }


def build(src, work, out, n):
    require(
        not out.exists()
        and not work.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve()) for p in (src, work, out)
        )
        and 1 <= n <= 16,
        "fresh external destinations",
    )
    m = inputs()
    work.mkdir()
    native = work / "native"
    tower.generate(native, src)
    require(
        json.loads((native / "native.json").read_bytes()) == m["tower"],
        "different programs",
    )
    hook = instrument(work / "instrumented")
    tasks = [
        Job(
            f"{b}-{rep}",
            [
                "node",
                str(HERE / "lily_window.mjs"),
                str(hook),
                str(native),
                str(src / "party.json"),
                str(work / f"{b}-{rep}"),
                str(b),
                str(rep),
            ],
            timeout=900,
        )
        for b in (1, 2)
        for rep in range(route.REPEATS)
    ]
    for e in run_jobs(tasks, n):
        require(
            not e.timed_out and not e.error and not e.exitcode,
            e.key + " " + e.stderr.decode()[-500:],
        )
    results = list(evaluate(work))
    out.mkdir()
    m["table"] = save(out, "opportunity", results, compress=True)
    (out / "evidence.json").write_bytes(encode(m))
    print(m["table"][:2])


def audit():
    v = json.loads((PUBLIC / "evidence.json").read_bytes())
    k, count, h = v.pop("table")
    require(
        v == inputs()
        and k == "opportunity.csv.gz"
        and count == 1134 == len(data(PUBLIC / k))
        and sha((PUBLIC / k).read_bytes()) == h,
        "changed opportunity",
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        audit()
    else:
        build(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
