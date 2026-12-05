"""Reprice 2,372 signed stages offline. Publication files are read-only."""

from __future__ import annotations
from collections import Counter
from statistics import median
from itertools import combinations
from math import fsum, ceil
from bisect import bisect_right
import csv, json, gzip
from replay import (
    HERE,
    RAW,
    VERSION,
    FLAGS,
    weights,
    CHANGES,
    qualification,
    minimum_folder,
    read,
    checksum,
    public_keys,
    banks,
    ENVIRONMENTS,
    PUBLIC,
)
from strength.policy import Policy
from strength.percentiles import approved, Reference, class_weights
# Keep the original pre-linear lookup fixed when today's display policy changes.
from tools.ranking_scale import ARCHIVED_BANDS as ORDER, ARCHIVED_CUTS as CUTS, ARCHIVE_REF
from strength.percentiles import TierReference
ARCHIVE = read(PUBLIC / "percentiles" / (ARCHIVE_REF + ".json"))
EX = (48.5,57.5,59.,60.)
OLD_REFS = {t: TierReference.read(ARCHIVE,t).official for t in range(1,5)}

def band(t, x):
    return "EX" if x>=EX[t-1] else ORDER[bisect_right(CUTS, OLD_REFS[t].percentile(x))]

MODELS = ["现行", "减半", "最多扣一分", "整体同压", "资格另列"]
SCEN = [(-1, 10)] + CHANGES
SCOPE = "同书子职"


def mapping(x, c, m):
    def compressed(g):
        return x if x <= g or g >= 65 else g + 5 * (x - g) / (5 + x - g)

    y = compressed(c)
    return min(70.0, max(0.0, (y, (x + y) / 2, max(y, x - 1), compressed(55), x)[m]))


def caseband(t, x, ref, limit):
    return "EX" if x >= limit else ORDER[bisect_right(CUTS, ref.percentile(x))]


def votes(lev, slot=0, test=""):
    return Counter(k for day in lev for k in (day[3].get(test, day[0]) if test else day[slot]))


def ranks(vals):
    out = {}
    before = None
    for i, k in enumerate(sorted(vals, key=lambda k: (-vals[k], k)), 1):
        if vals[k] != before:
            rk = i
            before = vals[k]
        out[k] = rk
    return out


def quant(seq, pct):
    return sorted(seq)[ceil(len(seq) * pct) - 1]


