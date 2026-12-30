"""Marginal strength and adventure readings for paired interval outcomes.

Every measurement is a ``(seed, low, high)`` triple: one actor on one seed with
an exact interval of possible outcomes.  Reports pair measurements by seed,
subtract intervals independently and keep every bit of uncertainty.  No floats,
no weighting, no sorting and no assumptions about correlation are used.
"""

from collections.abc import Mapping
from fractions import Fraction

SEED_LIMIT = 2**32

ZERO = Fraction(0)
ONE = Fraction(1)


def contrast(before, after):
    """Report the paired change of ``after`` against ``before``."""
    first = _read_measurements(before, "before")
    second = _read_measurements(after, "after")
    _check_same_seeds(first, second, "before", "after")
    return _summarise([_difference(second[seed], first[seed]) for seed in first])


def partition(actor_before, ref_before, actor_after, ref_after):
    """Report own, reference, gap and movement readings for one actor."""
    names = ("actor before", "reference before", "actor after", "reference after")
    sources = (actor_before, ref_before, actor_after, ref_after)
    readings = []
    for source, name in zip(sources, names):
        readings.append(_read_measurements(source, name))
    for reading, name in zip(readings, names):
        _check_same_seeds(readings[0], reading, names[0], name)
    actor_first, ref_first, actor_second, ref_second = readings
    seeds = list(actor_first)
    own = [_difference(actor_second[seed], actor_first[seed]) for seed in seeds]
    ref = [_difference(ref_second[seed], ref_first[seed]) for seed in seeds]
    first = [_difference(actor_first[seed], ref_first[seed]) for seed in seeds]
    second = [_difference(actor_second[seed], ref_second[seed]) for seed in seeds]
    change = [_difference(later, earlier) for later, earlier in zip(second, first)]
    return {
        "own": _summarise(own),
        "ref": _summarise(ref),
        "first": _summarise(first),
        "second": _summarise(second),
        "change": _summarise(change),
    }


def _read_measurements(source, name):
    """Collect one measurement iterable into a mapping keyed by seed."""
    measurements = {}
    for record in _iterate(source, name):
        seed, low, high = _read_record(record, name)
        if seed in measurements:
            raise ValueError("%s repeats the seed %s" % (name, seed))
        measurements[seed] = (low, high)
    if not measurements:
        raise ValueError("%s holds no measurement" % name)
    return measurements


def _iterate(source, name):
    """Return a one pass iterator over ``source`` or explain why it fails."""
    if source is None:
        raise ValueError("%s must be an iterable of measurements" % name)
    if isinstance(source, (str, bytes)):
        raise ValueError("%s must not be a string" % name)
    if isinstance(source, Mapping):
        raise ValueError("%s must not be a mapping" % name)
    try:
        return iter(source)
    except TypeError:
        raise ValueError("%s must be an iterable of measurements" % name) from None


def _read_record(record, name):
    """Check one measurement and return its seed with exact bounds."""
    if not isinstance(record, (tuple, list)):
        raise ValueError("%s holds a measurement that is not a tuple or list" % name)
    if len(record) != 3:
        raise ValueError("%s holds a measurement without seed, low and high" % name)
    seed, low, high = record
    _check_seed(seed, name)
    _check_probability(low, "low", name)
    _check_probability(high, "high", name)
    if high < low:
        raise ValueError("%s holds a measurement whose high is below its low" % name)
    return seed, Fraction(low), Fraction(high)


def _check_seed(seed, name):
    """Require an exact, unique range seed."""
    if type(seed) is not int:
        raise ValueError("%s holds a seed that is not an int" % name)
    if not ZERO <= seed < SEED_LIMIT:
        raise ValueError("%s holds a seed outside the unsigned 32 bit range" % name)


def _check_probability(value, field, name):
    """Require an exact unit interval bound."""
    if type(value) not in (int, Fraction):
        raise ValueError("%s holds a %s that is not an int or Fraction" % (name, field))
    if not ZERO <= value <= ONE:
        raise ValueError("%s holds a %s outside the unit interval" % (name, field))


def _check_same_seeds(first, second, first_name, second_name):
    """Require both readings to cover exactly the same seeds."""
    if set(first) != set(second):
        raise ValueError(
            "%s and %s must cover the same seeds" % (first_name, second_name)
        )


def _difference(after, before):
    """Subtract two outcome intervals, taking the extremes independently."""
    return after[0] - before[1], after[1] - before[0]


def _classify(low, high):
    """Name the movement an interval of change guarantees."""
    if low > 0:
        return "up"
    if high < 0:
        return "down"
    if low == 0 and high == 0:
        return "tie"
    return "open"


def _summarise(differences):
    """Turn paired difference intervals into one exact report."""
    counts = {"up": 0, "down": 0, "tie": 0, "open": 0}
    low_total = ZERO
    high_total = ZERO
    for low, high in differences:
        counts[_classify(low, high)] += 1
        low_total += low
        high_total += high
    total = len(differences)
    report = {"n": total}
    report.update(counts)
    report["low"] = low_total / total
    report["high"] = high_total / total
    return report
