from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = (
    PROJECT_ROOT
    / ".codex"
    / "skills"
    / "official-dnd-ranking-review"
    / "references"
    / "ranking-scale.json"
)
SCALE_MARKER_RE = re.compile(
    r"<!--\s*scale_version:\s*([a-z0-9._-]+)\s*-->", re.IGNORECASE
)
PUBLISHED_TIER_COUNT_RE = re.compile(
    r"<!--\s*published_tier_count:\s*([0-9]+)\s*-->", re.IGNORECASE
)


def _validate_manifest(data: object) -> dict:
    if not isinstance(data, dict):
        raise ValueError("ranking-scale manifest must be a JSON object")
    if data.get("schema_version") != 1:
        raise ValueError("ranking-scale manifest requires schema_version 1")
    if data.get("review_marker") != "<!-- scale_version: {version} -->":
        raise ValueError("ranking-scale manifest has a noncanonical review_marker")
    if data.get("published_tier_count_marker") != (
        "<!-- published_tier_count: {count} -->"
    ):
        raise ValueError(
            "ranking-scale manifest has a noncanonical "
            "published_tier_count_marker"
        )
    if data.get("overall_bands") != {
        "version":"tier-bands-v1.1", "below_reference":"D",
        "ascending":"D D+ C- C C+ B B+ A A+ S S+ EX".split(),
        "percentile_cut_numerators":[
            [48,129,201,240,309,360,440,477,560],
            [60,120,180,234,300,360,440,480,560],
            [60,120,180,240,300,360,435,480,560],
            [60,120,180,240,300,360,440,480,560],
        ],
        "percentile_cut_denominator":6,
        "ex_from":[48.5,58.5,61.0,67.5],
        "frozen_from":"v2.41.4-strength-602518e4ec911ddb",
    }:
        raise ValueError("Unexpected tier-bands-v1.1 boundaries")
    if data.get("active_score_format") != "score-percentile-v3":
        raise ValueError("Expected the current numerical score and official percentile format")
    review = data.get("batch_review")
    if review != {"version":"paired-position-v1",
                  "categories":["两者稳定","仅固定临界","仅相对临界","双重临界"],
                  "cohort":data.get("percentile_table",{}).get("reference"),"score_effect":False}:
        raise ValueError("Invalid same-batch review definition")
    policy = data.get("score_policy", {})
    env = data.get("dual_environment", {})
    if (policy.get("order") != ["band_desc","continuous_desc","net_pp_desc","key_asc"]
            or policy.get("group_weights") != {"days": .50, "damage": .10, "field": .22, "control": .18}
            or [env.get(k) for k in ("day", "damage", "field", "shared")] != [.50,.10,.22,.18]
            or policy.get("teams") != {"mixed": .5, "bard": .5}
            or policy.get("qualification_compression") is not False
            or policy.get("independent_witnesses") is not True
            or policy.get("sensitivity_day_percent") != [8,12,0]
            or policy.get("compare_within_tier") is not True):
        raise ValueError("Inconsistent default scoring policy")
    expected_current_headers = [
        ["阶段", "综合强度", "scale_version", "具体理由"],
        ["阶段", "综合强度", "scale_version", "归因", "具体理由"],
    ]
    expected_legacy_headers = [
        ["阶段", "综合强度", "具体理由"],
        ["阶段", "综合强度", "归因", "具体理由"],
    ]
    if data.get("overall_table_headers") != expected_current_headers:
        raise ValueError("ranking-scale manifest has unexpected current headers")
    if data.get("legacy_overall_table_headers") != expected_legacy_headers:
        raise ValueError("ranking-scale manifest has unexpected legacy headers")
    if data.get('percentile_table') != {
        'reference':'official-subclasses-equal-class-2026-12-05-linear-v3',
        'header':['阶段','综合档位','综合分','官方同阶 P','参照外读数','具体理由'],
    }:
        raise ValueError('invalid versioned official percentile table')

    orders = data.get("orders")
    if not isinstance(orders, dict):
        raise ValueError("ranking-scale manifest orders must be an object")
    required_orders = {
        "overall-v2.0",
        "overall-v1.0",
        "functional-v1.0",
        "dpr-v1.0",
        "dpr-v2.0",
        "dpr-v2.1",
        "dpr-v2.2",
        "dpr-v2.3",
        "design-v1.0",
    }
    actual_orders = set(orders)
    if actual_orders != required_orders:
        raise ValueError(
            "ranking-scale manifest order namespaces differ from the locked set; "
            f"missing={sorted(required_orders - actual_orders)}, "
            f"unexpected={sorted(actual_orders - required_orders)}"
        )
    for name, order in orders.items():
        if (
            not isinstance(order, list)
            or not order
            or not all(isinstance(rank, str) and rank for rank in order)
            or len(order) != len(set(order))
        ):
            raise ValueError(f"rank order {name!r} must be a nonempty unique string list")

    common_order = [
        "S+",
        "S",
        "S-",
        "A+",
        "A",
        "A-",
        "B+",
        "B",
        "C",
        "D",
        "E",
        "E-",
        "F",
    ]
    six_aspect_order = "EX S+ S S- A+ A A- B+ B B- C+ C C- D E E- F".split()
    expected_orders = {
        "overall-v2.0": ["S++", *common_order],
        "overall-v1.0": common_order,
        "functional-v1.0": common_order,
        "dpr-v1.0": common_order,
        "dpr-v2.0": six_aspect_order,
        "dpr-v2.1": six_aspect_order,
        "dpr-v2.2": six_aspect_order,
        "dpr-v2.3": six_aspect_order,
        "design-v1.0": [
            "S",
            "S-",
            "A+",
            "A",
            "A-",
            "B+",
            "B",
            "B-",
            "C+",
            "C",
            "C-",
            "D+",
            "D",
            "D-",
            "E+",
            "E",
            "F",
        ],
    }
    for name, expected in expected_orders.items():
        if orders[name] != expected:
            raise ValueError(f"rank order {name!r} differs from its locked sequence")

    active = data.get("active_overall_scale_version")
    legacy = data.get("legacy_default_overall_scale_version")
    if active != "overall-v2.0" or active not in orders:
        raise ValueError("active overall scale must resolve to overall-v2.0")
    if legacy != "overall-v1.0" or legacy not in orders:
        raise ValueError("legacy default overall scale must resolve to overall-v1.0")
    if orders[active][0] != "S++" or orders[active].count("S++") != 1:
        raise ValueError("overall-v2.0 must contain one leading S++")
    for name in (legacy, "functional-v1.0", "dpr-v1.0", "design-v1.0"):
        if "S++" in orders[name]:
            raise ValueError(f"S++ is not legal in {name}")
    if (data.get("active_dpr_scale_version"), data.get("dpr_scale_reference")) != (
        "dpr-v2.3", "dpr-scale.md"
    ):
        raise ValueError("active DPR scale must resolve to dpr-v2.3 and dpr-scale.md")
    if any("EX" in order for name, order in orders.items() if name not in ("dpr-v2.0", "dpr-v2.1", "dpr-v2.2", "dpr-v2.3")):
        raise ValueError("verified EX belongs only to the six-aspect DPR scale")

    sentinels = data.get("legacy_sentinels")
    if not isinstance(sentinels, dict):
        raise ValueError("legacy_sentinels must be an object")
    for version, values in sentinels.items():
        if version not in orders:
            raise ValueError(f"legacy sentinel references unknown order {version!r}")
        if (
            not isinstance(values, list)
            or not all(isinstance(value, str) and value for value in values)
            or len(values) != len(set(values))
            or set(values) & set(orders[version])
        ):
            raise ValueError(f"invalid legacy sentinels for {version}")
    expected_sentinels = {
        "overall-v1.0": ["EX"],
    }
    if sentinels != expected_sentinels:
        raise ValueError("legacy sentinels differ from the locked sentinel map")

    expected_break_labels = {"破界：遭遇", "破界：资源", "破界：战役"}
    break_labels = data.get("break_risk_labels")
    if (
        not isinstance(break_labels, list)
        or len(break_labels) != 3
        or set(break_labels) != expected_break_labels
    ):
        raise ValueError("break_risk_labels must contain the three canonical labels")
    return data


