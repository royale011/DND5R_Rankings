"""Nested first-aid evidence. Only change what happens after the same observed revival."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from .chain_catalog import read, require
from .chapter_trials import save
from .choice_review import schedules
from .egress_report import CUES, ROOT, SUPPLIES, basecases, digest, earlier, load, sha
from .landro_order import MEASURES, ORDER_RULE, SUMMARY, TESTS
from .secure_checks import direction

HERE = Path(__file__).parent
PAIRS = (
    ("spare", "treated"),
    ("treated", "wall"),
    ("spare", "public"),
    ("treated", "public"),
    ("public", "route"),
    ("public", "publicWall"),
)
CLOCK = ("first", "turn", "helperHP", "patientHP", "prone", "remaining", "lip", "independent", "route")
FIELDS = ("delivered", "returned", "totalSlots")
RUN = "a7068b943465904d377b2cdcf6632adfd988991759ab704f08a438c3d03eea00"
SOURCE = "b08dc7a5fac009106a80a1c347c54e9b5050f238e738a39f87855e57a4ad948a"


def rows(inputs, tag):
    with gzip.open(inputs / (tag + ".csv.gz"), "rt", encoding="utf-8-sig") as fp:
        yield from csv.DictReader(fp)


def compare(books, folder, source, dataset, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "new external destination")
    audit = json.loads((folder / "audit.json").read_bytes())
    for name, n, h in audit["files"]:
        require(h == sha((folder / name).read_bytes()), "different cohort " + name)
    selection = json.loads(source.read_bytes())
    require(digest(selection) == SOURCE, "different selection")
    result = load(dataset, RUN)
    tables = defaultdict(list)
    plans = schedules(books, tables)
    subjects = {s: (group, seats, trio) for group in ("six", "four") for s, seats, trio in basecases(group)}
    totals = defaultdict(Counter)
    diff = defaultdict(Counter)
    for (seed, path, grid, panels), (s, k, m, original) in zip(result, selection, strict=True):
        require((seed, path, grid) == (s, k, m), "unpaired replay")
        group, seats, trio = subjects[seed]
        members = [trio[t - 1] if t else path.split("/")[0] for t in seats]
        for (pre, i, j, cue, clock, arms), control in zip(panels, original, strict=True):
            require([pre, i, j, cue] == control[:4], "changed participants")
            view = dict(zip(CLOCK, clock, strict=True))
            require(view["patientHP"] > 0 and view["helperHP"] > 0, "no revival")
            values = {
                tag: dict(zip((*MEASURES, *SUMMARY), v, strict=True))
                for tag, v in zip(TESTS, arms, strict=True)
            }
            require(values["public"] == values["treated" if view["first"] else "spare"], "retroactive branch")
            for name, u in values.items():
                require(
                    u["bothOut"] == u["leadSafe"] * u["buddySafe"]
                    and u["buddySafe"] + u["buddyLost"] <= 1
                    and u["leadSafe"] + u["leadLost"] <= 1
                    and u["gave"] <= u["attemptHold"] <= 1
                    and u["sameTurn"] <= 1,
                    "double count",
                )
                for extent in ("all", "patient" if view["first"] else "guards"):
                    totals[group, grid, pre, cue, extent, name].update(n=1, **u)
                diff[path, grid, pre, cue, seed // 10000, name].update(
                    {f: u[f] - values["spare"][f] for f in FIELDS}
                )
                tables["turns"].append(
                    {
                        "sample": group,
                        "seed": seed,
                        "grid": grid,
                        "plan": pre,
                        "cue": cue,
                        "path": path,
                        "patient": i,
                        "helper": j,
                        "helperClass": members[j],
                        "patientClass": members[i],
                        **view,
                        "rule": name,
                        **u,
                    }
                )
    for (sample, grid, plan, cue, order, name), v in sorted(totals.items()):
        tables["joint"].append(
            {"sample": sample, "grid": grid, "plan": plan, "cue": cue, "next": order, "rule": name, **v}
        )
    for r in rows(folder, "firstAid"):
        if r["policy"] not in TESTS[:2] or r["status"] != "all":
            continue
        vals = totals[r["sample"], r["grid"], r["plan"], r["cue"], "all", r["policy"]]
        require(
            all(
                vals[x] == int(r[x])
                for x in (
                    "n",
                    "buddySafe",
                    "leadSafe",
                    "bothOut",
                    "leadLost",
                    "buddyLost",
                    "delivered",
                    "returned",
                    "totalSlots",
                    "oaDown",
                )
            ),
            "unmatched originals",
        )
    data = {}
    for row in rows(folder, "panels"):
        if row["policy"] != "spare":
            continue
        k, grid, pre, cue, b = row["path"], row["grid"], row["plan"], row["cue"], int(row["batch"])
        for name in TESTS:
            delta = diff[k, grid, pre, cue, b, name]
            data[k, f"{pre}/{cue}/{name}", grid, b] = {x: int(row[x]) + delta[x] for x in FIELDS}
    with (folder / "history.csv").open(encoding="utf-8-sig") as fp:
        tables["history"].extend(csv.DictReader(fp))
    pairs = [(f"{p}/{cue}/{a}", f"{p}/{cue}/{b}") for p in SUPPLIES for cue in CUES for a, b in PAIRS]
    for sample in ("six", "four"):
        batch = sorted({s // 10000 for s, _, _ in basecases(sample)})
        for j in range(0, len(batch), 2):
            direction(tables, "order-" + str(batch[j]), data, "Ref", pairs, FIELDS, batch[j : j + 2])
        for arm, grid in sorted({(arm, m) for k, arm, m, b in data}):
            pre, cue, rule = arm.split("/")
            n = 286 * len(batch)
            subs = {k: sum(data[k, arm, grid, b]["delivered"] for b in batch) for k in earlier.PATHS}
            require(0 <= min(subs.values()) <= max(subs.values()) <= n, "invalid rates")
            for name, plan in plans.items():
                val = plan.describe({k: F(100 * (subs[k] - subs["Ref"]), n) for k in plan.paths})
                tables["whole"].append(
                    {
                        "sample": sample,
                        "grid": grid,
                        "plan": pre,
                        "cue": cue,
                        "rule": rule,
                        "class": name,
                        "n": n,
                        "ref": subs["Ref"],
                        "net": float(val.point),
                        "low": float(val.low),
                        "high": float(val.high),
                    }
                )
    out.mkdir()
    receipts = []
    for name, v in sorted(tables.items()):
        if v:
            receipts.append(save(out, name, v, compress=name not in ("joint", "history", "whole")))
    history = [x for x in tables["history"] if x["scope"].startswith("secure-order-")]
    require(
        sum(r["opposite-up"] + r["opposite-down"] for r in history) == len(tables["opposite"]),
        "direction mismatch",
    )
    receipt = {
        "formal": False,
        "files": receipts,
        "input": SOURCE,
        "run": RUN,
        "prior": sha((folder / "audit.json").read_bytes()),
        "code": {f: sha((HERE / f).read_bytes()) for f in ("landro_order.py", "landro_results.py")},
        "initiative": digest(read("book/book-xdmg.json", ORDER_RULE)),
        "count": len(tables["turns"]) // len(TESTS),
        "changed": sum(r["n"] for r in history),
        "opposite": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
    }
    (out / "audit.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(receipt["count"], receipt["changed"], receipt["opposite"], receipt["both"])


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
