"""Checks on the revised analytical API. The old sampling kernel stays authoritative."""

from __future__ import annotations
import sys, json, lzma, hashlib
from pathlib import Path
from time import perf_counter_ns as now
from strength.storage import ROOT
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from numerical import runsolver, validate
from finite import line
from screen import margin, ARMS
from totals import load

ORIGINAL = ROOT / "docs/work-notes/increment-20261229"


def case():
    return [
        dict(
            target=dict(hp=100, count=1, ac=11),
            turns=[[dict(kind="attack", dice=[[1, 1, 1]], flat=n, bonus=0)]],
        )
        for n in (9, 7)
    ]


def toy(binary):
    data = "".join(line(j, n) for n in (256, 8192) for j in case()).encode()
    a, b, c, d = runsolver(binary, data, "cap")
    require(
        a.moments() == c.moments() and b.moments() == d.moments(), "trial-dependent law"
    )
    for item, m in ((a, 9), (b, 7)):
        values = [(1 + m if r >= 11 else 0) + int(r == 20) for r in range(1, 21)]
        mu = sum(values) / 20
        require(
            abs(item.effective - mu) < 1e-12
            and abs(item.variance - sum((v - mu) ** 2 for v in values) / 20) < 1e-12,
            "different 20 possible faces",
        )
    result = {
        k: dict(
            margin=margin(a, b, k),
            retained=a.effective - b.effective <= margin(a, b, k),
        )
        for k in ARMS
    }
    require(
        [v["retained"] for v in result.values()] == [True, False, False],
        "unexpected policy",
    )
    return dict(
        values=[
            dict(
                mean=r.effective,
                distributionVariance=r.variance,
                conditionalSamplingSE=r.sampling_se,
                numericErrorBound=r.numeric_error_bound,
                massResidual=r.mass_residual,
                hypothetical={str(t): r.reference_width(t) for t in (256, 8192)},
            )
            for r in (a, b)
        ],
        policies=result,
    )


def validate_all(bench, dest):
    start = now()
    test = validate(bench / "solve")
    example = toy(bench / "solve")
    old = json.loads(lzma.decompress((ORIGINAL / "jobs.json.xz").read_bytes()))
    chosen = [row for row in old["rows"] if row[6] is not None]
    data = (bench / "jobs").read_bytes()
    require(hashlib.sha256(data).hexdigest() == old["inputs"], "input mismatch")
    items = data.splitlines(keepends=True)
    require(len(chosen) == len(items) == 14610, "unmatched inputs")
    costs = []
    values = None
    for method, reverse in (("cap", True), ("full", False), ("cap", False)):
        t = now()
        rows = runsolver(
            bench / "solve", b"".join(reversed(items)) if reverse else data, method
        )
        stop = now()
        if reverse:
            rows.reverse()
        raw = [v.moments() for v in rows]
        if values is None:
            values = raw
        require(values == raw, "state leak or different expansion")
        require(
            all(
                row[6] == v.compatibility(row[2])
                for row, v in zip(chosen, rows, strict=True)
            ),
            "incompatible legacy screening projection",
        )
        costs.append(
            dict(
                method=method,
                reversed=reverse,
                elapsed=stop - t,
                verify=now() - stop,
                peak=max(z.peak for z in rows),
                residual=max(z.mass_residual for z in rows),
            )
        )
    report = dict(
        schema="LAW2",
        tests=test + 1,
        paired=len(values),
        source=old["inputs"],
        moments=digest(values),
        observations=costs,
        example=example,
        elapsed=now() - start,
        rankEligible=False,
    )
    dest.write_bytes(encode(report))
    print(len(values), report["moments"], example["policies"], flush=True)


def summary(root, dest):
    trials = {}
    before = json.loads(lzma.decompress((ORIGINAL / "selections.json.xz").read_bytes()))
    for label, mode, policy in (
        ("refKeep", "keep", "compatibility"),
        ("refCap", "choose", "compatibility"),
        ("refSample", "choose", "sampling-only"),
        ("refTimed", "choose", "large-reference"),
        ("refParent", "incremental", "compatibility"),
    ):
        current = load(root / label / "comparison.json")
        observed = load(root / (label + ".json"))
        require(
            current["mode"] == mode
            and current["screenPolicy"] == policy
            and current["format"] == "LAW2"
            and not observed["status"],
            "mixed run",
        )
        current.pop("clock")
        current["wall"] = observed["wall"]
        current["pause"] = sum(b - a for a, b in observed["intervals"])
        current["changedSelections"] = sum(
            len(v["changed"]) for v in current["summary"]
        )
        current["added"] = sum(v["added"] for v in current["summary"])
        current["removed"] = sum(v["removed"] for v in current["summary"])
        require(
            current["analyticSamplingSE"] is None
            and current["analyticNumericErrorBound"] is None
            and not current["rankEligible"],
            "reported nonexistent precision",
        )
        if label in ("refKeep", "refCap"):
            baseline = before["stable-" + mode]
            for key in ("raw", "summary", "shares", "stageEdits"):
                require(
                    baseline[key] == current[key],
                    ("changed legacy look-up", label, key),
                )
        trials[label] = current
        print(
            label,
            current["examined"],
            current["stageEdits"]["8192"],
            current["added"],
            current["removed"],
            current["changedSelections"],
            flush=True,
        )
    require(
        all(
            trials["refCap"][field] == trials["refParent"][field]
            for field in ("raw", "summary", "shares", "stageEdits", "requestsSHA")
        ),
        "prior changed numerical method",
    )
    dest.write_bytes(lzma.compress(encode(trials), preset=2))


if __name__ == "__main__":
    (validate_all if sys.argv[1] == "laws" else summary)(*map(Path, sys.argv[2:4]))