def load_manifest() -> dict:
    current = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    historical = json.loads(Path(__file__).with_name("legacy_rank_formats.json").read_text("utf-8"))
    previous = historical.pop("orders")
    if current.keys() & historical.keys() or current["orders"].keys() & previous.keys():
        raise ValueError("Current scoring and legacy formats must have distinct definitions")
    current["orders"].update(previous)
    return _validate_manifest({**current, **historical})


MANIFEST = load_manifest()
SCORE_VERSION = MANIFEST["active_score_format"]
BAND_VERSION = MANIFEST["overall_bands"]["version"]
BAND_MARKER = f"<!-- overall_bands: {BAND_VERSION} -->"
# The first twelve-band release and its four-batch audit retain the original T1 C+ line.
V1_BAND_MARKER = "<!-- overall_bands: tier-bands-v1 -->"
V1_CUTS = (
    (8,21.5,31.5,40,51.5,60,220/3,79.5,280/3),
    (10,20,30,39,50,60,220/3,80,280/3),
    (10,20,30,40,50,60,72.5,80,280/3),
    (10,20,30,40,50,60,220/3,80,280/3),
)
ARCHIVED_BANDS = "D C B B+ A- A A+ S- S S+ EX".split()
ARCHIVED_CUTS = [20,40,50,60,200/3,220/3,80,260/3,280/3]
PREVIOUS_SCORE_VERSION = "score-percentile-v1"
BANDED_ARCHIVE = "score-percentile-v2"
ARCHIVE_REF = "official-subclasses-equal-class-2026-12-04-v1"
LINEAR_ARCHIVE_REF = "official-subclasses-equal-class-2026-12-05-linear-v2"
# Compatibility API used only by historical letter-review readers and fixtures.
ACTIVE_OVERALL_VERSION: str = MANIFEST["active_overall_scale_version"]
LEGACY_DEFAULT_OVERALL_VERSION: str = MANIFEST[
    "legacy_default_overall_scale_version"
]
OVERALL_ORDERS: dict[str, list[str]] = {
    key: value
    for key, value in MANIFEST["orders"].items()
    if key.startswith("overall-")
}
LEGACY_SENTINELS: dict[str, list[str]] = MANIFEST["legacy_sentinels"]
TIER_LABELS = (
    "Tier 1（1-4）",
    "Tier 2（5-10）",
    "Tier 3（11-16）",
    "Tier 4（17-20）",
)


