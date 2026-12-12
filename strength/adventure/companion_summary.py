"""Conditional delta in the fixed calendar. Never merge with new source-aware results."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from collections import Counter, defaultdict
from math import fsum, isclose, isfinite
from pathlib import Path
from statistics import median

from . import companion_days as days
from . import companion_verify as verify
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write

OWNERS = ("candidate", "reference")
MODES = ("legacy", "declared")
TEAMS = ("mixed", "bard")
SEEN = ("total", "combat", "civil", "first", "second", "both")
HEADERS = (
    "旧队友净增",
    "新队友净增",
    "改动净影响",
    "A批净增",
    "B批净增",
    "新队伍完成度",
    "同队普通替补完成度",
    "队伍自身变动",
    "替补队变动",
    "战斗部分净增",
    "非战斗部分净增",
)
TITLES = (
    "官道伏击",
    "菌洞",
    "博物馆",
    "夜袭",
    "山堡",
    "城下遗物",
    "停机",
    "遗忘",
    "海湾",
    "地城警报",
    "巨人前哨",
    "灾厄",
    "盟军",
    "位面裂口",
    "召唤",
    "冰冠",
    "两方履约",
    "军团",
    "魔像工坊",
    "终局",
)


def day_code(i):
    return str(i // 5 + 1) + "ABCDE"[i % 5]


def checked(row, level):
    require(
        row["team"] in TEAMS and row["rep"] in (0, 1) and row["day"] // 5 == days.cold.tier(level) - 1,
        "wrong task or partner",
    )
    actual = (row["seed"], row["train"])
    require(
        actual in ({(870251, 290117)} if row["rep"] == 0 else {(1208749, 290117), (431887, 913991)}),
        "unmatched confirmation or screen seed",
    )
    for mode in MODES:
        for seat in OWNERS:
            item = row[mode][seat]
            vals = item["metrics"]
            require(
                len(vals) == 13
                and all(isfinite(v) for v in vals)
                and all(-1e-9 <= n <= 1 + 1e-9 for n in vals[:6])
                and item["policy"] in (0, 1, 2, 3),
                "missing or invalid observations",
            )
    # Candidate and reference are re-run on the same contacts. Never subtract
    # a revised subject from an old reference, even for zero apparent change.
    return tuple(row[k][who]["metrics"][j] for k in MODES for who in OWNERS for j in range(6))


def stats(rows):
    require(rows, "empty schedule")
    averages = tuple(fsum(group) / len(rows) for group in zip(*rows, strict=True))
    old, old_ref, new, new_ref = (averages[j] for j in (0, 6, 12, 18))
    net = new - new_ref
    change = net - (old - old_ref)
    require(isclose(change, (new - old) - (new_ref - old_ref), abs_tol=1e-12), "lost control")
    return dict(
        old=old,
        oldRef=old_ref,
        new=new,
        ref=new_ref,
        net=net,
        impact=change,
        direct=new - old,
        shift=new_ref - old_ref,
        combat=averages[13] - averages[19],
        civil=averages[14] - averages[20],
        first=averages[15],
        second=averages[16],
        both=averages[17],
    )


def paired(sides):
    require(set(sides) == {0, 1} and len(sides[0]) == len(sides[1]) > 0, "missing pairing")
    a, b = (stats(sides[k]) for k in (0, 1))
    mean = stats(sides[0] + sides[1])
    return mean, a, b


def printable(sides):
    z, a, b = paired(sides)
    vals = (
        z["old"] - z["oldRef"],
        z["net"],
        z["impact"],
        a["net"],
        b["net"],
        z["new"],
        z["ref"],
        z["direct"],
        z["shift"],
        z["combat"],
        z["civil"],
    )
    return [f"{round(x * 100, 6):.6f}" for x in vals]


def summary(index, cards, work, evidence, order, out):
    manifest = (work / "plan.json").read_bytes()
    plan = json.loads(manifest)
    signed = json.loads((work / "receipt.json").read_bytes())
    require(
        sha(manifest) == signed["plan"]
        and plan["edition"] == days.EDITION
        and plan["rankingEligible"] is False
        and signed["rankingEligible"] is False
        and sha(Path(days.__file__).read_bytes()) == plan["model"]
        and sha((HERE / days.SKILLS).read_bytes()) == plan["companion"]
        and sha((cards / "manifest.json").read_bytes()) == plan["cards"],
        "unverified calendar",
    )
    levels = list(dict.fromkeys(x[2] for x in plan["cases"]))
    require(sorted(levels) == list(range(1, 21)) and plan["samples"] >= 64, "not a complete calendar study")
    roster = days.roster(index, cards, levels, None)
    require(
        [list(x) for x in roster] == plan["cases"]
        and len(roster) == signed["cases"]
        and signed["pairs"] == 20 * len(roster),
        "not the admitted roster",
    )
    names = json.loads((ROOT / "data/strength/formal-publication.json").read_bytes())["verified_files"]
    require(set(names) == {r[0] for r in roster}, "missing public names")
    bound = verify.proofs(work, evidence)
    confirmed = json.loads(order.read_bytes())
    require(
        confirmed["prepared"] == sha(evidence.read_bytes()) and confirmed["rankingEligible"] is False,
        "unverified calendar countercheck",
    )
    control = {tuple(row["case"]): row for row in confirmed["results"]}
    require(
        set(control) <= set(bound)
        and {x["engine"] for x in bound.values()} == {x["engine"] for x in control.values()},
        "untested calendar variant",
    )
    outcomes = defaultdict(lambda: defaultdict(list))
    observations = defaultdict(lambda: defaultdict(list))
    per_level = defaultdict(lambda: defaultdict(list))
    matches = Counter()
    policies = Counter()
    hashes = []
    pairs = Counter()
    for task in roster:
        key, variant, lv = task
        blob = gzip.decompress(days.row_path(work, task).read_bytes())
        body = json.loads(blob)
        verify.verify(body, bound[task])
        if task in control:
            require(
                control[task]["hash"] == sha(blob) and control[task]["engine"] == body["engine"],
                "unbound order check",
            )
        hashes.append(sha(blob))
        require(
            body["case"] == list(task) and body["rankingEligible"] is False and len(body["rows"]) == 20,
            "changed identity, level or variant",
        )
        pairs[body["parent"], body["engine"]] += 1
        seen = set()
        for row in body["rows"]:
            day, arm, batch = (row[x] for x in ("day", "team", "rep"))
            token = (day, arm, batch)
            require(token not in seen, "duplicate calendar entry")
            seen.add(token)
            data = checked(row, lv)
            outcomes[key, variant, day // 5 + 1, arm][batch].append(data)
            observations[day, arm][batch].append(data)
            per_level[day, lv, arm][batch].append(data)
            for slot in OWNERS:
                if any(row["legacy"][slot][k] != row["declared"][slot][k] for k in ("policy", "route")):
                    policies[slot] += 1
            for label, i in (("candidate", 0), ("reference", 6)):
                matches[label] += int(abs(data[i] - data[i + 12]) > 1e-10)
            matches["net"] += int(abs((data[0] - data[6]) - (data[12] - data[18])) > 1e-10)
    require(
        sha(encode(hashes)) == signed["receipts"] and len(observations) == 40, "incomplete or altered results"
    )
    totals = Counter()
    extremes = {}
    roles = io.StringIO(newline="")
    output = csv.writer(roles, lineterminator="\n")
    output.writerow(["角色或评测路径", "路线", "阶段", "队伍", "有效等级数", *HEADERS, "项目身份"])
    for (key, variant, tier, arm), batches in sorted(
        outcomes.items(),
        key=lambda pair: (names[pair[0][0]], pair[0][1], pair[0][2], TEAMS.index(pair[0][3])),
    ):
        vals, a, b = paired(batches)
        n = len(batches[0])
        require(n % 5 == 0, "partial level panel")
        tag = f"T{tier}/{arm}"
        totals[tag + "/roles"] += 1
        totals[tag + "/changed"] += int(abs(vals["impact"]) > 1e-10)
        totals[tag + "/onePoint"] += int(abs(vals["impact"]) >= 0.01 - 1e-12)
        totals[tag + "/stableOnePoint"] += int(
            abs(vals["impact"]) >= 0.01 - 1e-12 and a["impact"] * b["impact"] > 1e-14
        )
        totals[tag + "/reversed"] += int(vals["net"] * (vals["old"] - vals["oldRef"]) < -1e-14)
        if tag not in extremes or abs(extremes[tag]["average"]) < abs(vals["impact"]):
            extremes[tag] = dict(
                identity=key, trajectory=variant, average=vals["impact"], a=a["impact"], b=b["impact"]
            )
        name = names[key].removeprefix("Rankings/").removesuffix(".md").removesuffix("/README")
        output.writerow(
            [
                name,
                {"same": "普通配置", "default": "原稿"}.get(variant, variant),
                f"T{tier}",
                "混合队" if arm == "mixed" else "固定诗人队",
                n // 5,
                *printable(batches),
                key,
            ]
        )
    tasks = io.StringIO(newline="")
    table = csv.writer(tasks, lineterminator="\n")
    table.writerow(
        [
            "任务",
            "名称",
            "队伍",
            "路线等级组合",
            *HEADERS,
            "候选队完成度最低",
            "中位",
            "最高",
            "两批均至少95%的组合",
            "两批均满分的组合",
            "两批均未得分的组合",
            "旧日程第一项",
            "旧日程第二项",
            "旧日程联合项",
        ]
    )
    for (day, team), batches in sorted(observations.items()):
        vals, a, b = paired(batches)
        sets = list(zip(batches[0], batches[1], strict=True))
        rates = [(x[12] + y[12]) / 2 for x, y in sets]
        table.writerow(
            [
                day_code(day),
                TITLES[day],
                "混合队" if team == "mixed" else "固定诗人队",
                len(rates),
                *printable(batches),
                *(f"{n * 100:.5f}" for n in (min(rates), median(rates), max(rates))),
                *(
                    sum(pred(x[12], y[12]) for x, y in sets)
                    for pred in (
                        lambda a, b: min(a, b) >= 0.95 - 1e-12,
                        lambda a, b: min(a, b) >= 1 - 1e-12,
                        lambda a, b: max(a, b) <= 1e-12,
                    )
                ),
                *(f"{vals[k] * 100:.6f}" for k in ("first", "second", "both")),
            ]
        )
    out.mkdir(parents=True, exist_ok=False)
    levels_view = io.StringIO(newline="")
    level_table = csv.writer(levels_view, lineterminator="\n")
    level_table.writerow(["任务", "名称", "等级", "队伍", "路线数", *HEADERS])
    require(len(per_level) == 200, "incomplete level / calendar grid")
    for (day, lv, team), batches in sorted(per_level.items()):
        level_table.writerow(
            [
                day_code(day),
                TITLES[day],
                lv,
                "混合队" if team == "mixed" else "固定诗人队",
                len(batches[0]),
                *printable(batches),
            ]
        )
    for name, stream in [("days.csv", tasks), ("trajectories.csv", roles), ("levels.csv", levels_view)]:
        write(out / name, stream.getvalue().encode("utf-8-sig"))
    write(
        out / "calendar.json",
        encode(
            dict(
                edition=days.EDITION,
                source=signed,
                regenerated=sha(evidence.read_bytes()),
                verification=confirmed,
                aggregate=sha(Path(__file__).read_bytes()),
                basis=dict(
                    samples=plan["samples"],
                    screen=plan["screen"],
                    model=plan["model"],
                    helpers=plan["companion"],
                ),
                rows=len(outcomes),
                policies=policies,
                changed=matches,
                summary=totals,
                largest=extremes,
                engines=[[*k, v] for k, v in sorted(pairs.items())],
                rankingEligible=False,
            )
        ),
    )
    print(signed, len(outcomes), matches)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("index", "cards", "work", "evidence", "order", "out"):
        p.add_argument("--" + arg, required=True, type=Path)
    opt = p.parse_args()
    require(not opt.out.resolve().is_relative_to(ROOT), "use an external output directory")
    summary(opt.index, opt.cards, opt.work, opt.evidence, opt.order, opt.out)
