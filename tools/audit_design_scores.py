from __future__ import annotations

import argparse
import collections
from dataclasses import dataclass
import pathlib
import re
from typing import Iterable, Sequence

if __package__:
    from .ranking_scale import MANIFEST
else:
    from ranking_scale import MANIFEST


ROOT = pathlib.Path("Rankings")
DESIGN_ITEMS = (
    "设计质量",
    "主题",
    "能力设计质量",
    "主题与能力关联度",
    "结构成熟度",
)
_DESIGN_HEADERS = {
    (item, rank, "具体理由")
    for item in ("项目", "设计项")
    for rank in ("评分", "等级")
}
_LEGACY_HEADER_ALIASES = {
    ("项目", "评级", "具体理由"),
    ("项目", "评分", "理由"),
    ("项目", "评分", "说明"),
    ("项目", "评分", "本项判断及相邻边界"),
}
_LEGACY_ITEM_ALIASES = {"综合设计质量": "设计质量"}
_LEGACY_AUXILIARY_ITEMS = frozenset({"平衡性"})
_SUPPORTED_DESIGN_RUBRIC_VERSIONS = (
    "design-rubric-v1.0",
    "design-rubric-v2.0",
    "design-rubric-v2.1",
)
_FIVE_AXIS_RUBRIC_VERSIONS = frozenset(_SUPPORTED_DESIGN_RUBRIC_VERSIONS[1:])
_METADATA_DEFAULTS = {
    "active_design_rubric_version": "design-rubric-v2.0",
    "legacy_default_design_rubric_version": "design-rubric-v1.0",
    "design_review_marker": "<!-- design_rubric_version: {version} -->",
    "design_rubric_versions": ["design-rubric-v1.0", "design-rubric-v2.0"],
    "design_unrated_status": "暂不评级",
}


def _design_rubric_metadata(manifest: dict) -> dict:
    """Accept supported manifest generations without silently changing defaults."""
    metadata = {}
    for key, expected in _METADATA_DEFAULTS.items():
        value = manifest.get(key, expected)
        if key not in {"active_design_rubric_version", "design_rubric_versions"} and value != expected:
            raise ValueError(f"ranking-scale manifest has unexpected {key}: {value!r}")
        metadata[key] = value
    versions = metadata["design_rubric_versions"]
    if versions not in (
        list(_SUPPORTED_DESIGN_RUBRIC_VERSIONS[:2]),
        list(_SUPPORTED_DESIGN_RUBRIC_VERSIONS),
    ):
        raise ValueError(f"ranking-scale manifest has inconsistent design_rubric_versions: {versions!r}")
    active = metadata["active_design_rubric_version"]
    if not isinstance(active, str) or active not in _FIVE_AXIS_RUBRIC_VERSIONS or active not in versions:
        raise ValueError(f"ranking-scale manifest has inconsistent active_design_rubric_version: {active!r}")
    return metadata


_METADATA = _design_rubric_metadata(MANIFEST)
ACTIVE_DESIGN_RUBRIC_VERSION = _METADATA["active_design_rubric_version"]
LEGACY_DEFAULT_DESIGN_RUBRIC_VERSION = _METADATA[
    "legacy_default_design_rubric_version"
]
# Parser capabilities include frozen versions even while an older manifest is active.
DESIGN_RUBRIC_VERSIONS = _SUPPORTED_DESIGN_RUBRIC_VERSIONS
DESIGN_REVIEW_MARKER = _METADATA["design_review_marker"]
DESIGN_UNRATED_STATUS = _METADATA["design_unrated_status"]
DESIGN_RANK_ORDER = tuple(MANIFEST["orders"]["design-v1.0"])
_HEADING_RE = re.compile(r"^(#{1,2})[ \t]+([^\r\n]+?)[ \t]*\r?$", re.M)
_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
_MARKER_KEY_RE = re.compile(r"\bdesign_rubric_version\b", re.I)
_MARKER_START_RE = re.compile(r"<!--\s*design_rubric_version\b", re.I)
_MARKER_RE = re.compile(r"<!--\s*design_rubric_version:\s*([^\s<>]+)\s*-->", re.I)