def pack(path, val):
    path.write_bytes(
        gzip.compress(
            json.dumps(val, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode(), mtime=0
        )
    )


def csvrows(f):
    with f.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load():
    base = minimum_folder()
    assert base.name == VERSION
    cohort = public_keys(base)
    table = PUBLIC / "repeatability" / VERSION / "两批复算.csv"
    assert (
        checksum(table.with_name("batches.json.gz")) == read(table.with_name("summary.json"))["data_sha256"]
    )
    paired = {(x["身份"], int(x["Tier"])): x for x in csvrows(table)}
    archive = read(HERE / "level-votes.json.gz")
    assert archive["edition"] == VERSION and archive["observation_sha256"] == checksum(
        RAW / "observations.json"
    )
    actual = {(k, t): levels for k, t, levels in archive["records"]}
    assert len(actual) == len(paired) == len(archive["records"]) == 2372
    out = {}
    for named, b in enumerate(banks(base)):
        dataset = b.evaluate()
        for (k, t), r in dataset.items():
            if not named and r.subject.identity_key not in cohort:
                continue
            sig = r.subject
            family = (
                ("构筑" if sig.kind == "build" else "本职" if sig.kind == "base" else SCOPE)
                if sig.shelf == "same"
                else "备选路线"
            )
            e = r.primary
            cc = b.curves[t]
            row = paired[k, t]
            lev = actual[k, t]
            assert len(lev) == r.levels and float(row["未舍入综合分"]) == e.continuous
            assert qualification(votes(lev), len(lev)) == e.cap_start
            assert abs(mapping(e.straight, e.cap_start, 0) - e.continuous) < 1e-10
            days = [0.0] * 5
            teams = [[0.0] * 5 for _ in range(2)]
            for side in range(2):
                for lay, values in b.tier_vectors[sig.id, t, ENVIRONMENTS.index(e.environment), side]:
                    for j in range(5):
                        slot, _, w = b.slots[lay][f"day.{5 * (t - 1) + j}"]
                        assert abs(w - 0.1) < 1e-10
                        days[j] += 0.5 * values[slot]
                        teams[side][j] += values[slot]
            assert abs(0.1 * sum(days) - e.contributions["days"]) < 1e-8
            matrix = [
                [
                    b.base_points[sig.id, t, ENVIRONMENTS.index(e.environment), j][b.group_pos[g]]
                    for g in ("days", "damage", "field", "control")
                ]
                for j in (0, 1)
            ]
            assert all(abs(fsum(z) - v) < 1e-8 for z, v in zip(matrix, e.party_pp))
            batches = []
            for z in "AB":
                total = fsum(
                    float(row[field])
                    for field in [
                        f"冒险日 {z} 贡献pp",
                        f"岗位 {z} 贡献pp",
                        "固定伤害贡献pp",
                        "固定受控题贡献pp",
                    ]
                )
                x = cc.project(total, e.cap_start)[0]
                assert abs(mapping(x, e.cap_start, 0) - float(row[f"{z} 批重算分"])) < 1e-8
                batches.append(x)
            xv = []
            cv = []
            for i, w in SCEN:
                shift = 0 if i < 0 else (w - 10) / 100 * (days[i] - (fsum(days) - days[i]) / 4)
                x = e.straight if i < 0 else cc.project(e.net_pp + shift, e.cap_start)[0]
                cap = qualification(votes(lev, test=f"{i}:{w}"), len(lev))
                xv.append(x)
                cv.append(cap)
            out[k, t] = dict(
                key=k,
                t=t,
                zh=sig.zh,
                cls=sig.class_name,
                family=family,
                environment=e.environment,
                days=days,
                teams=teams,
                net=e.net_pp,
                matrix=matrix,
                raw=xv,
                cap=cv,
                ab=batches,
                n=r.levels,
                level=lev,
                score=e.continuous,
                official=band(t, e.continuous),
                label=row["综合档位"],
            )
        # Independent check using the production policy evaluator with both whole-career choices.
        for ix, (i, w) in enumerate(SCEN[1:], 1):
            policy = Policy.from_dict(
                {
                    "tiers": {
                        t: {
                            "terms": {
                                f"day.{5 * (t - 1) + j}": mass / 100 for j, mass in enumerate(weights(i, w))
                            }
                        }
                        for t in range(1, 5)
                    }
                }
            )
            for (k, t), z in b.evaluate(policy).items():
                if (k, t) not in out:
                    continue
                entry = out[k, t]
                chosen = z.primary if z.primary.environment == entry["environment"] else z.alternate
                assert abs(chosen.straight - entry["raw"][ix]) < 1e-8
        for k, t in dataset:
            if (k, t) not in out:
                continue
            row = out[k, t]
            r = dataset[k, t]
            cc = b.curves[t]
            alt = r.alternate
            row["alternate"] = [alt.straight, alt.cap_start]
            row["environment_rechecks"] = []
            values = [0.0] * 5
            for side in (0, 1):
                for lay, v in b.tier_vectors[r.subject.id, t, ENVIRONMENTS.index(alt.environment), side]:
                    for j in range(5):
                        values[j] += 0.5 * v[b.slots[lay][f"day.{5 * (t - 1) + j}"][0]]
            assert abs(0.1 * fsum(values) - alt.contributions["days"]) < 1e-8
            for ix, (i, w) in enumerate(SCEN):
                diff = (w - 10) / 100 * (values[i] - (fsum(values) - values[i]) / 4)
                row["environment_rechecks"].append(cc.project(alt.net_pp + diff, alt.cap_start)[0])
    assert len(out) == 2372
    return out


def sample(t, rows, cases, mode):
    keys = list(rows)
    selected = {k: rows[k]["trials"][mode][0] for k in keys}
    first = min(keys, key=lambda k: (-selected[k], -rows[k]["net"], k))
    values = {k: rows[k]["batches"][mode] for k in keys}
    upper = max(max(v) for k, v in values.items() if k != first)
    gap = min(values[first]) - upper
    limit = ceil((max(upper, max(values[first])) + 1) * 2) / 2 if gap < 1 else ceil((upper + 1) * 2) / 2
    ref = Reference.make({k: selected[k] for k in cases}, class_weights(cases))
    return first, gap, limit, ref


def tilt(rows, scores):
    # Dominance refers only to the observed weighted group totals, not every underlying test.
    better = Counter()
    ahead = Counter()
    affected = []
    for x, y in combinations(rows.values(), 2):
        if x["raw"][0] < y["raw"][0]:
            x, y = y, x
        if x["raw"][0] <= y["raw"][0] or scores[x["key"]] >= scores[y["key"]]:
            continue
        ahead[y["key"]] += 1
        tx, ty = x["matrix"], y["matrix"]
        two = all(fsum(a) > fsum(b) + 1e-9 for a, b in zip(tx, ty))
        four = all(fsum(a) > fsum(b) + 1e-9 for a, b in zip(zip(*tx), zip(*ty)))
        eight = all(u > v + 1e-9 for a, b in zip(tx, ty) for u, v in zip(a, b))
        better["inverted"] += 1
        better["both_teams"] += two
        better["all_groups"] += four
        better["every_team_group"] += eight
        if eight:
            affected.append([y["key"], x["key"]])
    return dict(counts=better, beneficiaries=ahead, strict_pairs=affected)


def held_out(rows):
    """Pairwise ordering on the removed day; retain both team shells separately."""
    out = []
    for i in range(5):
        j = SCEN.index((i, 0))
        order = {k: [v[j] for v in r["trials"]] for k, r in rows.items()}
        evidence = {k: [r["days"][i], r["teams"][0][i], r["teams"][1][i]] for k, r in rows.items()}
        report = []
        for col in range(3):
            base = Counter()
            scored = [Counter() for _ in MODELS]
            for k, z in combinations(rows, 2):
                outcome = evidence[k][col] - evidence[z][col]
                if abs(outcome) < 1e-9:
                    base["outcome_tied"] += 1
                    continue
                diffs = [x - y for x, y in zip(order[k], order[z])]
                if any(abs(d) < 1e-9 for d in diffs):
                    base["prediction_tied"] += 1
                    continue
                base["n"] += 1
                for m in range(len(MODELS)):
                    if diffs[m] * outcome > 0:
                        scored[m]["correct"] += 1
                    if diffs[m] * diffs[-1] < 0:
                        scored[m]["versus_linear"] += 1
                        if diffs[m] * outcome > 0:
                            scored[m]["wins"] += 1
            assert sum(base.values()) == len(rows) * (len(rows) - 1) // 2
            report.append(dict(population=base, models=scored))
        out.append(report)
    return out


def main():
    data = load()
    docs = approved()[0]["official_subclasses"]
    cases = {d["identity"]: d["class"] for d in docs}
    assert len(cases) == 143
    totals = {}
    overview = []
    for (k, t), r in data.items():
        r["trials"] = [[mapping(x, c, m) for x, c in zip(r["raw"], r["cap"])] for m in range(len(MODELS))]
        r["batches"] = [[mapping(x, r["cap"][0], m) for x in r["ab"]] for m in range(len(MODELS))]
        assert abs(r["score"] - r["trials"][0][0]) < 1e-9
        r["rank"] = []
        r["custom"] = []
    for t in range(1, 5):
        rows = {k: r for (k, j), r in data.items() if t == j and r["family"] == SCOPE}
        n = len(rows)
        assert n == [524, 524, 509, 509][t - 1]
        staged = [r for (k, j), r in data.items() if j == t]
        base = {k: r["score"] for k, r in rows.items()}
        official = {k: r["official"] for k, r in rows.items()}
        raw = {k: r["raw"][0] for k, r in rows.items()}
        original_rank = ranks(base)
        summary = totals[t] = {"n": n, "models": {}, "gate_checks": {}, "cards": {}}
        for threshold, slot, relax in [
            ("现行", 0, False),
            ("覆盖至少一半", 0, True),
            ("复核差额八折", 1, False),
            ("复核差额一点二倍", 2, False),
        ]:
            eligible = Counter()
            paths = Counter()
            items = []
            for k, r in rows.items():
                tally = votes(r["level"], slot)
                c = qualification(tally, r["n"], relax)
                eligible[c] += 1
                paths.update(
                    [
                        name
                        for name, val in tally.items()
                        if val >= (ceil(r["n"] / 2) if relax else r["n"] // 2 + 1)
                    ]
                )
                if c != r["cap"][0]:
                    items.append([k, c, mapping(raw[k], c, 0)])
            summary["gate_checks"][threshold] = dict(counts=eligible, paths=paths, changed=items)
        summary["vote_changed"] = sum(any(z[3] for z in r["level"]) for r in rows.values())
        summary["cap_changed"] = sum(len(set(r["cap"])) > 1 for r in rows.values())
        for m, name in enumerate(MODELS):
            first, gap, limit, ref = sample(t, rows, cases, m)
            if m == 0:
                assert EX[t - 1] == limit
            results = [{k: r["trials"][m][i] for k, r in rows.items()} for i in range(len(SCEN))]
            standings = [ranks(z) for z in results]
            fixed = [{k: band(t, x) for k, x in d.items()} for d in results]
            matched = [{k: caseband(t, x, ref, limit) for k, x in d.items()} for d in results]
            for r in staged:
                r["custom"].append([caseband(t, x, ref, limit) for x in r["trials"][m]])
                if r["family"] == SCOPE:
                    r["rank"].append([z[r["key"]] for z in standings])
            if m == 0:
                baseline = matched[0]
            order = standings[0]
            delta = [abs(order[k] - original_rank[k]) for k in rows]
            pairs = sum(
                (base[k] - base[j]) * (results[0][k] - results[0][j]) < 0 for k, j in combinations(rows, 2)
            )
            report = summary["models"][name] = dict(
                top=first,
                order_audit=tilt(rows, results[0]),
                gap=gap,
                line=limit,
                top10_common=sum(order[k] <= 10 and original_rank[k] <= 10 for k in rows),
                mean_shift=sum(delta) / n,
                rank_change=sum(x > 0 for x in delta),
                max_shift=max(delta),
                reversals=pairs,
                fixed_band_change=sum(fixed[0][k] != official[k] for k in rows),
                fixed_ex=sum(x == "EX" for x in fixed[0].values()),
                matched_band_change=sum(matched[0][k] != baseline[k] for k in rows),
                matched_ex=[k for k, v in matched[0].items() if v == "EX"],
                ab_cross=sum(band(t, a) != band(t, b) for a, b in (r["batches"][m] for r in rows.values())),
                ab_rank_reversals=sum(
                    (a[0] - b[0]) * (a[1] - b[1]) < 0
                    for a, b in combinations((r["batches"][m] for r in rows.values()), 2)
                ),
            )
            for tag, levels in [("小幅减权", {8}), ("双向微调", {8, 12}), ("撤日", {0})]:
                group = [i for i, (_, w) in enumerate(SCEN) if w in levels]
                dif = [max(abs(standings[i][k] - order[k]) for i in group) for k in rows]
                report[tag] = dict(
                    fixed=sum(any(fixed[i][k] != fixed[0][k] for i in group) for k in rows),
                    matched=sum(any(matched[i][k] != matched[0][k] for i in group) for k in rows),
                    moved20=sum(x >= 20 for x in dif),
                    median_max_shift=median(dif),
                    p90_max_shift=quant(dif, 0.9),
                    ex_retained=[
                        k for k in rows if fixed[0][k] == "EX" and all(fixed[i][k] == "EX" for i in group)
                    ],
                    minimum_same_top10=min(
                        sum(order[k] <= 10 and standings[i][k] <= 10 for k in rows) for i in group
                    ),
                )
            for i, (idx, w) in enumerate(SCEN[1:], 1):
                diff = [abs(standings[i][k] - order[k]) for k in rows]
                card = summary["cards"].setdefault(
                    f"{idx}:{w}", {"name": FLAGS[5 * (t - 1) + idx]["name"], "models": {}}
                )
                card["models"][name] = dict(
                    fixed=sum(fixed[i][k] != fixed[0][k] for k in rows),
                    matched=sum(matched[i][k] != matched[0][k] for k in rows),
                    moved20=sum(x >= 20 for x in diff),
                    median_shift=median(diff),
                    mean_shift=sum(diff) / n,
                    top=min(standings[i], key=standings[i].get),
                )
            print(
                t,
                name,
                "first",
                first,
                "fixedEX",
                report["fixed_ex"],
                "newEX",
                limit,
                report["matched_ex"],
                "rankdiff",
                report["rank_change"],
                flush=True,
            )
        summary["leave_one_predictions"] = held_out(rows)
        linear_order = ranks(raw)
        for k, r in rows.items():
            r["main_ranks"] = original_rank[k], linear_order[k]
    for m, name in enumerate(MODELS):
        changes = Counter()
        for (k, t), r in data.items():
            if r["family"] != SCOPE:
                continue
            a = sum(
                z["n"] * (z["trials"][m][0] - mapping(z["alternate"][0], z["alternate"][1], m))
                for (key, _), z in data.items()
                if k == key
            )
            for idx in range(len(SCEN)):
                gap = a + r["n"] * (
                    (r["trials"][m][idx] - r["trials"][m][0])
                    - (
                        mapping(r["environment_rechecks"][idx], r["alternate"][1], m)
                        - mapping(r["alternate"][0], r["alternate"][1], m)
                    )
                )
                switch = gap < -1e-8 or (abs(gap) < 1e-8 and r["environment"] == "setting")
                if switch:
                    changes["default" if not idx else "drop" if SCEN[idx][1] == 0 else "adjust"] += 1
        overview.append([name, changes])
    obj = {
        "version": VERSION,
        "models": MODELS,
        "days": SCEN,
        "summary": totals,
        "whole_career_switches": overview,
    }
    (HERE / "summary.json").write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", "utf8", newline="\n"
    )
    pack(HERE / "scenarios.json.gz", list(data.values()))
    return obj, data


if __name__ == "__main__":
    from replay import require_snapshot
    require_snapshot()
    main()
