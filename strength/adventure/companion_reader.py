"""Render the declared outcome next to its comparator, without converting units to points."""

from __future__ import annotations

import argparse
import csv
import io
import json
from fractions import Fraction as F
from pathlib import Path

from . import companion_roles as roles
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write

COLUMNS = [
    (3, "rescue", "primary", "3级 分路救援 本人区域成功率"),
    (3, "rescue", "guideSector", "3级 分路救援 向导区域成功率"),
    (3, "rescue", "jointRescue", "3级 分路救援 两人均获救"),
    (4, "forest", "primary", "4级 林中全队少受伤害"),
    (5, "forest", "primary", "5级 林中全队少受伤害"),
    (5, "forest", "oldPrimary", "5级 林中全队少受伤害（旧队友）"),
    (5, "track", "primary", "5级 追踪时降低全队受伤风险（百分点）"),
    (7, "trunk", "primary", "7级 钱箱净增（百分点）"),
    (7, "trunk", "personal", "7级 钱箱 本人成功率"),
    (7, "trunk", "observed", "7级 钱箱 全队成功率"),
    (7, "trunk", "reference", "7级 钱箱 替补队成功率"),
    (7, "vials", "primary", "7级 检查小瓶净增（百分点）"),
    (7, "falcons", "primary", "7级 检查遗骸净增（百分点）"),
    (9, "door", "primary", "9级 被动发现密门净增（百分点）"),
    (9, "door", "personal", "9级 本人被动发现密门"),
    (9, "door", "soloActive", "9级 独行允许搜索一次"),
    (10, "rafter", "primary", "10级 搬开房梁净增（百分点）"),
    (10, "rafter", "oldPrimary", "10级 搬开房梁净增（旧队友，百分点）"),
    (11, "tripod", "primary", "11级 本人攀爬成功率"),
    (12, "gift", "primary", "12级 第一份礼物净增（百分点）"),
    (12, "thief", "primary", "12级 喝止窃贼净增（百分点）"),
    (17, "ritual", "primary", "17级 备用传送 本人平均承伤"),
]


def render(source, target):
    names = json.loads((ROOT / "data/strength/formal-publication.json").read_bytes())["verified_files"]
    proof = json.loads((source / "proof.json").read_bytes())
    require(
        proof["edition"] == roles.EDITION
        and proof["producer"] == sha(Path(roles.__file__).read_bytes())
        and proof["template"] == sha((HERE / roles.DECLARED).read_bytes())
        and not proof["rankingEligible"],
        "unverified participant branch",
    )
    data = {}
    for rec in proof["records"]:
        raw = (source / rec["table"]).read_bytes()
        require(sha(raw) == rec["digest"], "changed result table")
        for r in csv.DictReader(io.StringIO(raw.decode())):
            level = int(r["level"])
            key = (r["identity"], r["trajectory"], r["party"])
            profile = data.setdefault(key, {})
            coord = level, r["goal"]
            require(coord not in profile, "duplicate test")
            profile[coord] = r
    require(
        set(names) == {k[0] for k in data}
        and all((k, v, t) in data for k, v, _ in data for t in ("mixed", "bard")),
        "missing identity or setting",
    )
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["角色或评测路径", "成长路线", "队友", *[h for _, _, _, h in COLUMNS], "项目身份"])
    for key in sorted(data, key=lambda k: (names[k[0]], k[1], k[2] != "mixed")):
        identity, version, team = key
        name = names[identity].removeprefix("Rankings/").removesuffix(".md").removesuffix("/README")
        values = []
        for level, task, field, _ in COLUMNS:
            if (level, task) not in data[key]:
                require(max(l for l, _ in data[key]) < level, "unexpected missing result")
                values.append("未出版到该等级")
                continue
            r = data[key][level, task]
            value = float(F(r[field]))
            if r["unit"] == "damage":
                text = f"{value:.4f}"
            elif field in ("primary", "oldPrimary") and r["owner"] == roles.TEAM:
                text = f"{100 * value:.4f}"
            else:
                text = f"{value:.2%}"
            values.append(text)
        writer.writerow(
            [
                name,
                {"same": "普通配置", "default": "原稿"}.get(version, version),
                "混合队" if team == "mixed" else "固定诗人队",
                *values,
                identity,
            ]
        )
    write(target, buf.getvalue().encode("utf-8-sig"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tables", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    render(a.tables, a.out)
