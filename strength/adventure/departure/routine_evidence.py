"""Recalculate diagnostics from observed, paired packet results. Never authorize grades."""

import csv
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from math import fsum, isclose, isfinite
from pathlib import Path
from statistics import mean

from strength.adventure import portfolio_scan
from strength.adventure.field_profiles import require
from strength.contracts import LEVELS
from strength.storage import ROOT

from .routine_runner import ARMS, SEEDS, get, load, trial
from .salsvault import assignments, cases, evidence


def write_csv(file, rows):
    with file.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def scope(data):
    subjects = portfolio_scan.roster()
    expect = {(k, l) for k, (_, limit) in subjects.items() for l in range(1, limit + 1)}
    require(
        len(data) == len(expect) and {(r["identity"], r["level"]) for r in data} == expect, "roster drift"
    )
    bins = defaultdict(list)
    for r in data:
        k = r["identity"]
        require(
            r["role"] == subjects[k][0]
            and isclose(fsum(c["share"] for c in r["choices"]), 1, abs_tol=1e-8),
            "incorrect census",
        )
        for c in r["choices"]:
            require(
                c["share"] > 0
                and c["alternatives"]
                and all(not a["unclassified"] for a in c["alternatives"]),
                "unclassified input",
            )
        bins[k].append(r)
    out = []
    for k, rows in sorted(bins.items()):
        row = {"identity": k, "levels": len(rows), "role": subjects[k][0]}
        for name in ("read", "ritual", "missile", "familiar", "clair", "listedCost"):
            row[name] = sum(any(a[name] for c in z["choices"] for a in c["alternatives"]) for z in rows)
        out.append(row)
    return out


def evidence_sessions(d):
    require(
        d["rankEligible"] is False and d["rules"] == evidence() and d["cases"] == cases(), "scenario drift"
    )
    roles = assignments()
    require(
        all(d["choices"][k] == v for k, v in roles.items()) and len(set(d["parents"].values())) == 3,
        "substituted opening",
    )
    by = {x["name"]: x for x in d["results"]}
    require(
        set(by) == {c["name"] for c in d["cases"]} and len(by) == len(d["results"]), "missing condition"
    )
    for c in d["cases"]:
        x = by[c["name"]]
        cast = x["cast"]
        if x["alert"]:
            require(
                not x["readBy"] and x["elapsed"] == 6 and c["sentries"] and not c["quiet"],
                "unresolved arrival",
            )
        if x["readBy"] == "wizard":
            require(
                x["until"] >= x["elapsed"] and cast and c["visible"] and c["touch"], "invalid translation"
            )
        if x["readBy"] == "reader":
            require(x["elapsed"] == c["studySeconds"] and c["reader"] and c["visible"], "bad reader")
        if c["budget"] is not None:
            require(x["elapsed"] <= c["budget"], "overspending")
        if cast:
            require(
                cast["actions"] == (101 if x["method"] == "ritual" and not x["alert"] else 1),
                "missed Magic actions",
            )
            require(x["slots"] == [3, 3 - int(x["method"] == "slot")], "wrong price")
        if not c["requested"]:
            require(not cast and not x["elapsed"], "forced side task")
    pet = d["familiars"]
    require(len(pet) == len({(x["prepared"], x["key"]) for x in pet}) == 18, "pet control drift")
    for r in pet:
        require(r["turns"] * 6 == r["elapsed"] - (6 if r["stopped"] else 0), "incomplete familiar audit")
        require(r["consumed"] == int(r["pet"] and r["key"] != "already-serves"), "unpaid familiar")
        if r["route"] == "slot":
            require(r["prepared"] and r["turns"] == 600 and r["slots"] == [3, 2], "illegal slot")
        if r["route"] == "ritual":
            require((r["book"] or r["prepared"]) and r["slots"] == [3, 3], "unreadable ritual")
        if r["key"] == "disrupted":
            require(r["turns"] == 699 and r["remaining"] == 1 and not r["pet"], "interrupted completion")
    return {"entries": len(by), "familiarCases": len(pet)}


