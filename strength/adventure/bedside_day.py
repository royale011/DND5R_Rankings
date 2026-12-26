"""Keep six policies separate even if they happen to pick up the same key."""

import json
import lzma
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from strength.adventure import refuge_check
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle

if __package__:
    from . import bedside_return as resume
else:
    import bedside_return as resume

base = resume.trial
PUBLIC = ROOT / "docs/work-notes/bedside-day-20261226"
CODE = "8083c9b696aec5739a42bcaef3838a3f0165c266909ae7ac6180b17dcf888cdf"
TAPE = "routes.jsonl.xz"


def pulse(hp):
    """One save and one shared roll. This is not the chance of mission success."""
    require(type(hp) is int and 0 < hp <= 45, "invalid target")
    freq = Counter({0: 1})
    for _ in range(5):
        roll = Counter()
        for prev, n in freq.items():
            for k in range(1, 9):
                roll[prev + k] += n
        freq = roll
    return Fraction(
        sum(n for points, n in freq.items() if points >= hp) * 15, 20 * 8**5
    )


def check(initial, v):
    require(
        v["q"] == initial["q"]
        and v["code"] == CODE
        and v["driver"] == base.DRIVER
        and not v["rankEligible"],
        "wrong return",
    )
    return continue_route(initial, v)


def continue_route(initial, v):
    require(
        all(
            v[k][: len(initial[k])] == initial[k]
            for k in ("turns", "branch", "spells", "salvos")
        )
        and v["relief"]["log"][: len(initial["relief"]["log"])]
        == initial["relief"]["log"],
        "changed contact",
    )
    refuge_check.patient(v)
    refuge_check.gates(v)
    log = v["relief"]["log"]
    pulse_events = [z for z in log if z["kind"] == "relief-turn"]
    require(
        [z["left"] for z in pulse_events] == list(range(2, 2 - len(pulse_events), -1))
        and v["relief"]["channel"] == 3 - len(pulse_events) >= 0,
        "unearned channel",
    )
    clocks = [z["at"] for z in log if z["kind"] == "relief-read"]
    require(len(clocks) == 1 and clocks[0] >= base.WAKE, "unread clue")
    before = refuge_check.stage(v, "before return")
    person = before["positions"][1]
    require(
        before["at"] >= clocks[0] and person["at"] == "area31" and person["hp"] > 0,
        "no able responder",
    )
    (place,) = [e for e in log if e["kind"] == "relief-sight"]
    require(
        place["at"] >= before["at"] + 6
        and "west-0" not in place["targets"]
        and all(k != "west-0" for k in place["positions"]),
        "phantom guard",
    )
    # Entry centre may be occupied by another fallen creature, so the
    # final step can lead to the next free landing. Reserve the other bodies.
    require(
        place["entry"] in ([0, 0, 0], [0, 5, 0], [0, -5, 0])
        and all(
            v == place["entry"] if k == "cleric" else v != place["entry"]
            for k, v in place["positions"].items()
        ),
        "occupied destination",
    )
    stages = {j["stage"]: j for j in v["branch"]}
    if "rescued" in stages:
        record = stages["rescued"]
        require(
            record["positions"][3]["hp"] > 0
            and record["key"]["holder"] == "cleric"
            and any(
                t[1:5] == ["cleric", "take", "free", "rebel-key"]
                and place["at"] <= t[0] <= record["at"]
                for t in v["turns"]
            )
            and any(
                t[1:5] == ["cleric", "cast-healing-word", "bonus", "rogue"]
                and place["at"] <= t[0] <= record["at"]
                for t in v["turns"]
            ),
            "unpaid rescue",
        )
    if v["passed"]:
        require(
            v["proof"]
            and v["proof"]["key"] == "rebel-key"
            and v["proof"]["custodian"] == "follow-lead"
            and v["proof"]["at"] == v["at"]
            and v["key"]["holder"] == "follow-lead"
            and "all present" in stages
            and "ward contacted" in stages
            and any(t[2:5] == ["give", "free", "follow-lead"] for t in v["turns"]),
            "unpaid transfer",
        )
    return place


def table(folder, history):
    result = []
    tags = set()
    with lzma.open(folder / TAPE) as f:
        for old in resume.initial(history):
            q = old["q"]
            k = q["lane"], q["retry"], q["searchAfter"], q["bed"], q["aid"]
            require(k not in tags, "double opportunity")
            tags.add(k)
            played = resume.active(old)
            arrival = None
            current = old
            if played:
                current = json.loads(next(f))
                arrival = check(old, current)
            statuses = {y["stage"] for y in current["branch"]}
            seals = len(current["halted"])
            through = int(current["passed"])
            require(
                0 <= seals <= 2 and (played or not (seals or through)),
                "borrowed result",
            )
            initial = refuge_check.stage(current, "found at bedside")
            final = current["final"]
            due = int(
                any(v["kind"] == "lost-stability" for v in current["relief"]["bedside"])
            )
            result.append(
                {
                    "grid": k[0],
                    "retry": k[1],
                    "delay": k[2],
                    "guard": k[3],
                    "aid": k[4],
                    "contact": initial["at"],
                    "lostWake": due,
                    "returned": int(played),
                    "entry": arrival["at"] if arrival else "",
                    "read": sum(t[2] == "ward-read" for t in current["turns"]),
                    "reunited": int("all present" in statuses),
                    "helped": int("rescued" in statuses),
                    "gates": seals,
                    "through": through,
                    "verified": 45 * seals + 10 * through,
                    "clericHP": final[1]["hp"],
                    "rogueHP": final[3]["hp"],
                    "clericDead": int(final[1]["dead"]),
                    "partyDead": sum(int(x["dead"]) for x in final),
                    "channelLeft": current["relief"]["channel"],
                    "slotsLeft": sum(current["actors"][1][2]),
                    "end": current["at"],
                    "stop": current["stop"]
                    or ("delivered" if seals == 2 and through else "partial-handoff"),
                    "rankEligible": False,
                }
            )
        require(not f.read(1) and len(tags) == 108, "missing party")
    return result


def meta(out, history):
    return {
        "driver": base.DRIVER,
        "version": CODE,
        "prior": sha((history / "evidence.json").read_bytes()),
        "history": sha((out / TAPE).read_bytes()),
        "rankEligible": False,
        "sources": [
            sha(Path(f).read_bytes())
            for f in (__file__, resume.__file__, refuge_check.__file__)
        ],
    }


def publish(raw, history, out):
    base.verify(history)
    d = resume.edition(raw)
    require(
        d.name == CODE
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "mismatched or unsafe",
    )
    verify_bundle(d, CODE)
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for z in resume.initial(history):
            if resume.active(z):
                f.write(
                    encode(
                        json.loads(
                            (
                                raw / resume.identifier(d) / (digest(z["q"]) + ".json")
                            ).read_bytes()
                        )
                    )
                    + b"\n"
                )
    rows = table(out, history)
    (out / "evidence.json").write_bytes(
        encode(meta(out, history) | {"table": save(out, "delivery", rows)}) + b"\n"
    )


def verify(folder=PUBLIC, history=base.PUBLIC):
    manifest = json.loads((folder / "evidence.json").read_bytes())
    rows = table(folder, history)
    require(
        manifest
        == meta(folder, history)
        | {
            "table": [
                "delivery.csv",
                len(rows),
                sha((folder / "delivery.csv").read_bytes()),
            ]
        }
        and data(folder / "delivery.csv")
        == [{k: str(v) for k, v in x.items()} for x in rows],
        "different results",
    )
    return len(rows)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
