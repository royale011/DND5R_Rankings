"""Verify the two replay experiments and regenerate provisional cost comparisons."""

import gzip
import json
import lzma
import sys
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import (
    all_arrivals,
    control_sample,
    current_openings,
    light_witness,
    score_spread,
)
from strength.adventure import capacity_report as base
from strength.adventure import review_budget as study
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

DEST = study.PUBLIC
FILES = (
    "control-timing.json",
    "weights.json",
    "legacy.csv",
    "control.csv",
    "control-sets.csv",
    "events.json",
    "timings.json",
    "reuse.csv",
)
CODE = (
    "day_overlap.csv",
    "day_resemblance.py",
    "time_view.py",
    "time_view.html",
    "review_budget.py",
    "light_witness.py",
    "light_patrol.py",
    "light_road.py",
    "road_cover.mjs",
    "light_events.mjs",
    "control_sample.py",
    "control_cost.py",
    "scope_reuse.py",
    "light_review.py",
)


def verify_runs(source):
    archive = json.loads((base.PUBLIC / "audit.json").read_bytes())
    timing = json.loads((source / "timings.json").read_bytes())
    events = json.loads((source / "events.json").read_bytes())
    count = light_witness.validate(events, timing["linux16"]["items"], archive)
    require(timing["rankEligible"] is False and count == 1143343, "scope")
    for host, cores in base.HOSTS.items():
        batch = timing[host]
        require(
            batch["cores"] == cores
            and base.rates(batch)[0] == 16
            and all(
                q["count"] == 1 and q["result"] == x["record"]
                for q, x in zip(batch["items"], archive["rows"], strict=True)
            ),
            "changed exports",
        )
    old = json.loads(gzip.decompress((base.PUBLIC / "timing.json.gz").read_bytes()))
    for source_host, amount in (("patrol", 46904), ("station", 75552)):
        require(
            base.rates(timing[source_host])[0] == amount
            and timing[source_host]["cores"] == 16,
            "changed opening count",
        )
    for a, b in zip(
        timing["patrol"]["items"], old["warm"]["pyarados"]["items"], strict=True
    ):
        require(
            (a["count"], a["result"]) == (b["count"], b["result"]), "changed rescue"
        )
    ledger = old["station"]
    require(sha(encode(all_arrivals.stamp())) == ledger["inputs"], "changed repeats")
    raw = lzma.decompress((score_spread.PUBLIC / score_spread.TAPE).read_bytes())
    require(sha(raw) == ledger["raw"], "changed original")
    rows = list(map(json.loads, raw.splitlines()))
    require(len(rows) == 572, "changed arrivals")
    for i, lane in enumerate(timing["station"]["items"]):
        positions = range(i, len(rows), 16)
        require(
            lane["result"] == digest([[k, digest(rows[k])] for k in positions])
            and lane["count"] == sum(len(r[-1]) for k in positions for r in rows[k][1]),
            "lost station outcomes",
        )
    return count


def audit_controls(source):
    tests = json.loads((source / "control-timing.json").read_bytes())
    require(
        len(tests) == 13
        and {t["identity"] for t in tests} == set(control_sample.CASES)
        and all(
            t["rankEligible"] is False
            and t["workers"] == 16
            and [leg[0] for leg in t["cases"]] == list(range(3, 21))
            and all(0 < x[1] <= t["seconds"] and len(x[2]) == 64 for x in t["cases"])
            for t in tests
        ),
        "incomplete controls",
    )
    weights = json.loads((source / "weights.json").read_bytes())
    leaves = data(source / "control.csv")
    known = {k for k in weights if k.startswith("control.")}
    require(
        len(weights) == 70
        and len(leaves) == len(known) == 44
        and {x["term"] for x in leaves} == known
        and all(
            isclose(weights[r["term"]] * 100, float(r["weightPct"])) for r in leaves
        ),
        "unchanged coordinates required",
    )
    for col, value in (
        ("control", 0.13),
        ("ward", 0.02),
        ("alarm", 0.02),
        ("civil", 0.01),
    ):
        require(
            isclose(
                sum(v for k, v in weights.items() if k.startswith(col + ".")), value
            ),
            "wrong group",
        )
    largest = data(source / "control-sets.csv")
    require(
        len(largest) == 2
        and all(
            t["rankEligible"] == "False"
            and int(t["rows"]) == 2348
            and 0 <= int(t["band"]) <= int(t["changed"])
            for t in leaves + largest
        ),
        "bad sensitivity",
    )
    pairs = data(source / "legacy.csv")
    require(
        len(pairs) == 40
        and len({(r["left"], r["right"]) for r in pairs}) == 40
        and all(
            r["left"][0] == r["right"][0] == r["tier"]
            and r["left"] < r["right"]
            and int(r["n"]) == 439
            and r["rankEligible"] == "False"
            and all(-1 <= float(r[k]) <= 1 for k in ("parent_r", "party_r"))
            for r in pairs
        ),
        "different predecessor",
    )
    return len(tests) * 18


