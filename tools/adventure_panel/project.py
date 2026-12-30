"""Matched day deltas and historical cut sensitivities. Never change ranks or assign new bands."""

import csv
import io
import json
import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import combinations
from pathlib import Path

import paired as pa
from locked import DAYS, REF, SUBJECTS
from released import RELEASE, VERSION, field

from strength.adventure.chain_catalog import require
from strength.adventure.margin_review import LABELS, classify
from strength.adventure.validation import encode
from strength.bands import REFERENCE_ID, band
from strength.contracts import TEAMS, Term, tier
from strength.scoring import Replayed, Scores
from strength.storage import ROOT, checksum

NAMES = (
    "战地匠师",
    "狂战士道途",
    "逸闻学院",
    "生命领域",
    "月亮结社",
    "勇士",
    "战斗大师",
    "命流武者",
    "古贤之誓",
    "驯兽师",
    "魂刃",
    "盗贼",
    "时械术法",
    "天界宗主",
    "预言师",
    "防护师",
)
HISTORY = ROOT / "docs/work-notes/scope-20261228/history.csv"
PRIOR = "933f2a43924c2df21c897f5881165c6c7e031067f70187e74423c4d7b0b71727"


def avg(data):
    items = list(data)
    require(items, "no matched observations")
    return sum(items, F()) / len(items)


