"""S10–S18: source-qualified conditional checkpoints, never a whole day score."""

import csv
import json
import subprocess
import sys
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import chain_catalog
from strength.adventure import field_challenges as checks
from strength.adventure import field_edition, party_edition
from strength.adventure.departure import salsvault as ss
from strength.adventure.field_profiles import require
from strength.adventure.inputs import full_vocabulary
from strength.adventure.live_pilot import encode, sha
from strength.adventure.module_loot_review import at
from strength.adventure.validation import digest
from strength.resources.cold_cards import options
from strength.storage import ROOT

HERE = Path(__file__).parent
BARDS = ["Bard:2:0:0:0:0", "Bard:2:0:0:1:0"]
FOLDER = ROOT / "5etools-src/data"


def evidence():
    refs = json.loads((HERE / "frozen_note_sources.json").read_bytes())
    hits = {}
    for name, r in refs.items():
        obj = chain_catalog.read(r["file"], r["pointer"])
        require(digest(obj) == r["digest"], "changed source: " + name)
        hits[name] = obj
    require(
        hits["sal"]["_copy"]["name"] == "Wight"
        and hits["sal"]["_copy"]["source"] == "MM"
        and hits["wight"]["name"] == "Wight"
        and hits["wight"]["wis"] == 13
        and "insight" not in hits["wight"]["skill"]
        and not {"wis", "skill"} & hits["sal"].keys(),
        "unreviewed opponent",
    )
    require(
        hits["exhaustion"]["source"] == "XPHB" and hits["exhaustion"]["name"] == "Exhaustion",
        "check exhaustion",
    )
    return refs


@lru_cache(None)
def oppose(mod, edge, *, ties=False):
    """Use the printed contest. A tie leaves distrust in place by default."""
    enemy = 1
    success = sum(
        int((max(a, b) if edge else a) + mod + (1 if ties else 0) > d + enemy)
        for a in range(1, 21)
        for b in range(1, 21)
        for d in range(1, 21)
    )
    p = F(success, 8000)
    cutoff = lambda d: d + enemy - mod - (1 if ties else 0)
    check = 1 - sum(F(max(0, min(20, cutoff(d))), 20) ** (1 + int(edge)) for d in range(1, 21)) / 20
    require(p == check, "d20 mismatch")
    return p


def templates():
    with full_vocabulary():
        ref = options("Ref", 2, 0, 0)
        bard = options("Bard", 2, 0, 0)
    faces = {}
    for label, inputs in [("mixed", ref), ("bard", bard)]:
        party = set()
        for _, members in inputs:
            for x in members:
                require(not x["skillTraits"] and x["level"] == 2, "unexpected skill rule")
                party.add((x["skills"][9], x["skills"][8], x["stat"][0], ss.LANGUAGE in x["known"]))
        ((deceive, persuade, _, can_read),) = party
        require(can_read == (label == "bard"), "different interpreter")
        faces[label] = (deceive, persuade)
    # Use the same hand-assigned guard and guide as the paired project team.
    js = """import {companionSkills}from './companion_skills.mjs';
    const keys=['Athletics','Stealth','Tools','Investigation','Arcana','Perception','Survival','Insight','Persuasion','Deception','Intimidation','Nature','Medicine'];
    const helpers=[['Guard',[3,2,3,0,1,0]],['Guide',[1,3,2,1,2,0]]].map(([cls,stat])=>
      companionSkills({cls,stat,level:2,pb:2,skills:keys.map(()=>0),mod:Object.fromEntries(keys.map(k=>[k,0])),skillTraits:[]}).mod);
    console.log(JSON.stringify(helpers));"""
    guard, guide = json.loads(subprocess.check_output(["node", "--input-type=module", "-e", js], cwd=HERE))
    require(guide["Tools"] == 5 and guide["Perception"] == 4 and guard["Athletics"] == 5, "crew changed")
    return faces, guide["Tools"]


