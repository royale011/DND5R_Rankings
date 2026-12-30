"""Exact, conditional summaries of existing matched observations, without taking any new actions."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

if __package__:
    from .intervention_opening import opening, reference
else:
    from intervention_opening import opening, reference

BASE = "Cleric"
LIFE = "Cleric/Life Domain/XPHB"
PAGES = Path(__file__).resolve().parents[2] / "docs/work-notes/life-20261230"


def read(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


def unique(rows, size):
    out = {}
    for key, v in rows:
        require(key not in out, "duplicate condition")
        out[key] = v
    require(len(out) == size, "incomplete series")
    return out


def clock():
    proof = dict(
        key="stored-use",
        uses="grand",
        usedAt=20,
        rests=0,
        proof="only-faces-missing",
        noLaterUse=True,
    )
    tree = opening(level=20, history=proof)
    results = []
    for n in range(9):
        at = tree.advance(n)
        ready = at.readiness()
        require(
            ready == sum(z.weight for z in at.branches if "ordinary" in z.options(20)),
            "usage authority",
        )
        results.append(
            dict(
                completed=n,
                cases=len(at.branches),
                ready=str(ready),
                counts=[sum(z.left == k for z in at.branches) for k in range(9)],
            )
        )
    return results


def project(ready, cold, others, metric, n, slots):
    mixed = opening(level=20)
    require(
        all(type(v) in (str, int) for c in (ready, cold, others) for v in c.values()),
        "rounded counts",
    )

    def result(row):
        require(F(row[slots]) == n, "weight or trial count")
        return [
            F(row[metric]),
            F(row.get("grand", 0)),
            F(row.get("intervention", row.get("own", 0))),
        ]

    yes, no, ref = map(result, (ready, cold, others))
    require(no[1] == no[2] == ref[1] == ref[2] == 0, "unauthorized intervention")
    blend = [
        mixed.sensitivity(a, b, later_rests=0) for a, b in zip(yes, no, strict=True)
    ]
    return dict(
        n=n,
        ready=list(map(str, yes)),
        cooling=list(map(str, no)),
        reference=str(ref[0]),
        sensitivity=list(map(str, blend)),
        minusReference=[str(F(100, n) * (q[0] - ref[0])) for q in (yes, no, blend)],
    )


def contrast(folder=PAGES):
    riddle = read(folder, "riddle")
    throne = read(folder, "crown")["guarded"]
    ending = read(folder, "decision")["series"]
    originals = dict(
        riddle=digest(riddle), throne=digest(throne), ending=digest(ending)
    )
    require(
        riddle["eligible"] is False
        and throne["rankEligible"] is False
        and ending["rankEligible"] is False
        and throne["geometry"] == {"primary": "square", "quarantined": {}}
        and ending["conditions"] == ["square", "updated", "release"],
        "changed rules or population",
    )
    r = unique(
        (
            ((role, wait, partner, topic, wave), v)
            for role, wait, partner, topic, wave, v in riddle["tables"]
        ),
        120,
    )
    c = unique(
        (
            ((q["role"], q["opening"], q["grid"], q["batch"]), q["counts"])
            for q in throne["tables"]
        ),
        78,
    )
    b = unique(((tuple(k), v) for k, v in ending["results"]), 15)
    rows = []
    for role in (LIFE, BASE):
        for wave in range(3):
            waveKey = ["all", "a", "b"][wave]
            for partner in (0, 1):
                for topic in (
                    "memory",
                    "informed-patron",
                    "unclear-patron",
                    "obscure-reply",
                ):

                    def get(who, due, partner=partner, topic=topic, wave=wave):
                        return r[who, due, partner, topic, wave]

                    rows.append(
                        [
                            "4D",
                            topic,
                            partner,
                            role,
                            waveKey,
                            project(
                                get(role, 0),
                                get(role, 1),
                                get("Ref", None),
                                "arrived",
                                286 if wave else 572,
                                "starts",
                            ),
                        ]
                    )
            for grid in ("square", "alternating"):

                def room(who, opening, grid=grid, batch=str(wave or "all")):
                    return c[who, opening, grid, batch]

                rows.append(
                    [
                        "throne",
                        grid,
                        None,
                        role,
                        waveKey,
                        project(
                            room(role, "ready"),
                            room(role, "cooling"),
                            room("Ref", "control"),
                            "delivered",
                            286 if wave else 572,
                            "mass",
                        ),
                    ]
                )
            rows.append(
                [
                    "4E",
                    "square",
                    None,
                    role,
                    waveKey,
                    project(
                        b[role, 0, waveKey],
                        b[role, 1, waveKey],
                        b["Ref", 0, waveKey],
                        "chime",
                        72 if wave else 144,
                        "started",
                    ),
                ]
            )
    keyed = unique(((tuple(row[:5]), row[5]) for row in rows), 66)
    for (*key, wave), entry in keyed.items():
        if wave != "all":
            continue
        a, d = (keyed[*key, label] for label in ("a", "b"))
        require(
            entry["n"] == a["n"] + d["n"]
            and F(entry["reference"]) == F(a["reference"]) + F(d["reference"]),
            "missing trials",
        )
        for metric in ("ready", "cooling", "sensitivity"):
            require(
                all(
                    F(x) == F(y) + F(z)
                    for x, y, z in zip(entry[metric], a[metric], d[metric], strict=True)
                ),
                "different outcomes",
            )
    return dict(
        rankEligible=False,
        protocol="opening-comparison-1",
        source=originals,
        fields=["confirmed", "wish", "ordinary"],
        referenceRole="Ref",
        coldAndReady="subject only, partner held fixed",
        onlyForUnknownMid20=True,
        rows=rows,
        missingFaces=clock(),
        legacy=reference(),
    )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    with out.open("xb") as stream:
        evidence = contrast()
        stream.write(encode(evidence))
    print(len(evidence["rows"]), digest(evidence))
