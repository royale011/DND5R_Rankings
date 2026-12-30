"""Replay actual local choices; preserve unaffected starts and repeated seeds separately."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import cavern_archive as archive
from . import cavern_audit as audit
from . import cavern_contrast as contrast
from . import cavern_crossing as crossing
from . import cavern_factor as factor
from . import cavern_fall as fall
from . import cavern_metrics as metrics
from . import cavern_quiet as muted
from . import cavern_screen as screen
from . import cavern_sound as sound
from . import cavern_sources
from . import cavern_trial as trial
from . import cavern_watch as helpers
from . import cavern_windows as windows
from . import grid_policy as grid
from . import tabletop_archive as previous
from .decision_trials import table as encode_csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = trial.PUBLIC


def controls():
    result = {}
    initial = {}
    original = trial.base.PUBLIC
    inputs = previous.read(original, "scout")
    parent = json.loads((original / "summary.json").read_bytes())
    require(
        all(sha(v) == parent["files"][k] for k, v in inputs.items()), "replaced control"
    )
    for m, j, r in previous.restore(inputs, "scout", None):
        key = metrics.identity(m, j)
        require(key not in result, "duplicate control")
        result[key] = (j, metrics.describe(m, "original", j, r))
        if result[key][1]["entered"]:
            initial[key] = audit.start_hash(r)
            yield key, r, initial[key], result[key]
        else:
            yield key, r, None, result[key]
    require(
        len(result) == 2048 and set(initial) == trial.sample(), "selected on injury"
    )


def render(load, standby):
    eligible = {}
    before_mark = {}
    markers = {}
    answers = {}
    pre = {}
    jobs = {}
    checks = {}
    banks = {}
    stops = []
    cries = {}
    path_hashes = {}
    moments = []
    same = []
    shouts = []
    floor = []
    prior = {}
    issues = {m: defaultdict(list) for m in grid.MODES}

    def losses(row, m, r):
        if not row["down"]:
            return
        for fire in (False, True):
            item = fall.review(m, r, fire)
            floor.append(
                {
                    **{
                        k: row[k]
                        for k in (
                            "grid",
                            "batch",
                            "team",
                            "seat",
                            "plan",
                            "seed",
                            "arm",
                        )
                    },
                    "pressure": int(fire),
                    **item,
                }
            )

    for k, r, pair, (j, x) in controls():
        if pair:
            pre[k] = pair
            before_mark[k] = contrast.endpoint(r["route"])
        prior[k] = x
        jobs[k] = j
        issues[k[0]][k[-1]]
        losses(x, k[0], r)
    out = {}
    counts = Counter()
    for name in archive.RUNS:
        data = load(name)
        out.update(data)
        for m, arm, j, r in archive.restore(data, name):
            k = metrics.identity(m, j)
            require(
                k in pre and (k, arm) not in answers and audit.start_hash(r) == pre[k],
                "changed prior or extra branch",
            )
            try:
                audit.check(m, j, r)
            except grid.RangeConflict as err:
                issues[m][k[-1]].append([list(k[1:4]), arm, str(err)])
            row = metrics.describe(m, arm, j, r)
            answers[k, arm] = row
            moments.append(windows.observe(row, r))
            counts[name] += 1
            if helpers.opportunity(arm, j, r):
                eligible[helpers.key(m, arm, j)] = (j, r)
            if arm in ("ordinary", "legacy"):
                markers[k, arm] = contrast.endpoint(r["route"])
            losses(row, m, r)
            cry = r["route"]["deep"]["call"]
            if cry:
                shouts.append(
                    {
                        **{
                            a: row[a]
                            for a in (
                                "grid",
                                "batch",
                                "team",
                                "seat",
                                "plan",
                                "seed",
                                "arm",
                                "at",
                                "where",
                                "feet",
                                "sound",
                                "heard",
                                "witness",
                                "vaultOnly",
                                "early",
                            )
                        },
                        "height": cry["source"][2],
                        "toPost": min(
                            d for who, d in cry["guards"] if who.startswith("vault-")
                        ),
                    }
                )
            if arm in ("ordinary", "quiet"):
                here = r["route"]
                deadline = max(
                    [here["join"]["at"]] + [a["at"] for a in here["deep"]["records"]]
                )
                trace = digest(
                    [
                        [turn for turn in here["turns"] if turn[0] <= deadline],
                        here["hp"],
                        here["temp"],
                        here["wild"],
                        here["focus"],
                        here["watch"],
                        [
                            [step["at"], step["from"], step["view"], step["choice"]]
                            for step in here["deep"]["records"]
                        ],
                    ]
                )
                if arm == "ordinary":
                    path_hashes[k] = trace
                    if not factor.panel(j):
                        if cry:
                            cries[k] = ["quiet"]
                        else:
                            require(
                                screen.same_path(
                                    r, {"reserve": 1, "caution": 1, "call": "quiet"}
                                ),
                                "unproved silent path",
                            )
                else:
                    require(
                        not cry and path_hashes[k] == trace,
                        "silence changed earlier injury",
                    )
            if arm == "bank":
                result = crossing.check(m, banks[k], r)
                old = answers[k, "ordinary"]
                stops.append(
                    {
                        **{n: row[n] for n in ("grid", "batch", "seed")},
                        **result,
                        **{
                            c + side: x[c]
                            for c in (
                                "down",
                                "deadAtDepth",
                                "stable",
                                "awake",
                                "reported",
                                "installed",
                                "alert",
                                "slots",
                            )
                            for side, x in (("Fly", old), ("Bank", row))
                        },
                    }
                )
            elif factor.panel(j):
                if arm == "ordinary":
                    banks[k] = (crossing.state(r["route"]), crossing.receipt(r))
                    checks[k] = (
                        digest(r),
                        {
                            "route": {
                                n: r["route"][n]
                                for n in ("deep", "turns", "legs", "marks")
                            }
                        },
                    )
                else:
                    before, route = checks[k]
                    config = j[-1]["world"]["situation"]["cavern"]
                    table_style = factor.MATRIX[arm][1]
                    equivalent = table_style == "standard" and screen.same_path(
                        route, config
                    )
                    identical = digest(r) == before
                    require(not equivalent or identical, "unsafe route merge")
                    same.append(
                        {
                            "grid": m,
                            "batch": row["batch"],
                            "seed": row["seed"],
                            "arm": arm,
                            "samePolicyPath": int(equivalent),
                            "sameReceipt": int(identical),
                        }
                    )

    def reject(m, seed, errors):
        if errors:
            raise grid.RangeConflict(str(errors[0]))

    require(
        cries == muted.keys() and len(cries) == counts["muted"], "unpaired cry controls"
    )
    choice = grid.choose(issues, reject)
    out["watch.json"] = standby()
    watch_rows = helpers.verify(eligible, out["watch.json"])
    counts["watch"] = len(watch_rows)
    rows = []
    for k in sorted(prior):
        old = prior[k]
        rows.append({**old, "used": "original"})
        arms = ["ordinary", *factor.controls(k[0], jobs[k])]
        if factor.panel(jobs[k]):
            arms.append("bank")
        if "quiet" not in arms:
            arms.append("quiet")
        ordinary = answers.get((k, "ordinary"))
        for name in arms:
            if k not in pre:
                rows.append({**old, "arm": name, "used": "common"})
            elif name == "quiet" and not factor.panel(jobs[k]) and k not in cries:
                require(ordinary and not ordinary["called"], "expected a shared route")
                rows.append({**ordinary, "arm": "quiet", "used": "noCall"})
            else:
                x = answers.pop((k, name))
                rows.append({**x, "used": "ran"})
    require(
        not answers
        and counts["bank"] == len(checks) == len(stops)
        and counts["ordinary"] == len(pre)
        and counts["paired"]
        == len(same)
        + sum(k[0] == "alternating" and not factor.panel(jobs[k]) for k in pre),
        "incomplete cohort",
    )
    motion, matched, net = contrast.changes(rows, before_mark, markers)
    calls_by_team = contrast.attribution(motion)
    effects, totals = metrics.process(rows, prior)
    results = metrics.counts(rows)
    terms, examples = metrics.interactions(rows)
    risks = [
        sound.chances(*u)
        for u in sorted({(q["grid"], q["where"], q["height"]) for q in shouts})
    ]
    for fn, table in (
        ("cases", rows),
        ("crossing", stops),
        ("watch", watch_rows),
        ("windows", moments),
        ("motion", motion),
        ("attribution", calls_by_team),
        ("matched", matched),
        ("net", net),
        ("totals", results),
        ("paired", effects),
        ("shift", totals),
        ("calls", shouts),
        ("range", risks),
        ("falls", floor),
        ("cross", terms),
        ("variation", examples),
        ("reuse", same),
    ):
        if fn == "variation" and not table:
            out[fn + ".csv"] = encode_csv(
                [
                    [
                        "grid",
                        "batch",
                        "seed",
                        "from",
                        "to",
                        "metric",
                        "beforeJudged",
                        "beforeFirst",
                        "afterJudged",
                        "afterFirst",
                        "interaction",
                    ]
                ]
            )
        else:
            out[fn + ".csv"] = csv(table)
    out["sources.json"] = encode(cavern_sources.evidence())
    out["summary.json"] = encode(
        {
            "grid": choice,
            "rankEligible": False,
            "scope": "B12 orders, cry timing, earliest rendezvous and funded return, level 10",
            "runs": dict(counts),
            "openings": len(trial.base.seeds()),
            "exposed": len(pre),
            "rows": len(rows),
            "controls": len(checks),
            "screened": len(same),
            "requests": sha(muted.ROSTER.read_bytes()),
            "motion": len(motion),
            "reusable": sum(q["samePolicyPath"] for q in same),
            "identical": sum(q["sameReceipt"] for q in same),
            "candidate": digest(trial.protocol()),
            "factor": digest(factor.protocol()),
            "files": {k: sha(v) for k, v in out.items()},
            "code": {
                p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("cavern_*.py"))
            },
        }
    )
    return out


def verify(root=PUBLIC):
    data = render(
        lambda n: archive.read(root, n), lambda: (root / "watch.json").read_bytes()
    )
    require(
        set(data) == {f.name for f in root.iterdir()}
        and all((root / n).read_bytes() == v for n, v in data.items()),
        "stale cavern evidence",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        raw, dst = a.generate
        require(
            not dst.exists() and not dst.resolve().is_relative_to(ROOT),
            "external folder only",
        )
        data = render(
            lambda n: archive.pack(raw / n, n),
            lambda: (raw / "watch/watch.json").read_bytes(),
        )
        for name, b in data.items():
            write(dst / name, b)
        s = json.loads(data["summary.json"])
    else:
        s = verify()
    print(s["runs"], s["grid"], s["reusable"])
