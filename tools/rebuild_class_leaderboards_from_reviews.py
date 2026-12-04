from pathlib import Path

from ranking_scale import (
    OverallReview,
    TIER_LABELS,
    display_overall_rank,
    overall_rank_sort_key,
    parse_overall_review,
    require_single_overall_version,
)

ROOT = Path(__file__).resolve().parents[1]
RANKINGS = ROOT / "Rankings"

TIER_SHORT = ["T1", "T2", "T3", "T4"]
SUMMARY_FILE = "README.md"
LEADERBOARD_HEADINGS = (
    "## 分阶段子职排行榜",
    "## UA/合作方/第三方子职分阶段排行榜",
)


def write_utf8_lf(path: Path, text: str) -> None:
    path.write_bytes((text.rstrip() + "\n").encode("utf-8"))
NON_FIRST_PARTY_BASE_CLASSES = {
    "Apothecary",
    "Captain",
    "Champion",
    "Messenger",
    "Monster Hunter",
    "Scholar",
    "Tamer",
    "Treasure Hunter",
    "Warden",
    "灵能使",
    "秘术师",
    "血猎手",
    "邪狱使",
    "铳士",
    "拳斗士",
}


def leaderboard_block_start(text: str) -> int:
    """Return the first generated leaderboard heading, regardless of old ordering."""

    starts = [text.find(heading) for heading in LEADERBOARD_HEADINGS]
    present = [start for start in starts if start >= 0]
    return min(present) if present else -1


def display_name_for_path(class_dir: Path, path: Path) -> str:
    if class_dir.name == "法师" and path.parent.name == "神圣奇术":
        return f"神圣奇术（5E UA） - {path.stem}"
    return path.stem


def is_non_first_party(stem: str) -> bool:
    if "（" not in stem or "）" not in stem:
        return False
    # Source markers are mandatory for UA / partner / third-party files in this project.
    # First-party official / official legacy files are intentionally unmarked.
    return True


def render_leaderboard(title: str, entries: dict[str, OverallReview]) -> str:
    version = require_single_overall_version(
        (review.version for review in entries.values()), title
    )
    if version is None:
        raise ValueError(f"{title} has no versioned reviews")
    out = [
        f"## {title}",
    ]
    for idx, tier in enumerate(TIER_LABELS):
        out.extend([
            "",
            f"### {tier}",
            "",
            "| 阶段 | 评级 | scale_version | 子职 | 具体理由 |",
            "|---|---|---|---|---|",
        ])
        tier_entries: list[tuple[str, str, str]] = []
        for name, review in entries.items():
            row = review.row_for_tier(tier)
            if row is None:
                continue
            tier_entries.append((row.rank, name, row.reason))
        tier_entries.sort(
            key=lambda item: (overall_rank_sort_key(version, item[0]), item[1])
        )
        for rank, name, reason in tier_entries:
            shown = display_overall_rank(version, rank)
            out.append(
                f"| {TIER_SHORT[idx]} | {shown} | {version} | {name} | {reason} |"
            )
    return "\n".join(out).rstrip()


def class_dirs() -> list[str]:
    names: list[str] = []
    for path in sorted(RANKINGS.iterdir(), key=lambda p: p.name):
        if not path.is_dir() or path.name == "构筑":
            continue
        if (path / SUMMARY_FILE).exists():
            names.append(path.name)
    return names


def collect_class_entries(
    class_name: str,
) -> tuple[dict[str, OverallReview], dict[str, OverallReview]]:
    class_dir = RANKINGS / class_name
    official: dict[str, OverallReview] = {}
    non_first: dict[str, OverallReview] = {}

    paths = list(class_dir.glob("*.md"))
    if class_name == "法师" and (class_dir / "神圣奇术").exists():
        paths.extend((class_dir / "神圣奇术").glob("*.md"))

    for path in sorted(paths, key=lambda p: str(p.relative_to(class_dir))):
        if path.name == SUMMARY_FILE:
            continue
        if path.parent.name == "神圣奇术" and path.name == SUMMARY_FILE:
            continue
        stem = display_name_for_path(class_dir, path)
        non_first_party = is_non_first_party(stem)
        review = parse_overall_review(path)
        if non_first_party:
            non_first[stem] = review
        egw_exception = (
            (class_name == "战士" and stem == "回音骑士（EGW）")
            or (class_name == "法师" and stem in {"时间魔法（EGW）", "重力魔法（EGW）"})
        )
        if not non_first_party or egw_exception or class_name in NON_FIRST_PARTY_BASE_CLASSES:
            official[stem] = review

    require_single_overall_version(
        (review.version for review in official.values()),
        f"{class_name}/分阶段子职排行榜",
    )
    require_single_overall_version(
        (review.version for review in non_first.values()),
        f"{class_name}/UA合作方第三方排行榜",
    )
    return official, non_first


