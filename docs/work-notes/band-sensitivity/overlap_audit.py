"""Reproduce the 6927a278 snapshot audit from a Git checkout containing all three commits.

Run from the project root with Python 3.12. Read-only. No local score store is required.
"""

import csv
import io
import json
import math
import re
import statistics
import subprocess
from itertools import combinations, groupby, pairwise
from statistics import median
from typing import NamedTuple

rev = "6927a2788248370ea4ce389d8c7f2eab13c4db79"
editions = ("dc40879df831bbb1caab7bf80d63ba5b2b59b9c1", "7c1f793589c5dd0ccb111d2809dee8d9f2bda3cb", rev)


def read(f, ref=rev):
    return subprocess.check_output(["git", "show", ref + ":" + f]).decode("utf-8-sig")


def obj(f):
    return json.loads(read(f))


def table(f):
    return list(csv.DictReader(io.StringIO(read(f))))


root = "data/strength/"
ver = obj(root + "current.json")["release"]
cfg = obj(".codex/skills/official-dnd-ranking-review/references/ranking-scale.json")
rpt = obj(root + "repeatability/" + ver + "/summary.json")
raw = table(root + "repeatability/" + ver + "/两批复算.csv")
det = table(root + "score-tables/" + ver + "/全部阶段与环境.csv")


class Row(NamedTuple):
    key: str
    name: str
    band: str
    score: float
    net: float
    a: float
    b: float
    official: bool
    guest: bool

    @property
    def lo(self):
        return min(self.a, self.b)

    @property
    def hi(self):
        return max(self.a, self.b)


def flip(x, y):
    return (x.a - y.a) * (x.b - y.b) < 0


def meet(x, y):
    return max(x.lo, y.lo) <= min(x.hi, y.hi)


def groups(seq, method):
    """Keep the formal grade fixed. 'common' also preserves row order and a shared point."""
    out = []
    for _, items in groupby(seq, key=lambda x: x.band):
        # Sort by the upper endpoint to avoid false cuts in the interval graph.
        block = sorted(items, key=lambda x: -x.hi) if method == "chain" else list(items)
        g = []
        low, high = -math.inf, math.inf
        for x in block:
            if g and (x.hi < low or x.lo > high):
                out.append(g)
                g = []
            if not g:
                low, high = x.lo, x.hi
            elif method == "chain":
                low, high = min(low, x.lo), max(high, x.hi)
            else:
                low, high = max(low, x.lo), min(high, x.hi)
            g.append(x)
        out.append(g)
    assert len(seq) == sum(map(len, out))
    return out


def diagnostics(seq):
    adj = list(pairwise(seq))
    flips = [(x, y) for x, y in combinations(seq, 2) if flip(x, y)]
    result = dict(
        n=len(seq),
        exact_duplicate_rows=len(seq) - len({x.score for x in seq}),
        adjacent=len(adj),
        adjacent_flip=sum(flip(x, y) for x, y in adj),
        adjacent_tied_score_flips=sum(x.score == y.score and flip(x, y) for x, y in adj),
        adjacent_cross_band_flip=sum(flip(x, y) and x.band != y.band for x, y in adj),
        overlap=sum(meet(x, y) for x, y in adj),
        reversals=len(flips),
        cross_grade=sum(x.band != y.band for x, y in flips),
        overlapping_same_order=sum((x.a - y.a) * (x.b - y.b) > 0 and meet(x, y) for x, y in adj),
    )
    for method in ["chain", "common"]:
        gs = groups(seq, method)
        assignment = {x.key: i for i, g in enumerate(gs) for x in g}
        falsely_tied = sum(not meet(x, y) for g in gs for x, y in combinations(g, 2))
        big = max(gs, key=len)
        result[method] = dict(
            groups=len(gs),
            max_group=len(big),
            largest_band=big[0].band,
            grouped=sum(len(g) for g in gs if len(g) > 1),
            pairs=sum(math.comb(len(g), 2) for g in gs),
            disjoint=falsely_tied,
            inside_flips=sum(assignment[x.key] == assignment[y.key] for x, y in flips),
            largest_span=max(r.score for r in big) - min(r.score for r in big),
            exact_split=sum(x.score == y.score and assignment[x.key] != assignment[y.key] for x, y in adj),
        )
        if method == "chain":
            assert result[method]["inside_flips"] == len(flips) - result["cross_grade"]
        else:
            assert not falsely_tied
    return result