def probes(root):
    scan = ss.evidence()
    result = {}
    journal = [[n + ("|SCC" if n == "Silvery Barbs" else "|XPHB") for n in row] for row in ss.BOOK]
    for duty in ("regular", "translation"):
        ready = ss.assignments()[duty]
        picks = [ss.PICK, *BARDS]
        parent = party_edition.build(
            root, picks, growth_choices={ss.PICK: dict(growth=journal, prepared=ready)}
        )
        field_edition.verify(parent)
        roster = json.loads((parent / "packet.json").read_bytes())["selections"]
        require(roster[ss.PICK]["sourcePacket"]["ordinaryPrepared"] == ready, "wrong daily choice")
        for b in BARDS:
            require(ss.LANGUAGE in roster[b]["profile"]["known"], "missing bard spell")

        def run(which):
            raw = subprocess.run(
                ["node", "--v8-pool-size=1", str(HERE / "frozen_read.mjs"), str(parent)],
                input=encode(dict(rules=scan, picks=which)),
                capture_output=True,
                timeout=140,
            )
            require(raw.returncode == 0, raw.stderr.decode(errors="replace")[-900:])
            return json.loads(raw.stdout)

        rows = run(picks)
        require(sorted(rows, key=digest) == sorted(run(picks[::-1]), key=digest), "ordering dependency")
        result[duty] = dict(parent=parent.name, rows=rows)
    return result


def payment_menu(rows):
    options = {}
    for k, arm in rows.items():
        seen = set()
        for x in arm["rows"]:
            subject = x["pick"]
            require(
                subject in [ss.PICK, *BARDS] and x["route"] in ("slot", "ritual"), "unknown actor/price"
            )
            key = (subject, x["book"], x["material"], x["route"])
            require(key not in seen, "duplicate cost")
            seen.add(key)
            ready = k == "translation" or subject in BARDS
            must = x["material"] and (ready or x["route"] == "ritual" and x["book"] and subject == ss.PICK)
            require(x["prepared"] == ready and x["read"] == must, "wrong activation")
            require(
                x["slots"] == int(must and x["route"] == "slot")
                and x["elapsed"] == (0 if not must else 66 if x["route"] == "slot" else 666),
                "payment or timing drift",
            )
            if x["read"]:
                options[k, *key] = (x["elapsed"], x["slots"])
        require(len(seen) == 16, "missing activation trials")
    return options


def decide(
    menu,
    duty,
    party,
    budget,
    *,
    reader=False,
    speaker=True,
    report=True,
    mention=True,
    book=True,
    material=True,
    previous_advantage=False,
):
    """Only observations available at S10. The target's opposition is NOT an input."""
    if not speaker:
        return ("no-common-language", None, 0, False)
    if previous_advantage:
        return ("already-advantaged", 0, 0, True)
    if not mention:
        return ("omit", 0, 0, False)
    if reader and budget >= 180:
        return ("draconic", 180, 0, True)
    choices = []
    if duty != "reference":
        choices.append((ss.PICK, book, "wizard"))
    if party == "bard":
        choices.append((BARDS[0], False, "bard"))
    viable = []
    for actor, carried, label in choices:
        for route in ("slot", "ritual"):
            action = menu.get(("regular" if duty == "reference" else duty, actor, carried, material, route))
            if not action:
                continue
            seconds, fee = action
            # Only the designated Elven-speaking face makes the claim.
            share = label != "bard"
            if share and not report:
                continue
            dt = seconds + 6 * share
            if dt <= budget:
                # Prefer a free ritual, then preserving the face's resources.
                viable.append((fee, bool(fee and label == "bard"), dt, label + "-" + route))
    if not viable:
        return ("plain", 0, 0, False)
    fee, _, dt, how = min(viable)
    return how, dt, fee, True


def paths(face, edge, tools, *, ties=False):
    d, p = face
    trust = oppose(d, edge, ties=ties)
    key = trust * checks.probability(checks.Check(p), 15)
    # A failed lie causes combat. Do not invent a loss or free combat victory.
    # This last number conditions on safe arrival, detection and one opportunity.
    bypass = (
        checks.probability(checks.Check(tools), 15)
        if tools is not None
        else checks.probability(checks.Check(3), 18)
    )
    return trust, key, key + (trust - key) * bypass


