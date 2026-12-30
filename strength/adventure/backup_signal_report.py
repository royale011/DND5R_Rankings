"""Sensitivity only. Not an estimate of how often players volunteer to enter."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import backup_audit as audit
from . import backup_pairs as pair
from . import backup_report as report
from . import backup_score as score
from . import backup_signal as signal
from . import contest_report as archive
from . import draw_cove_report as draws
from . import grid_policy as grid
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode

PUBLIC = report.PUBLIC.parent / "backup-signal-20261215"


def read(path):
    pin, proofs = json.loads((path / "complete.json").read_bytes())
    require(
        pin == digest(signal.plan())
        and json.loads((path / "plan.json").read_bytes()) == signal.plan(),
        "different signals",
    )
    producers = []
    series = {}
    for (m, test, base, native, jobs), (mode, flag, uid, pins) in zip(
        signal.requests(), proofs, strict=True
    ):
        require((m, test) == (mode, flag), "mismatched request")
        for v in (uid, native):
            signal.verify_bundle(path / v, v)
        files = json.loads((path / uid / "manifest.json").read_bytes())
        rows = []
        for j, seal in zip(range(0, len(jobs), 64), pins, strict=True):
            a, b, v = json.loads((path / f"{uid}-{j}.json").read_bytes())
            require(
                a == digest(jobs[j : j + 64])
                and digest(v) == seal == b
                and len(v) == 64,
                "different observations",
            )
            rows.extend(v)
        series[report.label(m, test)] = rows
        producers.append([uid, files, digest(rows)])
    return {"plan": signal.plan(), "runs": producers}, series


def render(index, series):
    require(
        index["plan"] == signal.plan()
        and set(series)
        == {report.label(m, v) for m in grid.MODES for v in (False, True)},
        "different holdout",
    )
    prior = json.loads((report.PUBLIC / "inputs.json").read_bytes())
    store = archive.restore(report.PUBLIC)
    old = {m: {} for m in grid.MODES}
    batches = {m: {} for m in grid.MODES}
    for m in grid.MODES:
        for r in store[report.label(m, False)]:
            kind = r["backup"]["order"]
            if kind in signal.OBSERVED and not r["backup"]["briefing"][0][2]:
                old[m][r["label"], r["seed"], kind] = r
        require(len(old[m]) == 512, "missing historical comparisons")
    seen, errors = draws.scan(
        {**series, **{"control" + m: list(v.values()) for m, v in old.items()}}, True
    )
    require(not errors, "shifted attacks")
    for (m, fall, base, native, requests), (uid, files, stamp) in zip(
        signal.requests(), index["runs"], strict=True
    ):
        label = report.label(m, fall)
        previous = prior["groups"][grid.MODES.index(m)][1]
        changed = {k for k in previous if previous[k] != files[k]}
        require(
            set(previous) == set(files)
            and digest(files) == uid
            and digest(series[label]) == stamp
            and changed == ({"contest_day.mjs"} if fall else set()),
            "other intervention",
        )
        for q, r in zip(requests, series[label], strict=True):
            key = (
                q["label"],
                q["world"]["seed"],
                "collapse" if fall else q["world"]["situation"]["backup"],
            )
            require(key not in batches[m], "duplicate signal trial")
            batches[m][key] = q, r

    def check(m, k, entry):
        q, r = entry
        facts = audit.inspect(m, False, q, r, collapse=k[2] == "collapse")
        score.assess(r, facts)
        if k[2] == "stay":
            return
        if k[0] == "new-signal":
            base = batches[m][k[0], k[1], "stay"][1]
        else:
            base = old[m][k[0], k[1], "stay"]
        pair.before_split(r, base)

    selected = grid.choose(batches, check)
    cases = []
    summary = defaultdict(Counter)
    for mode in grid.MODES:
        if mode in selected["quarantined"]:
            continue
        records = {**old[mode], **{k: v[1] for k, v in batches[mode].items()}}
        for (panel, seed, arm), r in sorted(records.items()):
            baseline = records[panel, seed, "stay"]
            x = r["backup"]
            logs = r["relief"]["ledger"]
            mission = r["relief"]["mission"] or {}
            start = x["activated"]
            alert = x["signal"]
            paid = mission.get("decided")
            moved = pair.changes(r, baseline)
            blocked = bool(x["watchLog"] and alert is None)
            first = x["watchLog"][0] if x["watchLog"] else None
            e = r["battle"]["combat"]["tape"][first["index"]] if first else None
            values = dict(
                n=1,
                seen=int(alert is not None),
                obscured=int(blocked),
                initialBreath=int(bool(e and e[2] == "hit" and e[4] == "breath")),
                responded=int(mission.get("reason") == "signal"),
                overdue=int(mission.get("reason") == "missed"),
                departures=int(bool(mission)),
                back=int(mission.get("state") == "back"),
                retrieved=int(r["vane"] is True),
                unfinished=int(r["vane"] is None),
                transfers=sum(a["key"] == "transfer" for a in logs),
                slots=sum(t[3] > 0 for t in r["paid"]) + len(r["battle"]["shields"]),
                **moved,
            )
            cases.append(
                dict(
                    grid=mode,
                    panel=panel,
                    seed=seed,
                    arm=arm,
                    alertAt=None if alert is None else alert - start,
                    entryAt=None if paid is None else paid - start,
                    **values,
                    trace=digest(r),
                )
            )
            for key in [panel, "new" if panel == "new-signal" else "earlier"]:
                summary[mode, key, arm].update(values)
    for (m, p, a), c in summary.items():
        require(
            c["n"]
            == {
                "earlier": 256,
                "new": 64,
                "new-signal": 64,
                "replication": 128,
                "fresh": 64,
                "confirmation": 64,
            }[p]
            and c["departures"] == c["responded"] + c["overdue"],
            "incorrect participation",
        )
    data = {
        **archive.collect(series),
        "inputs.json": encode(index),
        "cases.csv": csv(cases),
        "signals.csv": csv(
            [
                dict(grid=m, panel=p, arm=arm, **v)
                for (m, p, arm), v in sorted(summary.items())
                if p != "new"
            ]
        ),
    }
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "draws": seen,
            "grid": selected,
            "episodes": sum(len(rows) for rows in series.values()),
            "reused": sum(map(len, old.values())),
            "parent": sha((report.PUBLIC / "summary.json").read_bytes()),
            "code": sha((HERE / "backup_signal_report.py").read_bytes()),
            "files": {n: sha(v) for n, v in data.items()},
        }
    )
    return data


def verify(path=PUBLIC):
    answer = render(
        json.loads((path / "inputs.json").read_bytes()), archive.restore(path)
    )
    require(
        {p.name for p in path.iterdir()} == set(answer)
        and all((path / n).read_bytes() == v for n, v in answer.items()),
        "changed alarm test",
    )
    return json.loads(answer["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external folder required",
        )
        result = render(*read(work))
        for n, v in result.items():
            write(out / n, v)
        meta = json.loads(result["summary.json"])
    else:
        meta = verify()
    print(meta["episodes"], meta["grid"])
