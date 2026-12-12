"""Build a compact, name-searchable view of paired field observations. No grades."""

from __future__ import annotations

import argparse
import csv
import io
import json
from fractions import Fraction
from pathlib import Path

from .field_profiles import require
from .live_pilot import ROOT, sha, write

COLUMNS = (
    (3, "darkSavedBoth", "3级 墓地黑暗中30尺 两人均获救"),
    (3, "farSavedBoth", "3级 墓地黑暗中60尺 两人均获救"),
    (3, "litSavedBoth", "3级 墓地明亮时30尺 两人均获救"),
    (3, "darkExtra", "3级 墓地黑暗中30尺 后续多出的敌群数"),
    (5, "fixedRaw", "5级 林中固定分工 全队承伤"),
    (5, "forestRaw", "5级 林中重新分工 全队承伤"),
    (5, "altTeamRaw", "5级 另按护卫向导自身属性 全队承伤"),
    (5, "trackRisk", "5级 追踪时全队受伤"),
    (5, "curseRisk", "5级 有厄运时追踪全队受伤"),
    (7, "trunk_person", "7级 钱箱 指定本人"),
    (7, "trunk_best", "7级 钱箱 任选一人"),
    (7, "trunk_help", "7级 钱箱 允许合规协助"),
    (7, "trunk_any", "7级 钱箱 允许四人各试一次"),
    (7, "vials_best", "7级 查验小瓶 任选一人调查"),
    (7, "falcons_best", "7级 检查遗骸 任选一人医药"),
    (9, "doorPersonal", "9级 独行 被动发现密门"),
    (9, "doorAlone", "9级 独行 允许再主动搜索一次"),
    (9, "doorAuto", "9级 同行 全队被动发现密门"),
    (10, "rafter_best", "10级 移开房梁 任选一人"),
    (11, "tripod_best", "11级 攀上三脚架 任选一人"),
    (12, "gift_best", "12级 已交出第一份礼物 一名巨人转为冷淡"),
    (12, "thief_best", "12级 喝止窃贼 任选一人"),
    (17, "arcanaDamage", "17级 备用传送仪式 全队承伤"),
)


def present(value, key):
    q = Fraction(value)
    if key.endswith(("Extra", "Raw", "Damage")):
        return format(float(q), ".4f")
    return format(float(q), ".2%")


def render(source, target):
    lookup = json.loads((ROOT / "data/strength/formal-publication.json").read_bytes())["verified_files"]
    results = json.loads((source / "measures.json").read_bytes())
    require(results["rankingEligible"] is False and results["roster"] == len(lookup), "not a field report")
    values = {}
    for lv, record in results["files"].items():
        blob = (source / f"L{int(lv):02}.csv").read_bytes()
        require(sha(blob) == record["sha256"], "different measured rows")
        for row in csv.DictReader(io.StringIO(blob.decode())):
            k = row["identity"], row["trajectory"], row["party"]
            require(int(lv) not in values.setdefault(k, {}), "duplicate trajectory")
            values[k][int(lv)] = row
    require({k[0] for k in values} == set(lookup) | {"Ref"}, "missing released identity")
    require(all((key, v, t) in values for key, v, _ in values for t in ("mixed", "bard")), "unpaired support")
    out = io.StringIO(newline="")
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["角色或评测路径", "成长路线", "固定队友", *(c[2] for c in COLUMNS), "项目身份"])
    for key, v, shell in sorted(
        values, key=lambda k: (k[0] != "Ref", lookup.get(k[0], ""), k[1], k[2] != "mixed")
    ):
        name = (
            lookup.get(key, "普通替补").removeprefix("Rankings/").removesuffix(".md").removesuffix("/README")
        )
        role = {"same": "普通配置", "default": "原稿", "reference": "对照"}.get(v, v)
        columns = values[key, v, shell]
        entries = [
            present(columns[lv][metric], metric) if lv in columns else "未出版到该等级"
            for lv, metric, _ in COLUMNS
        ]
        w.writerow([name, role, "混合队" if shell == "mixed" else "固定诗人队", *entries, key])
    write(target, out.getvalue().encode("utf-8-sig"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    render(args.source, args.out)
