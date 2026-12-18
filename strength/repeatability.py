"""Repeatability of the two paired adventure-day and field batches under the published policy."""

from __future__ import annotations

import argparse, gzip, json, math
from contextlib import nullcontext
from functools import lru_cache
from .contracts import ENVIRONMENTS, LEVELS, TEAMS
from .function.core import FIXED, REF, sampled_seat_batches
from .function.store import FunctionStore
from .function.named_results import ManuscriptReader
from .scoring import Scores
from .scope import public_keys
from .storage import PUBLIC, atomic_bytes, checksum, write_json


def banks(folder):
    return Scores(folder), Scores(folder, "build-score-basis.sqlite3", baseline_name="build-roster.sqlite3")


def targets(folder):
    public = public_keys(folder)
    for named, bank in enumerate(banks(folder)):
        results = bank.evaluate()
        for key, s in sorted(bank.by_key.items()):
            if not named and s.identity_key not in public:
                continue
            for t in range(1, 5):
                if (key, t) in results:
                    yield bool(named), bank, results[key, t]


def batch_reader(store):
    @lru_cache(512)
    def pairs(co, k, lv, env, mode, side):
        days, fields, _ = store._data(co, k, lv, env, mode)
        _, base, _ = store._data(co, REF, lv, env, mode)
        _, bard, _ = store._data(co, FIXED, lv, env, mode)
        if not bard:
            _, bard, _ = store._data(co, "Bard", lv, env, mode)
        data = {
            f"day.{di}": tuple(days[di, side, i]["margin"] for i in (0, 1))
            for di, s, r in days
            if s == side and not r
        }
        for coord, row in fields.items():
            j, b, h = coord
            if h:
                continue
            x, y, z = [(v["a"], v["b"]) for v in (row, base[coord], bard[coord])]
            data[f"field.{j}.{b}"] = sampled_seat_batches(x, y, z, side)
        return data

    def read(key, lv, env, side, mode):
        items = store.score_terms(key, lv, env, TEAMS[side], rules="current" if mode == 2 else None)
        result = [[0.0, 0.0], [0.0, 0.0]]
        for item in items:
            if item["group"] not in ("days", "field"):
                continue
            task = item["term_id"].split(".t")[0]
            values = [0.0, 0.0]
            for origin in item["evidence"]:
                pair = pairs(origin["cohort"], origin["actor"], lv, origin["environment"], mode, side)[task]
                for i in range(2):
                    values[i] += origin["coefficient"] * pair[i]
            if abs(sum(values) / 2 - item["raw_seat_pp"]) > 1e-8:
                raise ValueError(("Unmatched published task", key, lv, env, side, task))
            subtotal = result[int(item["group"] == "field")]
            for i in range(2):
                subtotal[i] += values[i] * item["default_weight"]
        return result

    return read


def path(folder):
    return PUBLIC / "repeatability" / folder.name