def report(receipts, faces, tool):
    menu = payment_menu(receipts)
    data = []
    cases = {
        "brief": (120, {}),
        "time": (720, {}),
        "reader": (720, dict(reader=True)),
        "no-report": (120, dict(report=False)),
        "unavailable": (720, dict(material=False)),
        "left-book": (720, dict(book=False)),
        "omit": (120, dict(mention=False)),
        "edge": (120, dict(previous_advantage=True)),
        "no-common-language": (720, dict(speaker=False)),
    }
    require(set(faces) == {"mixed","bard"}, "missing team")
    for party in ("mixed", "bard"):
        face = faces[party]
        for case, (budget, kw) in cases.items():
            ref = decide(menu, "reference", party, budget, **kw)
            for duty in ("regular", "translation"):
                actual = decide(menu, duty, party, budget, **kw)
                z = dict(
                    team=party,
                    condition=case,
                    duty=duty,
                    budget=budget,
                    by=actual[0],
                    seconds=actual[1],
                    cost=actual[2],
                    instead=ref[0],
                    refSeconds=ref[1],
                    refCost=ref[2],
                )
                for name, tools, tie in [
                    ("main", tool, False),
                    ("force", None, False),
                    ("tie", tool, True),
                ]:
                    subjects, base = [paths(face, q[-1], tools, ties=tie) for q in (actual, ref)]
                    for label, x, y in zip(("trust", "key", "afterOneAttempt"), subjects, base):
                        for suffix, value in [("Actor", x), ("Reference", y), ("Gain", x - y)]:
                            z[name + label + suffix] = (
                                float(value * 100) if kw.get("speaker", True) else None
                            )
                data.append(z)
    return data


def ice_chest(*, limit, mode, first_exposed=False, withdraw=2):
    # Conditional on arriving alive at the chest with the crabs resolved.
    # No repeated encounter, return trip, surprise, or assured exit is inferred.
    if (
        type(limit) is not int
        or not 1 <= limit <= 10
        or type(withdraw) is not int
        or not 1 <= withdraw <= 6
        or type(first_exposed) is not bool
    ):
        raise ValueError("invalid retry window")
    if mode not in ("key", "guide", "guard"):
        raise ValueError("unverified access method")
    stat = 3 if mode == "guard" else 2  # Con without save proficiency
    bonus = 3 if mode == "guard" else 5
    start = {0: F(1)}
    finish = defaultdict(F)
    actions = F(0)
    for t in range(limit):
        after = defaultdict(F)
        for fatigue, p in start.items():
            fail = (
                (1 - checks.probability(checks.Check(stat - 2 * fatigue), 10))
                if t or first_exposed
                else F(0)
            )
            for e, mass in ((fatigue, p * (1 - fail)), (fatigue + 1, p * fail)):
                if not mass:
                    continue
                if e >= withdraw:
                    finish["dead" if e == 6 else "stopped", e] += mass
                    continue
                actions += mass
                ok = (
                    F(1)
                    if mode == "key"
                    else checks.probability(checks.Check(bonus - 2 * e), 18 if mode == "guard" else 15)
                )
                finish["opened", e] += ok * mass
                after[e] += (1 - ok) * mass
        start = after
    for e, p in start.items():
        finish["cutoff", e] += p
    require(sum(finish.values()) == 1, "lost exposure")
    return dict(
        opened=sum(p for (status, e), p in finish.items() if status == "opened"),
        failedTime=sum(p for (status, e), p in finish.items() if status == "cutoff"),
        exhausted=sum(p for (_, e), p in finish.items() if e > 0),
        meanActions=actions,
        stopped=sum(p for (status, e), p in finish.items() if status == "stopped"),
        died=finish["dead", 6],
    )


def water_table():
    result = []
    for exposed in (False, True):
        for limit in (1, 2, 3, 5):
            for mode in ("guide", "guard", "key"):
                d = ice_chest(limit=limit, mode=mode, first_exposed=exposed)
                result.append(
                    dict(
                        mode=mode, limit=limit, firstExposed=exposed, **{k: float(v) for k, v in d.items()}
                    )
                )
    return result


def write_csv(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(work):
    require(not work.resolve().is_relative_to(ROOT), "external scratch")
    work.mkdir()
    facts = evidence()
    faces, tool = templates()
    r = probes(work)
    rows = report(r, faces, tool)
    write_csv(work / "ferol.csv", rows)
    write_csv(work / "water.csv", water_table())
    meta = dict(
        rankEligible=False,
        group="S10 note through S17 key with conditional S18 check",
        faces=faces,
        tools=tool,
        receipts=r,
        sources=facts,
        report=sha((work / "ferol.csv").read_bytes()),
        water=sha((work / "water.csv").read_bytes()),
        files={
            k: sha((HERE / k).read_bytes())
            for k in (
                "frozen_note.py",
                "frozen_read.mjs",
                "companion_skills.mjs",
                "departure/routine_preparation.py",
            )
        },
    )
    (work / "ferol.json").write_bytes(encode(meta))
    return rows


if __name__ == "__main__":
    print(len(run(Path(sys.argv[1]).resolve())))