def audit():
    details = {
        (x["身份"], int(x["Tier"])): x for x in det if x["书目"] == "same" and x["主副版本"] == "采用"
    }
    output = {}
    for t in range(1, 5):
        seq = []
        for r in raw:
            if r["类型"] != "subclass" or r["书目"] != "same" or int(r["Tier"]) != t:
                continue
            key = r["身份"]
            d = details[key, t]
            assert d["未舍入综合分"] == r["未舍入综合分"]
            x = Row(
                key,
                r["中文名"],
                r["综合档位"],
                float(r["未舍入综合分"]),
                float(d["两队净增pp"]),
                float(r["A 批重算分"]),
                float(r["B 批重算分"]),
                d["准入依据"] in ("wotc_official", "wotc_official_digital"),
                r["书目"] == "same" and d["来源"] == "EGW",
            )
            assert x.lo - 1e-10 <= x.score <= x.hi + 1e-10
            seq.append(x)
        seq.sort(key=lambda r: (-r.score, -r.net, r.key))
        first = [x for x in seq if x.official]
        ext = [x for x in seq if not x.official or x.guest]
        assert [len(first), len(ext)] == list(
            map(int, re.findall("本阶有 ([0-9]+) 项", read(f"Rankings/Tier-{t}.md")))
        )
        stats = diagnostics(seq)
        for field, stat in [
            ("adjacent_flip", "reversed_pairs"),
            ("overlap", "intersecting_ranges"),
            ("reversals", "all_reversals"),
            ("cross_grade", "across_bands"),
        ]:
            assert stats[field] == rpt["by_tier"][str(t)][stat], (t, field, stats[field])
        info = dict(combined=stats, official=diagnostics(first), expanded=diagnostics(ext))
        xs = [float(r["未舍入综合分"]) for (k, j), r in details.items() if j == t]
        info["span"] = (len(xs), min(xs), max(xs), max(xs) - min(xs))
        leader = seq[0]
        upper = max(x.hi for x in seq[1:])
        margin = leader.lo - upper
        control = upper if margin >= 1 else max(upper, leader.hi)
        threshold = math.ceil(2 * (control + 1)) / 2
        assert threshold == cfg["overall_bands"]["ex_from"][t - 1]
        info["ex"] = dict(
            first=leader.name,
            score=leader.score,
            lower=leader.lo,
            upper=leader.hi,
            second=seq[1].name,
            next_score=seq[1].score,
            others=upper,
            margin=margin,
            control=control,
            line=threshold,
        )
        widths = sorted(x.hi - x.lo for x in seq)
        info["diff"] = [median(widths), widths[math.ceil(0.9 * len(widths)) - 1], max(widths)]
        for g in sorted(groups(seq, "chain"), key=len, reverse=True):
            high = max(g, key=lambda x: x.score)
            low = min(g, key=lambda x: x.score)
            if not meet(high, low):
                info["example"] = [len(g), high, low]
                break
        output[t] = info
    return output


def documents(sha):
    registry = json.loads(read(root + "formal-review-files.json", sha))
    cmd = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    result = {}
    for name in sorted(registry):
        cmd.stdin.write(f"{sha}:Rankings/{name}\n".encode("utf8"))
        cmd.stdin.flush()
        size = int(cmd.stdout.readline().split()[2])
        result[name] = cmd.stdout.read(size).decode("utf8").replace("\r\n", "\n")
        assert cmd.stdout.read(1) == b"\n"
    cmd.stdin.close()
    assert cmd.wait() == 0
    return result


