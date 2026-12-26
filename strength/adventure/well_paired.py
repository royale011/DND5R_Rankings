"""Use the same event-addressed road and H6 for both arms of each policy comparison."""

import base64
import gzip
import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import well_audit as audit
from . import well_repeat as panel
from . import well_results as main
from . import well_streams as study
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load, record
from .validation import digest, verify_bundle

runtime = study.runtime
ARMS = ("hands", "open", "exit", "bump", "sides", "reserve", "noAid", "cover")
ROOTS = ("main", "1", "2")


def name(k, s, a):
    return f"{k}-{s}-{a}"


def baseline(folder):
    data = {s: load(folder, s + "-event") for s in main.SIDES}
    exposed = {panel.address(x["q"])[:2] for rows in data.values() for x in rows if panel.witnessed(x)}
    return data, exposed


def settings(k):
    if k == "exit":
        return {}
    if k == "open":
        return {"advance": False}
    key = runtime.follow.ARMS[k][0] if k in runtime.follow.ARMS else k
    return runtime.follow.base.ARMS[key][1]


def questions(src, exposed, k):
    changes = settings(k)
    return [
        dict(x["q"], well={**x["q"]["well"], **changes}) for x in src if panel.address(x["q"])[:2] in exposed
    ]


def run(first, repeat, out, n, tags):
    require(
        0 < n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve())
        and set(tags) <= set(ARMS) - {"exit"},
        "external",
    )
    out.mkdir(exist_ok=True)
    for key, home in (("initial", first), ("repeat", repeat)):
        actors = load(home, "links")
        baseline_rows, eligible = baseline(home)
        for arm in tags or [p for p in ARMS if p != "exit"]:
            for side in main.SIDES:
                qs = questions(baseline_rows[side], eligible, arm)
                done = {}
                for level in (0,) if side == "full" else (1, 2):
                    batch = [q for q in qs if not level or q["level"] == level]
                    if not batch:
                        continue
                    uid = actors[str(level or "main")]
                    p = home / "programs" / uid
                    verify_bundle(p, uid)
                    outrows = runtime.stone_days.jobs(
                        [*runtime.stone_days.NODE, str(p / runtime.HARNESS), str(p), "event"], batch, n, 3
                    )
                    for r in outrows:
                        x = json.loads(gzip.decompress(base64.b64decode(r, validate=True)))
                        idx = panel.address(x["q"])
                        require(idx not in done, "duplicate reply")
                        done[idx] = x
                    verify_bundle(p, uid)
                rows = [done[panel.address(q)] for q in qs]
                require([r["q"] for r in rows] == qs, "different inputs")
                label = name(key, side, arm)
                record(out, label, rows)
                print(label, len(rows), digest(rows), flush=True)


def plans(rows):
    # Reuse the paired arithmetic without changing the global definition
    # of the original cohorts.
    return main.rollup(rows, sets=dict.fromkeys(main.SETS, ARMS))


def basis(folder):
    return {
        p.name: sha(p.read_bytes())
        for p in [
            Path(__file__),
            *(folder / f for f in ("audit.json", "dice.json", "repeat-dice.json", "history.csv")),
        ]
    }


def initial_path(x):
    vals = []
    for event in x["steps"]:
        v = event[4]
        if v and v.get("action") == "lip-contact":
            return digest(
                [x["first"], x["start"], x["reply"], vals, v["id"], v["enemy"], v["spent"], v["rise"]]
            )
        vals.append(event)
    return None


