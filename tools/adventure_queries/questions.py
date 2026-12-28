"""Verify narrowly reusable actions on existing skill, inventory and weapon controls."""

import json
import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from math import prod
from pathlib import Path

from strength.adventure import burden_sheets as gear
from strength.adventure import longsword_control as sword
from strength.adventure import longsword_results, scout_pruning
from strength.adventure import scout_groups as scout
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

PUBLIC = ROOT / "docs/work-notes/queries-20261228"
PRIOR = ROOT / "docs/work-notes/ability-review-20261226"
SKILLS = ROOT / "docs/work-notes/parent-test-20261227/skills.csv"


def roster(source):
    r, classes, _ = scout.project(source)
    # Only public first-attempt details. Never store a raw character sheet.
    return [(a, b, classes[a, b], [(v, str(w)) for v, w in c]) for (a, b), c in sorted(r.items())]


@cache
def faces(mod, floor, dc):
    require(type(mod) is int and type(floor) is bool and type(dc) is int, "unsupported check")
    return tuple(d for d in range(1, 21) if max(10 if floor else 1, d) + mod >= dc)


def signature(form):
    # Retain each cutoff separately. One perception input is used against
    # two different DCs. The assignment code must not consult the DCs.
    return tuple(
        faces(*form[scout.FIELDS.index(ability)], dc)
        for ability, dc in (scout.road_audit.TESTS[k] for k in scout.TRIALS)
    )


def skill_study(raw):
    distributions = {
        (key, v): tuple((tuple(map(tuple, form)), F(mass)) for form, mass in values)
        for key, v, role, values in raw
    }
    require(len(distributions) == len(raw) == 548, "missing reference")
    require(
        all(
            sum(w for p, w in value) == 1 and all(w > 0 and len(p) == 3 for p, w in value)
            for value in distributions.values()
        ),
        "dropped option",
    )
    groups = scout.watch_cycle.sequence(scout.watch_cycle.BATCHES[0])
    trios = scout.companions(distributions)
    panels = [scout_pruning.table(trios[k]) for k in groups]
    facts = {p for dist in distributions.values() for p, w in dist}
    sig = {p: signature(p) for p in facts}
    for profile, mask in sig.items():
        require(tuple(F(len(vals), 20) for vals in mask) == scout.tests(profile), "different die")

    @cache
    def coefficients(i, score):
        return scout_pruning.weights(panels[i], score)

    @cache
    def trial(score, mask):
        success = F(prod(map(len, mask)), 20**4)
        return tuple(
            x + y * success for x, y in (coefficients(i, score) for i in range(len(panels)))
        )

    @cache
    def outcomes(d):
        terms = [(trial(scout.aptitude(p), sig[p]), w) for p, w in d]
        return [str(sum(w * series[i] for series, w in terms)) for i in range(286)]

    labels = data(SKILLS)
    require(len(labels) == len({s["identity"] for s in labels}) == 439, "scope changed")
    counts = Counter()
    evidence = []
    for label in labels:
        key = label["identity"]
        cls = label["parent"]
        base = distributions[cls, ""]
        actor = distributions[key, ""]
        values = outcomes(actor)
        require(digest(values) == label["series"], "different weighted check")
        counts["fullRoster"] += len(values)
        counts["exactDistribution"] += base == actor
        if base != actor:
            for spec, share in actor:
                if any(spec == p for p, w in base):
                    continue
                counts["newInputs"] += 1
                available = {i for i in range(4) if any(sig[p][i] == sig[spec][i] for p, w in base)}
                counts["reuseFaces"] += len(available)
                counts["wholeMask"] += len(available) == 4
                counts["partialMask"] += 0 < len(available) < 4
                counts["newFaces"] += 4 - len(available)
                evidence.append([key, spec, str(share), sorted(available)])
    counts["forms"] = len(facts)
    counts["maskSets"] = len(set(sig.values()))
    counts["withAssignment"] = len({(scout.aptitude(p), v) for p, v in sig.items()})
    counts["individualTests"] = sum(len({row[i] for row in sig.values()}) for i in range(4))
    return {"counts": counts, "missing": evidence}


def equipment():
    standard = gear.kit("Fighter", 13)
    a = read("items-base.json", "/baseitem/7")
    q = read("items.json", "/item/1786")
    ladder = read("items.json", "/item/1237")
    blade = read("items-base.json", "/baseitem/118")
    short = read("items-base.json", "/baseitem/179")
    bow = read("items-base.json", "/baseitem/115")
    require(
        all(r["source"] == "XPHB" for r in (a, q, ladder, blade, short, bow))
        and [a["name"], q["name"], ladder["name"]] == ["Arrows (20)", "Quiver", "Ladder"]
        and "20 Arrows" in str(q["entries"]),
        "wrong items",
    )
    require(
        blade["mastery"] == ["Sap|XPHB"]
        and short["mastery"] == ["Vex|XPHB"]
        and bow["mastery"] == ["Slow|XPHB"],
        "weapon or mastery drift",
    )
    require(standard["stats"][:2] == [10, 20] and not standard["shield"], "different fighter")
    require(
        all([k, 1, 100] in standard["items"] for k in ("Arrows (20)", "Quiver")),
        "starting ammunition",
    )
    return (
        standard,
        [(a["weight"] + q["weight"], a["value"] + q["value"]), (ladder["weight"], ladder["value"])],
        digest([a, q, ladder, blade, short, bow]),
    )


