"""The unit is one opening under one declared policy, not one die or opportunity."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import grasp_audit as audit
from . import grasp_ledger as ledger
from . import grasp_trials as ordinary
from . import grid_policy as grid
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = ordinary.PUBLIC


def sources():
    hashes = {}
    for language in ("src", "cn"):
        base = ROOT / ("5etools-" + language) / "data"

        def fetch(path, k, base=base):
            return json.loads((base / (path + ".json")).read_bytes())[k]

        def book(name, seq):
            obj = fetch("book/book-" + name, "bookData")[0]["data"][seq[0]]
            for i in seq[1:]:
                obj = obj["entries"][i]
            return obj

        dragon = fetch("bestiary/bestiary-xmm", "monster")[5]
        barb = fetch("class/class-barbarian", "classFeature")
        bard = fetch("class/class-bard", "classFeature")[28]
        ready = fetch("actions", "action")[35]
        dc = book("xdmg", (1, 6, 8))
        if language == "src":
            require(
                "holding a door shut" in str(dc)
                and [dragon["str"], dragon["size"], dragon["hp"]["average"]]
                == [23, ["H"], 195]
                and [barb[i]["name"] for i in (25, 28, 37)]
                == ["Rage", "Danger Sense", "Feral Instinct"]
                and ready["name"] == "Ready"
                and bard["name"] == "Bardic Inspiration",
                "check sources",
            )
        hashes[language] = [
            digest(x)
            for x in (
                book("xphb", (1, 13)),
                dc,
                ready,
                dragon,
                bard,
                *(barb[i] for i in (25, 28, 35, 37, 38)),
                fetch("spells/spells-xphb", "spell")[99],
                fetch("spells/spells-xphb", "spell")[180],
                fetch("actions", "action")[9],
                *[
                    fetch("adventure/adventure-drde-bts", "adventureData")[0]["data"][
                        1
                    ]["entries"][7]["entries"][6]["entries"][i]
                    for i in (12, 13)
                ],
            )
        ]
    return hashes


def chances():
    result = []
    for key, mod, rage in [
        ("Wizard", -1, False),
        ("Ref", 1, False),
        ("Guard", 7, False),
        ("Barbarian", 9, False),
        ("Barbarian", 9, True),
    ]:
        for hard, song in product((False, True), repeat=2):
            total = passed = 0
            for a, b, bonus in product(range(1, 21), range(1, 21), range(1, 11)):
                value = (a if hard == rage else max(a, b) if rage else min(a, b)) + mod
                passed += int(value >= 19 or song and value + bonus >= 19)
                total += 1
            result.append(
                {
                    "seat": key,
                    "modifier": mod,
                    "rage": int(rage),
                    "disadvantage": int(hard),
                    "inspiration": int(song),
                    "passed": passed,
                    "faces": total,
                    "percent": round(100 * passed / total, 4),
                }
            )
    return result


def facts(m, key, q, r):
    phase, role, job, plan, seed = key
    earlier = r.get("first", r)
    before = earlier["prior"]
    exit_state = earlier["after"]
    post = r["after"] if "first" in r else None
    status = (
        post["stage"]
        if post
        else (
            "first-" + exit_state["stage"]
            if exit_state
            else before["last"]["stage"] if "last" in before else "west"
        )
    )
    events = post["events"] if post else []
    check = next((x for x in events if x["op"] == "check"), {})
    hands = post["grasp"] if post else {}
    door = post and post["back"]
    returned = bool(door)
    assessment = (post or {}).get("briefing") or {}
    informed = assessment.get("facts", {})
    again = assessment.get("recheck", {})
    safe = dead = open_room = 0
    entered = bool(post and post["departed"])
    if entered and phase != "escape":
        for u in post["end"]["people"]:
            if u[3]:
                dead += 1
            elif u[1] in audit.HOME:
                safe += 1
            else:
                open_room += 1
    tape = post["tape"] if post else []
    tally = {
        "records": 1,
        "westPending": int(status == "west"),
        "shoreAlert": int(status == "shore-alert"),
        "firstInstalled": int(status == "first-installed"),
        "firstOpen": int(status in ("first-split", "first-lair")),
        "withdrawn": int(post is not None),
        "defer": int(status == "defer"),
        "entered": int(entered),
        "opportunity": int(bool(check)),
        "reaction": int("reaction" in check),
        "captured": int(bool(check.get("passed"))),
        "dropped": int(any(e[2] == "dropped" and audit.D in e[5] for e in tape)),
        "recovered": int(any(x["op"] == "lift" for x in events)),
        "installed": int(status == "installed"),
        "empty": int(status == "empty"),
        "stranded": int(status == "stranded"),
        "onFoot": int(status == "foot-stop"),
        "reachedEntry": int(
            status == "foot-stop" and post["end"]["gems"][1][1] == audit.earlier.SPOT
        ),
        "carriedThroughTurn": int(
            status == "foot-stop"
            and post["end"]["gems"][1][1:] == [audit.earlier.SPOT, hands["rider"]]
        ),
        "paidReturn": int(returned),
        "bardReturn": int(returned and door["who"] == audit.B),
        "casterDown": int(any(x[2:4] == ["down", audit.B] for x in tape)),
        "safe": safe,
        "dead": dead,
        "leftAlive": open_room,
        "shifted": int(any(x["op"] == "step" for x in events)),
        "inspired": int(any(x["op"] == "inspire" for x in events)),
        "heals": sum(x["op"] == "healing" for x in events),
        "reopened": int(again.get("advice", {}).get("usual", False)),
        "spentDie": int(check.get("die") is not None),
        "raged": int(any(x["op"] == "rage" for x in events)),
        "usual": int(assessment.get("advice", {}).get("usual", False)),
        "careful": int(assessment.get("advice", {}).get("careful", False)),
    }
    require(
        tally["westPending"]
        + tally["firstInstalled"]
        + tally["firstOpen"]
        + tally["shoreAlert"]
        + tally["withdrawn"]
        == 1
        and tally["entered"]
        == sum(tally[k] for k in ("installed", "empty", "stranded", "onFoot"))
        and tally["withdrawn"] == tally["entered"] + tally["defer"]
        and safe + dead + open_room == 4 * entered * int(phase != "escape"),
        "incomplete accounting",
    )
    wave = next(
        (
            i + 1
            for i, n in enumerate(ledger.field.STARTS)
            if n <= seed < n + ledger.field.COUNT
        ),
        0,
    )
    require(
        (phase in ("field", "care", "side")) == bool(wave),
        "used a discovery seed for confirmation",
    )
    stats = {
        "grid": m,
        "phase": phase,
        "seat": role,
        "rider": job,
        "plan": plan,
        "seed": seed,
        "wave": wave,
        "stage": status,
        "actual": hands.get("role"),
        "athletics": hands.get("modifier"),
        "loss": informed.get("loss"),
        "afterHeal": informed.get("pilot"),
        "afterExtra": again.get("facts", {}).get("pilot"),
        "backup": informed.get("backup"),
        "checkRound": check.get("turn"),
        "face1": check.get("first"),
        "face2": check.get("second"),
        "inspiration": check.get("die"),
        "returnCaster": door and door["who"],
        "exitAt": exit_state and exit_state["end"]["at"],
        "endAt": post and post["end"]["at"],
        "initial": digest(exit_state),
        "observations": digest(informed),
        "proof": digest(r),
        **tally,
    }
    if phase == "escape" or not entered:
        for field in ("safe", "dead", "leftAlive"):
            stats[field] = None
    return stats, tally


def pair_table(data):
    paired = []
    impact = []
    travel = []
    extensions = []
    sides = []
    originals = set()
    expected = set()
    for (m, phase, role, seat, plan, seed), row in data.items():
        if phase == "field" and plan == "reserve" and row["defer"]:
            expected.add((m, role, seed))
        if phase == "field" and plan == "step" and row["withdrawn"]:
            originals.add((m, role, seed))
        if phase == "side":
            previous = data[m, "field", role, seat, plan, seed]
            require(
                previous["withdrawn"]
                and all(
                    previous[k] == row[k]
                    for k in (
                        "initial",
                        "observations",
                        "afterHeal",
                        "entered",
                        "rider",
                    )
                ),
                "landing affected a prior decision",
            )
            if plan == "step":
                sides.append(
                    {
                        "grid": m,
                        "seat": role,
                        "seed": seed,
                        "eastReact": previous["reaction"],
                        "westReact": row["reaction"],
                        "eastStepped": previous["shifted"],
                        "westStepped": row["shifted"],
                        "eastTook": previous["captured"],
                        "westTook": row["captured"],
                        "eastDelivered": previous["installed"],
                        "westDelivered": row["installed"],
                        "eastDead": previous["dead"],
                        "westDead": row["dead"],
                    }
                )
            continue
        if phase == "care":
            original = data[m, "field", role, seat, "reserve", seed]
            require(
                original["defer"]
                and original["observations"] == row["observations"]
                and original["initial"] == row["initial"],
                "selection beyond the first refusal",
            )
            if plan == "assess":
                control = data[m, phase, role, seat, "wait", seed]
                paid = data[m, phase, role, seat, "treat", seed]
                require(
                    paid["afterExtra"] == row["afterExtra"]
                    and (
                        not row["entered"]
                        or all(
                            row[k] == paid[k]
                            for k in (
                                "stage",
                                "endAt",
                                "dead",
                                "safe",
                                "face1",
                                "face2",
                                "captured",
                            )
                        )
                    ),
                    "changed decision after treatment",
                )
                extensions.append(
                    {
                        "grid": m,
                        "seat": role,
                        "seed": seed,
                        "loss": row["loss"],
                        "first": row["afterHeal"],
                        "extra": row["afterExtra"],
                        "noExtra": control["stage"],
                        "extraAndGo": paid["stage"],
                        "actualChoice": row["stage"],
                        "spent": row["heals"],
                        "proof": row["proof"],
                    }
                )
            continue
        if phase == "escape":
            parent = data[m, "ready", role, seat, "prepare", seed]
            require(row["initial"] == parent["initial"], "changed first trip")
            if plan == "foot":
                west = data[m, phase, role, seat, "west", seed]
                require(
                    all(
                        row[k] == parent[k]
                        for k in (
                            "captured",
                            "face1",
                            "face2",
                            "reaction",
                            "opportunity",
                        )
                    ),
                    "later movement changed the decision",
                )
                travel.append(
                    {
                        "grid": m,
                        "seat": role,
                        "rider": seat,
                        "seed": seed,
                        "eastReaction": parent["reaction"],
                        "westReaction": west["reaction"],
                        "eastPossession": parent["captured"],
                        "westPossession": west["captured"],
                        "eastInstalled": parent["installed"],
                        "westInstalled": west["installed"],
                        "disengaged": row["onFoot"],
                        "walkedToEntry": row["reachedEntry"],
                        "aliveWithGem": row["carriedThroughTurn"],
                        "proof": row["proof"],
                    }
                )
            continue
        baseplan = {"force": "closed", "ready": "pass", "field": "closed"}[phase]
        base = data[m, phase, role, seat, baseplan, seed]
        require(
            base["initial"] == row["initial"]
            and base["observations"] == row["observations"],
            "different withdrawal or information",
        )
        if phase == "field" and plan == "reserve" and row["withdrawn"]:
            alt = data[m, phase, role, seat, "step", seed]
            require(
                row["entered"] == row["usual"]
                and (
                    not row["entered"]
                    or all(
                        row[k] == alt[k]
                        for k in (
                            "stage",
                            "dead",
                            "safe",
                            "leftAlive",
                            "captured",
                            "paidReturn",
                            "endAt",
                            "face1",
                            "face2",
                            "inspiration",
                        )
                    )
                ),
                "the score changed a choice",
            )
        if phase == "ready" and plan in ("tie", "tie-song"):
            std = data[m, phase, role, seat, plan.replace("tie", "prepare"), seed]
            if row["reaction"] or std["reaction"]:
                require(
                    all(
                        row[k] == std[k]
                        for k in (
                            "reaction",
                            "face1",
                            "face2",
                            "inspiration",
                            "captured",
                        )
                    ),
                    "a later tie rewrote the reaction",
                )
        if phase == "force" and role == "Alternate":
            main = data[m, phase, "Barbarian", seat, plan, seed]
            require(
                all(
                    main[k] == row[k]
                    for k in ("stage", "dead", "safe", "captured", "face1", "face2")
                ),
                "alternate career matters",
            )
        if role in ("Wizard", "Barbarian"):
            # Compare by role for the same instruction, or let each side
            # bring its own chosen companion in the fresh policy test.
            sub = data[
                m,
                phase,
                "Ref",
                "guard" if phase == "field" else seat,
                "force" if plan == "quiet" else plan,
                seed,
            ]
            if plan == "quiet":
                continue
            paired.append(
                {
                    "grid": m,
                    "phase": phase,
                    "plan": plan,
                    "seat": role,
                    "rider": seat,
                    "refRider": sub["rider"],
                    "seed": seed,
                    "bothEntered": int(row["entered"] and sub["entered"]),
                    "roleStage": row["stage"],
                    "refStage": sub["stage"],
                    "capturedDiff": (
                        row["captured"] - sub["captured"]
                        if row["entered"] and sub["entered"]
                        else None
                    ),
                    "installedDiff": (
                        row["installed"] - sub["installed"]
                        if row["entered"] and sub["entered"]
                        else None
                    ),
                    "safeDiff": (
                        row["safe"] - sub["safe"]
                        if row["entered"] and sub["entered"]
                        else None
                    ),
                }
            )
        if phase == "field" and plan == "step":
            direct = data[m, phase, role, seat, "direct", seed]
            hard = data[m, phase, role, seat, "strict", seed]
            play = data[m, phase, role, seat, "reserve", seed]
            if row["reaction"] or direct["reaction"]:
                require(
                    all(
                        row[k] == direct[k]
                        for k in ("reaction", "face1", "face2", "captured")
                    ),
                    "reaction after moving",
                )
            impact.append(
                {
                    "grid": m,
                    "seed": seed,
                    "seat": role,
                    "wave": row["wave"],
                    "start": base["stage"],
                    "direct": direct["stage"],
                    "step": row["stage"],
                    "hard": hard["stage"],
                    "usual": play["stage"],
                    "eligible": row["withdrawn"],
                    "changedPosition": row["shifted"],
                    "check": row["opportunity"],
                    "took": row["captured"],
                    "delivered": row["installed"],
                }
            )
    require(
        expected == {(v["grid"], v["seat"], v["seed"]) for v in extensions}
        and len(expected) == len(extensions),
        "missing deferral",
    )
    require(
        originals == {(v["grid"], v["seat"], v["seed"]) for v in sides}
        and len(originals) == len(sides),
        "unmatched landing",
    )
    return {
        "adjacent.csv": csv(sides),
        "care.csv": csv(extensions),
        "pairs.csv": csv(paired),
        "fresh.csv": csv(impact),
        "motion.csv": csv(travel),
    }


def decisions(data):
    """A stopped path keeps all earlier payments, never a guessed safe return."""
    counts = defaultdict(Counter)
    for (m, phase, role, seat, plan, seed), initial in data.items():
        if phase != "field" or plan != "reserve" or not initial["withdrawn"]:
            continue
        push = data[m, phase, role, seat, "step", seed]
        extra = data.get((m, "care", role, seat, "assess", seed))
        require(bool(extra) == bool(initial["defer"]), "late treatment trigger")
        for posture, row, proceed in [
            ("careful", initial, bool(initial["careful"])),
            ("usual", initial, bool(initial["entered"])),
            ("extra", extra or initial, bool((extra or initial)["entered"])),
            ("urgent", push, True),
        ]:
            require(not proceed or row["entered"], "unreplayed action")
            line = {
                "withdrawn": 1,
                "entry": int(proceed),
                "pending": int(not proceed),
                "thirdLevelHeals": row["heals"],
                "delivered": int(proceed and row["installed"]),
                "survivalObserved": 4 * int(proceed),
                "safe": row["safe"] if proceed else 0,
                "dead": row["dead"] if proceed else 0,
                "unresolvedInRoom": row["leftAlive"] if proceed else 0,
            }
            counts[m, role, posture].update(line)
    return csv(
        [
            {"grid": m, "seat": role, "posture": posture, **line}
            for (m, role, posture), line in counts.items()
        ]
    )


def render(index, batches):
    work = {m: {} for m in grid.MODES}
    for m, key, q, r in ledger.unpack(index, batches):
        require(key not in work[m], "repeated opening")
        work[m][key] = (q, r)
    union = set().union(*work.values())

    def verify_case(m, key, value):
        if value is not None:
            audit.verify(m, key, *value)

    choice = grid.choose(
        {m: {k: v.get(k) for k in sorted(union)} for m, v in work.items()}, verify_case
    )
    details = {}
    summary = defaultdict(Counter)
    waves = defaultdict(Counter)
    restored = 0
    source = ordinary.previous.PUBLIC
    pool = list(map(json.loads, (source / "pool.jsonl").read_bytes().splitlines()))
    original = {
        (m, ref, seed): (pool[i][1], pool[j])
        for m, ref, arm, plan, seed, _, i, j in map(
            json.loads, (source / "healed.jsonl").read_bytes().splitlines()
        )
        if arm == "hand" and plan == "pair"
    }
    for m, group in work.items():
        if m in choice["quarantined"]:
            continue
        for key, (q, r) in group.items():
            phase, role, seat, plan, seed = key
            if (
                phase == "force"
                and role in ("Wizard", "Ref")
                and seat == "guest"
                and plan == "closed"
            ):
                old, z = original[m, role == "Ref", seed]
                require(
                    r["first"]["after"] == old
                    and {k: v for k, v in r["after"].items() if k != "grasp"} == z,
                    "closed control broken",
                )
                restored += 1
            line, stats = facts(m, key, q, r)
            details[m, *key] = line
            summary[m, phase, role, seat, plan].update(stats)
            if phase in ("field", "side"):
                waves[m, phase, line["wave"], role, plan].update(stats)
    out = {
        **ledger.files(index, batches),
        **pair_table(details),
        "choices.csv": decisions(details),
        "cases.csv": csv(list(details.values())),
        "summary.csv": csv(
            [
                {
                    "grid": m,
                    "phase": phase,
                    "seat": role,
                    "rider": seat,
                    "plan": plan,
                    **d,
                }
                for (m, phase, role, seat, plan), d in summary.items()
            ]
        ),
        "waves.csv": csv(
            [
                {"grid": m, "phase": phase, "wave": w, "seat": role, "plan": plan, **d}
                for (m, phase, w, role, plan), d in waves.items()
            ]
        ),
        "chances.csv": csv(chances()),
    }
    out["summary.json"] = encode(
        {
            "grid": choice,
            "sources": sources(),
            "rankEligible": False,
            "scope": "one-optional-contest",
            "records": len(details),
            "matchedOld": restored,
            "cases": {k: len(t[0]) for k, t in batches.items()},
            "programs": {k: digest(a.protocol()) for k, a in ledger.PHASES.items()},
            "checkers": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "grasp_audit.py",
                    "grasp_report.py",
                    "grasp_ledger.py",
                    "vigil_audit.py",
                    "perch_audit.py",
                    "grid_audit.py",
                    "grid_policy.py",
                )
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    out = render(*ledger.parse(path))
    require(
        set(out) == {p.name for p in path.iterdir()}
        and all((path / n).read_bytes() == v for n, v in out.items()),
        "changed evidence",
    )
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", type=Path, nargs=2)
    a = parser.parse_args()
    if a.generate:
        src, dest = a.generate
        require(
            not dest.exists() and not dest.resolve().is_relative_to(ROOT),
            "new external destination",
        )
        result = render(*ledger.read(src))
        for k, v in result.items():
            write(dest / k, v)
        final = json.loads(result["summary.json"])
    else:
        final = verify()
    print(final["grid"], final["cases"], final["matchedOld"])
