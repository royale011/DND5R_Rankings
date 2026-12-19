"""Bind the confirmed team and reading rule to the previous, intact task edition."""

from __future__ import annotations

import argparse
import csv
import io
import json
import multiprocessing
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path

from . import field_edition, field_replay, field_report
from . import field_experiments as exp
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, encode, sha, write

EDITION = "companion-roles-v2"
PREVIOUS = ROOT / "docs/work-notes/adventure-policy-evidence/roles-20261212"
DECLARED = "companion_skills.mjs"
TEAM = "team"
PERSON = "person"
SPLIT = "split"


# The team's primary outcome is measured as gain over its OWN substitution
# control. Personal and assigned-sector observations retain their own units.
def measurements(level):
    if level in (3, 4, 5):
        return (
            ("forest", TEAM, "forestRaw", -1, "damage", None),
            ("track", TEAM, "trackRisk", -1, "risk", None),
            ("rescue", SPLIT, "focalSector", 1, "success", None),
        )
    if level == 9:
        return (("door", TEAM, "doorAuto", 1, "success", "doorPersonal"),)
    if level == 17:
        # All four make the journey, each pays their own Arcana outcome.
        return (("ritual", PERSON, "personalDamage", -1, "damage", "personalDamage"),)
    tasks = {7: ["trunk", "vials", "falcons"], 10: ["rafter"], 11: ["tripod"], 12: ["gift", "thief"]}
    if level not in tasks:
        raise ValueError("not an original test level")
    return tuple(
        (
            k,
            PERSON if k == "tripod" else TEAM,
            k + ("_person" if k == "tripod" else "_help"),
            1,
            "success",
            k + "_person",
        )
        for k in tasks[level]
    )


def effect(mode, actual, reference, sign):
    if mode not in (TEAM, PERSON, SPLIT) or sign not in (-1, 1):
        raise ValueError("unbound outcome owner")
    return sign * (actual - reference) if mode == TEAM else actual


def actor_source(work):
    raw = (HERE / "field_party.mjs").read_bytes()
    require(
        sha(raw) == "55cf5a0d35e8b9e26c5b2bc6aac2ccd56c222e88ce41b537ec4501cbb8478abc",
        "review roster adapter",
    )
    old = b"const npc = commoner(p, job);"
    require(raw.count(old) == 1, "changed NPC boundary")
    script = b"import {companionSkills} from './companion_skills.mjs';\n" + raw.replace(
        old, b"const npc = companionSkills(commoner(p, job));"
    )
    write(work / DECLARED, (HERE / DECLARED).read_bytes())
    write(work / "roles.mjs", script)
    return sha(script)


def validate_companions(old, new):
    require(len(old) == len(new) == 2, "wrong helper count")
    for i, (before, after) in enumerate(zip(old, new, strict=True)):
        require(
            {k: v for k, v in before.items() if k != "skills"}
            == {k: v for k, v in after.items() if k != "skills"},
            "unapproved change to companion",
        )
        pb = before["pb"]
        values = (
            [3 + pb, 2, 2, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1, 2]
            if i == 0
            else [1, 3 + pb, 3 + pb, 1, 1, 2 + pb, 2 + pb, 2, 0, 0, 0, 1, 2, 3]
        )
        trained = {"Athletics"} if i == 0 else {"Stealth", "Tools", "Perception", "Survival"}
        keys = (
            "Athletics",
            "Stealth",
            "Tools",
            "Investigation",
            "Arcana",
            "Perception",
            "Survival",
            "Insight",
            "Persuasion",
            "Deception",
            "Intimidation",
            "Nature",
            "Medicine",
            "Acrobatics",
        )
        require(
            after["skills"] == {k: [v, 1, False, k in trained] for k, v in zip(keys, values, strict=True)},
            "stat, proficiency or training counted incorrectly",
        )


def rebind(cards, legacy, out, row):
    lvl = str(row["level"])
    dest = out / "native" / (lvl + ".jsonl")
    subprocess.run(
        [
            "node",
            out / "roles.mjs",
            legacy / "native/setup.json",
            cards / lvl / "cards.jsonl",
            row["sha256"],
            dest,
        ],
        cwd=ROOT,
        check=True,
        timeout=120,
    )
    before = exp.read_level(legacy / "native", row)
    new = {**row, "native": sha(dest.read_bytes())}
    after = exp.read_level(out / "native", new)
    for a, b in zip(before, after, strict=True):
        if a["key"] == "Ref":
            validate_companions(a.pop("helpers"), b.pop("helpers"))
        require(a == b, "changed candidate, Bard, or reference")
    return exp.level_table(out / "native", new, out)


