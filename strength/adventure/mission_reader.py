"""Render the same 7th/8th-level trajectories and validate the public mission receipts."""

import argparse
import csv
import io
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from . import chain_catalog, chain_checks, cove_trials, mission_replay
from .chain_catalog import require
from .live_pilot import ROOT, encode, sha, write
from .validation import digest

COLUMNS = [
    (7, "guardLayout", "actual", "7级 前守卫给出一层布局"),
    (7, "guardExtra", "actual", "7级 另给一条消息"),
    (7, "paidExtra", "actual", "7级 支付10金币后另给一条消息"),
    (7, "bothSeen", "actual", "7级 发现两道符文"),
    (7, "bothDisabled", "alone", "7级 本人独立解除两道符文"),
    (7, "bothDisabled", "actual", "7级 全队解除两道符文"),
    (7, "bothDisabled", "reference", "7级 替补队解除两道符文"),
    (7, "bothDisabled", "primary", "7级 解除两道符文净增（百分点）"),
    (7, "bothDisabled", "primaryWithoutHelp", "7级 无协助时净增（百分点）"),
    (7, "bothDisabled", "primaryByModifier", "7级 先看固定加值分工时净增（百分点）"),
    (7, "outerAlarm", "actual", "7级 触发展柜警报"),
    (7, "innerAlarm", "actual", "7级 触发物品警报"),
    (7, "stopped", "actual", "7级 未触发警报就停手"),
    (8, "watchers", "primary", "8级 守望者交涉净增（百分点）"),
    (8, "carving", "alone", "8级 本人查看雕刻"),
    (8, "carving", "actual", "8级 全队查看雕刻"),
    (8, "carving", "reference", "8级 替补队查看雕刻"),
    (8, "carving", "primary", "8级 查看雕刻净增（百分点）"),
    (8, "carving", "primaryByModifier", "8级 先看固定加值分工时净增（百分点）"),
    (8, "first", "primary", "8级 被埋后本人第一次就脱困"),
    (8, "selfEscape", "primary", "8级 被埋后本人三次内脱困"),
]


def archive(folder):
    report = json.loads((folder / "chains.json").read_bytes())
    require(
        report["rankEligible"] is False
        and report["areas"] == sha(chain_catalog.SHORTLIST.read_bytes())
        and report["sources"] == sha(chain_catalog.PINS.read_bytes())
        and report["actorSource"] == sha(chain_checks.RECEIPTS.read_bytes())
        and (folder / "chapters.csv").read_bytes() == chain_catalog.table(),
        "changed sources",
    )
    for name, value in report["scripts"].items():
        require(
            Path(name).name == name and sha(Path(__file__).with_name(name).read_bytes()) == value,
            "changed script",
        )
    data = {}
    for lv in [7, 8]:
        raw = (folder / f"L{lv:02}.csv").read_bytes()
        meta = report["levels"][str(lv)]
        require(sha(raw) == meta["sha256"], "changed level table")
        seen = set()
        for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            actor = (row["key"], row["variant"], row["team"])
            seen.add(actor)
            slots = data.setdefault(actor, {})
            task = lv, row["outcome"]
            require(task not in slots and row["owner"] in ("team", "individual"), "duplicate observation")
            require(
                F(row["primary"])
                == F(row["actual"]) - (F(row["reference"]) if row["owner"] == "team" else 0),
                "wrong team comparison",
            )
            slots[task] = row
        require(
            len(seen) == 2 * meta["routes"]
            and len({r[0] for r in seen}) == meta["subjects"]
            and all((k, v, t) in seen for k, v, _ in seen for t in ("mixed", "bard")),
            "missing roster",
        )
        for actor in seen:
            slots = data[actor]
            for group in [chain_checks.WARDS] if lv == 7 else [chain_checks.DIG]:
                require(
                    all(
                        sum(F(slots[lv, k][field]) for k in group) == 1
                        for field in ("actual", "reference", "alone", "withoutHelp", "byModifier")
                    ),
                    "overlapping outcomes",
                )
    return data


def render(folder):
    names = json.loads((ROOT / "data/strength/formal-publication.json").read_bytes())["verified_files"]
    records = archive(folder)
    result = io.StringIO(newline="")
    writer = csv.writer(result, lineterminator="\n")
    writer.writerow(["角色或评测路径", "成长路线", "队友", *[t for _, _, _, t in COLUMNS], "项目身份"])
    for key, sheet in sorted(
        records.items(), key=lambda pair: (names[pair[0][0]], pair[0][1], pair[0][2] != "mixed")
    ):
        who, route, team = key
        role = names[who].removeprefix("Rankings/").removesuffix(".md").removesuffix("/README")
        values = []
        for level, task, field, label in COLUMNS:
            row = sheet[level, task]
            amount = float(F(row[field]))
            if field.startswith("primary") and row["owner"] == "team":
                require("百分点" in label, "unlabelled difference")
                values.append(f"{100 * amount:.4f}")
            else:
                values.append(f"{amount:.2%}")
        writer.writerow(
            [
                role,
                {"same": "普通配置", "default": "原稿"}.get(route, route),
                "混合队" if team == "mixed" else "固定诗人队",
                *values,
                who,
            ]
        )
    return result.getvalue().encode("utf-8-sig")


def check(folder):
    require(render(folder) == (folder / "people.csv").read_bytes(), "reader differs")
    counts = {}
    for day in ("1E", "3A", "3D", "4B", "2D"):
        rows = list(map(json.loads, (folder / (day + ".jsonl")).read_bytes().splitlines()))
        report = json.loads((folder / (day + ".json")).read_bytes())
        if day != "2D":
            require(encode(mission_replay.summarize(day, rows)) == encode(report), "changed mission archive")
        else:
            require(
                report["plan"] == cove_trials.plan()
                and report["count"] == len(rows)
                and digest(rows) == report["observations"],
                "changed 2D observations",
            )
            for case, row in zip(cove_trials.cases(), rows, strict=True):
                require(
                    (row["label"], row["seed"]) == (case["label"], case["world"]["seed"]), "changed 2D case"
                )
                known = F(13 * row["rescued"], 60) + F(7, 20) * int(row["vane"] is True)
                require(
                    F(row["lower"]) == known
                    and F(row["upper"]) == known + F(7, 20) * int(row["vane"] is None),
                    "wrong task interval",
                )
            for key in cove_trials.design():
                group = [r for r in rows if r["label"] == key]
                period = cove_trials.SIZE
                expected = report["groups"][key]
                for sample, part in zip(
                    (group, group[:period], group[period:]), [expected, *expected["batches"]], strict=True
                ):
                    require(part["runs"] == len(sample), "wrong condition denominator")
                    for field in ("rescued", "vane", "caster", "swap", "stop"):
                        require(
                            Counter(str(x[field]) for x in sample) == part[field], "wrong grouped condition"
                        )
                    for field in ("b6", "b13", "report", "knock", "gap", "alarm", "shortRest"):
                        require(sum(x[field] for x in sample) == part[field], "wrong event count")
                    for field in ("lower", "upper"):
                        require(
                            sum(F(x[field]) for x in sample) == len(sample) * F(part[field]), "wrong bounds"
                        )
        counts[day] = len(rows)
    return counts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tables", type=Path, required=True)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.out:
        write(args.out, render(args.tables))
    else:
        print(check(args.tables))