def series(data):
    require(
        data["rankEligible"] is False and data["samples"] == 128 and tuple(data["seeds"]) == SEEDS,
        "wrong batch",
    )
    raw = load(ROOT / "docs/work-notes/wizard-options-20261218/observations.json.gz")
    originals = {x["index"]: x for x in raw if not x["added"]}
    require(len(originals) == 1180 and len(data["groups"]) == 180, "different panel")
    total = defaultdict(Counter)
    counts = Counter()
    payments = Counter()
    profiles = 0
    members = set()
    for grp in data["groups"]:
        ids = {(r["identity"], r["level"]) for r in grp["openings"]}
        require(len(ids) == 1, "mixed cohort")
        who, l = next(iter(ids))
        require((who, l) not in members, "duplicate cohort")
        members.add((who, l))
        ref = data["references"][str(l)]
        require(len(ref) == 20 and all(0 <= x <= 1 + 1e-8 for x in ref), "invalid reference")
        required = set()
        for r in grp["openings"]:
            prior = originals.pop(r["index"])
            require(
                (who, l, r["share"], r["source"])
                == (prior["identity"], prior["level"], prior["share"], prior["profile"]),
                "changed parent",
            )
            require(
                set(r["choices"]) == set(ARMS) and r["bookHash"] == trial.sha(r["actualBook"]),
                "incomplete record",
            )
            for label, x in r["choices"].items():
                n = x["profileHash"]
                required.add(n)
                cells = grp["results"][n]
                require(
                    set(x["ordinary"]) <= set(r["actualBook"])
                    and not set(x["ordinary"]) & set(r["given"])
                    and len(set(x["ordinary"])) == len(x["ordinary"]) == r["capacity"]
                    and len(cells) == 20,
                    "slot drift",
                )
                if label in (
                    "absent",
                    "absentFamiliar",
                    "repack",
                    "interpreter",
                    "quiet",
                    "earlier",
                    "present",
                ):
                    for y, paid in cells:
                        require(
                            not any(
                                k.startswith("paid/")
                                and k.split("/")[1] in r["missing"]
                                and k.split("/")[-1] in ("slot", "ritual", "free", "mastery")
                                for k in paid
                            ),
                            "missing component",
                        )
                counts[label] += int(set(x["ordinary"]) != set(r["original"]))
                for j, (a, costs) in enumerate(cells):
                    require(isfinite(a) and 0 <= a <= 1 + 1e-8, "invalid outcome")
                    if label in ("repack", "quiet", "interpreter", "absentFamiliar", "earlier", "focus"):
                        require(not costs.get("familiar/candidate"), "unearned scout")
                    for token, npaid in costs.items():
                        payments[label, token] += npaid
                    total[who, l, label][j] += r["share"] * 100 * (a - ref[j])
            for a, b in [
                ("repack", "present"),
                ("focus", "focusPet"),
                ("legacy", "absent"),
                ("absent", "absentFamiliar"),
            ]:
                require(r["choices"][a]["ordinary"] == r["choices"][b]["ordinary"], "confounded arm")
        require(
            required == grp["results"].keys()
            and isclose(fsum(r["share"] for r in grp["openings"]), 1, abs_tol=1e-8),
            "not a matched set",
        )
        profiles += len(required)
    require(not originals and len(members) == 180, "incomplete results")
    return total, dict(changed=dict(counts), uniqueWithinGroups=profiles), payments


def summarize(work, out):
    require(not out.is_relative_to(ROOT), "external destination only")
    out.mkdir()
    census = scope(load(work / "census.json.gz"))
    state = evidence_sessions(get(work / "salsvault.json"))
    from .controls_report import rows as controls
    from .controls_report import runtime_receipts

    packet = load(work / "observations.json.gz")
    total, meta, paid = series(packet)
    meta.update(controls(work, packet, write_csv, out), **runtime_receipts(work))
    from . import seagrow_report

    write_csv(out / "seagrow.csv", seagrow_report.summarize(work))
    write_csv(out / "gifts.csv", list(seagrow_report.award_rows(work)))
    write_csv(out / "scope.csv", census)
    names = sorted({k[0] for k in total})
    rows = []
    local = []
    for t, (low, high) in enumerate(LEVELS, 1):
        for who in names:
            for l in range(low, high + 1):
                for j in range(20):
                    local.append(
                        dict(
                            tier=t,
                            level=l,
                            identity=who,
                            day=str(t) + "ABCDE"[j // 4],
                            team=("mixed", "bard")[j % 4 // 2],
                            seed=SEEDS[j % 2],
                            **{k: total[who, l, k][j] for k in ARMS}
                        )
                    )
        for side, rep in [("both", 0), ("mixed", 0), ("bard", 0), ("both", 1), ("both", 2)]:
            for k in range(5):
                cells = [
                    x
                    for x in local
                    if x["day"] == str(t) + "ABCDE"[k]
                    and (side == "both" or x["team"] == side)
                    and (not rep or x["seed"] == SEEDS[rep - 1])
                ]
                row = dict(day=str(t) + "ABCDE"[k], team=side, batch=rep)
                for label in ARMS:
                    row[label] = mean(z[label] for z in cells)
                row.update(
                    petBefore=row["absent"] - row["absentFamiliar"],
                    petAfter=row["present"] - row["repack"],
                    repackGain=row["repack"] - row["absentFamiliar"],
                    glass=row["focus"] - row["repack"],
                    combined=row["focusPet"] - row["repack"],
                    interaction=row["focusPet"] - row["focus"] - row["present"] + row["repack"],
                )
                rows.append(row)
    write_csv(out / "days.csv", rows)
    write_csv(out / "local.csv", local)
    write_csv(out / "activity.csv", [dict(arm=k, event=ev, count=n) for (k, ev), n in sorted(paid.items())])
    meta.update(state)
    meta["roster"] = {
        k: dict(identities=sum(int(x[k] > 0) for x in census), levels=sum(x[k] for x in census))
        for k in ("familiar", "listedCost", "clair", "read", "missile", "ritual")
    }
    files = [
        "salsvault.json",
        "census.json.gz",
        "observations.json.gz",
        "controls.json.gz",
        "manifest.json",
        "survey.json",
        "prior-cave.json.gz",
        "seagrow.json.gz",
    ]
    paths = (
        list(Path(__file__).parent.glob("*.py"))
        + list(Path(__file__).parent.glob("*.mjs"))
        + [Path(__file__).parent / "salsvault_pins.json"]
    )
    paths += [
        ROOT / "strength/adventure" / n
        for n in (
            "fungi.mjs",
            "fungi_edition.py",
            "fungi_turns.mjs",
            "fungi_gift.mjs",
            "fungi_goals.mjs",
            "objectives.mjs",
            "card_contracts.mjs",
            "current_contracts.mjs",
        )
    ]
    meta.update(
        sources={f.name: digest(f) for f in sorted(paths)},
        rankEligible=False,
        seeds=SEEDS,
        samples=128,
        inputs={k: digest(work / k) for k in files},
        derived={f.name: digest(f) for f in sorted(out.glob("*.csv"))},
    )
    (out / "report.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(meta["roster"], state)


if __name__ == "__main__":
    summarize(*(Path(k).resolve() for k in sys.argv[1:]))
