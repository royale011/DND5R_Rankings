"""2D has two different questions. A kill is not a third term in the day total."""

from fractions import Fraction as F

from .field_profiles import require


def scores(rescued, restored, slain, settled):
    """Return separately scaled results, with None for unfinished endpoints."""
    require(type(rescued) is int and 0 <= rescued <= 3, "invalid rescued count")
    require(
        (type(restored) is bool or restored is None)
        and type(slain) is bool
        and type(settled) is bool,
        "invalid outcome",
    )
    rescue = F(65 * rescued, 3)
    # The specific printed consequence attaches to the death of the leader,
    # even when other defenders or casualties still block the party's return.
    pirates = 100 if slain else 0 if settled else None
    values = {
        "day": None if restored is None else rescue + 35 * restored,
        "pirates": pirates,
    }
    bounds = {"day": (rescue, rescue + 35), "pirates": (0, 100)}
    return {
        k: {"score": v, "low": lo if v is None else v, "high": hi if v is None else v}
        for k, v in values.items()
        for lo, hi in [bounds[k]]
    }


def measure(row):
    b = row["battle"]
    raid = b["combat"]
    slain = bool(raid and raid["slain"])
    settled = bool(row["vane"] is not None or b["status"] == "lost")
    return scores(len(row["victims"]), row["vane"], slain, settled)


def compare(score, reference):
    require(
        score.keys() == reference.keys() == {"day", "pirates"}, "different questions"
    )
    return {
        k: {
            "score": (
                x["score"] - reference[k]["score"]
                if x["score"] is not None and reference[k]["score"] is not None
                else None
            ),
            "low": x["low"] - reference[k]["high"],
            "high": x["high"] - reference[k]["low"],
        }
        for k, x in score.items()
    }


def average(values):
    """Do not drop unknowns from the denominator or assign their lower endpoints as scores."""
    require(values, "empty set")

    def mean(field):
        ns = [x[field] for x in values]
        return None if None in ns else F(sum(ns), len(ns))

    return [mean("score"), mean("low"), mean("high")]
