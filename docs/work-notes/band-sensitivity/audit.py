"""Offline audit of the pre-/post-linear publications. Never writes to live score inputs."""

from __future__ import annotations
from collections import Counter, defaultdict
from bisect import bisect_right
from itertools import combinations
from math import inf, nextafter, isclose
from pathlib import Path
from statistics import median, mean
import csv, io, json, subprocess, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from strength.percentiles import Reference, class_weights, read_reference
from strength.scoring import Scores
from strength.runtime import data_folder

OLD = "01bd6102af5bf74df2985d736fe2ec619906ecb4"
NEW = "dc40879df831bbb1caab7bf80d63ba5b2b59b9c1"
EDITION = "v2.41.4-strength-602518e4ec911ddb"
LEVELS = ["D", "C", "B", "B+", "A-", "A", "A+", "S-", "S", "S+", "EX"]
INTERNAL = {2, 4, 5, 7, 8}
NAMES = ["原线", "统一取整", "只调内部", "放宽到大档", "只求最少跨档"]


def raw(rev, f):
    return subprocess.check_output(["git", "-C", str(ROOT), "show", rev + ":" + f])


def doc(rev, f):
    return json.loads(raw(rev, f))


def dump(f, x):
    (HERE / f).write_text(
        json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8", newline="\n"
    )


def get(rev):
    r = doc(rev, ".codex/skills/official-dnd-ranking-review/references/ranking-scale.json")
    policy = r["overall_bands"]
    cuts = [v / policy["percentile_cut_denominator"] for v in policy["percentile_cut_numerators"]]
    assert LEVELS == policy["ascending"]
    ref = doc(rev, "data/strength/percentiles/" + r["percentile_table"]["reference"] + ".json")
    source = "data/strength/repeatability/" + EDITION + "/"
    content = list(csv.DictReader(io.StringIO(raw(rev, source + "两批复算.csv").decode("utf-8-sig"))))
    cells = {(r["身份"], int(r["Tier"])): r for r in content}
    assert len(cells) == len(content) == 2372
    assert doc(rev, "data/strength/current.json")["release"] == EDITION
    return cuts, policy["ex_from"], ref, cells, doc(rev, source + "summary.json")


cuts, oldex, archive, before, oldstats = get(OLD)
newcuts, ex, current, now, stats = get(NEW)
assert cuts == newcuts and before.keys() == now.keys()
roster = {r["identity"]: r["class"] for r in current["official_subclasses"]}
assert roster == {r["identity"]: r["class"] for r in archive["official_subclasses"]} and len(roster) == 143


def numbers(item):
    return tuple(float(item[k]) for k in ["未舍入综合分", "A 批重算分", "B 批重算分"])


def scale(table, t, col=0):
    return Reference.make({k: numbers(table[k, t])[col] for k in roster}, class_weights(roster))


def cutoff(ref, p):
    x = ref.quantile(p)
    return x if ref.percentile(x) >= p else nextafter(x, inf)


def project(ref, threshold, values):
    return tuple(101.0 if x >= threshold else ref.percentile(x) for x in values)


def grade(index, z):
    return 10 if z == 101 else bisect_right(index, z)


def crosses(index, pp):
    return grade(index, pp[1]) != grade(index, pp[2])


def edges(index, pp):
    return {i for i, h in enumerate([*index, 101]) if min(pp[1:]) < h <= max(pp[1:])}


def inversion(x, y):
    return (x[1] - y[1]) * (x[2] - y[2]) < 0


def countedges(pps, qs):
    return [sum(i in edges(qs, p) for p in pps) for i in range(10)]


def stats_for(pps, qs, flips):
    new = [grade(qs, p[0]) for p in pps]
    return dict(
        cuts=qs,
        cross=sum(crosses(qs, p) for p in pps),
        moved=sum(x != grade(cuts, p[0]) for x, p in zip(new, pps)),
        across=sum(new[i] != new[j] for i, j in flips),
        multistep=sum(abs(grade(qs, p[1]) - grade(qs, p[2])) > 1 for p in pps),
        sizes=[new.count(i) for i in range(11)],
        edge=countedges(pps, qs),
    )