def extract(folder):
    """Keep the published whole-career environment and qualifications fixed."""
    release = json.loads((folder / "release.json").read_bytes())
    required = [
        "function.sqlite3",
        "function-current.sqlite3",
        "function-builds.sqlite3",
        *(f"function-l{lv:02}.sqlite3" for lv in range(1, 21)),
    ]
    for file in required:
        if not (folder / file).is_file() or checksum(folder / file) != release["files"][file]["sha256"]:
            raise ValueError(("Full signed functional inputs needed for extraction", file))
    rows = []
    with FunctionStore(folder) as f:
        ordinary = batch_reader(f)
        for named, bank, r in targets(folder):
            s = r.subject
            variant = "default" if s.shelf == "same" else s.shelf
            source = ManuscriptReader(folder, s.identity_key, variant) if named else nullcontext(f)
            with source as st:
                read = batch_reader(st) if named else ordinary
                k = st.alias if named else s.key
                start = LEVELS[r.tier - 1][0]
                values = [
                    [read(k, lv, r.primary.environment, j, 0 if named else 2) for j in (0, 1)]
                    for lv in range(start, start + r.levels)
                ]
                rows.append([s.key, r.tier, r.primary.environment, values])
            if not len(rows) % 400:
                print("paired stages", len(rows), flush=True)
    file = path(folder) / "batches.json.gz"
    body = dict(
        edition=folder.name,
        manifest=checksum(folder / "release.json"),
        axes=["level", "team: mixed,bard", "group: days,field", "batch: A,B"],
        rows=rows,
    )
    atomic_bytes(
        file,
        gzip.compress(
            json.dumps(body, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(), mtime=0
        ),
    )
    return file


def estimate(folder, *, archive=False):
    file = path(folder) / "batches.json.gz"
    inputs = json.loads(gzip.decompress(file.read_bytes()))
    if inputs["edition"] != folder.name or inputs["manifest"] != checksum(folder / "release.json"):
        raise ValueError("Repeat measurements refer to another release")
    from .build_scope import admitted
    selected = None if archive else {c.key for c in admitted().values()}
    for (named, bank, r), (key, t, env, arr) in zip(targets(folder), inputs["rows"], strict=True):
        end = r.primary
        if (key, t, env, len(arr)) != (r.subject.key, r.tier, end.environment, r.levels):
            raise ValueError(key)
        for j in range(len(TEAMS)):
            expected = bank.base_points[r.subject.id, t, ENVIRONMENTS.index(env), j]
            for g, label in enumerate(("days", "field")):
                values = [row[j][g][i] for row in arr for i in (0, 1)]
                if (
                    not all(map(math.isfinite, values))
                    or abs(math.fsum(values) / len(values) - expected[bank.group_pos[label]]) > 1e-8
                ):
                    raise ValueError(("Unmatched team", key, t, env, TEAMS[j], label))
        sums = [
            [math.fsum(row[j][g][i] for row in arr for j in (0, 1)) / (2 * r.levels) for i in (0, 1)]
            for g in (0, 1)
        ]
        for label, x in zip(("days", "field"), sums, strict=True):
            if abs(sum(x) / 2 - end.contributions[label]) > 1e-8:
                raise ValueError((key, t, label, x, end.contributions))
        fixed = end.contributions["damage"] + end.contributions["control"]
        scores = [bank.curves[t].project(fixed + sums[0][i] + sums[1][i])[1] for i in (0, 1)]
        if min(scores) > end.continuous + 1e-8 or max(scores) < end.continuous - 1e-8:
            raise ValueError(key)
        # Consume and check the original paired stream, including archived concepts.
        if not named or archive or key in selected:
            yield r, scores, sums


def display_range(scores):
    return f"{min(scores):.3f}–{max(scores):.3f}"


@lru_cache(maxsize=2)
def pairs(folder):
    if not (path(folder) / "batches.json.gz").is_file():
        return {}
    # The CLI may initially hydrate only one of the two score banks.
    required=("score-basis.sqlite3","baseline.sqlite3","public-scope.csv","build-score-basis.sqlite3","build-roster.sqlite3")
    if folder.parent.resolve()==(PUBLIC/"local").resolve() and any(not (folder/n).exists() for n in required):
        from .release import hydrate
        hydrate(PUBLIC,required,version=folder.name)
    return {(r.subject.key,r.tier):tuple(pair) for r,pair,_ in estimate(folder)}


@lru_cache(maxsize=2)
def paired_references(folder):
    from .batch_review import references
    return references(pairs(folder))


@lru_cache(maxsize=2)
def reviews(folder):
    from .batch_review import assess
    raw=pairs(folder)
    return assess(raw,paired_references(folder)) if raw else {}


def ranges(folder):
    """Only show paired evidence belonging to this exact default edition."""
    if not (path(folder) / "batches.json.gz").exists():
        return {}
    return {key:display_range(pair) for key,pair in pairs(folder).items()}


def publish(folder, *, check=False):
    from .score_tables import csv_bytes
    from .bands import band, label, calibration, POLICY
    from .batch_review import VERSION,counts,columns,EXTRA_FIELDS
    from .independent import votes_by_stage, witness
    evidence={x:votes_by_stage(b) for x,b in enumerate(banks(folder))}
    from itertools import combinations
    from .percentiles import displayed_position

    file = path(folder) / "batches.json.gz"
    if not file.is_file():
        if check:
            raise FileNotFoundError(file)
        return None
    reviewed=reviews(folder)
    rows = []
    by_tier = {t: [] for t in range(1, 5)}
    for r, pair, parts in estimate(folder):
        s = r.subject
        e = r.primary
        rows.append(
            [
                s.key,
                s.zh,
                s.kind,
                s.shelf,
                r.tier,
                e.environment,
                r.levels,
                f"{e.displayed_score:.3f}",
                displayed_position(r.tier, e.continuous),
                repr(e.continuous),
                *map(repr, pair),
                display_range(pair),
                repr(abs(pair[0] - pair[1])),
                *map(repr, parts[0]),
                *map(repr, parts[1]),
                repr(e.contributions["damage"]),
                repr(e.contributions["control"]),
                witness(evidence[int(s.kind=="build")][s.id,r.tier,e.environment],r.levels),
                label(r.tier,e.continuous,reviewed[s.key,r.tier]),*(band(r.tier,x) for x in pair),
                *columns(reviewed[s.key,r.tier]),
            ]
        )
        if s.shelf == "same" and s.kind == "subclass":
            by_tier[r.tier].append((r, pair))
    from statistics import median

    stats = {}
    for t, group in by_tier.items():
        order = sorted(
            group, key=lambda v: (-v[0].primary.continuous, -v[0].primary.net_pp, v[0].subject.key)
        )
        gaps = sorted(abs(a - b) for _, (a, b) in order)
        neighbors = [(x[1], y[1]) for x, y in zip(order, order[1:])]
        indices=[band(t,r.primary.continuous) for r,_ in order]
        inverted=[(i,j) for i,j in combinations(range(len(order)),2)
                  if (order[i][1][0]-order[j][1][0])*(order[i][1][1]-order[j][1][1])<0]
        stats[str(t)] = dict(
            calibration_ex=calibration(order),
            all_reversals=len(inverted),
            across_bands=sum(indices[i]!=indices[j] for i,j in inverted),
            review_categories=counts(reviewed[r.subject.key,t] for r,_ in order),
            relative_band_changes=sum(len(set(reviewed[r.subject.key,t].relative))==2 for r,_ in order),
            batch_band_changes=sum(band(t,a)!=band(t,b) for _,(a,b) in order),
            subclasses=len(order),
            adjacent=len(neighbors),
            median_spread=median(gaps),
            p90_spread=gaps[math.ceil(len(gaps) * 0.90) - 1],
            maximum_spread=max(gaps),
            reversed_pairs=sum((x[0] - y[0]) * (x[1] - y[1]) < 0 for x, y in neighbors),
            intersecting_ranges=sum(min(x) <= max(y) and min(y) <= max(x) for x, y in neighbors),
        )
    detail = csv_bytes(
        [
            "身份",
            "中文名",
            "类型",
            "书目",
            "Tier",
            "采用环境",
            "实测等级数",
            "综合分",
            "官方同阶 P",
            "未舍入综合分",
            "A 批重算分",
            "B 批重算分",
            "两批复算范围",
            "两批绝对差",
            "冒险日 A 贡献pp",
            "冒险日 B 贡献pp",
            "岗位 A 贡献pp",
            "岗位 B 贡献pp",
            "固定伤害贡献pp",
            "固定受控题贡献pp",
            "不可替代性证据",
            "综合档位","A 批档位","B 批档位",*EXTRA_FIELDS,
        ],
        rows,
    )
    target = file.with_name("两批复算.csv")
    note = file.with_name("summary.json")
    report = dict(
        edition=folder.name,
        stages=len(rows),
        batch_review=VERSION,
        band_policy=POLICY["version"],
        review_categories=counts(reviewed.values()),
        frozen_ex=POLICY["ex_from"],
        data_sha256=checksum(file),
        by_tier=stats,
        scope="Two held-out day and field batches with fixed control, damage, primary environment; witnesses reported separately. Not a confidence interval.",
    )
    if check:
        if target.read_bytes() != detail or json.loads(note.read_bytes()) != report:
            raise ValueError("Stale paired results")
    else:
        atomic_bytes(target, detail)
        write_json(note, report)
    return report


def main():
    from .formal_measures import minimum_folder

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    folder = minimum_folder()
    if args.extract:
        extract(folder)
    print(publish(folder, check=args.check), flush=True)


if __name__ == "__main__":
    main()
