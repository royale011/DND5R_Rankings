"""Two independent batches of within-itinerary 2D controls. No population mixture."""

import argparse
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import storm_cove_edition
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

ADDRESS = "dbb74fe76875e1f4143fa55a3562b22d5df0cd5fb2d6287687a905c53efb031c"
NATIVE = "0adfa6a8842c57775e40581d10cc609f1f7dc070d8e3b2268cccd1024a39bd17"
NODE = Path(__file__).with_suffix(".mjs")
FIRST = (520181, 563381)
SIZE = 32
PARTY = ["wizard", "cleric", "warlock", "rogue"]


def require(value, reason):
    if not value:
        raise ValueError(reason)


def design():
    def case(*, caster="available", scouting="none", rest=True, explore=False, **world):
        return {
            "world": world,
            "itinerary": {"caster": caster, "scouting": scouting, "rest": rest, "explore": explore},
        }

    locks = {"opening": "locks", "study": "survey"}
    clue = {"study": "report"}
    return {
        "direct": case(),
        "direct-no-rest": case(rest=False),
        "round-two": case(collapseRound=2),
        "round-four": case(collapseRound=4),
        "no-bars": case(crowbars=False),
        "exposed-approach": case(entrance="exposed"),
        "exposed-door": case(sideDoor="exposed"),
        "blind-sight": case(b13Cover="three-quarters"),
        "no-survey": case(survey=False),
        "visit-side-room": case(survey=False, explore=True),
        "rain": case(prepareWater=True),
        "swap": case(field=locks, caster="wizard"),
        "swap-no-book": case(field={**locks, "book": "lodging"}, caster="wizard"),
        "swap-no-rest": case(field=locks, rest=False, caster="wizard"),
        "substitute": case(field={**locks, "book": "lodging"}),
        "scout-tools": case(field=clue, scouting="report"),
        "scout-tools-no-rest": case(field=clue, scouting="report", rest=False),
        "scout-silent": case(field=clue, scouting="silent"),
        "scout-spell": case(field=clue, tools=False, scouting="report"),
        "spell-silent": case(field=clue, tools=False, scouting="silent"),
        "spell-no-book": case(field={**clue, "book": "lodging"}, tools=False, scouting="report"),
        "spell-no-rest": case(field=clue, tools=False, scouting="report", rest=False),
        "precaution": case(field={"opening": "locks"}, tools=False),
    }


def plan():
    return {
        "scope": "one fixed party, conditional observations only",
        "rankEligible": False,
        "edition": ADDRESS,
        "native": NATIVE,
        "first": list(FIRST),
        "size": SIZE,
        "conditions": design(),
        "program": {p.name: sha(p.read_bytes()) for p in (NODE, Path(__file__))},
    }


def cases():
    return [
        {"label": label, "world": {**c["world"], "seed": seed}, "itinerary": c["itinerary"]}
        for first in FIRST
        for seed in range(first, first + SIZE)
        for label, c in design().items()
    ]


def check(request, trial):
    proof = trial["proof"]
    require(
        trial == {**request, "proof": proof} and proof["rankEligible"] is False, "wrong task or condition"
    )
    require(
        set(proof["saved"]) <= {"pinned", "unconscious", "kitchen"}
        and all(x[1] < proof["collapse"] for x in proof["saved"].values()),
        "unverified rescue",
    )
    require(proof["vane"] is None or type(proof["vane"]) is bool, "missing or bad vane outcome")
    require((proof["vane"] is None) == bool(proof["gaps"]), "mistaken gap status")
    require(
        proof["rest"] in ([], PARTY) and (not proof["rest"] or request["itinerary"]["rest"]), "extra rest"
    )
    short = [t for t in proof["study"] if t["window"] == "short-rest"]
    require(len(short) == int(bool(proof["rest"])), "no matching study window")
    if short and short[0]["choice"]:
        t = short[0]
        require(
            t["readable"]
            and (
                (t["choice"] == ["Knock", "Dimension Door"] and t["survey"])
                or (
                    t["choice"] == ["Invisibility", "Knock"]
                    and proof["report"]
                    and proof["report"]["actionId"] == t["report"]
                    and proof["report"]["at"] < t["at"]
                )
            ),
            "unearned exchange",
        )
    for who, amounts in proof["slots"].items():
        used = [0] * len(amounts)
        for _, _, payer, spell, rank in proof["payments"]:
            if payer == who:
                require(
                    (who, spell, rank)
                    in [
                        ("cleric", "Create or Destroy Water", 3),
                        ("wizard", "Knock", 2),
                        ("wizard", "Dimension Door", 4),
                        ("warlock", "Dimension Door", 5),
                    ],
                    "unknown payment method",
                )
                used[rank - 1] += 1
        require(used == amounts, "slot balance did not reconcile")
    travel = [p for p in proof["payments"] if p[3] == "Dimension Door"]
    if proof["vane"]:
        require(
            set(proof["installed"]) == set(proof["taken"]) == {"B6-gem", "B13-gem"}
            and all(proof["taken"][k][1] < e[1] < proof["deadline"] for k, e in proof["installed"].items()),
            "not physically installed",
        )
        require(
            len(proof["opened"]) == 2
            and len(travel) == 2
            and all(p[3] == "Dimension Door" and p[2] == proof["caster"] for p in travel),
            "unproved transit",
        )
    if proof["sounds"]:
        require(
            proof["vane"] is None
            and (
                (
                    proof["sounds"][0]["target"] == "B5"
                    and proof["lock"] == "unlocked"
                    and not proof["opened"]
                    and proof["lockedInside"]
                )
                or (
                    proof["sounds"][0]["target"] == "B6"
                    and proof["lock"] == "open"
                    and len(proof["opened"]) == 1
                    and not proof["lockedInside"]
                )
            )
            and len(proof["sounds"]) == len(proof["knocks"]) == 1
            and proof["sounds"][0]["rangeFt"] == 300,
            "mistaken sound outcome",
        )
    rescued = len(proof["saved"])
    earned = Fraction(13 * rescued, 60) + (Fraction(7, 20) if proof["vane"] else 0)
    return {
        "label": request["label"],
        "seed": request["world"]["seed"],
        "rescued": rescued,
        "lower": str(earned),
        "upper": str(earned + (Fraction(7, 20) if proof["vane"] is None else 0)),
        "witness": digest(proof),
        "vane": proof["vane"],
        "stop": proof["stop"],
        "caster": proof["caster"],
        "b6": "B6-gem" in proof["taken"],
        "b13": "B13-gem" in proof["taken"],
        "report": bool(proof["report"]),
        "swap": short[0]["choice"][1] if short and short[0]["choice"] else None,
        "knock": bool(proof["knocks"]),
        "gap": bool(proof["gaps"]),
        "alarm": proof["alarm"],
        "shortRest": bool(proof["rest"]),
    }