def personal_arcana(low, ref, neutral):
    # The three other actors are identical in the paired day. A reference
    # character with +2 has p=3/20 at DC 20. Read this from the actual card.
    return neutral + (low - ref)


def sectors(actors, distance=30):
    party = tuple(exp.convert(a) for a in actors)
    chances = tuple(max(exp.ck.probability(s[k], 12) for k in exp.ck.GRAVES) for s in party)
    require(max(chances) > 0, "unresolved search")
    rounds = exp.ck.rescue((*chances, chances[0]))
    focal = guide = both = F(0)
    for n, weight in rounds.items():
        timely = []
        for i in (0, 2):
            per_turn = exp.follow.dark_search(party[i]["Perception"])
            attempts = exp.follow.arrival_trials(n, actors[i]["speed"], distance)
            timely.append(1 - (1 - per_turn) ** attempts)
        focal += weight * timely[0]
        guide += weight * timely[1]
        both += weight * timely[0] * timely[1]
    return focal, guide, both


def split_results(sheets, baseline, results):
    groups = defaultdict(list)
    for tag, ref, peer, positions in exp.arrangements(sheets):
        label = "mixed" if tag == "mixed" else "bard"
        prior = (
            F(1)
            if label == "mixed"
            else sum(
                F(str(s["weight"])) for s in sheets if s["key"] == "Bard" and (s["f"], s["a"]) in positions
            )
        )
        for s in sheets:
            require(s["a"] == 0, "unresolved selection branch")
            weight = F(str(s["weight"])) if s["weight"] is not None else F(1)
            members = [s["actor"], *ref["helpers"], peer["actor"]]
            groups[s["key"], s["variant"], label].append((weight * prior, sectors(members)))
    for key, values in groups.items():
        target = baseline[key[2]] if key[0] == "Ref" else results[key]
        a, b, joint = field_report.weighted(values)
        require(
            joint == target["darkSavedBoth"] and 2 - a - b == target["darkExtra"],
            "sector probabilities disagree with the complete rescue",
        )
        target.update(focalSector=a, guideSector=b)


def summary(legacy, work, row, prior):
    level = row["level"]
    prev, old = field_report.level_results(legacy, prior)
    base, new = field_report.level_results(work, row)
    require(old.keys() == new.keys(), "new or missing trajectory")
    sheets = exp.read_level(work / "native", row)
    (ref,) = [s["actor"] for s in sheets if s["key"] == "Ref"]
    if level in (3, 4, 5):
        split_results(sheets, base, new)
        split_results(exp.read_level(legacy / "native", prior), prev, old)
    neutral = F(45) - F(45, 2) * exp.ck.probability(exp.convert(ref)["Arcana"], 20)
    records = []
    counts = Counter()
    for key in sorted(new):
        who, variant, arm = key
        b, z = base[arm], prev[arm]
        a, c = new[key], old[key]
        if level == 17:
            for vals, reference in ((a, b), (c, z)):
                vals["personalDamage"] = personal_arcana(
                    vals["arcanaDamage"], reference["arcanaDamage"], neutral
                )
                reference["personalDamage"] = neutral
            require(a["personalDamage"] == c["personalDamage"], "unrelated ally changed personal damage")
        for goal, mode, metric, sign, unit, solo in measurements(level):
            measured = effect(mode, a[metric], b[metric], sign)
            earlier = effect(mode, c[metric], z[metric], sign)
            if solo:
                require(a[solo] == c[solo], "solo result changed with companions")
            if mode == PERSON:
                require(measured == earlier, "personal gate depends on companion")
            counts[arm, goal, "rows"] += 1
            counts[arm, goal, "unchanged"] += int(measured == earlier)
            counts[arm, goal, "zero"] += int(measured == 0)
            counts[arm, goal, "reversal"] += int(mode == TEAM and measured * earlier < 0)
            counts[arm, goal, "capped"] += int(unit == "success" and a[metric] == 1)
            # Preserve all underlying inputs, separately from the headline.
            records.append(
                [
                    level,
                    who,
                    variant,
                    arm,
                    goal,
                    mode,
                    unit,
                    metric,
                    measured,
                    earlier,
                    a[metric],
                    b[metric],
                    c[metric],
                    z[metric],
                    a[solo] if solo else "",
                    a.get(goal + "_best", ""),
                    a.get(goal + "_any", ""),
                    a.get("forestStop", "") if goal == "forest" else "",
                    a.get("guideSector", "") if goal == "rescue" else "",
                    a.get("darkSavedBoth", "") if goal == "rescue" else "",
                    a.get("fixedRaw", "") if goal == "forest" else "",
                    b.get("fixedRaw", "") if goal == "forest" else "",
                    a.get("doorAlone", "") if goal == "door" else "",
                ]
            )
    data = io.StringIO(newline="")
    writer = csv.writer(data, lineterminator="\n")
    writer.writerow(
        (
            "level",
            "identity",
            "trajectory",
            "party",
            "goal",
            "owner",
            "unit",
            "metric",
            "primary",
            "oldPrimary",
            "observed",
            "reference",
            "oldObserved",
            "oldReference",
            "personal",
            "delegateWithoutHelp",
            "allTry",
            "stopBeforeRift",
            "guideSector",
            "jointRescue",
            "fixedObserved",
            "fixedRef",
            "soloActive",
        )
    )
    writer.writerows(records)
    return data.getvalue().encode(), {"/".join(k): v for k, v in sorted(counts.items())}