class MissingDesignSection(ValueError):
    """The file has no ordinary 设计相关评分 section."""


@dataclass(frozen=True)
class DesignReview:
    version: str
    rows: tuple[tuple[str, str, str], ...]

    @property
    def axis_rows(self) -> tuple[tuple[str, str, str], ...]:
        """Canonical axis view; raw rows retain all legacy labels and auxiliaries."""
        return tuple(
            (canonical, rank, reason)
            for item, rank, reason in self.rows
            if (canonical := _canonical_design_item(self.version, item)) is not None
        )


def _canonical_design_item(version: str, item: str) -> str | None:
    if version == LEGACY_DEFAULT_DESIGN_RUBRIC_VERSION:
        if item in _LEGACY_AUXILIARY_ITEMS:
            return None
        return _LEGACY_ITEM_ALIASES.get(item, item)
    return item


def iter_review_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for path in ROOT.rglob("*.md"):
        if "Archive" in path.parts:
            continue
        if path.name.lower() == "changelog.md":
            continue
        files.append(path)
    return sorted(files)


def _without_fenced_code(text: str) -> str:
    """Mask examples while preserving offsets for section and marker scope."""
    masked = []
    fence: str | None = None
    for line in text.splitlines(keepends=True):
        opening = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence is None and opening:
            fence = opening.group(1)
        elif fence is not None:
            closing = re.match(r"^ {0,3}([`~]{3,})[ \t]*(?:\r?\n)?$", line)
            if (
                closing
                and set(closing.group(1)) == {fence[0]}
                and len(closing.group(1)) >= len(fence)
            ):
                fence = None
                masked.append(re.sub(r"[^\r\n]", " ", line))
                continue
        masked.append(re.sub(r"[^\r\n]", " ", line) if fence else line)
    return "".join(masked)


def _split_row(line: str) -> list[str]:
    line = line.strip()
    if not (line.startswith("|") and line.endswith("|")):
        return []
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line[1:-1])]


def _is_supplementary_section(title: str) -> bool:
    return title.startswith("设计相关评分") and title != "设计相关评分" and any(
        label in title for label in ("个人", "历史")
    )