class MissingOverallSection(ValueError):
    """The file is not a review with a 综合评分 section."""


@dataclass(frozen=True)
class OverallRow:
    tier: str
    rank: str | None
    reason: str
    score: float | None = None
    percentile: float | None = None
    boundary: str | None = None
    band_note: str = ""

    @property
    def band_label(self):
        return (self.rank or "") + self.band_note


@dataclass(frozen=True)
class OverallReview:
    version: str
    rows: tuple[OverallRow, ...]
    percentile_reference: str | None = None

    def row_for_tier(self, tier: str) -> OverallRow | None:
        return next((row for row in self.rows if row.tier == tier), None)


def explicit_overall_scale_version(
    text: str, path: Path | None = None
) -> str | None:
    matches = list(SCALE_MARKER_RE.finditer(text))
    where = f" in {path}" if path else ""
    if len(matches) > 1:
        raise ValueError(
            f"multiple overall scale markers{where}: "
            f"{[match.group(1) for match in matches]}"
        )
    if not matches:
        return None
    match = matches[0]
    version = match.group(1)
    if version not in (SCORE_VERSION,PREVIOUS_SCORE_VERSION,BANDED_ARCHIVE) and version not in OVERALL_ORDERS:
        raise ValueError(f"unknown overall scale version {version!r}{where}")
    canonical = MANIFEST["review_marker"].format(version=version)
    if match.group(0) != canonical:
        raise ValueError(
            f"noncanonical overall scale marker{where}; expected {canonical!r}"
        )
    return version


def overall_scale_version(text: str, path: Path | None = None) -> str:
    return (
        explicit_overall_scale_version(text, path)
        or LEGACY_DEFAULT_OVERALL_VERSION
    )


