"""Verify the original substitute's spell list and the price of a later round trip."""

import csv
import json
from collections import Counter

from . import attempt_follow as follow
from . import attempt_report as baseline
from . import attempt_trials as trial
from . import split_audit as audit
from . import split_rest as rest
from .field_profiles import require
from .live_pilot import HERE
from .validation import digest, verify_bundle


def groups():
    # Recheck only the cases in which a caster is outside with fewer than
    # two returns left. The other 71 have no proven caster at the entrance.
    with (baseline.PUBLIC / "2D-cases.csv").open(encoding="utf-8-sig") as src:
        wanted = {
            (r["grid"], int(r["seed"]))
            for r in csv.DictReader(src)
            if r["choice"] == "recover-fetch-18"
            and r["ref"] == "0"
            and not r["main"]
            and r["coveDoors"] in ("0", "1")
        }
    index = json.loads((baseline.PUBLIC / "inputs.json").read_bytes())
    for (mode, ref, jobs), spec in zip(trial.groups(), index["groups"], strict=True):
        require(
            spec[:2] == [mode, ref] and digest(jobs) == spec[4],
            "changed original requests",
        )
        selected = [
            q
            for q in jobs
            if q["world"]["situation"]["rescue"] == "fetch"
            and q["world"]["situation"]["delay"] == 18
            and (ref or (mode, q["world"]["seed"]) in wanted)
        ]
        yield mode, ref, spec[7], selected[:1] if ref else selected


def run(engines, workers):
    hours = []
    roles = {}
    for mode, ref, uid, selected in groups():
        version = engines / uid
        verify_bundle(version, uid)
        script = "attempt_party.mjs" if ref else "split_rest.mjs"
        answers = trial.driver.jobs(
            [*trial.driver.NODE, str(HERE / script), str(version)], selected, workers, 2
        )
        if ref:
            (roles[mode],) = answers
        else:
            hours.extend([mode, a] for a in answers)
    return {"hours": hours, "roles": roles}


def inspect(facts):
    original = baseline.old.restore(baseline.PUBLIC)
    require(
        set(facts) == {"hours", "roles"}
        and set(facts["roles"]) == {"square", "alternating"},
        "missing reference probes",
    )
    lines = iter(facts["hours"])
    counts = Counter()
    for mode, ref, _, jobs in groups():
        rows = {
            follow.identifier(r): r
            for kind in ("first", "after")
            for r in original[f"{mode}-{int(ref)}-{kind}"]
        }
        if ref:
            test = facts["roles"][mode]
            bard = test["begin"][2]
            require(
                test["begin"] == test["after"]
                and test["status"] == "absent"
                and test["when"] < audit.raid.NIGHT
                and [v["role"] for v in test["begin"]]
                == ["Ref", "Guard", "Bard", "Guide"]
                and bard["id"] == "warlock"
                and {"Dimension Door", "Polymorph", "Invisibility"}
                <= set(bard["prepared"])
                and "Arcane Eye" not in bard["prepared"],
                "different reserves",
            )
            for label in ("first", "pull"):
                for r in original[f"{mode}-1-{label}"]:
                    require(
                        not r["travel"]
                        and not r["paid"]
                        and r["slots"][2][5] == bard["slots"]
                        and r["knowledge"]["source"] is None
                        and r["port"]["items"][0]["mounted"] is not None
                        and r["port"]["items"][1]["mounted"] is None,
                        "not an observation of the same entry problem",
                    )
                    counts["withoutRoute"] += 1
            continue
        for q in jobs:
            k, v = next(lines)
            seed = q["world"]["seed"]
            r = rows[q["label"], seed, "recover", "fetch", 18]
            wizard = r["slots"][0]
            require(
                mode == k
                and seed == v["seed"]
                and r["battle"]["ending"] == v["ending"]
                and r["rally"]["first"] == v["first"]
                and v["here"] == wizard[6] == "cove"
                and v["hp"] == wizard[2] > 0
                and v["slots"] == wizard[5]
                and v["prepared"]
                and v["holdsBook"]
                and not v["used"]
                and not v["offered"]
                and v["previous"] == 1
                and v["ending"]["at"] + 3600 < audit.raid.NIGHT,
                "wrong wizard or unearned hour",
            )
            available = rest.after(
                wizard[5],
                wizard[4],
                book=True,
                used=False,
                hp=v["hp"],
                uninterrupted=True,
            )
            require(
                sum(v["after"][3:]) == available == sum(v["slots"][3:]) + 1 <= 2,
                "incorrect recovery",
            )
            counts["ifTwo" if available == 2 else "ifOne"] += 1
    require(
        next(lines, None) is None
        and counts == {"withoutRoute": 3840, "ifTwo": 46, "ifOne": 4},
        "incomplete independent evidence",
    )
    return counts