def parse_design_review_text(
    text: str, path: pathlib.Path | None = None
) -> DesignReview:
    """Validate one ordinary table without borrowing personal/history scores."""
    where = f" in {path}" if path else ""
    scoped_text = _without_fenced_code(text)
    headings = list(_HEADING_RE.finditer(scoped_text))
    sections = [
        (heading, headings[index + 1].start() if index + 1 < len(headings) else len(text))
        for index, heading in enumerate(headings)
    ]
    ordinary = [
        (heading, end)
        for heading, end in sections
        if heading.group(1) == "##" and heading.group(2) == "设计相关评分"
    ]
    if len(ordinary) > 1:
        raise ValueError(f"multiple ordinary 设计相关评分 sections{where}")

    markers: list[re.Match[str]] = []
    marker_keys = list(_MARKER_START_RE.finditer(scoped_text))
    comments = [
        comment for comment in _COMMENT_RE.finditer(scoped_text)
        if _MARKER_KEY_RE.search(comment.group(0))
    ]
    if any(
        not any(comment.start() <= key.start() < comment.end() for comment in comments)
        for key in marker_keys
    ):
        raise ValueError(f"malformed design rubric marker{where}")
    owners_with_marker: set[int] = set()
    for comment in comments:
        marker = _MARKER_RE.fullmatch(comment.group(0))
        if marker is None:
            raise ValueError(f"malformed design rubric marker{where}: {comment.group(0)!r}")
        version = marker.group(1)
        if version not in DESIGN_RUBRIC_VERSIONS:
            raise ValueError(f"unknown design rubric version {version!r}{where}")
        if comment.group(0) != DESIGN_REVIEW_MARKER.format(version=version):
            raise ValueError(f"noncanonical design rubric marker{where}")
        owner = next(
            ((heading, end) for heading, end in sections
             if heading.end() <= comment.start() < end), None,
        )
        line_start = scoped_text.rfind("\n", 0, comment.start()) + 1
        line_end = scoped_text.find("\n", comment.end())
        if line_end == -1:
            line_end = len(scoped_text)
        if (
            scoped_text[line_start:comment.start()].strip()
            or scoped_text[comment.end():line_end].strip()
        ):
            raise ValueError(f"design rubric marker must occupy its own line{where}")
        if owner and _is_supplementary_section(owner[0].group(2)):
            # A separate personal/history marker never assigns the ordinary version.
            if owner[0].start() in owners_with_marker:
                raise ValueError(f"multiple/conflicting supplementary design rubric markers{where}")
            owners_with_marker.add(owner[0].start())
            following = scoped_text[comment.end():owner[1]].lstrip().splitlines()
            header = _split_row(following[0]) if following else []
            separator = _split_row(following[1]) if len(following) > 1 else []
            if (
                len(header) < 3
                or len(separator) != len(header)
                or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in separator)
            ):
                raise ValueError(f"supplementary design rubric marker must immediately precede its table{where}")
            continue
        if not ordinary or owner != ordinary[0]:
            raise ValueError(f"design rubric marker outside ordinary design table section{where}")
        markers.append(comment)
    if not ordinary:
        raise MissingDesignSection(f"missing ordinary 设计相关评分 section{where}")
    if len(markers) > 1:
        raise ValueError(f"multiple/conflicting ordinary design rubric markers{where}")

    heading, section_end = ordinary[0]
    section_start = heading.end()
    section = scoped_text[section_start:section_end]
    lines = section.splitlines(keepends=True)
    candidates = [
        (index, cells)
        for index, line in enumerate(lines)
        if (cells := _split_row(line)) and cells[0] in {"项目", "设计项"}
    ]
    if len(candidates) != 1:
        raise ValueError(f"expected one ordinary design table header{where}")
    header_index, header = candidates[0]
    if markers:
        marker = markers[0]
        header_start = section_start + sum(len(line) for line in lines[:header_index])
        if marker.end() > header_start or scoped_text[marker.end():header_start].strip():
            raise ValueError(f"design rubric marker must immediately precede ordinary design table{where}")
        version = _MARKER_RE.fullmatch(marker.group(0)).group(1)
    else:
        version = LEGACY_DEFAULT_DESIGN_RUBRIC_VERSION
    allowed_headers = _DESIGN_HEADERS
    if version == LEGACY_DEFAULT_DESIGN_RUBRIC_VERSION:
        allowed_headers = allowed_headers | _LEGACY_HEADER_ALIASES
    if tuple(header) not in allowed_headers:
        raise ValueError(f"unexpected ordinary design table header{where}: {header}")
    separator_index = header_index + 1
    separator = _split_row(lines[separator_index]) if separator_index < len(lines) else []
    if len(separator) != 3 or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in separator):
        raise ValueError(f"malformed ordinary design table separator{where}")

    rows: list[tuple[str, str, str]] = []
    seen_items: set[str] = set()
    axes: set[str] = set()
    row_end = separator_index + 1
    for row_end, line in enumerate(lines[separator_index + 1:], start=separator_index + 1):
        if not line.lstrip().startswith("|"):
            break
        cells = _split_row(line)
        if len(cells) != 3:
            raise ValueError(f"ordinary design row must have three cells{where}: {line.strip()}")
        item, rank, reason = cells
        canonical_item = _canonical_design_item(version, item)
        if canonical_item is not None and canonical_item not in DESIGN_ITEMS:
            raise ValueError(f"unknown ordinary design item {item!r}{where}")
        item_key = canonical_item if canonical_item is not None else item
        if item_key in seen_items:
            raise ValueError(f"duplicate ordinary design item {item!r}{where}")
        seen_items.add(item_key)
        if canonical_item is not None:
            axes.add(canonical_item)
        validate_design_rank(version, rank, path)
        if not reason:
            raise ValueError(f"empty 具体理由 for {item}{where}")
        rows.append((item, rank, reason))
    else:
        row_end = len(lines)
    if any(line.lstrip().startswith("|") for line in lines[row_end:]):
        raise ValueError(f"stray table rows in ordinary design section{where}")
    allowed_sets = [set(DESIGN_ITEMS)]
    if version == LEGACY_DEFAULT_DESIGN_RUBRIC_VERSION:
        allowed_sets.append(set(DESIGN_ITEMS[:-1]))
    if axes not in allowed_sets:
        expected = "four or five" if len(allowed_sets) == 2 else "five"
        raise ValueError(f"{version} requires {expected} design axes{where}; found {sorted(axes)}")
    return DesignReview(version=version, rows=tuple(rows))


