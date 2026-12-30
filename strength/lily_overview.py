"""A local-only view of observed tower branches. Do not import released scores."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_goals as goals
from strength.adventure import lily_help_check as extra
from strength.adventure import lily_roles as study
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.mission_registry import current
from strength.storage import ROOT

NAMES = ROOT / "data/strength/score-tables/v2.41.4-strength-1d3c266b34a63cca"
PAGE = ROOT / "docs/weight-preview/lily.html"
SOURCE = ROOT / "strength/weight-preview/lily.html"
COLUMNS = ("n", "entered", "first", "second", "third", "fourth", "dead", "ended")
STYLES = ("team", "team3", "pool", "repeat")
GRIDS = ("square", "alternating")


def labels(actors):
    names = {
        s["身份"]: s["中文名"]
        for key in ("本职", "T2-子职")
        for s in data(NAMES / (key + ".csv"))
    }
    result = []
    for row in actors:
        n, v, r = (row[q] for q in ("identity", "variant", "role"))
        if n in names:
            label = names[n]
        elif r == "build":
            label = n.removeprefix("build:")
            if "咒唤微元素炮台" in label:
                label += " · " + ("战士二级" if v == "Fighter2_turret" else "原案")
        else:
            require(n == "Ref", "missing name")
            label = "普通替补"
        result.append([n, v, r, label])
    return result


def exits(people):
    """Join only the branch which really ran a given additional route."""
    from strength.adventure import lily_effects, lily_roof_review

    actions = ("cooperate", "restored", "proactive", "noMaterial", "otherOnly")
    roofs = ("known", "tall", "lateAnchor", "companions", "easy")
    body = {}
    for r in data(lily_effects.PUBLIC / "rescue.csv.gz"):
        pos = (
            r["identity"],
            r["variant"],
            r["policy"],
            r["entry"],
            r["mode"],
            int(r["batch"]),
        )
        require(pos not in body and r["rankEligible"] == "False", "duplicate branch")
        body[pos] = r
    moves = {}
    for r in data(lily_roof_review.PUBLIC / "roof.csv.gz"):
        if r["site"] not in roofs:
            continue
        pos = (
            r["identity"],
            r["variant"],
            r["entry"],
            r["mode"],
            int(r["batch"]),
            r["site"],
        )
        require(
            pos not in moves and r["rankEligible"] == "False", "unknown roof exposure"
        )
        moves[pos] = r
    result = []
    for n, v, _, _ in people:
        items = []
        for method in actions:
            for entry in ("team", "team3"):
                for grid in GRIDS:
                    for wave in (1, 2):
                        row = body[n, v, method, entry, grid, wave]
                        primary = [
                            int(row[k])
                            for k in (
                                "n",
                                "entered",
                                "first",
                                "second",
                                "third",
                                "fourth",
                                "dead",
                                "local",
                                "freed",
                            )
                        ]
                        total, entered, one, two, three, four, dead, local, safe = (
                            primary
                        )
                        require(
                            total == 4576
                            and total
                            >= entered
                            >= local
                            >= one
                            >= two
                            >= three
                            >= four
                            >= safe
                            >= 0
                            and 0 <= dead <= 4 * entered,
                            "bad passage",
                        )
                        direct = 12 * (one + two + three) + 3 * four + 9 * safe
                        tracked = 36 * one + 4 * (two + three) + four + 3 * safe
                        require(
                            direct == int(row["equal"]) and tracked == int(row["lost"]),
                            "inconsistent stage price",
                        )
                        if method == "cooperate":
                            for site in roofs:
                                other = moves.get((n, v, entry, grid, wave, site))
                                if other is None:
                                    require(four == safe, "missing return")
                                else:
                                    require(
                                        int(other["n"]) == four - safe
                                        and int(other["safe"]) <= four - safe,
                                        "unrelated door attempt",
                                    )
                                primary.append(int(other["safe"]) if other else 0)
                        items.append(primary)
        result.append(items)
    return {"names": actions, "roofs": roofs, "items": result}


def collect():
    task = current(5, "spa")
    require(
        task.primary == goals.PRIMARY and task.parts == goals.MAIN_PARTS,
        "different primary",
    )
    allocations = {}
    for name, parts in task.choices:
        who = [
            dict(parts)["cure/" + p] + dict(parts)["safe/" + p] for p in goals.PEOPLE
        ]
        require(
            who[1:] == [who[1]] * 3
            and all(
                dict(parts)["cure/" + p] == w / 4
                for p, w in zip(goals.PEOPLE, who, strict=True)
            ),
            "nonuniform timing model",
        )
        allocations[name] = int(100 * who[0])
    require(allocations == {"equal": 25, "lost": 75}, "unexpected probe")
    people = labels(study.identities()[0])
    lookup = {(n, v): i for i, (n, v, r, t) in enumerate(people)}
    reference = lookup["Ref", ""]
    table = {}
    for path, field in (
        (study.PUBLIC / "dispatch.csv.gz", "style"),
        (extra.PUBLIC / "account.csv.gz", "support"),
    ):
        for r in data(path):
            if r[field] not in STYLES:
                continue
            index = lookup[r["identity"], r["variant"]]
            key = (index, r[field], r["mode"], int(r["batch"]))
            require(
                r["rankEligible"] == "False" and key not in table,
                "not the planned conditions",
            )
            table[key] = r
    output = []
    for i, (n, v, role, name) in enumerate(people):
        sets = []
        for style in STYLES:
            if (i, style, "square", 0) not in table:
                require(style in ("pool", "repeat"), "no team")
                continue
            for mode in GRIDS:
                checkpoints = [table[i, style, mode, b] for b in (0, 1, 2)]
                parts = []
                for wave, r in enumerate(checkpoints):
                    nums = [int(r[k]) for k in COLUMNS]
                    count, entered, first, second, third, fourth, dead, end = nums
                    require(
                        count == (4576 if wave else 9152)
                        and count
                        >= entered
                        >= end
                        >= first
                        >= second
                        >= third
                        >= fourth
                        >= 0
                        and 0 <= dead <= 4 * entered,
                        "missing people",
                    )
                    for policy, price in allocations.items():
                        ref = table[reference, style, mode, wave]
                        d0, d1, d2, d3 = (int(r[x]) - int(ref[x]) for x in COLUMNS[2:6])
                        value = F(
                            3 * price * d0 + (100 - price) * (d1 + d2 + d3), 300 * count
                        )
                        require(value == F(r[policy + "Net"]), "not the paired reading")
                    if wave:
                        parts.append(nums)
                require(
                    [sum(v) for v in zip(*parts, strict=True)]
                    == [int(checkpoints[0][k]) for k in COLUMNS],
                    "incomplete pair",
                )
                sets.extend(parts)
        output.append([n, v, role, name, sets])
    require(
        len(people) == 570
        and len(table) == 7008
        and sum(len(e[-1]) == 16 for e in output) == 14,
        "incomplete view",
    )
    return {
        "ref": reference,
        "actors": output,
        "primary": allocations[task.primary],
        "control": allocations[goals.CONTROL],
        "replay": exits(people),
    }


def render(source=SOURCE):
    template = source.read_text()
    require(template.count("@@PAYLOAD@@") == 1, "unknown template")
    return template.replace(
        "@@PAYLOAD@@",
        json.dumps(collect(), ensure_ascii=False, separators=(",", ":")).replace(
            "<", "\\u003c"
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "outdated view")
    else:
        Path(sys.argv[1]).write_bytes(render())
