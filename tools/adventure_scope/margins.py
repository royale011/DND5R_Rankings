"""Matched time-of-observation contrasts. Only the all-openings panel extends the history."""

from collections import Counter, defaultdict
from csv import DictReader
from fractions import Fraction
from math import prod

import dependencies as dep

from strength.adventure.chain_catalog import require
from strength.adventure.margin_review import LABELS, classify
from strength.storage import ROOT, checksum

PRIOR = ROOT / "docs/work-notes/lily-aid-20261227/history.csv"
STAMP = "be0643a7302833fa4ed2bba63b34a90c6b91b8c651df863ed24514dd05424b7a"
COLUMNS = {"residents": 0, "relic": 2, "team": 4, "message": 7}


def signed_prior():
    require(checksum(PRIOR) == STAMP, "check previous comparisons")
    with PRIOR.open(encoding="utf-8-sig") as f:
        history = list(DictReader(f))
    require(
        len(history) == 2857
        and all(sum(int(v[k]) for k in LABELS) == int(v["n"]) for v in history),
        "wrong history",
    )
    return history


def minus(b, a):
    return (b[0] - a[1], b[1] - a[0])


def pairs(data, sheets):
    sums = defaultdict(Counter)
    for (i, card), r in data.items():
        mass = prod(p[2] for p in dep.select(sheets, i < 96, card))
        for group in ("both", "A" if i % 48 < 24 else "B"):
            values = sums[group, i >= 96, i % 96 < 48]
            values["wt"] += mass
            for k in COLUMNS.values():
                for j in [k, k + 1]:
                    values[j] += mass * r[5][j]
    for (g, is_cleric, alternating), r in sums.items():
        require(r["wt"] == (48 if g == "both" else 24) * dep.S**4, "wrong weights")
    result = []
    flags = Counter()
    for group in ("A", "B", "both"):
        for test, k in COLUMNS.items():
            means = []
            for own in (True, False):
                for alt in (False, True):
                    row = sums[group, own, alt]
                    means.append(tuple(Fraction(row[i], row["wt"]) for i in (k, k + 1)))
            a, b, c, d = means
            first, second = minus(a, c), minus(b, d)
            party, ref = minus(b, a), minus(d, c)
            label = classify(party, ref)
            if group == "both":
                flags[label] += 1
            row = {"batch": group, "axis": test, "direction": label}
            for name, bounds in zip(
                (
                    "party",
                    "partyAlt",
                    "ref",
                    "refAlt",
                    "net",
                    "netAlt",
                    "change",
                    "refChange",
                    "netChange",
                ),
                (*means, first, second, party, ref, minus(party, ref)),
                strict=True,
            ):
                for part, v in zip(("Lo", "Hi"), bounds, strict=True):
                    row[name + part] = str(v)
            result.append(row | {"rankEligible": False})
    return result, flags


def summarize(data, sheets):
    records, flags = pairs(data, sheets)
    prior = signed_prior()
    scopes = "2A/5/member-preparations/square-to-alternating/observed"
    require(not any(r["scope"] == scopes for r in prior), "duplicate loan")
    later = {"scope": scopes, "n": sum(flags.values()), **{k: flags[k] for k in LABELS}}
    return records, prior + [later]