def extract_design_rows(text: str) -> list[tuple[str, str, str]]:
    """Preserve the existing list interface while validating ordinary tables."""
    try:
        return list(parse_design_review_text(text).rows)
    except MissingDesignSection:
        return []


def validate_design_rank(
    version: str, rank: str, path: pathlib.Path | None = None
) -> None:
    where = f" in {path}" if path else ""
    if version not in DESIGN_RUBRIC_VERSIONS:
        raise ValueError(f"unknown design rubric version {version!r}{where}")
    if rank == DESIGN_UNRATED_STATUS and version in _FIVE_AXIS_RUBRIC_VERSIONS:
        return
    if rank not in DESIGN_RANK_ORDER:
        raise ValueError(f"rank {rank!r} is not valid for {version}{where}")


def require_single_design_rubric_version(
    versions: Iterable[str], pool_name: str
) -> str | None:
    """Call before sorting/output when these reviews form one comparison pool."""
    unique = sorted(set(versions))
    if not unique:
        return None
    unknown = [version for version in unique if version not in DESIGN_RUBRIC_VERSIONS]
    if unknown:
        raise ValueError(f"{pool_name} contains unknown design rubric versions {unknown}")
    if len(unique) != 1:
        raise ValueError(f"{pool_name} mixes design rubric versions {unique}; compare each rubric separately")
    return unique[0]


def design_rank_sort_key(version: str, rank: str) -> int:
    validate_design_rank(version, rank)
    if rank == DESIGN_UNRATED_STATUS:
        raise ValueError(f"{DESIGN_UNRATED_STATUS} is an unrated status and cannot be sorted")
    return DESIGN_RANK_ORDER.index(rank)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Validate ordinary design-score tables and audit repeated reasons."
    )
    parser.add_argument("paths", nargs="*", type=pathlib.Path,
                        help="Review files; defaults to active Rankings Markdown files.")
    parser.add_argument("--require-single-rubric", action="store_true",
                        help="Reject mixed rubric versions before emitting comparison-pool output.")
    args = parser.parse_args(argv)
    reviews: dict[pathlib.Path, DesignReview] = {}
    for path in args.paths or iter_review_files():
        try:
            reviews[path] = parse_design_review_text(path.read_text(encoding="utf-8"), path)
        except MissingDesignSection:
            continue
    if args.require_single_rubric:
        require_single_design_rubric_version(
            (review.version for review in reviews.values()), "design audit comparison pool"
        )

    same_design_feature: list[pathlib.Path] = []
    all_reasons: list[tuple[pathlib.Path, str, str, str]] = []
    for path, review in reviews.items():
        by_item = {item: (rank, reason) for item, rank, reason in review.axis_rows}
        if by_item["设计质量"][1] == by_item["能力设计质量"][1]:
            same_design_feature.append(path)
        all_reasons.extend((path, item, rank, reason) for item, rank, reason in review.rows)

    print(f"Design-score files: {len(reviews)}")
    print(f"Rows: {len(all_reasons)}")
    for version, count in sorted(collections.Counter(review.version for review in reviews.values()).items()):
        print(f"Rubric\t{version}\t{count}")
    print(f"Same 设计质量 / 能力设计质量 reason: {len(same_design_feature)}")
    for path in same_design_feature:
        print(f"SAME\t{path}")

    print("\nRepeated reasons:")
    counter = collections.Counter(reason for _, _, _, reason in all_reasons)
    for reason, count in counter.most_common():
        if count <= 1:
            break
        print(f"{count}\t{reason}")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from error
