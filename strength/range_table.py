"""Render verified score ranges without placing overlapping results in a total order."""

from fractions import Fraction as F
from functools import lru_cache

from . import bands, percentiles
from .score_ranges import Reading, Span, check, standings


@lru_cache(1)
def members():
    entries = percentiles.approved()[0]["official_subclasses"]
    pool = {r["identity"]: r["class"] for r in entries}
    check(
        len(pool) == len(entries) == 143 and len(set(pool.values())) == 13,
        "wrong official roster",
    )
    return tuple(percentiles.class_weights(pool).items())


def relative(identity, tier, score, reference):
    """An outer bound on position within *one* confirmation batch.

    Vary the other official scores in the adverse direction. If this
    subject is in the reference, compare its own value with itself.
    """
    mass = dict(members())
    check(
        set(reference) == set(mass)
        and isinstance(score, Span)
        and all(
            isinstance(v, Span) and 0 <= v.low <= v.high <= 70
            for v in (*reference.values(), score)
        )
        and reference.get(identity, score) == score,
        "incomplete or different reference",
    )

    def position(q, attr):
        values = {
            name: q if name == identity else getattr(raw, attr)
            for name, raw in reference.items()
        }
        if q >= max(values.values()):
            return F(100)
        return F(
            50 * sum(mass[k] * ((v <= q) + (v < q)) for k, v in values.items()),
            sum(mass.values()),
        )

    rank = Span(position(score.low, "high"), position(score.high, "low"))
    low = bands.band_at(tier, float(score.low), float(rank.low))
    high = bands.band_at(tier, float(score.high), float(rank.high))
    return rank, low if low == high else None


def rows(cohort):
    """A table is for one edition, subject type and tier. Names order the display only."""
    check(
        cohort
        and all(isinstance(r, Reading) for r in cohort.values())
        and len({r.tier for r in cohort.values()}) == 1,
        "mixed tiers",
    )
    placement = standings({who: q.score for who, q in cohort.items()})
    # In particular, never collapse a chain of overlaps into an equality group.
    for who in sorted(cohort, key=lambda k: (placement[k].first, k)):
        entry = cohort[who]
        pos = placement[who]
        yield {
            "综合档位": entry.grade or "待定",
            "身份": who,
            "Tier": entry.tier,
            **entry.public(),
            "先后": pos.label,
            "确定高于本席": pos.first - 1,
            "确定低于本席": len(cohort) - pos.last - pos.equal,
            "并列待定人数": pos.unresolved,
            "同分人数": pos.equal,
            "下界": str(entry.score.low),
            "上界": str(entry.score.high),
            "官方同阶P下界": str(entry.percentile.low),
            "官方同阶P上界": str(entry.percentile.high),
        }


def compare(table, left, right):
    check(
        left != right
        and left in table
        and right in table
        and table[left].tier == table[right].tier,
        "select two members of the same cohort",
    )
    return table[left].score.versus(table[right].score)