def csv_bytes(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def dec(rate):
    return f"{float(rate):.6f}"


def direction(own, ref):
    return classify((own, own), (ref, ref))


def condition(actors, table, weights):
    @cache
    def absolute(key, lv, d, t, s):
        return tuple(v * 100 for v in pa.sums(table[key, lv, d, t, s], weights[key]))

    return {
        (key, lv, d, t, s): (absolute(key, lv, d, t, s), absolute(REF, lv, d, t, s))
        for key in actors
        for lv in range(1, 21)
        for d, t, s in pa.coordinate(lv)
    }


def deltas(key, lv, d, t, values):
    sides = [values[key, lv, d, t, s] for s in pa.SEEDS]
    own, ref = [[avg(side[i][j] for side in sides) for j in range(3)] for i in range(2)]
    a, b = own[2] - own[0], ref[2] - ref[0]
    tests = [(x[-1] - x[0], y[-1] - y[0]) for x, y in sides]
    dx = [x - y for x, y in tests]
    c = own[1] - own[0] - ref[1] + ref[0]
    return {
        "own": own,
        "ref": ref,
        "da": a,
        "db": b,
        "change": a - b,
        "rules": c,
        "helpers": a - b - c,
        "direction": direction(a, b),
        "batch": dx,
        "twice": all(direction(*v) == direction(a, b) for v in tests),
        "cross": (own[0] - ref[0]) * (own[2] - ref[2]) < 0,
    }


def detail(actors, values):
    rows = []
    counts = Counter()
    for key, n in actors.items():
        for lv in range(1, 21):
            for di, team, seed in pa.coordinate(lv):
                if seed != pa.SEEDS[0]:
                    continue
                r = deltas(key, lv, di, team, values)
                x, y = r["own"], r["ref"]
                counts[r["direction"]] += 1
                rows.append(
                    {
                        "身份": key,
                        "子职": n,
                        "等级": lv,
                        "日程": DAYS[di],
                        "队友": team,
                        "旧参评队": dec(x[0]),
                        "旧替补": dec(y[0]),
                        "新参评队": dec(x[2]),
                        "新替补": dec(y[2]),
                        "参评队变化": dec(r["da"]),
                        "替补变化": dec(r["db"]),
                        "旧净增": dec(x[0] - y[0]),
                        "新净增": dec(x[2] - y[2]),
                        "仅修执行器": dec(r["rules"]),
                        "再改队友": dec(r["helpers"]),
                        "净增变化": dec(r["change"]),
                        "甲变化": dec(r["batch"][0]),
                        "乙变化": dec(r["batch"][1]),
                        "方向": r["direction"],
                        "两批分类相同": r["twice"],
                        "净增变号": r["cross"],
                        "rankEligible": False,
                    }
                )
    return rows, counts


def update_history(counts, n):
    require(checksum(HISTORY) == PRIOR, "review intervening comparisons")
    with HISTORY.open(encoding="utf-8-sig") as f:
        prior = list(csv.DictReader(f))
    require(
        all(sum(int(v[k]) for k in LABELS) == int(v["n"]) for v in prior)
        and sum(counts.values()) == n,
        "coverage",
    )
    return prior + [
        dict(
            scope="20261229/legacy-calendar/both-batches/by-seat-level-day-team",
            n=n,
            **{k: counts[k] for k in LABELS},
        )
    ]


def range_data(actors, values):
    vector = {}
    for (key, lv, d, t, s), (x, y) in values.items():
        require(key in actors, "unregistered participant")
        for j in range(3):
            vector[key, lv, d, t, s, j] = x[j] - y[j]
    return vector


def stage_rows(actors, vector, base, curves):
    out = []
    for key, n in actors.items():
        for k in range(1, 5):
            levels = [lv for lv in range(1, 21) if tier(lv) == k]

            def margin(j, seeds=pa.SEEDS, levels=levels, key=key, k=k):
                return avg(
                    vector[key, l, d, t, s, j]
                    for l in levels
                    for d in range(5 * k - 5, 5 * k)
                    for t in TEAMS
                    for s in seeds
                )

            m = [margin(i) for i in range(3)]
            old = base[key, k]
            diff = [margin(2, [s]) - margin(0, [s]) for s in pa.SEEDS]
            curve = curves[k]

            def assess(change, curve=curve, old=old):
                return curve.project(old + float(change) / 2)[1]

            value = assess(0)
            new = assess(m[2] - m[0])
            boundary = band(k, value)
            same = [band(k, assess(change)) == band(k, new) for change in diff]
            out.append(
                {
                    "身份": key,
                    "子职": n,
                    "阶段": k,
                    "旧冒险日净增": dec(m[0]),
                    "修执行器后": dec(m[1]),
                    "再改队友后": dec(m[2]),
                    "净增变化": dec(m[2] - m[0]),
                    "甲变化": dec(diff[0]),
                    "乙变化": dec(diff[1]),
                    "旧分": dec(value),
                    "旧档": boundary,
                    "冻结其他项的分数": dec(new),
                    "变化": dec(new - value),
                    "固定界线对照": band(k, new),
                    "跨线": boundary != band(k, new),
                    "甲乙均支持该落点": all(same),
                    "rankEligible": False,
                }
            )
    return out


def official_bank(path, vector):
    doc = path.parents[1] / "releases" / RELEASE / "release.json"
    require(checksum(doc) == VERSION, "wrong calibration")
    files = json.loads(doc.read_bytes())["files"]
    for name in ("baseline.sqlite3", "score-basis.sqlite3"):
        require(checksum(path / name) == files[name]["sha256"], "unverified score data")
    scores = Scores(path, include_keys={*SUBJECTS, "Cleric"})
    original = scores.evaluate()
    rep = Replayed()
    for key in scores.by_key:
        for lv in range(1, 21):
            for t in TEAMS:
                slot = (key, lv, "standard", t)
                revised = []
                for term in scores.level_terms(*slot):
                    if term.group != "days":
                        continue
                    di = int(term.term_id.split(".")[1])
                    vals = [
                        avg(vector[key, lv, di, t, s, j] for s in pa.SEEDS)
                        for j in range(3)
                    ]
                    require(
                        abs(float(vals[0]) - term.raw_seat_pp) < 2e-8
                        and term.default_weight == 0.1,
                        ("old day not restored", slot, di, term.raw_seat_pp, vals[0]),
                    )
                    revised.append(
                        Term(term.term_id, "days", float(vals[2]), term.default_weight)
                    )
                require(len(revised) == 5, "missing day")
                for env in ("standard", "setting"):
                    require(
                        [
                            r
                            for r in scores.level_terms(key, lv, env, t)
                            if r.group == "days"
                        ]
                        == [r for r in scores.level_terms(*slot) if r.group == "days"],
                        "unexpected alternate days",
                    )
                    rep.terms[key, lv, env, t, "days"] = tuple(revised)
    updated = scores.evaluate(replayed=rep)

    def standard(item):
        return next(
            row
            for row in (item.primary, item.alternate)
            if row.environment == "standard"
        )

    lookup = {k: standard(v).net_pp for k, v in original.items()}
    return (
        lookup,
        scores.curves,
        {k: standard(v).continuous for k, v in updated.items()},
    )


def points(basis, curves, vector, people, t):
    out = {}
    for key in people:
        change = []
        for seed in pa.SEEDS:
            difference = avg(
                vector[key, lv, d, tm, seed, 2] - vector[key, lv, d, tm, seed, 0]
                for lv in range(1, 21)
                if tier(lv) == t
                for d in range(t * 5 - 5, t * 5)
                for tm in TEAMS
            )
            change.append(difference)
        out[key] = tuple(
            curves[t].project(basis[key, t] + float(z) / 2)[1]
            for z in (0, avg(change), *change)
        )
    return out


def orders(outputs, t):
    rows = []
    for k, h in combinations(outputs, 2):
        diffs = [a - b for a, b in zip(outputs[k], outputs[h], strict=True)]

        def sign(v):
            return 0 if abs(v) < 1e-9 else 1 if v > 0 else -1

        old, new, a, b = map(sign, diffs)
        mode = "翻转" if old * new < 0 else "未分先后" if not old or not new else "同向"
        rows.append(
            {
                "阶段": t,
                "甲方": k,
                "乙方": h,
                "原分差": dec(diffs[0]),
                "对照分差": dec(diffs[1]),
                "批次甲": dec(diffs[2]),
                "批次乙": dec(diffs[3]),
                "方向": mode,
                "两批同向翻转": mode == "翻转" and a == b == new,
                "rankEligible": False,
            }
        )
    return rows


def view(root, where, account):
    entries, cells, weights = pa.checked(root, where, field(account))
    proof = {k: {a: str(w) for a, w in share.items()} for k, share in weights.items()}
    actors = dict(zip(SUBJECTS, NAMES, strict=True))
    raw = condition([*actors, "Cleric"], cells, weights)
    subset = {k: v for k, v in raw.items() if k[0] in actors}
    rows, counts = detail(actors, subset)
    vector = range_data([*actors, "Cleric"], raw)
    base, curves, projected = official_bank(account, vector)
    stages = stage_rows(actors, vector, base, curves)
    require(
        all(
            abs(float(r["冻结其他项的分数"]) - projected[r["身份"], r["阶段"]])
            < 0.00000051
            for r in stages
        ),
        "nonlinear scale or different projection",
    )
    return {
        "rows": rows,
        "counts": counts,
        "stages": stages,
        "entries": entries,
        "shares": proof,
        "base": base,
        "curves": curves,
        "raw": raw,
        "vector": vector,
    }


def save(path, result):
    path.mkdir(exist_ok=True)
    samples = [
        line
        for t in range(1, 5)
        for line in orders(
            points(result["base"], result["curves"], result["vector"], SUBJECTS, t), t
        )
    ]
    (path / "orders.csv").write_bytes(csv_bytes(samples))
    (path / "calendar.csv.xz").write_bytes(
        lzma.compress(csv_bytes(result["rows"]), preset=6)
    )
    (path / "stages.csv").write_bytes(csv_bytes(result["stages"]))
    (path / "history.csv").write_bytes(
        csv_bytes(update_history(result["counts"], len(result["rows"])))
    )
    record = {
        "version": 1,
        "old": RELEASE,
        "sha256": VERSION,
        "rankingEligible": False,
        "signals": list(pa.KINDS),
        "n": pa.N,
        "grid": pa.GRID,
        "threshold": REFERENCE_ID,
        "order": ["rules", "helpers", "both"],
        "changes": ["higher", "lower", "detailChanged"],
        "entries": result["entries"],
        "shares": result["shares"],
    }
    (path / "results.json.xz").write_bytes(lzma.compress(encode(record), preset=4))
    print(result["counts"], sum(r["跨线"] for r in result["stages"]), "complete")


if __name__ == "__main__":
    save(Path(sys.argv[4]), view(*map(Path, sys.argv[1:4])))