def export(source, out):
    count = verify_runs(source)
    controls = audit_controls(source)
    bank = study.menu()
    table = study.budget_table(source)
    plans = study.plans(bank)
    census, scenarios, tasks = [], [], []
    for title, selection in plans.items():
        census.extend(
            {"set": title, **summary, "rankEligible": False}
            for summary in study.inspect(bank, selection)
        )
        for pc, pace in study.product((0, 0.5, 1), ("busy", "wave")):
            for probe, reuse in [
                ("short", "none"),
                ("long", "none"),
                *(("typical", v) for v in ("none", "env", "refs", "both")),
            ]:
                scenarios.append(
                    study.cost(bank, table, title, selection, pc, pace, probe, reuse)
                )
        for k, r in bank.items():
            original = sum(v["level"] == r["level"] for v in bank.values())
            selected = sum(bank[name]["level"] == r["level"] for name in selection)
            if k in selection:
                tasks.append(
                    {
                        "set": title,
                        "id": k,
                        "tier": r["tier"],
                        "level": r["level"],
                        "sameLevelBefore": original,
                        "sameLevelAfter": selected,
                        "shareMultiplier": str(study.F(original, selected)),
                        "rankEligible": False,
                    }
                )
    scores = list(study.new_cases(bank, table, plans))
    parts = []
    for k, r in bank.items():
        timing = {}
        for pc, pace in study.product((0, 0.5, 1), ("busy", "wave")):
            a, b = study.hours(r, pc, pace, table["rates"], table["station"])
            timing[f"h{int(pc * 24)}{pace}"] = round(
                (a * r["profiles"] + b * r["routes"]) * r["assigned"] / 24, 5
            )
        parts.append({**r, **timing})
    report = {
        "rankEligible": False,
        "events": count,
        "controls": controls,
        "sources": {
            p.name: sha(p.read_bytes())
            for p in [
                *(source / k for k in FILES),
                study.FULL,
                study.TIMES,
                study.GOALS,
                current_openings.FAMILIES,
                base.PUBLIC / "evidence.json",
            ]
        },
        "code": {k: sha((Path(__file__).parent / k).read_bytes()) for k in CODE},
        "tables": [
            save(out, key, rows)
            for key, rows in (
                ("overlap", parts),
                ("bank", census),
                ("shares", tasks),
                ("estimates", scenarios),
                ("subclass", scores),
            )
        ],
    }
    (out / "evidence.json").write_bytes(encode(report))
    return report


def check(source=DEST):
    with TemporaryDirectory() as d:
        out = Path(d)
        report = export(source, out)
        for file in out.iterdir():
            require(
                file.read_bytes() == (source / file.name).read_bytes(),
                "changed summary " + file.name,
            )
    return report


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(check()["tables"])
    else:
        source = Path(sys.argv[1])
        require(
            not source.resolve().is_relative_to(ROOT.resolve())
            and {p.name for p in source.iterdir()} == set(FILES),
            "fresh external evidence",
        )
        print(export(source, source)["tables"])
