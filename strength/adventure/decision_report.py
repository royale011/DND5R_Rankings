"""Summarise frozen policy contrasts. All numbers are conditional, never rank inputs."""

from __future__ import annotations

import argparse
import csv
import io
import json
import tempfile
from fractions import Fraction as F
from pathlib import Path

from . import decision_days as days, decision_trials as roles
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode

NAMES = {
    "bothDisabled": "解除两道符文",
    "guardExtra": "守卫透露额外消息",
    "watchers": "说服或威吓守望者",
    "carving": "看懂雕刻",
}
TEAMS = {"mixed": "混合队", "bard": "固定诗人队"}
BUDGETS = (4000, 8000, 16000)
SEEDS = tuple(s + i for s in (28151, 43741) for i in range(32))
CONDITIONS = ("original", "changed", "unknown", "difficult", "closed", "short", "interrupted", "noRest")


def dispatch(folder):
    rows = [
        json.loads(line) for p in sorted(folder.glob("probe-*.jsonl")) for line in p.read_bytes().splitlines()
    ]
    idx = {(r["seed"], r["nodeBudget"], r["condition"]): r for r in rows}
    require(len(rows) == len(idx) == len(SEEDS) * len(BUDGETS) * len(CONDITIONS), "invalid dispatch matrix")
    stats = {}
    for name in CONDITIONS:
        runs = [idx[s, BUDGETS[0], name] for s in SEEDS]
        for r in runs:
            require(
                type(r["delivered"]) is bool and type(r["complete"]) is bool and 0 <= r["spent"] <= 1,
                "wrong dispatch outcome",
            )
            for b in BUDGETS[1:]:
                other = idx[r["seed"], b, name]
                require(
                    all(
                        r[k] == other[k]
                        for k in ("trace", "choices", "delivered", "checks", "spent", "through", "actions")
                    ),
                    "dispatch changes with budget",
                )
        stats[name] = {k: sum(r[k] for r in runs) for k in ("delivered", "checks", "spent", "complete")}
        stats[name]["batches"] = [sum(r["delivered"] for r in part) for part in (runs[:32], runs[32:])]
    return dict(
        forecastComplete={
            str(b): sum(int(r["complete"]) for r in rows if r["nodeBudget"] == b) for b in BUDGETS
        },
        rankingEligible=False,
        n=len(rows),
        budgets=BUDGETS,
        seeds=SEEDS,
        totalsAtFirstBudget=stats,
        observations=digest([idx[s, b, k] for s in SEEDS for b in BUDGETS for k in CONDITIONS]),
        scripts={
            f: sha((HERE / f).read_bytes())
            for f in (
                "policy.mjs",
                "dispatch_policy.mjs",
                "live_pilot.mjs",
                "dispatch_check.mjs",
                "live_pilot.py",
            )
        },
    )


def matched(folder, report):
    names = json.loads((ROOT / "data/strength/formal-publication.json").read_bytes())[
        "verified_files"
    ]
    headers = ["角色或评测路径", "成长路线", "队友", "等级", "目标"]
    for history in ("只看加值", "记得优势与保底"):
        for tactic in ("先定主手", "先看配合"):
            headers.extend([f"{history}，{tactic}，{key}" for key in ("角色队", "替补队", "净增（百分点）")])
    rows = []
    for info in report["levels"]:
        lv = info["level"]
        if lv not in roles.TASKS.values():
            continue
        raw = (folder / f"L{lv:02}.csv").read_bytes()
        require(info["sha256"] == sha(raw), "changed paired inputs")
        checked = roles.reference(lv)
        for r in csv.reader(io.StringIO(raw.decode("utf-8-sig"))):
            if r[4] != "1":
                continue
            key, variant, team, task = r[:4]
            expected = checked.pop((key, variant, team, task))
            values = list(map(F, r[5:]))
            require(
                len(values) == 8 and tuple(values[-2:]) == expected and all(0 <= x <= 1 for x in values),
                "wrong pairing",
            )
            name = names[key].removeprefix("Rankings/").removesuffix(".md").removesuffix("/README")
            result = [
                name,
                {"same": "普通配置", "default": "原稿"}.get(variant, variant),
                TEAMS[team],
                lv,
                NAMES[task],
            ]
            for a, b in zip(values[::2], values[1::2], strict=True):
                result.extend([f"{float(a):.4%}", f"{float(b):.4%}", f"{float((a - b) * 100):.4f}"])
            rows.append([*result, key])
        require(not checked, "missing same-level records")
    return roles.table([headers + ["项目身份"], *sorted(rows)])


