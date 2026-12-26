"""Independent, paired adventure tasks on actual native actors. Never an overall score."""

from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
from pathlib import Path

from . import field_challenges as ck
from . import field_edition, field_profiles, inputs, party_edition
from . import field_followup as follow
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write

EDITION = "adventure-field-roles-v1"
ATTITUDES = {"trunk": "friendly", "gift": "hostile", "thief": "hostile"}
SKILL_TESTS = {
    "trunk": (("Intimidation", "Persuasion"), 20),
    "vials": (("Investigation",), 15),
    "falcons": (("Medicine",), 15),
    "rafter": (("Athletics",), 12),
    "tripod": (("Athletics",), 14),
    "gift": (("Persuasion",), 13),
    "thief": (("Intimidation",), 14),
}


def check_sources():
    path = HERE / "field_sources.json"
    rows = json.loads(path.read_bytes())
    for name, src in rows.items():
        data = (ROOT / name).read_bytes()
        require(sha(data) == src["sha256"], "changed source " + name)
        doc = json.loads(data)
        for _, label, _, pointer in src["locations"]:
            value = doc
            for part in pointer.split("/")[1:]:
                value = value[int(part)] if type(value) is list else value[part]
            require(bool(value), "missing rule " + label)
    return sha(path.read_bytes())


def project(cards, out, workers):
    from strength.function.source_world import definition

    doc = json.loads((cards / "manifest.json").read_bytes())
    require(
        doc["producer"] == sha(Path(field_profiles.__file__).read_bytes())
        and doc["edition"] == field_profiles.EDITION
        and doc["rankingEligible"] is False,
        "input producer changed",
    )
    out.mkdir(parents=True, exist_ok=False)
    parent = party_edition.build(out, ["Fighter:3:0:0:0:0", "Rogue:3:0:0:0:0"])
    field_edition.verify(parent)
    with inputs.full_vocabulary():
        worlds = {i: definition(i) for i in (0, 1, 4)}
    write(out / "setup.json", encode(dict(parent=parent.name, worlds=worlds)))

    def one(row):
        level = str(row["level"])
        path = cards / level / "cards.jsonl"
        target = out / (level + ".jsonl")
        subprocess.run(
            ["node", HERE / "field_party.mjs", out / "setup.json", path, row["sha256"], target],
            cwd=ROOT,
            check=True,
        )
        raw = target.read_bytes()
        require(len(raw.splitlines()) == row["options"] + 1, "incomplete native binding")
        return {**row, "native": sha(raw)}

    with ThreadPoolExecutor(workers) as pool:
        levels = list(pool.map(one, doc["levels"]))
    field_edition.verify(parent)
    write(
        out / "actors.json",
        encode(
            dict(
                levels=levels,
                parent=parent.name,
                setup=sha((out / "setup.json").read_bytes()),
                edition=EDITION,
                adapter=sha((HERE / "field_party.mjs").read_bytes()),
                roster=doc["roster"],
            )
        ),
    )


def convert(actor):
    return {k: ck.Check(*v) for k, v in actor["skills"].items()}


def bard_supports(rows):
    # All different Bard sheets, even if sharing the same identity. No implicit weighting.
    groups = {}
    for r in rows:
        if r["key"] == "Bard":
            groups.setdefault(sha(encode(r["actor"])), []).append(r)
    require(len(groups) > 0, "no actual supporting Bard")
    return groups


def arrangements(rows):
    (ref,) = (r for r in rows if r["key"] == "Ref")
    yield "mixed", ref, ref, [(ref["f"], ref["a"])]
    for i, options in enumerate(bard_supports(rows).values()):
        yield f"bard-{i}", ref, options[0], [(r["f"], r["a"]) for r in options]


def specialist(party, dc):
    # Fixed predeclared player order. Each character chooses one of five methods,
    # then can try again on the next cycle. Stop tracking failures after four.
    ps = tuple(max(ck.probability(s[k], dc) for k in ck.GRAVES) for s in party)
    rounds = ck.rescue((*ps, ps[0]))
    return sum(k * v for k, v in rounds.items()), sum(v for k, v in rounds.items() if k >= 4)