def arms():
    authority = sword.stamp()
    old = PRIOR / longsword_results.FIRST
    name = old.name
    require(
        checksum(old) == json.loads((PRIOR / "evidence.json").read_bytes())["tapes"][name],
        "unknown controls",
    )
    standard, offers, items = equipment()
    # First resolve physical access, then observe the actual user's
    # attack and the affected creature's *next* attack independently.
    observed = Counter()
    fronts = {}
    starts = set()
    with lzma.open(old) as stream:
        for line in stream:
            seed, actor, capacity, grids = json.loads(line)
            require(
                seed not in starts
                and actor in range(4)
                and [t[0] for t in grids] == list(sword.trial.GRIDS),
                "same opening twice",
            )
            starts.add(seed)
            for kind, (mass, cp) in zip(("quiver", "ladder"), offers, strict=True):
                # A lower bound on free capacity is enough for this narrow
                # question. Never infer the owner when that bound is too low.
                require(
                    standard["unissuedCp"] >= sword.COST + cp + capacity[3],
                    "insufficient ordinary funds",
                )
                observed[kind + "Fits"] += capacity[0] >= mass * 100
            for grid, branches in grids:
                normal, long, disabled, extra = branches
                require(long == disabled, "source control drift")
                observed["unchangedControl"] += 1
                observed["differentWeapon"] += normal[:2] != long[:2]
                observed["additionalDamage"] += extra[:2] != long[:2]
                triggered = any(t.get("proficiency", 0) for t in extra[2].values())
                hit = any(t.get("hits", 0) for t in disabled[2].values())
                observed["withHit"] += hit
                observed["appliedBonus"] += triggered
                if not hit:
                    # This branch uses the same paid longsword and the same
                    # plan. The only extra effect requires a suitable hit.
                    require(not triggered and extra == disabled, "different pre-hit choice")
                    observed["noHit"] += 1
                if not triggered:
                    require(long[:2] == extra[:2], "different post-hit history")
                elif long[:2] == extra[:2]:
                    observed["sameRecordWithTrigger"] += 1
                for tag, branch in zip(sword.ARMS, branches, strict=True):
                    for room, counts in longsword_results.events(tag, branch[2]):
                        t = fronts.setdefault(f"{grid}/{tag}/{room}", Counter())
                        t["starts"] += 1
                        t.update(counts)
                        t["active"] += int(counts["proficiency"] > 0)
    require(len(starts) == 572, "missing party")
    return {
        "openings": len(starts),
        "source": checksum(old),
        "authority": digest(authority),
        "items": items,
        "offers": offers,
        "observed": observed,
        "fronts": fronts,
    }


def rules():
    types = {
        a["name"]: a
        for a in read("items-base.json", "/itemMastery")
        if a["source"] == "XPHB" and a["name"] in ("Vex", "Sap", "Slow")
    }
    reliable = [
        a
        for a in read("class/class-rogue.json", "/classFeature")
        if a["source"] == "XPHB" and a["name"] == "Reliable Talent"
    ]
    require(
        set(types) == {"Sap", "Vex", "Slow"} and len(reliable) == 1 and reliable[0]["level"] == 7,
        "different skill floor",
    )
    tape = PRIOR / "sources.json.xz"
    require(
        checksum(tape) == json.loads((PRIOR / "evidence.json").read_bytes())["tapes"][tape.name],
        "wrong official plate",
    )
    (entry,) = [r for r in json.loads(lzma.decompress(tape.read_bytes())) if r[0] == sword.VIKING]
    require(
        entry[3] == "5etools-homebrew/collection/Kobold Press; Northlands Worldbook.json",
        "wrong Viking source",
    )
    (ref,) = [
        f
        for f in json.loads((ROOT / entry[3]).read_bytes())["subclassFeature"]
        if f["name"] == "Viking Weapon Mastery" and f["subclassShortName"] == "Viking"
    ]
    require(ref["level"] == 3 and "once on each of your turns" in str(ref), "unreviewed timing")
    return digest([types, reliable, ref])


def brief(raw):
    return {
        "rankEligible": False,
        "skills": skill_study(raw),
        "equipment": arms(),
        "checks": checksum(SKILLS),
        "rules": rules(),
        "inputs": digest(raw),
    }


if __name__ == "__main__":
    if len(sys.argv) == 3:
        inputs = roster(Path(sys.argv[1]))
        out = Path(sys.argv[2])
        require(
            out.is_absolute() and out.is_relative_to(Path("/tmp")) and not out.exists(),
            "new scratch only",
        )
        out.mkdir()
        (out / "skills.json.xz").write_bytes(lzma.compress(encode(inputs)))
        result = brief(inputs)
        (out / "queries.json").write_bytes(encode(result))
    else:
        folder = Path(sys.argv[1]) if len(sys.argv) == 2 else PUBLIC
        source = json.loads(lzma.decompress((folder / "skills.json.xz").read_bytes()))
        result = brief(source)
        require(
            encode(result) == (folder / "queries.json").read_bytes(), "different local controls"
        )
    print(result["skills"]["counts"], result["equipment"]["observed"])
