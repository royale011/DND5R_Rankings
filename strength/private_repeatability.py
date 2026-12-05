"""Optional held-out batch evidence belonging to the selected private edition."""

from __future__ import annotations

import json
from math import isclose, isfinite

from .changes import Scenario
from .private_edition import selected
from .private_scenarios import numeric
from .storage import ROOT, checksum


def pairs(folder):
    file = folder / "private-repeatability.json"
    if not file.is_file():
        return {}
    doc = json.loads(file.read_bytes())
    basis, limits, edition = selected(folder)
    if (
        doc.get("complete") is not True
        or doc.get("edition") != edition
        or doc.get("basis_sha256") != checksum(basis)
        or doc.get("limits_sha256") != checksum(limits)
    ):
        raise ValueError("Private confirmations belong to another numerical edition")
    home = (ROOT / "homebrews").resolve()
    source = (home / doc["observations_file"]).resolve()
    if not source.is_relative_to(home) or checksum(source) != doc["observations_sha256"]:
        raise ValueError("Private confirmation observations changed")
    current = {(r["key"], r["tier"]): r for r in numeric(folder, Scenario.from_dict({}))}
    result = {}
    for row in doc["rows"]:
        key = row["key"], row["tier"]
        if key not in current or key in result:
            raise ValueError(("Unknown or repeated private confirmation", key))
        expected = current[key]
        if any(
            not isclose(row[name], expected[name], rel_tol=0, abs_tol=1e-10)
            for name in ("score", "continuous")
        ):
            raise ValueError(("Private confirmation score mismatch", key))
        pair = tuple(row["pair"])
        if (
            len(pair) != 2
            or not all(isfinite(x) for x in pair)
            or not min(pair) - 1e-8 <= expected["continuous"] <= max(pair) + 1e-8
        ):
            raise ValueError(("Invalid private confirmation pair", key))
        result[key] = pair
    return result


def reviews(folder):
    """Compare private subjects to the signed PUBLIC cohorts of the bound edition."""
    from .batch_review import assess
    from .repeatability import paired_references
    from .runtime import data_folder
    from .percentiles import REFERENCE_ID, REFERENCE_FILE
    from tools.ranking_scale import SCORE_VERSION

    raw = pairs(folder)
    if not raw:
        return {}
    pointer = json.loads((folder / "private-current.json").read_bytes())
    source = json.loads((folder / "private-repeatability.json").read_bytes())
    if any(
        doc.get("score_format") != SCORE_VERSION or doc.get("percentile_reference") != REFERENCE_ID
        for doc in (pointer, source)
    ) or pointer.get("percentile_reference_sha256") != checksum(REFERENCE_FILE):
        raise ValueError("Mismatched private score or percentile reference")
    parent = data_folder(version=pointer["public_parent_edition"])
    if checksum(parent / "score-basis.sqlite3") != pointer["parent_basis_sha256"]:
        raise ValueError("Unmatched public parent of private confirmations")
    return assess(raw, paired_references(parent))