def summarize(records):
    rows = [check(c, r) for c, r in zip(cases(), records, strict=True)]
    # Hold the pre-briefing fire constant whenever its inputs coincide.
    starts = {}
    arrivals = {}
    for row, record in zip(rows, records, strict=True):
        w = record["world"]
        key = (row["seed"], w.get("collapseRound", 3), w.get("crowbars", True), w.get("prepareWater", False))
        if row["label"] in ("scout-tools", "scout-silent", "scout-spell", "spell-silent"):
            match = (row["seed"], w.get("tools", True))
            legs = [h[1:] for h in record["proof"]["journeys"] if h[3] == "rest-stop"]
            require(legs == arrivals.setdefault(match, legs), "inconsistent rendezvous times")
        snapshot = record["proof"]["saved"]
        require(starts.setdefault(key, snapshot) == snapshot, "changed rescue history before briefing")

    def counts(group):
        result = {"runs": len(group)}
        for key in ["rescued", "vane", "caster", "swap", "stop"]:
            result[key] = dict(Counter(str(r[key]) for r in group))
        for key in ["b6", "b13", "report", "knock", "gap", "alarm", "shortRest"]:
            result[key] = sum(r[key] for r in group)
        for key in ["lower", "upper"]:
            result[key] = str(sum(Fraction(r[key]) for r in group) / len(group))
        return result

    groups = {}
    for key in design():
        group = [r for r in rows if r["label"] == key]
        groups[key] = {**counts(group), "batches": [counts(group[:SIZE]), counts(group[SIZE:])]}
    return {"plan": plan(), "count": len(rows), "observations": digest(rows), "groups": groups}, rows


def execute(work, workers):
    work = work.resolve()
    require(
        not work.exists() and not work.is_relative_to(ROOT), "new work directory outside repository required"
    )
    work.mkdir(parents=True)
    current = plan()
    write(work / "plan.json", encode(current))
    folder = storm_cove_edition.build(work)
    verify_bundle(folder, ADDRESS)
    verify_bundle(work / NATIVE, NATIVE)
    tasks = cases()
    jobs = [
        Job(
            str(i),
            ["node", "--v8-pool-size=1", str(NODE), str(folder), encode(tasks[i : i + 4]).decode()],
            cwd=ROOT,
            timeout=220,
            env={"UV_THREADPOOL_SIZE": "1"},
        )
        for i in range(0, len(tasks), 4)
    ]
    records = []
    for job, res in zip(jobs, run_jobs(jobs, workers=workers), strict=True):
        require(
            res.key == job.key
            and not (res.error or res.timed_out or res.stdout_truncated or res.exitcode != 0),
            (job.key, res.error, res.stderr.decode(errors="replace")[-600:]),
        )
        records.extend(map(json.loads, res.stdout.splitlines()))
    write(work / "observations.jsonl", b"".join(encode(r) + b"\n" for r in records))
    verify_bundle(folder, ADDRESS)
    verify_bundle(work / NATIVE, NATIVE)
    report, rows = summarize(records)
    require(
        report["plan"] == current and (work / "plan.json").read_bytes() == encode(current), "changed inputs"
    )
    write(work / "verdicts.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    write(work / "report.json", encode(report) + b"\n")
    return digest(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--workers", type=int, default=1)
    args = cli.parse_args()
    print(execute(args.work, args.workers))
