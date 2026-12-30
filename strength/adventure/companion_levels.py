"""Select the original chapter level. Preserve four PCs and both party environments."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from . import companion_roles as roles
from . import companion_summary as summary
from . import field_challenges as checks
from . import field_experiments as exp
from . import field_report
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write

NAMES = {
    "chapter": "原作对应等级",
    "open-17": "原作明确允许17级以上",
    "second-mission": "须核对第二项任务",
    "scaled": "须采用2级变体",
    "project-progress": "项目进度变体",
    "off": "跨级对照",
}
EXERCISES = {
    "Orcus": (4, "Insight", 15),
    "Orso": (7, "Persuasion", 20),
    "Basalt": (8, "Athletics", 14),
    "Giants": (12, "Persuasion", 13),
    "Pool": (13, "Arcana", 19),
}


@lru_cache(None)
def anchors():
    table = json.loads((HERE / "companion_levels.json").read_bytes())
    require(
        set(table) == {summary.day_code(i) for i in range(20)} | EXERCISES.keys(), "incomplete scenario index"
    )
    for k, group in table.items():
        levels = set()
        for binding in group:
            path = (ROOT / binding["path"]).resolve()
            require(path.is_relative_to(ROOT / "5etools-src/data/adventure"), "foreign source")
            obj = json.loads(path.read_bytes())
            for part in binding["pointer"].split("/")[1:]:
                obj = obj[int(part)] if isinstance(obj, list) else obj[part]
            require(
                isinstance(obj, str) and sha(obj.encode()) == binding["textHash"], "review changed chapter"
            )
            for lv in binding["levels"]:
                require(
                    type(lv) is int and 1 <= lv <= 20 and lv not in levels and binding["condition"] in NAMES,
                    "duplicated level, or missing qualification",
                )
                levels.add(lv)
        if k in EXERCISES:
            require(levels == {EXERCISES[k][0]}, "mismatched short exercise")
    return table


def category(day, level):
    chosen = [row for row in anchors()[day] if level in row["levels"]]
    return chosen[0]["condition"] if chosen else "off"


def rank_cases(source, output):
    table = list(csv.reader(io.StringIO(source.read_text(encoding="utf-8-sig"))))
    labels, *rows = table
    headers = ["适用等级", "横向人数", "原作明确标注的人数（节选）", *labels]
    partitions = {s: io.StringIO(newline="") for s in ("same", "separate")}
    writers = {s: csv.writer(out, lineterminator="\n") for s, out in partitions.items()}
    for w in writers.values():
        w.writerow(headers)
    seen = set()
    schedules = defaultdict(set)
    for row in rows:
        key, _, lv, party = row[:4]
        t = int(lv)
        require(
            (key, lv, party) not in seen
            and party in ("固定诗人队", "混合队")
            and key[0] == str(days_tier(t))
            and key not in EXERCISES,
            "bad comparison",
        )
        seen.add((key, lv, party))
        tag = category(key, t)
        if tag in ("chapter", "open-17"):
            group = "same"
        else:
            group = "separate"
        schedules[t, tag].add(key)
        size = next((s["party"] for s in anchors()[key] if s["party"]), "未在本处登记")
        writers[group].writerow([NAMES[tag], 4, size, *row])
    expected = {
        (summary.day_code(day), str(lv), arm)
        for lv in range(1, 21)
        for day in range(5 * (days_tier(lv) - 1), 5 * days_tier(lv))
        for arm in ("固定诗人队", "混合队")
    }
    require(seen == expected, "missing level or roster")
    for label, out in partitions.items():
        write(output / (label + ".csv"), out.getvalue().encode("utf-8-sig"))
    index = []
    for lv in range(1, 21):
        primary = sorted(schedules[lv, "chapter"] | schedules[lv, "open-17"])
        conditional = sorted(
            schedules[lv, "scaled"] | schedules[lv, "second-mission"] | schedules[lv, "project-progress"]
        )
        index.append(
            dict(
                level=lv,
                primary=primary,
                conditional=conditional,
                noLinkedDay=not bool(primary or conditional),
                cross=sorted(schedules[lv, "off"]),
            )
        )
    return index


def days_tier(lv):
    if type(lv) is not int or not 1 <= lv <= 20:
        raise ValueError("level must be within a real career")
    return 1 + int(lv >= 5) + int(lv >= 11) + int(lv >= 17)


def short_exercise(party, key):
    # All five tasks permit a capable party member to do the work. Arm-specific
    # helpers must be eligible and able to assist. Never grant automatic clean-up
    # at the pool on the strength of recognizing the runes.
    _, skill, dc = EXERCISES[key]
    options = ("Persuasion", "Intimidation") if key == "Orso" else (skill,)
    attitude = {"Orso": "friendly", "Giants": "hostile"}.get(key, "plain")
    r = checks.single_task(party, options, dc, attitude)
    recognize = None
    if key == "Pool":
        recognize = F(1) if any(s[skill].trained for s in party) else checks.role(party, (skill,), 15)[0]
    return r["person"], r["best"], r["help"], recognize


def samples(sectors, output):
    proof = json.loads((sectors / "tables/proof.json").read_bytes())
    require(
        proof["edition"] == roles.EDITION
        and proof["producer"] == sha(Path(roles.__file__).read_bytes())
        and proof["template"] == sha((HERE / roles.DECLARED).read_bytes()),
        "wrong companion evidence",
    )
    lines = io.StringIO(newline="")
    w = csv.writer(lines, lineterminator="\n")
    w.writerow(
        [
            "等级",
            "场景",
            "身份",
            "路线",
            "队伍",
            "本人成功率",
            "单人代劳",
            "允许协助",
            "替补队",
            "净增（百分点）",
            "察觉符文异常",
            "开门同时示警",
        ]
    )
    results = {}
    for scene, (lv, _, _) in EXERCISES.items():
        (info,) = [row for row in proof["levels"] if row["level"] == lv]
        sheets = exp.read_level(sectors / "native", info)
        sets = defaultdict(list)
        for tag, ref, fourth, positions in exp.arrangements(sheets):
            env = "mixed" if tag == "mixed" else "bard"
            pri = (
                F(1)
                if env == "mixed"
                else sum(
                    F(str(r["weight"]))
                    for r in sheets
                    if r["key"] == "Bard" and (r["f"], r["a"]) in positions
                )
            )
            fixed = tuple(exp.convert(a) for a in [*ref["helpers"], fourth["actor"]])
            for s in sheets:
                require(s["a"] == 0, "no weighting rule for mutually exclusive unbound variants")
                a, b, c, r = short_exercise((exp.convert(s["actor"]), *fixed), scene)
                mult = F(str(s["weight"])) if s["weight"] is not None else F(1)
                sets[s["key"], s["variant"], env].append(
                    (pri * mult, (a, b, c) if r is None else (a, b, c, r))
                )
        rates = {k: field_report.weighted(v) for k, v in sets.items()}
        if scene in ("Orso", "Giants"):
            prior = list(csv.DictReader(io.StringIO((sectors / "tables" / f"L{lv:02}.csv").read_text())))
            match = {
                (r["identity"], r["trajectory"], r["party"]): r
                for r in prior
                if r["goal"] == ("trunk" if scene == "Orso" else "gift")
            }
        for arm in ("mixed", "bard"):
            base = rates["Ref", "same", arm][2]
            delta = []
            for key, trial in sorted(rates.items()):
                if key[2] != arm or key[0] == "Ref":
                    continue
                own, delegate, helped = trial[:3]
                change = helped - base
                if scene in ("Orso", "Giants"):
                    require(
                        change == F(match[key]["primary"]) and own == F(match[key]["personal"]),
                        "divergent repeated task",
                    )
                delta.append(change)
                show = lambda x: f"{float(x):.4%}"
                w.writerow(
                    [
                        lv,
                        scene,
                        *key,
                        show(own),
                        show(delegate),
                        show(helped),
                        show(base),
                        f"{float(change * 100):.4f}",
                        show(trial[3]) if scene == "Pool" else "",
                        show(helped) if scene == "Basalt" else "",
                    ]
                )
            results[scene + "/" + arm] = dict(
                routes=len(delta),
                tied=delta.count(0),
                reference=str(base),
                lowest=str(min(delta)),
                highest=str(max(delta)),
            )
    write(output / "encounters.csv", lines.getvalue().encode("utf-8-sig"))
    return results


def main(calendar, sectors, output):
    require(not output.is_relative_to(ROOT) and not output.exists(), "external output required")
    output.mkdir(parents=True)
    agenda = rank_cases(calendar / "levels.csv", output)
    tests = samples(sectors, output)
    write(
        output / "levels.json",
        encode(
            dict(
                schedule=agenda,
                encounters=tests,
                manifest=sha((HERE / "companion_levels.json").read_bytes()),
                sectors=sha((sectors / "tables/proof.json").read_bytes()),
                calendar=sha((calendar / "levels.csv").read_bytes()),
                program=sha(Path(__file__).read_bytes()),
                rankingEligible=False,
            )
        ),
    )
    print([x["level"] for x in agenda if x["noLinkedDay"]])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for f in ("calendar", "sectors", "out"):
        p.add_argument("--" + f, type=Path, required=True)
    a = p.parse_args()
    main(a.calendar, a.sectors, a.out.resolve())
