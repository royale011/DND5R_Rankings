"""Rebuild conditional rescue comparisons from the same raw fifth-level roster."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_people as crew
from strength.adventure import lily_rest as exact
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-visit-20261226"
CASES = (
    "start",
    "short",
    "healing",
    "early",
    "untilNight",
    "prepared",
    "available",
    "later",
    "testimony",
    "strict",
    "night",
    "inference",
    "contact",
    "absent",
    "identified",
    "latePrayer",
)
COMPARISONS = (
    ("start", "short"),
    ("short", "healing"),
    ("healing", "prepared"),
    ("prepared", "available"),
    ("available", "early"),
    ("available", "untilNight"),
    ("untilNight", "later"),
    ("strict", "testimony"),
    ("testimony", "contact"),
    ("testimony", "inference"),
    ("contact", "identified"),
    ("latePrayer", "available"),
)
REFERENCE = ("Ref", "", "replacement")


def evidence():
    scripts = [
        Path(__file__),
        *[
            HERE / f"{name}.mjs"
            for name in (
                "rest",
                "outpost_gate",
                "lily_panel",
                "lily_visit",
                "lily_recovery",
            )
        ],
    ]
    return {
        "rankEligible": False,
        "script": {t.name: sha(t.read_bytes()) for t in scripts},
        "cards": exact.run(),
        "evidence": sha((exact.PUBLIC / "evidence.json").read_bytes()),
        "sample": [[30721000 + i * 1000, 286] for i in (1, 2)],
    }


def schedule(src, run, n):
    require(
        1 <= n <= 16
        and not run.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (src, run)),
        "fresh external volume only",
    )
    require(sha((src / "party.json").read_bytes()) == exact.run(), "input drift")
    crew.load(src)
    run.mkdir()
    tasks = [
        Job(
            f"{b}-{i}",
            [
                "node",
                str(HERE / "lily_panel.mjs"),
                str(src / "party.json"),
                str(run / f"{b}-{i}"),
                str(i),
                str(n),
                str(b),
            ],
            timeout=1200,
        )
        for b in (1, 2)
        for i in range(n)
    ]
    for t in run_jobs(tasks, n):
        require(
            t.exitcode == 0 and not t.error and not t.timed_out,
            t.key + " " + t.stderr.decode()[-400:],
        )
    (run / "completed.json").write_bytes(
        encode(
            {
                "parts": n,
                "evidence": evidence(),
                "files": {j.key: sha((run / j.key).read_bytes()) for j in tasks},
            }
        )
    )


def verify(item):
    require(all(type(v) is int and v >= 0 for v in item.values()), "negative total")
    require(
        item["first"] <= 286
        and item["rescued"] <= 1144
        and item["recognized"] <= 1144
        and item["all"] + item["open"] == 286
        and item["all"] <= item["first"] <= item["rescued"]
        and 4 * item["all"] <= item["rescued"] <= 3 * 286 + item["all"]
        and item["assumed"] <= item["rescued"]
        and item["equal"] == 3 * item["rescued"]
        and item["lost"] == 8 * item["first"] + item["rescued"]
        and item["dayLost"] <= item["lost"]
        and item["dayEqual"] <= item["equal"]
        and item["dayAll"] <= item["all"]
        and item["interruptions"] == 0,
        "inconsistent rescue",
    )
    require(
        item["tried"] >= item["rescued"]
        and 4 * (item["tried"] - item["rescued"])
        <= item["injury"]
        <= 24 * (item["tried"] - item["rescued"]),
        "missing 4d6",
    )
    require(
        item["seconds"]
        >= 8 * 3600 * item["long"] + 3600 * item["short"] + 600 * item["prayer"],
        "unearned recovery",
    )


def batch(folder, n, b, expected):
    panel = {}
    for i in range(n):
        cells = json.loads((folder / f"{b}-{i}").read_bytes())
        require([tuple(k) for k, x in cells] == expected[i::n], "wrong selection")
        for k, arms in cells:
            require(set(arms) == set(CASES), "missing arm")
            for arm, v in arms.items():
                verify(v)
                if arm != "later":
                    require(
                        v["long"] == 0
                        and v["dayLost"] == v["lost"]
                        and v["dayEqual"] == v["equal"],
                        "free long rest",
                    )
                if arm in ("start", "short"):
                    require(
                        v["magic"] == v["pool"] == v["boost"] == 0, "unmatched baseline"
                    )
            require(
                arms["start"]["short"] == 0
                and arms["short"]["short"] == arms["start"]["open"],
                "different no-rest history",
            )
            require(
                arms["testimony"]["all"] == arms["strict"]["all"] == 0,
                "unobserved fourth portrait",
            )
            for k1 in ("lost", "equal", "all"):
                require(
                    arms["testimony"][k1] == arms["absent"][k1]
                    and arms["night"][k1] == arms["available"][k1]
                    and arms["later"]["day" + k1.title()] == arms["untilNight"][k1],
                    "unobserved witness or rest",
                )
            panel[tuple(k)] = arms
    require(panel.keys() == set(expected) and len(panel) == 570, "coverage")
    return panel


def summarize(a, b):
    rows = []
    fixed = []
    changed = []
    for batch_num, grid in (
        (1, a),
        (2, b),
        (
            0,
            {
                k: {arm: dict(Counter(v) + Counter(b[k][arm])) for arm, v in d.items()}
                for k, d in a.items()
            },
        ),
    ):
        n = 286 if batch_num else 572
        ref = grid[REFERENCE]
        for (key, var, role), arms in sorted(grid.items()):
            for arm in CASES:
                # Counter addition omits zero-valued entries.
                item = {k: arms[arm].get(k, 0) for k in a[REFERENCE][arm]}
                row = {
                    "identity": key,
                    "variant": var,
                    "role": role,
                    "wave": batch_num,
                    "arm": arm,
                    "n": n,
                    **item,
                }
                for k in ("lost", "equal", "all"):
                    units = n if k == "all" else n * 12
                    x = F(item[k], units)
                    y = F(ref[arm].get(k, 0), units)
                    row[k + "Rate"] = float(x)
                    row[k + "Net"] = float(x - y)
                rows.append(dict(row, rankEligible=False))
            if key == "Ref" or batch_num:
                continue
            for x, y in COMPARISONS:
                for label in ("lost", "equal"):
                    result = ledger.flow(
                        "5/field/" + x + "-" + y + "/" + label,
                        key,
                        var,
                        role,
                        label,
                        "Ref",
                        tuple(
                            F(q[arm].get(label, 0), 12 * n)
                            for q in (arms, ref)
                            for arm in (x, y)
                        ),
                        lambda t: (t, t),
                    )
                    changed.append(result)
    history = data(exact.PUBLIC / "history.csv")
    require(len(history) == 2048, "missing prior observations")
    for x, y in COMPARISONS:
        for label in ("lost", "equal"):
            scope = "5/field/" + x + "-" + y + "/" + label
            counts = Counter(v["known"] for v in changed if v["scope"] == scope)
            require(sum(counts.values()) == 569, "missing matching team")
            history.append(
                dict(scope=scope, n=569, **{k: counts[k] for k in ledger.LABELS})
            )
    # Match all 570 totals with the independent exact no-spell model. These
    # are diagnostics of two finite batches, never an equality requirement.
    before = {
        (v["identity"], v["variant"], v["stage"]): v
        for v in data(exact.PUBLIC / "rest.csv.gz")
    }
    for v in rows:
        if v["wave"] != 0 or v["arm"] not in ("start", "short"):
            continue
        orig = before[
            v["identity"], v["variant"], "first" if v["arm"] == "start" else "short"
        ]
        fixed.append(
            {
                "identity": v["identity"],
                "variant": v["variant"],
                "arm": v["arm"],
                "exact": orig["all"],
                "sampled": v["allRate"],
                "difference": v["allRate"] - float(orig["all"]),
                "rankEligible": False,
            }
        )
    return {"field": rows, "changes": changed, "checks": fixed, "history": history}


def publish(src, folder, out):
    require(
        not out.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve()) for p in (src, folder, out)
        ),
        "external",
    )
    receipt = json.loads((folder / "completed.json").read_bytes())
    inputs = evidence()
    require(
        inputs == receipt["evidence"]
        and sha((src / "party.json").read_bytes()) == inputs["cards"],
        "mismatched generation",
    )
    n = receipt["parts"]
    for b in (1, 2):
        for i in range(n):
            key = f"{b}-{i}"
            require(
                sha((folder / key).read_bytes()) == receipt["files"][key],
                "changed replay",
            )
    expected = [tuple(it[:3]) for it in crew.load(src)]
    results = summarize(*(batch(folder, n, b, expected) for b in (1, 2)))
    out.mkdir()
    inputs["tables"] = [
        save(out, name, t, compress=name != "history") for name, t in results.items()
    ]
    (out / "evidence.json").write_bytes(encode(inputs))
    print([(k, len(v)) for k, v in results.items()])


def audit():
    packet = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = packet.pop("tables")
    require(packet == evidence(), "different trial")
    for (f, n, h), (k, v) in zip(
        tabs,
        (
            ("field.csv.gz", 27360),
            ("changes.csv.gz", 13656),
            ("checks.csv.gz", 1140),
            ("history.csv", 2072),
        ),
        strict=True,
    ):
        require(
            f == k
            and v == n == len(data(PUBLIC / f))
            and sha((PUBLIC / f).read_bytes()) == h,
            "changed sample",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        audit()
    else:
        src, folder, out = map(Path, sys.argv[1:4])
        schedule(src, folder, int(sys.argv[4]))
        publish(src, folder, out)