def strip_display(s):
    s = re.sub(r"(?ms)^<!-- strength_leaderboards:start -->.*?^<!-- strength_leaderboards:end -->", "", s)
    s = s.replace("- [两批复核](#两批复核)\n", "")
    s = re.sub(r"(?ms)^## 两批复核\n.*?(?=^<!-- (?:overall_bands|percentile_reference):)", "", s)
    s = re.sub(r"(?m)^<!-- (?:overall_bands|percentile_reference): [^>\n]+-->\n", "", s)
    s = re.sub(r"(?m)^(\| Tier [1-4]（[^）]+） \| )[^|\n]+ \| (\d+\.\d{3}) \| P\d+\.\d \|", r"\1\2 |", s)
    # Book and named-build comparisons put "grade · score · P" in one table cell.
    s = re.sub(r"(?m)(?<=\| )(?:EX|[DSABC][+-]?)(?:（[^）\n]+）)? · (\d+\.\d{3}) · P\d+\.\d", r"\1", s)
    return s


def compare():
    data = [documents(sha) for sha in editions]
    assert data[0].keys() == data[1].keys() == data[2].keys()
    result = []
    for a, b in pairwise(data):
        diffs = [k for k in a if strip_display(a[k]) != strip_display(b[k])]
        result.append(dict(changed=sum(a[k] != b[k] for k in a), other=diffs))
    return result


def score_effects():
    # Preserve the actual career environment. Quantify spread, not a new score policy.
    costs = ["冒险日贡献pp", "伤害贡献pp", "岗位贡献pp", "受控题贡献pp"]
    assert len(det) == 4616
    error = max(abs(math.fsum(float(r[c]) for c in costs) - float(r["两队净增pp"])) for r in det)
    assert error < 1e-10
    data = {}
    for curve in table("docs/work-notes/tier-adventure-days/field-trial/conversion.csv"):
        t = int(curve["Tier"])
        g = [
            d
            for d in det
            if d["类型"] == "subclass"
            and d["书目"] == "same"
            and d["主副版本"] == "采用"
            and int(d["Tier"]) == t
        ]
        total = [float(z["两队净增pp"]) for z in g]
        variance = statistics.variance(total)
        components = [[float(z[c]) for z in g] for c in costs]
        shares = [statistics.covariance(x, total) / variance for x in components]
        assert math.isclose(math.fsum(shares), 1.0)
        slope = 5 * float(curve["每pp斜率"])
        for row, net in zip(g, total, strict=True):
            predicted = 5 * float(curve["档序中心"]) + slope * (net - float(curve["净增中心pp"]))
            assert 0 < predicted < 70 and math.isclose(
                predicted, float(row["未舍入综合分"]), abs_tol=1e-10, rel_tol=0
            )
        without_damage = [math.fsum((a, c, d)) for a, _, c, d in zip(*components, strict=True)]
        data[t] = dict(
            variance_share=shares,
            damage_ten_point_effect=slope * 10 * cfg["score_policy"]["group_weights"]["damage"],
            reversals_without_damage=sum(
                (total[i] - total[j]) * (without_damage[i] - without_damage[j]) < 0
                and abs(without_damage[i] - without_damage[j]) > 1e-10
                and abs(total[i] - total[j]) > 1e-10
                for i, j in combinations(range(len(g)), 2)
            ),
        )
    return dict(max_component_error=error, by_tier=data)


if __name__ == "__main__":
    publication = obj(root + "formal-publication.json")
    assert publication["reference"] == cfg["percentile_table"]["reference"]
    signatures = [
        json.loads(read("docs/work-notes/from-observations/expected.json", ref)) for ref in editions
    ]
    for k in ["continuous_9dp", "witnesses", "primary_order"]:
        assert len({doc[k] for doc in signatures}) == 1
    print(
        json.dumps(
            dict(
                commit=rev,
                grades=cfg["overall_bands"]["ascending"],
                reference=publication["reference"],
                weights=cfg["score_policy"]["group_weights"],
                effects=score_effects(),
                tiers=audit(),
                manuscripts=compare(),
            ),
            indent=2,
            ensure_ascii=False,
        )
    )