def fit(pps, mode, indices=None, span=2):
    if mode == 0:
        return list(cuts)
    if mode == 1:
        return [20, 40, 50, 60, 67, 73, 80, 87, 93]
    # Independent per-edge loss. Final reports count identities only once even if an interval spans two edges.
    chosen = list(cuts)
    for j, p in enumerate(cuts):
        if mode == 2 and j not in INTERNAL:
            continue
        allowed = sorted({p} | {k / 2 for k in range(1, 200) if abs(k / 2 - p) <= span + 1e-10})
        if indices is None:
            indices = range(len(pps))

        def trial(q):
            crossing = move = 0
            for i in indices:
                score, a, b = pps[i]
                crossing += int((a < q) != (b < q))
                move += int((score < q) != (score < p))
            return crossing, move

        base = trial(p)[0]

        def loss(q):
            n, m = trial(q)
            return n + (0 if mode == 4 else m), m, abs(q - p), q

        best = min(allowed, key=loss)
        if mode == 4 or base - trial(best)[0] >= 5:
            chosen[j] = best
    assert sorted(chosen) == chosen and len(set(chosen)) == len(chosen)
    return chosen


def cv(pps, groups, mode, span=2):
    # Withhold all siblings together when tuning. The official P lookup is always frozen.
    folds = []
    for group in sorted(set(groups)):
        train = [i for i, g in enumerate(groups) if g != group]
        test = [i for i, g in enumerate(groups) if g == group]
        lines = fit(pps, mode, train, span)
        folds.append(
            dict(
                hold=group,
                n=len(test),
                base=sum(crosses(cuts, pps[i]) for i in test),
                trial=sum(crosses(lines, pps[i]) for i in test),
                cuts=lines,
            )
        )
    return folds


def reference_audit():
    oldfolder = data_folder(version=archive["release"])
    root = data_folder(version=EDITION)
    matrices = [Scores(d) for d in (oldfolder, root)]
    old, new = [b.evaluate() for b in matrices]
    rows = []
    historical_linear = []
    for t in range(1, 5):
        historical_linear.append(
            Reference.make({k: old[k, t].primary.continuous for k in roster}, class_weights(roster))
        )
        changes = defaultdict(list)
        for z in archive["official_subclasses"]:
            k = z["identity"]
            u, v = old[k, t].primary, new[k, t].primary
            assert u.environment == v.environment and isclose(
                u.straight, matrices[0].curves[t].project(u.net_pp)[0], abs_tol=1e-9
            )

            def previous(curve, x):
                s = x.straight
                c = x.cap_start
                return s if s <= c or c >= 65 else c + 5 * (s - c) / (5 + s - c)

            assert abs(previous(matrices[0].curves[t], u) - z["scores"][t - 1]) < 1e-9
            assert abs(previous(matrices[1].curves[t], v) - numbers(before[k, t])[0]) < 1e-9
            assert abs(v.straight - numbers(now[k, t])[0]) < 1e-9
            for g in u.contributions:
                changes[g].append(v.contributions[g] - u.contributions[g])
        rows.append(
            {g: dict(changed=sum(abs(x) > 1e-8 for x in xs), median=median(xs)) for g, xs in changes.items()}
        )
    return rows, historical_linear