def run(cards, legacy, out, workers):
    cpus = physical_set(workers)
    _pin(cpus)
    require(
        not out.exists() and not any(out.is_relative_to(p) for p in (cards, legacy, ROOT)),
        "use a fresh location",
    )
    prev = json.loads((PREVIOUS / "measures.json").read_bytes())
    report = json.loads((legacy / "report.json").read_bytes())
    require(
        prev["paired"] == report
        and report["rules"] == exp.check_sources()
        and report["producer"] == sha(Path(exp.__file__).read_bytes())
        and report["checks"] == sha(Path(exp.ck.__file__).read_bytes())
        and report["follow"] == sha(Path(exp.follow.__file__).read_bytes()),
        "stale prior edition",
    )
    actors = json.loads((legacy / "native/actors.json").read_bytes())
    require(
        actors == prev["actors"] and actors["setup"] == sha((legacy / "native/setup.json").read_bytes()),
        "foreign level binding",
    )
    field_edition.verify(legacy / "native" / actors["parent"])
    (out / "native").mkdir(parents=True)
    script = actor_source(out)
    with ProcessPoolExecutor(
        workers, mp_context=multiprocessing.get_context("spawn"), initializer=_pin, initargs=(cpus,)
    ) as pool:
        jobs = [pool.submit(rebind, cards, legacy, out, row) for row in actors["levels"]]
        data = [x.result() for x in jobs]
        rolls = out / "rolls"
        rolls.mkdir()
        checks = [
            pool.submit(field_replay.level_batch, out, row, s, rolls)
            for row in data
            if row["level"] in (3, 4, 5)
            for s in field_replay.BATCHES
        ]
        records = []
        for row, old in zip(data, report["levels"], strict=True):
            require((row["level"], row["pairs"]) == (old["level"], old["pairs"]), "different calendar")
            if row["level"] not in field_report.CASES:
                continue
            blob, counts = summary(legacy, out, row, old)
            name = f"L{row['level']:02}.csv"
            write(out / "tables" / name, blob)
            records.append(dict(table=name, digest=sha(blob), counts=counts))
        samples = [x.result() for x in checks]
    write(
        out / "tables" / "proof.json",
        encode(
            dict(
                edition=EDITION,
                rankingEligible=False,
                producer=sha(Path(__file__).read_bytes()),
                template=sha((HERE / DECLARED).read_bytes()),
                adapter=script,
                earlier=sha((PREVIOUS / "measures.json").read_bytes()),
                levels=data,
                records=records,
                batches=samples,
                scope="isolated role outcomes, no conversion to release scores",
            )
        ),
    )
    print(len(data), sum(r["pairs"] for r in data), sum(r["checks"] for r in samples), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for f in ("cards", "legacy", "out"):
        p.add_argument("--" + f, type=Path, required=True)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.cards.resolve(), args.legacy.resolve(), args.out.resolve(), args.workers)
