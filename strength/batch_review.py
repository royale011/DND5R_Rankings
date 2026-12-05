"""Fixed score boundaries and position relative to the same batch. No scoring changes."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import isfinite
from .percentiles import Reference, approved, class_weights
from .bands import band, band_at
from tools.ranking_scale import MANIFEST

POLICY = MANIFEST["batch_review"]
VERSION = POLICY["version"]
STABLE, FIXED, RELATIVE, BOTH = POLICY["categories"]
TITLE = "## 两批复核"


@dataclass(frozen=True)
class Review:
    tier: int
    scores: tuple[float, float]
    fixed: tuple[str, str]
    positions: tuple[float, float]
    relative: tuple[str, str]

    @property
    def category(self):
        fixed = self.fixed[0] != self.fixed[1]
        relative = self.relative[0] != self.relative[1]
        return (STABLE, FIXED, RELATIVE, BOTH)[int(fixed) + 2 * int(relative)]

    def direction(self):
        return "固定 " + " → ".join(self.fixed) + " · 同批 " + " → ".join(self.relative)

    def detail(self):
        fixed = " → ".join(f"{x:.3f} {g}" for x, g in zip(self.scores, self.fixed, strict=True))
        relative = " → ".join(f"P{x:.1f} {g}" for x, g in zip(self.positions, self.relative, strict=True))
        return (f"T{self.tier}", fixed, relative, self.category)


def references(pairs):
    """Only the frozen 143 identities enter A and B. No resampling or cohort substitution."""
    entries = approved()[0]["official_subclasses"]
    members = {row["identity"]: row["class"] for row in entries}
    if len(entries) != 143 or len(members) != 143 or len(set(members.values())) != 13:
        raise ValueError("Expected the complete frozen official roster")
    weights = class_weights(members)
    result = {}
    for t in range(1, 5):
        for k in members:
            z = pairs.get((k, t))
            if z is None or len(z) != 2 or not all(isfinite(x) and 0 <= x <= 70 for x in z):
                raise ValueError(("Missing or invalid official batch pair", k, t))
        result[t] = tuple(Reference.make({k: pairs[k, t][j] for k in members}, weights, highest_is_100=True) for j in (0, 1))
    return result


def evaluate(tier, pair, refs):
    if len(pair) != 2:
        raise ValueError("Two ordered observations required")
    fixed = tuple(band(tier, x) for x in pair)
    positions = tuple(ref.percentile(x) for ref, x in zip(refs[tier], pair, strict=True))
    relative = tuple(band_at(tier, x, p) for x, p in zip(pair, positions, strict=True))
    return Review(tier, tuple(pair), fixed, positions, relative)


def assess(pairs, refs):
    return {key: evaluate(key[1], pair, refs) for key, pair in pairs.items()}


def counts(reviews):
    n = Counter(x.category for x in reviews)
    return {name: n[name] for name in POLICY["categories"]}


def section(rows):
    from .report import table

    if not rows:
        return ""
    tiers = sorted(rows)
    if not all(isinstance(rows[t], Review) and rows[t].tier == t for t in tiers):
        raise ValueError("Expected a review from the matching tier for each pair")
    return "\n".join(
        [
            TITLE,
            "",
            "固定档用正式参照判断两批分数是否跨线。同批档把 A、B 分别与同批的 143 个官方子职比较，观察相对位置是否跨档。两列按 A → B 列出。双重临界表示两列都跨档，方向可以相反。EX 始终按同一分数线判定，复核不改变正式成绩。",
            "",
            *table(
                ("阶段", "固定档线 · 分数与档位", "同批参照 · P 与档位", "复核结论"),
                (rows[t].detail() for t in tiers),
            ),
        ]
    )


EXTRA_FIELDS = ("两批复核", "同批 A 未舍入 P", "同批 A 档位", "同批 B 未舍入 P", "同批 B 档位")


def columns(r):
    if not isinstance(r, Review):
        return ("未复核", "", "", "", "")
    return (r.category, repr(r.positions[0]), r.relative[0], repr(r.positions[1]), r.relative[1])