def stress_test(data):
    # Same observed margins, extra check on 10 small weight shifts, not new dice.
    import gzip

    previous = json.loads(gzip.decompress(raw(NEW, "docs/work-notes/qualification-audit/scenarios.json.gz")))
    table = {(r["key"], r["t"]): r["trials"][4] for r in previous}
    for t in data["tiers"]:
        tier = t["t"]
        ref = read_reference(current, tier)
        dist = []
        for row in t["rows"]:
            scores = table[row["key"], tier]
            assert abs(scores[0] - row["scores"][0]) < 1e-9 and len(scores) == 16
            dist.append(project(ref, ex[tier - 1], scores))
        for result in t["stats"]:
            c = result["cuts"]
            result["stress"] = sum(
                any(grade(c, r[i]) != grade(c, r[0]) for i in range(1, 16) if i % 3) for r in dist
            )
            result["drop"] = sum(any(grade(c, r[i]) != grade(c, r[0]) for i in range(3, 16, 3)) for r in dist)
        assert t["stats"][0]["cross"] == stats["by_tier"][str(tier)]["batch_band_changes"]
        assert t["stats"][0]["across"] == stats["by_tier"][str(tier)]["across_bands"]


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    assert oldstats["data_sha256"] == stats["data_sha256"]
    for k, r in now.items():
        for col in [
            "身份",
            "类型",
            "书目",
            "采用环境",
            "实测等级数",
            "冒险日 A 贡献pp",
            "冒险日 B 贡献pp",
            "岗位 A 贡献pp",
            "岗位 B 贡献pp",
            "固定伤害贡献pp",
            "固定受控题贡献pp",
        ]:
            assert r[col] == before[k][col]
    ref_changes, archived_linear = reference_audit()
    data = dict(
        old=OLD,
        new=NEW,
        thresholds=cuts,
        ex=ex,
        plans=NAMES,
        labels=LEVELS,
        reference_changes=ref_changes,
        count_order=[
            "old on old",
            "old on refreshed compressed",
            "linear on refreshed linear",
            "linear on old frozen + old EX",
            "linear on old frozen + new EX",
            "linear on refreshed linear + old EX",
            "linear on archived linear",
            "old on refreshed compressed + new EX",
        ],
        tiers=[],
    )
    classes = {
        (r["身份"], t): r["本职"]
        for t in range(1, 5)
        for r in csv.DictReader(
            io.StringIO(raw(NEW, f"data/strength/score-tables/{EDITION}/T{t}-子职.csv").decode("utf-8-sig"))
        )
    }
    for t in range(1, 5):
        previous = read_reference(archive, t)
        rebased = scale(before, t)
        fresh = read_reference(current, t)
        assert fresh == scale(now, t)
        varying = [scale(now, t, i) for i in (1, 2)]
        z = sorted(
            [k for (k, j), r in now.items() if j == t and r["类型"] == "subclass" and r["书目"] == "same"]
        )
        assert len(z) == [524, 524, 509, 509][t - 1]
        x = [numbers(before[k, t]) for k in z]
        y = [numbers(now[k, t]) for k in z]
        groups = [classes[k, t] for k in z]

        def experiment(seq, ref, threshold):
            return [project(ref, threshold[t - 1], s) for s in seq]

        curves = [
            experiment(x, previous, oldex),
            experiment(x, rebased, oldex),
            experiment(y, fresh, ex),
            experiment(y, previous, oldex),
            experiment(y, previous, ex),
            experiment(y, fresh, oldex),
            experiment(y, archived_linear[t - 1], ex),
            experiment(x, rebased, ex),
        ]
        pp0, bridge, pp = curves[:3]
        changed = [{i for i, p in enumerate(ps) if crosses(cuts, p)} for ps in curves]
        oldset, inter, newset = changed[:3]
        flips = [(i, j) for i, j in combinations(range(len(z)), 2) if inversion(y[i], y[j])]
        assert len(flips) == stats["by_tier"][str(t)]["all_reversals"]
        assert len(oldset) == oldstats["by_tier"][str(t)]["batch_band_changes"]
        assert len(newset) == stats["by_tier"][str(t)]["batch_band_changes"]
        for ps, table in [(pp0, before), (pp, now)]:
            for k, v in zip(z, ps):
                assert all(
                    LEVELS[grade(cuts, v[i])] == table[k, t][f"{letter} 批档位"]
                    for i, letter in [(1, "A"), (2, "B")]
                )
                assert LEVELS[grade(cuts, v[0])] == table[k, t]["综合档位"].split("（")[0]
        fits = []
        for mode in range(len(NAMES)):
            lines = fit(pp, mode)
            item = stats_for(pp, lines, flips)
            folds = cv(pp, groups, mode)
            item.update(
                folds=folds, held=sum(f["trial"] for f in folds), breaks=[cutoff(fresh, q) for q in lines]
            )
            fits.append(item)
        robust = []
        for radius in (1, 1.5, 2, 2.5):
            for mode in (2, 3, 4):
                proposal = fit(pp, mode, span=radius)
                result = stats_for(pp, proposal, flips)
                result.update(
                    radius=radius, mode=mode, held=sum(f["trial"] for f in cv(pp, groups, mode, radius))
                )
                robust.append(result)
        pivot = [cutoff(fresh, q) for q in cuts]
        day_field = [
            (
                float(now[k, t]["冒险日 B 贡献pp"]) - float(now[k, t]["冒险日 A 贡献pp"]),
                float(now[k, t]["岗位 B 贡献pp"]) - float(now[k, t]["岗位 A 贡献pp"]),
            )
            for k in z
        ]
        rel = set()
        center = set()
        shift = varying[1].mean - varying[0].mean
        for i, (s, a, b) in enumerate(y):
            if grade(cuts, project(varying[0], ex[t - 1], [a])[0]) != grade(
                cuts, project(varying[1], ex[t - 1], [b])[0]
            ):
                rel.add(i)
            if crosses(cuts, project(fresh, ex[t - 1], [s, a + shift / 2, b - shift / 2])):
                center.add(i)
        edges_info = []
        for j, h in enumerate(cuts):
            hit = [i for i, p in enumerate(pp) if j in edges(cuts, p)]
            edges_info.append(
                dict(
                    boundary=LEVELS[j] + "/" + LEVELS[j + 1],
                    old_score=cutoff(previous, h),
                    new_score=pivot[j],
                    old=sum(j in edges(cuts, p) for p in pp0),
                    count=len(hit),
                    plus=sum(y[i][2] > y[i][1] for i in hit),
                    classes=Counter(groups[i] for i in hit),
                    profiles=len(set(y[i][1:] for i in hit)),
                )
            )
        subset = [
            dict(
                key=k,
                zh=now[k, t]["中文名"],
                parent=groups[i],
                scores=y[i],
                pcts=pp[i],
                old_cross=i in oldset,
                new_cross=i in newset,
                relative_cross=i in rel,
            )
            for i, k in enumerate(z)
        ]
        details = dict(
            t=t,
            n=len(z),
            counts=list(map(len, changed)),
            common=len(oldset & newset),
            added=len(newset - oldset),
            left=len(oldset - newset),
            bridge_only=len(inter - newset),
            now_only=len(newset - inter),
            profile_counts=[len({seq[i][1:] for i in hit}) for seq, hit in [(x, oldset), (y, newset)]],
            sources=len(set(groups)),
            raw_changed=sum(a != b for a, b in zip(x, y)),
            B_above=sum(r[2] > r[1] for r in y),
            cross_B_above=sum(y[i][2] > y[i][1] for i in newset),
            drift=shift,
            mean_day_field=list(map(mean, zip(*day_field))),
            centered=len(center),
            relative=len(rel),
            rel_only=len(rel - newset),
            fixed_only=len(newset - rel),
            both=len(rel & newset),
            edges=edges_info,
            flips=len(flips),
            stats=fits,
            robustness=robust,
            rows=subset,
        )
        data["tiers"].append(details)
        print(t, details["counts"], "raw & held", [(v["cross"], v["held"]) for v in fits], flush=True)
    stress_test(data)
    dump("audit.json", data)


if __name__ == "__main__":
    main()