def check_day(day, raw, report):
    rows = list(map(json.loads, raw.splitlines()))
    spec = report["plan"]
    seeds = [start + i for start in days.FIRST for i in range(1, days.SIZE + 1)]
    require(
        spec["day"] == day
        and not spec["rankEligible"]
        and not spec["probe"]
        and spec["seeds"] == seeds
        and spec["conditions"] == days.experiments(day)
        and all(
            r["rankEligible"] is False
            and r["day"] == day
            and r["edition"] == spec["bundles"].get(r["choice"], spec["bundles"]["base"])
            for r in rows
        ),
        "condition or version mismatch",
    )
    require(
        all(Path(n).name == n and sha((HERE / n).read_bytes()) == v for n, v in spec["program"].items()),
        "changed decision script",
    )
    base = days.cove.plan() if day == "2D" else days.replay.manifest(day)
    require(
        encode(spec["parent"]) == encode(base) and spec["bundles"]["base"] == base["edition"],
        "wrong source edition",
    )
    require(
        len(rows) == report["n"]
        and digest(rows) == report["observations"]
        and days.summarize(day, rows, seeds) == report["groups"]
        and [
            days.summarize(day, [r for r in rows if r["seed"] in s], s)
            for s in (seeds[: days.SIZE], seeds[days.SIZE :])
        ]
        == report["batches"],
        "incomplete or changed run",
    )
    for r in rows:
        if day == "2D":
            earned = F(13 * r["rescued"], 60) + F(7, 20) * int(r["vane"] is True)
            require(
                (r["vane"] is None) == r["gap"]
                and F(r["lower"]) == earned
                and F(r["upper"]) == earned + F(7, 20) * r["gap"],
                "Cove bounds",
            )
            if r["vane"]:
                require(
                    r["b6"] and r["b13"] and len([p for p in r["payments"] if p[1] == "Dimension Door"]) == 2,
                    "unpaid route",
                )
        else:
            original = days.replay.adjudicator.verdict(day, r["parts"], r["proof"])
            require(all(r[k] == v for k, v in original.items()), "unproved points")
        if day == "3D":
            opened = r["proof"]["openingSeconds"]
            require(
                r["parts"]["opener"] == (opened is not None and 0 <= opened <= 36)
                and r["fullyProtected"] == (len(r["proof"]["finalGuards"]) == 3)
                and F(r["protectedValue"]) - F(r["value"])
                == F(11, 40) * (int(r["fullyProtected"]) - int(r["parts"]["opener"])),
                "disputed protection counted as opening",
            )
    return len(rows)


def pack_levels(folder, metadata):
    """Intern identical probability vectors, retaining every identity/variant separately."""
    pool = {}
    schedules = {}
    for info in metadata:
        lv = info["level"]
        raw = (folder / f"L{lv:02}.csv").read_bytes()
        require(
            sha(raw) == info["sha256"] and sha((folder / f"roles{lv:02}.csv").read_bytes()) == info["roles"],
            "changed measurements or role worksheets",
        )
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
        header = next(reader)
        for r in reader:
            key = tuple(r[:4])
            require(len(r) == 13 and int(r[4]) == int(roles.TASKS[r[3]] == lv), "wrong task or level")
            index = pool.setdefault(tuple(r[5:]), len(pool))
            series = schedules.setdefault(key, [None] * 20)
            require(series[lv - 1] is None, "repeated route")
            series[lv - 1] = index
    return dict(
        header=header,
        values=list(pool),
        series=[
            [*key, series]
            for key, series in sorted(
                schedules.items(), key=lambda kv: (kv[0][:3], list(roles.TASKS).index(kv[0][3]))
            )
        ],
    )


