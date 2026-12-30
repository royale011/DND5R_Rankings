"""Whole-batch distance decision. Keep geometry failures separate from missing evidence."""

from .field_profiles import require

MODES = ("square", "alternating")


class RangeConflict(ValueError):
    """Two measurements inside a single ruleset disagree."""


def consistent(condition, message):
    if not condition:
        raise RangeConflict(message)


def choose(batches, audit):
    """Check *both* full replays. Never select a rule per cast or by outcome.

    A damaged record, unproved plan or unsupported encounter is not a
    geometry conflict. The caller must check provenance and paired inputs
    before this point. A failed alternate cannot serve as a fallback.
    """
    require(set(batches) == set(MODES), "two measurement runs required")
    first, second = MODES
    require(
        batches[first] and batches[first].keys() == batches[second].keys(),
        "incomplete paired replay",
    )
    faults = {}
    for mode in MODES:
        for key, row in batches[mode].items():
            try:
                audit(mode, key, row)
            except RangeConflict as error:
                faults.setdefault(mode, []).append([key, str(error)])
    if second in faults:
        raise RangeConflict(
            "comparison failed, review both runs: " + str(faults[second][0])
        )
    return {"primary": second if faults else first, "quarantined": faults}
