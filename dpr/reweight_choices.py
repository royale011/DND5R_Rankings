"""Reweight measured character builds without generating routes or rolling dice."""
import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile

from dpr.audit_publication import LANE_BY_NAME, SCORE, equal, number, require, rows, same_keys, unique, within
from dpr.resource_matrix.model import CN, LANES, OUT, TIER_LEVELS
from dpr.resource_matrix.rank_bands import grade

OUTPUT_COLUMNS = ("身份", "Tier", "分项", "原未舍入%", "重加权未舍入%", "变化pp", "原普通档", "重加权普通档")


def revised_shares(path, identities):
    shares = defaultdict(dict)
    if path is None:
        return shares
    for row in rows(path, ("身份", "等级", "固定配置", "采用权重")):
        who = row["身份"]
        if identities and who not in identities:
            continue
        key = who, int(row["等级"])
        value = number(row, "采用权重")
        require(0 <= value <= 1, key, "采用权重须在 0 到 1 之间")
        unique(shares[key], row["固定配置"], value, key)
    require(bool(shares), path.name, "所选角色没有待重加权的配置")
    for key, options in shares.items():
        equal(math.fsum(options.values()), 1.0, (key, "同级采用份额之和"))
    return shares


def reweight(folder, replacements=None, identities=()):
    """Return audited stage comparisons; a replacement covers one whole character level."""
    identities = set(identities)
    shares = revised_shares(replacements, identities)
    original = defaultdict(dict)
    values = defaultdict(dict)
    for row in rows(folder / "profiles.csv.gz", ("身份", "等级", "分项", "配置", "中央权重", "条件未舍入%")):
        who = row["身份"]
        if identities and who not in identities:
            continue
        level = int(row["等级"])
        key = who, level
        require(1 <= level <= TIER_LEVELS[-1][1], key, "角色等级越界")
        option = row["配置"]
        lane = LANE_BY_NAME[row["分项"]]
        weight = number(row, "中央权重")
        require(0 <= weight <= 1, (key, option), "原采用权重越界")
        equal(original[key].setdefault(option, weight), weight, (key, option, "六项须使用同一份额"))
        value = number(row, "条件未舍入%")
        within(value, 0, 100 / 3 if lane.endswith("sustained") else 100, (key, option, lane))
        unique(values[who, level, lane], option, value, (key, lane))

    available = {who for who, _ in original}
    same_keys(available, identities or available, "角色覆盖")
    require(bool(available), folder.name, "缺少已测角色")
    require(shares.keys() <= original.keys(), folder.name, "部分待重加权的角色等级缺少实测")
    levels = {}
    for (who, level), options in original.items():
        key = who, level
        current = shares.get(key, options)
        # An explicit zero keeps a measured alternative available for later cohorts.
        same_keys(current, options, (key, "采用率须列全同级实测配置，新增配置需局部补测"))
        equal(math.fsum(options.values()), 1.0, (key, "原采用份额之和"))
        for lane in LANES:
            scores = values[who, level, lane]
            same_keys(scores, options, (key, lane, "缺少同构筑的对应分项"))
            levels[who, level, lane] = tuple(math.fsum(w * scores[o] for o, w in weights.items())
                                             for weights in (options, current))

    stage_rows = []
    covered = set()
    for row in rows(folder / "tiers.csv", ("身份", "Tier", "分项", SCORE)):
        who = row["身份"]
        if who not in available:
            continue
        phase = int(row["Tier"])
        require(1 <= phase <= len(TIER_LEVELS), who, "Tier 越界")
        lane = LANE_BY_NAME[row["分项"]]
        key = who, phase, lane
        require(key not in covered, key, "阶段分项重复")
        covered.add(key)
        lo, hi = TIER_LEVELS[phase-1]
        pairs = [levels[who, lv, lane] for lv in range(lo, hi+1)]
        before, after = map(fmean, zip(*pairs))
        equal(before, number(row, SCORE), (key, "须先复原已发布的中央百分比"))
        stage_rows.append((who, phase, CN[lane], before, after, after-before,
                           grade(lane, before, phase), grade(lane, after, phase)))
    require(len(covered) == len(available)*len(TIER_LEVELS)*len(LANES), folder.name, "阶段覆盖不全")
    return stage_rows


def write_comparison(path, results):
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as f:
            require(next(csv.reader(f), None) == list(OUTPUT_COLUMNS), path.name, "目标已有其他数据")
    path.parent.mkdir(parents=True, exist_ok=True)
    output = NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8-sig", newline="", delete=False)
    pending = Path(output.name)
    try:
        with output as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(OUTPUT_COLUMNS)
            writer.writerows(results)
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="复用已测固定配置并按角色等级重加权")
    parser.add_argument("--official", type=Path, default=OUT / "official")
    parser.add_argument("--adoption", type=Path, help="沿用 adoption.csv 列名，仅列需要改动的完整身份与等级组")
    parser.add_argument("--identity", action="append", default=[], help="完整身份键，可重复")
    parser.add_argument("--out", type=Path, help="另存阶段比较。省略时只核对并打印统计")
    args = parser.parse_args()
    results = reweight(args.official, args.adoption, args.identity)
    if args.out:
        write_comparison(args.out, results)
    changed = sum(abs(row[5]) > 1e-9 for row in results)
    letters = sum(row[6] != row[7] for row in results)
    print(f"复原并比较 {len(results):,} 个阶段分项，其中 {changed:,} 个百分比变化，{letters:,} 个普通档变化。")


if __name__ == "__main__":
    main()