def unpack_levels(folder, doc):
    """Check all 20 original digest values and reconstruct the unrounded five endpoints."""
    source = json.loads((folder / "levels.json").read_bytes())
    require([m["level"] for m in doc["levels"]] == list(range(1, 21)), "incomplete level table")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for info in doc["levels"]:
            lv = info["level"]
            lines = [source["header"]]
            for key, trajectory, team, task, series in source["series"]:
                require(len(series) == 20, "broken series")
                i = series[lv - 1]
                if i is None:
                    continue
                require(type(i) is int and 0 <= i < len(source["values"]), "unknown vector")
                lines.append(
                    [key, trajectory, team, task, int(roles.TASKS[task] == lv), *source["values"][i]]
                )
            raw = roles.table(lines)
            require(sha(raw) == info["sha256"], "wrong reconstructed level")
            write(root / f"L{lv:02}.csv", raw)
        require(roles.across(root, doc["levels"]) == doc["bounds"], "wrong boundaries")
        require(
            (root / "bounds.csv").read_bytes() == (folder / "bounds.csv").read_bytes(), "endpoint mismatch"
        )


def verify(folder):
    counts = {}
    for day in days.DAYS:
        report = json.loads((folder / (day + ".json")).read_bytes())
        counts[day] = check_day(day, (folder / (day + ".jsonl")).read_bytes(), report)
    roles_doc = json.loads((folder / "decision.json").read_bytes())
    require(
        roles_doc["rankingEligible"] is False
        and roles_doc["source"] == sha(roles.chain.RECEIPTS.read_bytes())
        and roles_doc["driver"] == sha((HERE / "decision_trials.py").read_bytes())
        and all(Path(n).name == n and sha((HERE / n).read_bytes()) == v for n, v in roles_doc["code"].items())
        and roles_doc["bounds"]["sha256"] == sha((folder / "bounds.csv").read_bytes()),
        "changed exact inputs",
    )
    unpack_levels(folder, roles_doc)
    require(matched(folder, roles_doc) == (folder / "people.csv").read_bytes(), "reader diverged")
    require(encode(dispatch(folder)) == (folder / "dispatch.json").read_bytes(), "changed dispatch")
    return counts


def build(root, paired, pilots, out):
    require(not out.exists() and not out.is_relative_to(ROOT), "new external output required")
    summary = json.loads((paired / "decision.json").read_bytes())
    require([m["level"] for m in summary["levels"]] == list(range(1, 21)), "incomplete roster")
    out.mkdir(parents=True)
    for day in days.DAYS:
        folder = root / day
        for src, suffix in [("report.json", ".json"), ("verdicts.jsonl", ".jsonl")]:
            write(out / (day + suffix), (folder / src).read_bytes())
    for name in ("decision.json", "bounds.csv", "L07.csv", "L08.csv"):
        write(out / name, (paired / name).read_bytes())
    write(out / "levels.json", encode(pack_levels(paired, summary["levels"])))
    write(out / "people.csv", matched(paired, summary))
    write(out / "dispatch.json", encode(dispatch(pilots)))
    # Source records of the probe are short, but pack them into one stable file.
    write(out / "probe-all.jsonl", b"".join(p.read_bytes() for p in sorted(pilots.glob("probe-*.jsonl"))))
    return verify(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", type=Path)
    for name in ("root", "paired", "pilots", "out"):
        p.add_argument("--" + name, type=Path)
    args = p.parse_args()
    if args.check:
        print(verify(args.check))
    else:
        require(all((args.root, args.paired, args.pilots, args.out)), "missing active inputs")
        print(build(args.root, args.paired, args.pilots, args.out.resolve()))