def build(first, repeat, work, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    # The three input reports have already been merged into the external result directory.
    main.public(out)
    logs = []
    drops = []
    modes = {}
    hashes = {}
    count = 0
    for key, home in (("initial", first), ("repeat", repeat)):
        source = study.public(out, key == "repeat")
        base, eligible = baseline(home)
        require(load(home, "links") == source["links"], "different actors")
        for side in main.SIDES:
            require(digest(base[side]) == source["hashes"][side + "-event"], "rolled again")
        starts = {side: [initial_path(x) for x in base[side]] for side in main.SIDES}
        for arm in ARMS:
            groups = {m: {} for m in grid_policy.MODES}
            for side in main.SIDES:
                baseline_rows = base[side]
                cases = baseline_rows if arm == "exit" else load(work, name(key, side, arm))
                expected = (
                    [r["q"] for r in baseline_rows]
                    if arm == "exit"
                    else questions(baseline_rows, eligible, arm)
                )
                require([x["q"] for x in cases] == expected, "other cohort")
                hashes[name(key, side, arm)] = digest(cases)
                by = {panel.address(x["q"]): x for x in cases}
                for j, old in enumerate(baseline_rows):
                    idx = panel.address(old["q"])
                    x = by.get(idx, old)
                    if idx not in by:
                        require(not starts[side][j], "skipped interaction")
                    if idx in by and arm != "exit":
                        count += 1
                        study.check_draws(x, "event")
                        require(initial_path(x) == starts[side][j], "strategy used advance knowledge")
                        if not starts[side][j]:
                            require(main.unchanged(x, old), "change without contact")
                    groups[idx[2]][side, *idx[:2]] = x
                    row, impacts = audit.inspect(x, side, arm)
                    logs.append({"panel": key, **row})
                    drops.extend({"panel": key, **e} for e in impacts)
            modes[key + "-" + arm] = grid_policy.choose(groups, audit.surface)
    totals, net, delta = plans(logs)
    history = main.lane_results.initial.old.read(out / "history.csv")
    for k in main.SETS:
        dice = main.lane_results.initial.old.read(
            out / ("difference.csv" if k == "initial" else "repeat-difference.csv")
        )
        for label, group in (("dice", dice), ("event", [r for r in delta if r["panel"] == k])):
            for stat in ("direction", "withOpen"):
                c = Counter(r[stat] for r in group if r["part"] == "all")
                history.append(
                    dict(scope=f"well-{k}-{label}-{stat}", n=sum(c.values()), **{t: c[t] for t in LABELS})
                )
    primary = main.public(out)["primary"]
    extra = [r for again in (False, True) for r in study.public(out, again)["geometry"].values()]
    if any(r["primary"] == "alternating" for r in [*extra, *modes.values()]):
        primary = "alternating"
    meta = {
        "rankEligible": False,
        "sources": basis(out),
        "primary": primary,
        "geometry": modes,
        "hashes": hashes,
        "reruns": count,
        "files": [
            save(out, "event-cases", logs, compress=True),
            save(out, "event-impact", drops),
            save(out, "event-teams", totals),
            save(out, "event-margins", net),
            save(out, "event-changes", delta),
            save(out, "cumulative", history),
        ],
    }
    (out / "scope.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=main.PUBLIC):
    a = main.public(folder)
    b, c = [study.public(folder, t) for t in (False, True)]
    info = json.loads((folder / "scope.json").read_bytes())
    require(
        info["sources"] == basis(folder)
        and not info["rankEligible"]
        and set(info["hashes"]) == {name(k, s, a) for k, s, a in product(main.SETS, main.SIDES, ARMS)}
        and set(info["geometry"]) == {k + "-" + v for k, v in product(main.SETS, ARMS)},
        "invalid evidence",
    )
    alt = any(
        x["primary"] == "alternating"
        for x in [a, *info["geometry"].values(), *b["geometry"].values(), *c["geometry"].values()]
    )
    require(info["primary"] == grid_policy.MODES[int(alt)], "different ruler")
    names = {
        "event-cases.csv.gz",
        "event-impact.csv",
        "event-teams.csv",
        "event-margins.csv",
        "event-changes.csv",
        "cumulative.csv",
    }
    require({k for k, n, h in info["files"]} == names, "missing evidence")
    for k, n, h in info["files"]:
        p = folder / k
        require(sha(p.read_bytes()) == h and len(main.lane_results.initial.old.read(p)) == n, "stale " + k)
    return info


if __name__ == "__main__":
    if sys.argv[1] == "report":
        build(*(Path(v) for v in sys.argv[2:]))
    else:
        run(*(Path(v) for v in sys.argv[1:4]), int(sys.argv[4]), sys.argv[5:])
