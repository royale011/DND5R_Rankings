"""Expand the tower intervention only after joining the exact career, party and alternate programs."""

import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from strength.adventure import career_continuity, lily_people, social_roster
from strength.adventure import opening_index as idx
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, refresh_runtime_manifests, sha, tree
from strength.adventure.validation import digest, encode
from strength.function import kernel, named_profiles, named_scenes
from strength.function.cold_context import Cold
from strength.function.source_world import definition

if __package__:
    from . import lily_tower as tower
else:
    import lily_tower as tower


GLADIATOR = "Fighter/Gladiator/XUA2025ApocalypticSubclasses"
SUBCLASS = (
    ROOT
    / "5etools-unearthed-arcana/subclass/Unearthed Arcana 2025 - Apocalyptic Subclasses.json"
)
FEATURES = {
    7: "f8d338a82f6b19d2a14aefe95e0babdf1c50c29cc814b0751e196de83bac404f",
    9: "96f15bde5ab3f1a5e4884c3c869e4feac6e00cd2e523315e7d1e9a68bcdc7d9e",
}


def current_rules():
    rows = json.loads(SUBCLASS.read_bytes())["subclassFeature"]
    for i, h in FEATURES.items():
        require(digest(rows[i]) == h, "reread Gladiator")
    return digest({str(i): v for i, v in FEATURES.items()})


def apply_flair(identity, raw):
    """The exporter records the extra proficiency, but not the ability modifier."""
    if identity != GLADIATOR:
        return 0
    require(
        raw["level"] >= 3
        and raw["cls"] == "Fighter"
        and "Athletics" in raw["trained"]
        and raw["skills"][0] == raw["stat"][0] + raw["pb"]
        and [
            v["kind"]
            for v in raw["publication"]["rules"]
            if v["name"] == "Combat Theatrics"
        ]
        == ["trained"],
        "review permission or duplicate skill modifier",
    )
    return max(1, raw["stat"][5])


def programs(directory):
    store = Cold(directory / "programs")
    traces = {}
    for edition in tower.ENGINES:
        store.ensure_program("warlord316" if edition == "warlord316" else "standard")
        source = kernel.materialize(
            store, edition.replace("named-steel", "named:steel")
        )
        dest = directory / edition / "runtime/standard"
        shutil.copytree(source, dest)
        combat = dest / "tier-adventure-days/trial/combat.mjs"
        combat.write_bytes(tower.change(combat.read_bytes(), edition))
        refresh_runtime_manifests(dest)
        traces[edition] = digest(tree(dest))
    return traces


def skill_choice(inputs, base):
    data = {}
    roles = [
        k
        for k, group in inputs.items()
        if any(g[1][0]["cls"] in ("Artificer", "Rogue") for g in group)
    ]
    base.normal.cache_clear()
    original = {k: social_roster.original(inputs[k]) for k in roles}
    try:
        with patch.dict(base.inputs.SKILLS, social_roster.EXTRA):
            for k in roles:
                changed = idx.options(k, 5, 0, 0)
                require(
                    original[k] == social_roster.original(changed),
                    "tool slot altered: " + k,
                )
                for _, (actor,) in changed:
                    normal = dict(
                        actor,
                        skills=actor["skills"][:13],
                        trained=[
                            s for s in actor["trained"] if s not in social_roster.EXTRA
                        ],
                    )
                    key = digest(normal)
                    data[key] = {
                        "sleight": "Sleight" in actor["trained"],
                        "sleightMod": actor["skills"][13],
                    }
    finally:
        base.normal.cache_clear()
    return data


def issue(source, people, directory):
    require(
        not directory.exists()
        and all(
            not q.resolve().is_relative_to(ROOT.resolve())
            for q in (source, people, directory)
        ),
        "separate workspace",
    )
    roster = lily_people.load(people)
    require(
        sha((people / "party.json").read_bytes()) == tower.visit.exact.run(),
        "unreviewed hands",
    )
    directory.mkdir()
    scripts = programs(directory)
    batch = {}
    modes = defaultdict(dict)
    extras = {}
    where = {}
    tools = tower.tools()
    with idx.full_vocabulary() as m:
        for k, role, level in idx.list_jobs():
            if level != 5:
                continue
            spec = m[0].get(k)
            official = (
                k == "Ref"
                or k in m[2].inputs.SUBJECTS
                and (
                    spec.group in ("官方", "EGW对照", "Plane Shift 出版对照")
                    or k in m[1].CORE
                )
            )
            book = 0 if official else 4 if spec and spec.book == m[7] else 1
            edition = "warlord316" if book == 4 else "standard"
            where[k, ""] = (edition, book)
            batch[k] = idx.options(k, 5, 0, 0)
            for _, (z,) in batch[k]:
                modes[edition, book][digest(z)] = z
        extras.update(skill_choice(batch, m[2]))
        for k, v in idx.admitted():
            raw = career_continuity.current(
                idx.named_cards.card(source / "cards", k, 5, v)
            )
            edition = named_scenes.program_for(raw).replace(":", "-")
            where[k, v] = (edition, 1)
            a = named_profiles.raw(raw, definition(1))
            key = digest(raw)
            modes[edition, 1][key] = a
            if raw["first_class"] in tools:
                require(
                    "Thieves' Tools" in a["named"]["tool_training"],
                    "review the tool allocation",
                )
                sleight = "Sleight of Hand" in a["trained"]
                bonus = 3 * int(sleight) + 3 * int(
                    "Sleight of Hand" in a["named"]["expertise"]
                )
                extras[key] = {"sleight": sleight, "sleightMod": a["stat"][1] + bonus}
        support = {
            digest(c): c for k in (*lily_people.CLASSES, "Ref") for _, (c,) in batch[k]
        }
        indexes = []
        current_rules()
        for k, v, role, alts in roster:
            e, co = where[k, v]
            indexes.append([e, co])
            for mass, h in alts:
                raw = modes[e, co][h["proof"]]
                bonus = apply_flair(k, raw)
                if bonus:
                    require(h["proof"] not in extras, "overlap with another modifier")
                    extras[h["proof"]] = {"athleticFlair": bonus}
                require(
                    raw["hp"] == h["hp"]
                    and raw["skills"] == h["skill"]
                    and raw["stat"] == h["stat"],
                    "wrong physical card " + k,
                )
                if "Artificer" in h["levels"] or "Rogue" in h["levels"]:
                    require(h["proof"] in extras, "no skill source")
        files = {}
        for (edition, co), model in modes.items():
            target = directory / edition / str(co)
            target.mkdir()
            body = encode(
                {
                    "actors": support | model,
                    "world": definition(co),
                    "tools": tools,
                    "extra": extras,
                    "names": [],
                }
            )
            (target / "field.json").write_bytes(body)
            files[edition + "/" + str(co)] = sha(body)
    require(len(indexes) == 570 and len(where) == len(indexes), "roster gap")
    (directory / "engines.json").write_bytes(encode(indexes))
    result = {
        "program": scripts,
        "inputs": files,
        "index": digest(indexes),
        "selection": digest(roster),
        "rankEligible": False,
    }
    (directory / "ready.json").write_bytes(encode(result))
    print("assigned", Counter(map(tuple, indexes)), len(extras))


if __name__ == "__main__":
    issue(*map(Path, sys.argv[1:]))