def validate_overall_rank(version: str, rank: str, path: Path | None = None) -> None:
    if version not in OVERALL_ORDERS:
        where = f" in {path}" if path else ""
        raise ValueError(f"unknown overall scale version {version!r}{where}")
    if rank not in OVERALL_ORDERS[version] and rank not in LEGACY_SENTINELS.get(
        version, []
    ):
        where = f" in {path}" if path else ""
        raise ValueError(
            f"rank {rank!r} is not valid for {version}{where}; "
            f"expected one of "
            f"{OVERALL_ORDERS[version] + LEGACY_SENTINELS.get(version, [])}"
        )


def _split_markdown_row(line: str) -> list[str]:
    line = line.strip()
    if not (line.startswith("|") and line.endswith("|")):
        return []
    return [
        cell.strip()
        for cell in re.split(r"(?<!\\)\|", line[1:-1])
    ]


def _is_separator_row(cells: list[str], width: int) -> bool:
    return len(cells) == width and all(
        re.fullmatch(r":?-{3,}:?", cell) is not None for cell in cells
    )


def parse_overall_review_text(
    text: str, path: Path | None = None
) -> OverallReview:
    """Parse one versioned overall table and reject ambiguous or mixed data."""

    where = f" in {path}" if path else ""
    headings = list(
        re.finditer(r"^## 综合评分[ \t]*$", text, re.MULTILINE)
    )
    if not headings:
        raise MissingOverallSection(f"missing ## 综合评分{where}")
    if len(headings) != 1:
        raise ValueError(f"multiple ## 综合评分 sections{where}")
    heading = headings[0]
    if heading.group(0) != "## 综合评分":
        raise ValueError(f"noncanonical ## 综合评分 heading{where}")

    explicit_version = explicit_overall_scale_version(text, path)
    scale_matches = list(SCALE_MARKER_RE.finditer(text))
    formal_ref = MANIFEST['percentile_table']['reference'] if explicit_version==SCORE_VERSION else ARCHIVE_REF
    if explicit_version==SCORE_VERSION and BAND_MARKER not in text and V1_BAND_MARKER not in text:
        formal_ref=LINEAR_ARCHIVE_REF
    percent_manuscript = bool(formal_ref and f'<!-- percentile_reference: {formal_ref} -->' in text)
    def adjacent(prefix, marker):
        normal=prefix.replace('\r\n','\n')
        if percent_manuscript:return re.search(r'(?:^|\n)'+re.escape(marker)+r'[ \t]*\n(?:[ \t]*\n)*\Z',normal) is not None
        return normal.endswith(marker+'\n')
    if explicit_version is not None:
        canonical_marker = MANIFEST["review_marker"].format(
            version=explicit_version
        )
        prefix = text[: heading.start()]
        if not adjacent(prefix,canonical_marker):
            raise ValueError(
                f"overall scale marker must be immediately before "
                f"## 综合评分{where}"
            )

    count_matches = list(PUBLISHED_TIER_COUNT_RE.finditer(text))
    if len(count_matches) > 1:
        raise ValueError(f"multiple published_tier_count markers{where}")
    published_tier_count: int | None = None
    if count_matches:
        count_match = count_matches[0]
        published_tier_count = int(count_match.group(1))
        if published_tier_count not in range(1, len(TIER_LABELS)):
            raise ValueError(
                f"published_tier_count must be 1-3; a full progression "
                f"must omit the marker{where}"
            )
        canonical_count = MANIFEST["published_tier_count_marker"].format(
            count=published_tier_count
        )
        if count_match.group(0) != canonical_count:
            raise ValueError(
                f"noncanonical published_tier_count marker{where}; "
                f"expected {canonical_count!r}"
            )
        if explicit_version is None:
            raise ValueError(
                f"published_tier_count is legal only in a versioned review{where}"
            )
        scale_match = scale_matches[0]
        before_scale = text[: scale_match.start()]
        if not adjacent(before_scale,canonical_count):
            raise ValueError(
                f"published_tier_count marker must be immediately before "
                f"the scale marker{where}"
            )

    tail = text[heading.end() :]
    next_heading = re.search(r"^## ", tail, re.MULTILINE)
    section = tail[: next_heading.start()] if next_heading else tail
    table_lines = section.splitlines()

    header_candidates: list[tuple[int, list[str]]] = []
    for index, line in enumerate(table_lines):
        cells = _split_markdown_row(line)
        if cells and cells[0] == "阶段":
            header_candidates.append((index, cells))
    if not header_candidates:
        raise ValueError(f"missing header-aware 综合评分 table{where}")
    if len(header_candidates) != 1:
        raise ValueError(f"multiple 综合评分 table headers{where}")
    header_index, header = header_candidates[0]
    if any(line.strip() for line in table_lines[:header_index]):
        raise ValueError(f"unexpected content before 综合评分 table{where}")

    expected_headers = (
        MANIFEST["overall_table_headers"]
        if explicit_version is not None
        else MANIFEST["legacy_overall_table_headers"]
    )
    percentile_format = MANIFEST.get('percentile_table',{})
    with_bands = header == percentile_format["header"]
    by_percentile = with_bands or header == [x for x in percentile_format["header"] if x!="综合档位"]
    expected_versions = (SCORE_VERSION,BANDED_ARCHIVE) if with_bands else (PREVIOUS_SCORE_VERSION, ACTIVE_OVERALL_VERSION)
    band_labels = {}
    markers = re.findall(r"^<!-- overall_bands: .*?-->(?=\r?$)", text, re.M)
    current_bands = bool(markers)
    if current_bands and (markers not in ([BAND_MARKER], [V1_BAND_MARKER]) or not with_bands or explicit_version != SCORE_VERSION
                          or not re.search(re.escape(markers[0])+r"\r?\n<!-- percentile_reference:",text)):
        raise ValueError(f"Invalid tier band policy marker{where}")
    ref_markers = re.findall(r'^<!-- percentile_reference: ([A-Za-z0-9._-]+) -->\r?$',text,re.M)
    if by_percentile:
        if (explicit_version not in expected_versions or ref_markers != [formal_ref] or
                not re.search(r'^<!-- strength_edition: [A-Za-z0-9._-]+ -->\r?$',text,re.M)):
            raise ValueError(f"An official percentile table needs the numerical edition and accepted reference{where}")
        insertion=count_matches[0].start() if count_matches else scale_matches[0].start()
        if not adjacent(text[:insertion],f'<!-- percentile_reference: {ref_markers[0]} -->'):
            raise ValueError(f"Misplaced official percentile reference{where}")
    elif ref_markers or explicit_version in (SCORE_VERSION,PREVIOUS_SCORE_VERSION,BANDED_ARCHIVE):
        raise ValueError(f"Percentile reference on an unrelated overall table{where}")
    if not by_percentile and header not in expected_headers:
        raise ValueError(
            f"unexpected 综合评分 header{where}: {header}; "
            f"expected one of {expected_headers}"
        )
    rank_index = header.index("综合分" if by_percentile else "综合强度")
    reason_index = header.index("具体理由")
    version_index = (
        header.index("scale_version") if explicit_version is not None and not by_percentile else None
    )
    attribution_index = header.index("归因") if "归因" in header else None
    separator_index = header_index + 1
    if separator_index >= len(table_lines):
        raise ValueError(f"missing 综合评分 separator row{where}")
    separator = _split_markdown_row(table_lines[separator_index])
    if not _is_separator_row(separator, len(header)):
        raise ValueError(f"malformed 综合评分 separator row{where}")

    parsed: list[tuple[str, str, str, str | None]] = []
    positions = {}
    row_end = separator_index + 1
    for row_end, line in enumerate(
        table_lines[separator_index + 1 :], start=separator_index + 1
    ):
        if not line.strip() or not line.lstrip().startswith("|"):
            break
        cells = _split_markdown_row(line)
        if len(cells) != len(header):
            raise ValueError(
                f"综合评分 row has {len(cells)} cells, expected "
                f"{len(header)}{where}: {line}"
            )
        tier = cells[0]
        if tier not in TIER_LABELS:
            raise ValueError(f"unknown 综合评分 Tier label {tier!r}{where}")
        if any(existing[0] == tier for existing in parsed):
            raise ValueError(f"duplicate {tier} 综合评分 row{where}")
        rank = cells[rank_index]
        row_version = cells[version_index] if version_index is not None else explicit_version if by_percentile else None
        if by_percentile:
            p=cells[header.index('官方同阶 P')]; boundary=cells[header.index('参照外读数')]
            if not re.fullmatch(r'(?:0|[1-9]\d?)\.\d{3}',rank) or not 0<=float(rank)<=70:
                raise ValueError(f"Invalid overall score for {tier}{where}")
            if not re.fullmatch(r'P(?:0|[1-9]\d?|100)\.\d',p) or float(p[1:])>100:
                raise ValueError(f"Invalid official percentile for {tier}{where}")
            pct=float(p[1:])
            if pct==0 or (pct==100 and (not current_bands or boundary!="—")):
                direction='低于下沿' if pct==0 else '高于上沿'
                gap=re.fullmatch(direction+r' (?:\d+\.\d{3}|不足 0\.001|<0\.001) 分，公开 P((?:0|[1-9]\d?|100)\.\d)',boundary)
                if not gap or float(gap[1])>100:raise ValueError(f"Missing percentile boundary for {tier}{where}")
            elif boundary!='—':raise ValueError(f"Unexpected percentile boundary for {tier}{where}")
            if with_bands:
                tag=cells[header.index("综合档位")]
                main,_,suffix=tag.partition("（")
                allowed=MANIFEST["overall_bands"]["ascending"] if current_bands else ARCHIVED_BANDS
                if main not in allowed:
                    raise ValueError(f"Unknown overall band for {tier}{where}")
                rules=MANIFEST["overall_bands"]
                ex_start=([48.5,57.5,59.,60.] if explicit_version==BANDED_ARCHIVE else rules["ex_from"])[TIER_LABELS.index(tier)]
                # The reader sees rounded values. Publication checks the original full precision.
                if main=="EX":
                    if float(rank)<ex_start:
                        raise ValueError(f"Score below EX for {tier}{where}")
                else:
                    if current_bands:
                        numerators=rules["percentile_cut_numerators"][TIER_LABELS.index(tier)]
                        cuts = (V1_CUTS[TIER_LABELS.index(tier)] if markers == [V1_BAND_MARKER]
                                else tuple(n/rules["percentile_cut_denominator"] for n in numerators))
                        edges=[0.,0.,*cuts,100.]
                        if (main=="D") != (pct==0):
                            raise ValueError(f"Only a score below the official range can be D for {tier}{where}")
                    else:
                        edges=[0.,*ARCHIVED_CUTS,100.]
                    index=allowed.index(main)
                    if float(rank)>ex_start or not edges[index]-.05000001<=pct<=edges[index+1]+.05000001:
                        raise ValueError(f"Band contradicts score or percentile for {tier}{where}")
                if "（" in tag:
                    other=suffix.removeprefix("临界 ").removesuffix("）").split("／")
                    pending=main=="EX" and suffix=="待复核）" and "<!-- strength_edition: private-" in text
                    if current_bands and not pending:
                        raise ValueError(f"Place batch evidence in its own section for {tier}{where}")
                    annotated=(explicit_version==SCORE_VERSION and suffix in {x+"）" for x in MANIFEST["batch_review"]["categories"][1:]})
                    if not (pending or annotated) and (suffix != "临界 "+"／".join(other)+"）" or len(other)>2 or
                          any(x not in allowed or x==main for x in other) or len(set(other))!=len(other)):
                        raise ValueError(f"Invalid transition for {tier}{where}")
                band_labels[tier]=(main,tag[len(main):])
            positions[tier]=(pct,boundary)
        reason = cells[reason_index]
        if not rank:
            raise ValueError(f"empty 综合强度 for {tier}{where}")
        if not reason:
            raise ValueError(f"empty 具体理由 for {tier}{where}")
        if attribution_index is not None and not cells[attribution_index]:
            raise ValueError(f"empty 归因 for {tier}{where}")
        if explicit_version is not None and not row_version:
            raise ValueError(f"empty scale_version for {tier}{where}")
        parsed.append((tier, rank, reason, row_version))
    else:
        row_end = len(table_lines)

    for line in table_lines[row_end:]:
        cells = _split_markdown_row(line)
        if cells and (
            cells[0] == "阶段"
            or cells[0] in TIER_LABELS
            or cells[0].startswith("Tier ")
        ):
            raise ValueError(f"stray 综合评分 table row{where}: {line}")

    present = [row[0] for row in parsed]
    if not present:
        raise ValueError(f"综合评分 table has no Tier rows{where}")
    expected_prefix = list(TIER_LABELS[: len(present)])
    if present != expected_prefix:
        raise ValueError(
            f"综合评分 rows must be a contiguous Tier prefix; found {present}{where}"
        )

    if explicit_version is None:
        version = LEGACY_DEFAULT_OVERALL_VERSION
    else:
        version = explicit_version
        row_versions = {row[3] for row in parsed}
        if len(row_versions) != 1:
            raise ValueError(
                f"mixed row scale_version values "
                f"{sorted(str(value) for value in row_versions)}{where}"
            )
        row_version = next(iter(row_versions))
        if row_version != explicit_version:
            raise ValueError(
                f"file marker {explicit_version!r} disagrees with row version "
                f"{row_version!r}{where}"
            )
        if len(present) < len(TIER_LABELS) and published_tier_count is None:
            raise ValueError(
                f"partial versioned review requires a canonical "
                f"published_tier_count marker{where}"
            )
        if (
            published_tier_count is not None
            and published_tier_count != len(present)
        ):
            raise ValueError(
                f"published_tier_count {published_tier_count} disagrees with "
                f"{len(present)} Tier rows{where}"
            )

    rows: list[OverallRow] = []
    for tier, rank, reason, _ in parsed:
        score = None
        decorated = re.fullmatch(r"([A-Z]+[+-]*)（(\d{1,2}\.\d{3})）", rank)
        if by_percentile:
            score=float(rank)
            rank=band_labels.get(tier,(None,""))[0]
        elif decorated:
            if version != ACTIVE_OVERALL_VERSION or not re.search(r"<!-- strength_edition: [A-Za-z0-9._-]+ -->", text):
                raise ValueError(f"a numeric rating needs its source edition{where}")
            rank = decorated[1]
            score = float(decorated[2])
            ascending = tuple(reversed(OVERALL_ORDERS[version]))
            if not 0 <= score <= 70 or ascending[min(len(ascending)-1,int(score//5))] != rank:
                raise ValueError(f"display rating disagrees with its score for {tier}{where}")
        if not by_percentile:
            validate_overall_rank(version, rank, path)
        pct,boundary=positions.get(tier,(None,None))
        rows.append(OverallRow(tier=tier, rank=rank, reason=reason, score=score,percentile=pct,boundary=boundary,band_note=band_labels.get(tier,(None,""))[1]))
    return OverallReview(version=version, rows=tuple(rows),percentile_reference=ref_markers[0] if ref_markers else None)


def parse_overall_review(path: Path) -> OverallReview:
    return parse_overall_review_text(path.read_text(encoding="utf-8"), path)


def require_single_overall_version(
    versions: Iterable[str], pool_name: str
) -> str | None:
    unique = sorted(set(versions))
    if not unique:
        return None
    unknown = [version for version in unique if version not in OVERALL_ORDERS]
    if unknown:
        raise ValueError(
            f"{pool_name} contains unknown overall scale versions {unknown}"
        )
    if len(unique) != 1:
        raise ValueError(
            f"{pool_name} mixes overall scale versions {unique}; "
            "finish one source-verified migration batch or build each version "
            "separately instead of producing a mixed leaderboard"
        )
    return unique[0]


def overall_rank_order(version: str) -> list[str]:
    try:
        return OVERALL_ORDERS[version]
    except KeyError as exc:
        raise ValueError(f"unknown overall scale version {version!r}") from exc


def overall_rank_sort_key(version: str, rank: str) -> tuple[int, int]:
    validate_overall_rank(version, rank)
    sentinels = LEGACY_SENTINELS.get(version, [])
    if rank in sentinels:
        return (0, sentinels.index(rank))
    return (1, overall_rank_order(version).index(rank))


def display_overall_rank(version: str, rank: str) -> str:
    validate_overall_rank(version, rank)
    if rank in LEGACY_SENTINELS.get(version, []):
        return f"legacy_{rank}"
    return rank
