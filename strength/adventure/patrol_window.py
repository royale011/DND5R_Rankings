"""Check a predetermined one-step look on every S2 approach, including the ordinary replacement."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import patrol_call as call
from . import patrol_sight as sight
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .secure_checks import direction
from .station_trials import dispatch
from .validation import digest

PLANS = ("hold", "shout", "early", "inspect")
TOTALS = ("team", "dead", "personal", "others", "joined", "slots")


def part(args):
    *folders, health, pilot, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, panels, cost = sight.bank.trial.load(folders, health, "whole")
    sample = json.loads((pilot / "sums.json").read_bytes())
    require(digest(sample) == call.review.public()["pilot"], "unverified source")
    decks = {k[0]: deck for k, deck in jobs if k[0] in sight.bank.trial.study.CANDIDATES}
    cases = []
    for (s, seats, trio), (seed, arrivals) in list(
        zip(sorted(sight.bank.trial.cases("whole")), sample, strict=True)
    )[i::n]:
        require(s == seed, "different opening")
        hero = seats.index(0)
        rng = sight.bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(seats)]
        forms = [""] * 4
        rows = []
        for name, m, _, _, old in arrivals:
            h = crew[hero] = rng.hand(decks[name], hero)
            forms[hero] = sight.bank.trial.choose(name, h)
            context = crew, forms, hero, s, m, panels[m], cost
            for plan in PLANS:
                current, data = call.trial(context, False, plan)
                if plan == "hold" or not data["moves"]:
                    require(current == old[2], "unpaid change")
                delta = call.review.changed(hero, old[2], current)
                rows.append([name, m, plan, data, delta])
        cases.append([s, rows])
    (out / f"{i}.json").write_text(json.dumps(cases, separators=(",", ":")))


def report(work, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT), "scratch only")
    baseline = call.review.PUBLIC
    source = json.loads((work / "sums.json").read_bytes())
    totals = defaultdict(Counter)
    details = []
    with gzip.open(baseline / "batches.csv.gz", "rt", encoding="utf-8-sig") as fp:
        for r in csv.DictReader(fp):
            if r["arm"] != "opening" or r["identity"] not in sight.bank.trial.study.CANDIDATES:
                continue
            for plan in PLANS:
                totals[r["identity"], plan, r["mode"], int(r["batch"])].update(
                    {k: int(r[k]) for k in ("n", "arrival", *TOTALS)}
                )
    for (s, _, _), (sig, rows) in zip(sorted(sight.bank.trial.cases("whole")), source, strict=True):
        require(s == sig and len(rows) == len({tuple(t[:3]) for t in rows}), "duplicate record")
        for name, m, plan, data, delta in rows:
            key = name, plan, m, s // 10000
            require(key in totals, "unknown arm")
            row = totals[key]
            row.update({k: delta.get(k, 0) for k in TOTALS})
            row.update(
                {k: int(bool(data[k])) for k in ("call", "heard", "noticed", "chance", "moves", "treated")}
            )
            row.update(checked=1, **{k: delta.get(k, 0) for k in ("newDeal", "lostDeal", "changed")})
            if data["moves"]:
                details.append(
                    {
                        "seed": s,
                        "identity": name,
                        "plan": plan,
                        "mode": m,
                        **data,
                        **{k + "Delta": delta.get(k, 0) for k in TOTALS},
                    }
                )
    require(
        len(totals) == 15 * len(PLANS) * 4
        and all(x["checked"] == x["arrival"] and x["n"] == 286 for x in totals.values()),
        "incomplete replays",
    )
    tables = defaultdict(list)
    with (baseline / "history.csv").open(encoding="utf-8-sig") as f:
        tables["history"] = list(csv.DictReader(f))
    direction(
        tables, "station-look", totals, "Ref", [("hold", p) for p in PLANS[1:]], TOTALS, (762713, 762721)
    )
    cols = sorted(set().union(*(r.keys() for r in totals.values())))
    for (name, plan, m, b), r in sorted(totals.items()):
        ref = totals["Ref", plan, m, b]
        tables["look"].append(
            {
                "identity": name,
                "plan": plan,
                "mode": m,
                "batch": b,
                **{k: r[k] for k in cols},
                **{k + "Net": r[k] - ref[k] for k in TOTALS},
            }
        )
    tables["steps"] = details
    out.mkdir()
    files = [save(out, k, v, compress=k == "steps") for k, v in sorted(tables.items()) if v]
    last = tables["history"][-1]
    require(len(tables["opposite"]) == last["opposite-up"] + last["opposite-down"], "unreported reversals")
    meta = {
        "input": sha((baseline / "audit.json").read_bytes()),
        "raw": digest(source),
        "scripts": {
            f: sha(Path(__file__).with_name(f).read_bytes()) for f in ("patrol_call.py", "patrol_window.py")
        },
        "files": files,
        "rankEligible": False,
    }
    (out / "audit.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(last, len(details))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    elif sys.argv[1] == "report":
        report(*map(Path, sys.argv[2:]))
    else:
        dispatch("patrol_window", sys.argv[1:-1], int(sys.argv[-1]))