def evaluate(actors):
    party = tuple(convert(a) for a in actors)
    hp = tuple(a["hp"] for a in actors)
    policy = ck.plan(party)
    revised = follow.participant_skills(actors, coherent=True)
    other = ck.forest(revised, hp, ck.plan(revised))
    in_dark, added = follow.recover(actors, party)
    more_distance, farther = follow.recover(actors, party, distance=60)
    lit, bright = follow.recover(actors, party, light="bright")
    normal = ck.forest(party, hp, policy)
    fixed = ck.forest(party, hp, ck.FIXED)
    curse = ck.forest(party, hp, policy, dc=14)
    if normal["tracking"] == 0:
        require(normal["raw"] <= 32, "zero tracking failure yet oversized damage")
    door = [ck.passive(s["Perception"]) >= 15 for s in party]
    window, enough = specialist(party, 12)
    exposed = tuple(ck.probability(s["Persuasion"], 10) for s in party)
    claimant = party[0]["Perception"]
    out = dict(
        altTeamRaw=other["raw"],
        altTeamTrack=other["tracking"],
        moved=",".join(ck.plan(revised)),
        darkSavedBoth=in_dark,
        darkExtra=added,
        farSavedBoth=more_distance,
        farExtra=farther,
        litSavedBoth=lit,
        litExtra=bright,
        doorPersonal=int(door[0]),
        doorAlone=1 if door[0] else ck.probability(claimant, 15),
        doorNoGuide=int(door[0] or door[1] or door[3]),
        pineRisk=ck.risk(exposed)[0],
        trackChoice=",".join(policy),
        trackRisk=normal["tracking"],
        fixedRisk=fixed["tracking"],
        curseRisk=curse["tracking"],
        forestRaw=normal["raw"],
        fixedRaw=fixed["raw"],
        curseRaw=curse["raw"],
        forestNoDamage=normal["unhurt"],
        forestStop=normal["earlyStop"],
        forestDown=normal["anyDown"],
        rescueRounds=window,
        rescueAtLeast4=enough,
        doorAuto=int(any(door)),
        doorWithSearch=1 if any(door) else ck.role(party, ("Perception",), 15, helpers=False)[0],
        arcanaDamage=sum(F(45) - F(45, 2) * ck.probability(s["Arcana"], 20) for s in party),
    )
    for label, (keys, dc) in SKILL_TESTS.items():
        attitude = ATTITUDES.get(label, "plain")
        if label in ATTITUDES:
            out[label + "_neutral"] = ck.single_task(party, keys, dc)["best"]
        out.update({label + "_" + k: v for k, v in ck.single_task(party, keys, dc, attitude).items()})
        out[label + "_altBest"] = ck.role(revised, keys, dc, helpers=False, attitude=attitude)[0]
        out[label + "_altHelp"] = ck.role(revised, keys, dc, attitude=attitude)[0]
    return out


def roundtrip(doc, levels):
    expected = [v for v in doc["levels"] if v["level"] in levels]
    require(
        doc["edition"] == EDITION
        and len(levels) == len(expected)
        and doc["adapter"] == sha((HERE / "field_party.mjs").read_bytes()),
        "native projection drift",
    )
    require(len(set(levels)) == len(levels), "duplicated measurement level")
    return expected


def read_level(path, row):
    data = (path / (str(row["level"]) + ".jsonl")).read_bytes()
    require(sha(data) == row["native"], "native file changed")
    rows = [json.loads(line) for line in data.splitlines()]
    require(
        len(rows) == row["options"] + 1
        and all(r["level"] == row["level"] for r in rows)
        and len({r["key"] for r in rows}) == row["subjects"] + 1
        and len({(r["key"], r["variant"], r["f"], r["a"]) for r in rows}) == len(rows),
        "missing role or duplicate row",
    )
    return rows


def level_table(source, row, output):
    """Only coalesce identical observed inputs to these pure check routines."""
    rows = read_level(source, row)
    memo, results, comps = {}, [], {}
    for tag, ref, fourth, slots in arrangements(rows):
        shell = [*ref["helpers"], fourth["actor"]]
        base = evaluate([ref["actor"], *shell])
        comps[tag] = dict(slots=slots, reference={k: str(v) for k, v in base.items()})
        for record in rows:
            if record["key"] == "Ref":
                continue
            actor = record["actor"]
            key = (tag, encode([actor["skills"], actor["hp"], actor["speed"]]))
            if key not in memo:
                memo[key] = evaluate([actor, *shell])
            fields = {k: record[k] for k in ("level", "key", "variant", "f", "a", "digest", "weight")}
            results.append(dict(**fields, support=tag, **memo[key]))
    require(len(results) == row["options"] * len(comps), "lost paired results")
    b = io.StringIO(newline="")
    writer = csv.DictWriter(b, list(results[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    data = b.getvalue().encode()
    write(output / (str(row["level"]) + ".csv"), data)
    return dict(**row, pairs=len(results), reference=comps, digest=sha(data))


def main():
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("cards", "out"):
        p.add_argument("--" + arg, required=True, type=Path)
    p.add_argument("--workers", default=1, type=int)
    p.add_argument("--levels", nargs="+", type=int, default=list(range(1, 21)))
    opt = p.parse_args()
    cpus = field_profiles.physical_set(opt.workers)
    field_profiles._pin(cpus)
    out = opt.out.resolve()
    require(
        not out.exists() and not out.is_relative_to(ROOT) and not out.is_relative_to(opt.cards.resolve()),
        "new external work directory required",
    )
    rules = check_sources()
    out.mkdir(parents=True)
    actors = out / "native"
    project(opt.cards, actors, opt.workers)
    doc = json.loads((actors / "actors.json").read_bytes())
    field_edition.verify(actors / doc["parent"])
    require(doc["setup"] == sha((actors / "setup.json").read_bytes()), "changed world bindings")
    eligible = field_profiles.study.publication()
    require(eligible["formal_count"] == doc["roster"], "different source roster")
    selected = roundtrip(doc, opt.levels)
    with ProcessPoolExecutor(opt.workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = [pool.submit(level_table, actors, row, out) for row in selected]
        summaries = []
        for job in jobs:
            rec = job.result()
            summaries.append(rec)
            print(rec["level"], rec["pairs"], rec["digest"], flush=True)
    write(
        out / "report.json",
        encode(
            dict(
                edition=EDITION,
                rules=rules,
                levels=summaries,
                producer=sha(Path(__file__).read_bytes()),
                checks=sha(Path(ck.__file__).read_bytes()),
                follow=sha(Path(follow.__file__).read_bytes()),
                roster=doc["roster"],
                inputs=sha((actors / "actors.json").read_bytes()),
                rankingEligible=False,
            )
        ),
    )


if __name__ == "__main__":
    main()