def rebuild_class(
    class_name: str,
    entries: tuple[dict[str, OverallReview], dict[str, OverallReview]] | None = None,
) -> None:
    class_dir = RANKINGS / class_name
    summary = class_dir / SUMMARY_FILE
    if not summary.exists():
        raise FileNotFoundError(summary)

    official, non_first = entries or collect_class_entries(class_name)

    if not official and not non_first:
        text = summary.read_text(encoding="utf-8")
        start = leaderboard_block_start(text)
        if start >= 0:
            search_from = start
            design = text.find("## 设计相关评分", search_from)
            if design < 0:
                write_utf8_lf(summary, text[:start].rstrip())
            else:
                write_utf8_lf(summary, text[:start].rstrip() + "\n\n" + text[design:])
        return

    sections: list[str] = []
    if official:
        sections.append(render_leaderboard("分阶段子职排行榜", official))
    if non_first and class_name not in NON_FIRST_PARTY_BASE_CLASSES:
        sections.append(
            render_leaderboard("UA/合作方/第三方子职分阶段排行榜", non_first)
        )
    replacement = "\n\n".join(sections) + "\n\n"

    text = summary.read_text(encoding="utf-8")
    start = leaderboard_block_start(text)
    search_from = start if start >= 0 else 0
    design = text.find("## 设计相关评分", search_from)
    if design < 0 and start >= 0:
        write_utf8_lf(summary, text[:start].rstrip() + "\n\n" + replacement)
        return
    if design < 0:
        raise ValueError(f"{summary} missing 设计相关评分 after leaderboard")
    if start < 0:
        write_utf8_lf(summary, text[:design] + replacement + text[design:])
    else:
        write_utf8_lf(summary, text[:start] + replacement + text[design:])


def collect_theurgy_entries(
) -> tuple[dict[str, OverallReview], dict[str, OverallReview]]:
    hub_dir = RANKINGS / "法师" / "神圣奇术"
    official: dict[str, OverallReview] = {}
    non_first: dict[str, OverallReview] = {}

    for path in sorted(hub_dir.glob("*.md"), key=lambda p: p.name):
        if path.name == SUMMARY_FILE:
            continue
        review = parse_overall_review(path)
        if is_non_first_party(path.stem):
            non_first[path.stem] = review
        else:
            official[path.stem] = review

    require_single_overall_version(
        (review.version for review in official.values()),
        "神圣奇术/分阶段子职排行榜",
    )
    require_single_overall_version(
        (review.version for review in non_first.values()),
        "神圣奇术/UA合作方第三方排行榜",
    )
    return official, non_first


def rebuild_theurgy_hub(
    entries: tuple[dict[str, OverallReview], dict[str, OverallReview]] | None = None,
) -> None:
    hub_dir = RANKINGS / "法师" / "神圣奇术"
    summary = hub_dir / SUMMARY_FILE
    if not summary.exists():
        return

    official, non_first = entries or collect_theurgy_entries()

    sections: list[str] = []
    if official:
        sections.append(render_leaderboard("分阶段子职排行榜", official))
    if non_first:
        sections.append(
            render_leaderboard("UA/合作方/第三方子职分阶段排行榜", non_first)
        )
    replacement = "\n\n".join(sections) + "\n\n"

    text = summary.read_text(encoding="utf-8")
    start = leaderboard_block_start(text)
    search_from = start if start >= 0 else 0
    if start >= 0:
        design = text.find("## 设计相关评分", search_from)
        if design < 0:
            write_utf8_lf(summary, text[:start].rstrip() + "\n\n" + replacement)
            return
        write_utf8_lf(summary, text[:start] + replacement + text[design:])
        return

    insert_at = text.find("## 设计相关评分")
    if insert_at < 0:
        write_utf8_lf(summary, text.rstrip() + "\n\n" + replacement)
    else:
        write_utf8_lf(summary, text[:insert_at] + replacement + text[insert_at:])


def main() -> None:
    if (ROOT / 'data/strength/current.json').is_file():
        import sys
        sys.path.insert(0, str(ROOT))
        from strength.boards import published_boards
        published_boards('classes', root=ROOT)
        return
    names = class_dirs()
    # Parse and version-check every output pool before the first write.
    class_plans = {name: collect_class_entries(name) for name in names}
    theurgy_plan = collect_theurgy_entries()
    for class_name in names:
        rebuild_class(class_name, class_plans[class_name])
    rebuild_theurgy_hub(theurgy_plan)


if __name__ == "__main__":
    main()
