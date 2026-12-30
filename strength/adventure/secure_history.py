"""Read only earlier cases with person-level evidence and an actually replayed reserve."""

import csv
from collections import defaultdict

from strength.storage import ROOT

from . import seagrow_blackout_report as spores
from . import secure_pairs as pairs
from .chain_catalog import require
from .live_pilot import sha

DATA = ROOT / "docs/work-notes"
ARCHIVE = DATA / "adventure-policy-evidence"
GATE = ARCHIVE / "survival-pairs-20261214"
AFTER = ARCHIVE / "aftermath-20261214"
CAVE = DATA / "seagrow-aftercare-20261218"
CODES = {"A": "S", "H": "S", "D": "D", "U": "U", "S": "U", "?": "U"}
OLD = ("1B", "1E", "2A", "2D", "4A", "4D")


def source(path):
    with path.open(encoding="utf-8-sig") as fp:
        yield from csv.DictReader(fp)


def seagrow():
    # A means home. H and E require a verified end to local danger,
    # not merely a living PC or an unused possible exit.
    data = spores.load(CAVE / "events.json.gz")
    require(
        data["parents"] == spores.antecedents()
        and data["rules"] == spores.sim.evidence()
        and not data["rankEligible"]
        and data["paths"] == spores.PATHS
        and data["code"] == {n: sha((spores.HERE / n).read_bytes()) for n in spores.CODE},
        "unapproved cave inputs",
    )
    known = {}
    for seq, (shape, result) in enumerate(zip(spores.sim.inputs(), data["results"], strict=True)):
        require(seq == result["index"], "same label, different cave")
        key = tuple(shape[x] for x in ("panel", "part", "seed", "policy", "geometry"))
        condition = (key, shape["key"], shape["armor"])
        require(condition not in known, "duplicate chamber")
        known[condition] = spores.expand(result, shape)

    def parse(row):
        return pairs.facts(row["states"], {**CODES, "E": "S"})

    for (key, role, armor), branches in known.items():
        if role == "reference":
            continue
        panel, _, _, policy, layout = key
        ref = known[key, "reference", False]
        for posture in ("wait", "fuel"):
            yield (
                "1B",
                "room",
                f"{panel}/{policy}/{layout}/{posture}/{role}/armor{int(armor)}",
                0,
                parse(branches[posture]),
                parse(ref[posture]),
            )


def gate_and_cove():
    for r in source(GATE / "cases.csv"):
        if r["comparison"] != "reference":
            continue
        code = r["card"]
        require(code in ("1E", "2D") and r["rightRole"] == "Ref", "wrong gate or cove")
        outcomes = []
        for side in ("left", "right"):
            state = r[side + "State"]
            require(
                all(
                    (c in "AH") == (v == "Y") and (c == "D") == (v == "N")
                    for c, v in zip(state, r[side + "Outside"], strict=True)
                ),
                "alive is not outside",
            )
            outcomes.append(pairs.facts(state, CODES))
        yield code, r["rule"], r["pace"] + "/" + r["plan"], 1 if code == "1E" else 0, *outcomes


def later():
    for name in ("2A", "4A", "4D"):
        lookup = {}
        for row in source(AFTER / (name + "-cases.csv")):
            key = tuple(row[k] for k in ("rule", "setting", "order", "seed", "secondSeat"))
            require(key not in lookup, "reused relief")
            state = pairs.facts(row["terminal"], CODES)
            require(
                [int(row[k]) for k in ("secure", "dead", "unresolved")]
                == [x.bit_count() for x in (state.safe, state.dead, state.open)],
                "relabelled witness",
            )
            lookup[key] = state
        for (rule, place, plan, seed, role), r in lookup.items():
            if role != "Ref":
                continue
            yield name, rule, place + "/" + plan, 1, lookup[rule, place, plan, seed, "Cleric"], r


def verify_files():
    # Verifies stored prices, line of sight, timing and split/carry receipts.
    from . import aftermath_report, survival_report

    survival_report.verify()
    aftermath_report.verify()


def compare():
    data = defaultdict(pairs.groups)
    for group in (seagrow(), gate_and_cove(), later()):
        for name, mode, tag, who, a, b in group:
            pairs.add(data[name, mode, tag], a, b, who)
    require({k[0] for k in data} == set(OLD), "coverage gap")
    return [
        {"card": name, "rule": mode, "condition": tag, "party": part, **pairs.results(r)}
        for (name, mode, tag), rows in sorted(data.items())
        for part, r in sorted(rows.items())
    ]
