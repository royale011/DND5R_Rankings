"""Extract printed checks without changing the skill vocabulary used by previous releases."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.field_challenges import Check
from strength.adventure.inputs import full_vocabulary
from strength.adventure.portfolio_scan import roster
from strength.adventure.validation import digest
from strength.build_scope import admitted
from strength.damage import named_cards
from strength.function.named_loadout import ABIL, SK_ABIL, SKILLS, literary
from strength.physical_workers import Job, run_jobs
from strength.release import hydrate
from strength.resources.cold_cards import options
from strength.storage import ROOT

EXTRA = {"Sleight": "dex", "Religion": "int", "History": "int"}
COLUMNS = dict(zip(SKILLS, SK_ABIL, strict=True)) | EXTRA
LEVELS = (7, 13)


@dataclass(frozen=True)
class Actor:
    checks: tuple[Check, ...]

    def __getitem__(self, name):
        return self.checks[tuple(COLUMNS).index(name)]


def actor(scores, trained, rogue=0, silver=False):
    require(len(scores) == len(COLUMNS) and all(type(n) is int for n in scores), "unmapped skill")

    def check(k, score):
        reliable = rogue >= 7 and k in trained
        tongue = silver and k in ("Persuasion", "Deception")
        return Check(score, 10 if reliable or tongue else 1, False, k in trained)

    return Actor(tuple(check(k, v) for k, v in zip(COLUMNS, scores, strict=True)))


@lru_cache(None)
def companions(level):
    # Same attributes and proficiencies as companion_skills.mjs. No inherited bonuses.
    require(level in LEVELS, "unknown companion tier")

    def build(stats, trained):
        return actor(
            [stats[ABIL.index(a)] + (2 + (level - 1) // 4) * (k in trained) for k, a in COLUMNS.items()],
            trained,
        )

    return (
        build((3, 2, 3, 0, 1, 0), {"Athletics"}),
        build((1, 3, 2, 1, 2, 0), {"Tools", "Perception", "Survival", "Stealth"}),
    )


def original(rows):
    # Compare the entire old card, including non-social resources and option families.
    signed = []
    for w, profiles in rows:
        require(len(profiles) == 1 and w > 0, "review new alternatives")
        c = profiles[0]
        signed.append(
            (
                w,
                digest(
                    dict(
                        c,
                        skills=c["skills"][: len(SKILLS)],
                        trained=[s for s in c["trained"] if s not in EXTRA],
                    )
                ),
            )
        )
    return sorted(signed)


def todo():
    return [(k, role, l) for k, (role, cap) in roster().items() for l in LEVELS if l <= cap] + [
        ("Ref", "replacement", l) for l in LEVELS
    ]


def export(chunk):
    with full_vocabulary() as modules:
        prep = modules[2]
        require(
            list(prep.inputs.SKILLS.items()) == list(COLUMNS.items())[: len(SKILLS)],
            "old skill columns changed",
        )
        before = {(k, l): original(options(k, l, 0, 0)) for k, _, l in chunk}
        prep.normal.cache_clear()
        result = []
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key, role, level in chunk:
                    rows = options(key, level, 0, 0)
                    require(original(rows) == before[key, level], "changed hand or mass: " + key)
                    for mass, (c,) in rows:
                        require(
                            c["level"] == level and len(c["skills"]) == len(COLUMNS), "wrong level or skills"
                        )
                        traits = c["skillTraits"]
                        result.append(
                            {
                                "key": key,
                                "role": role,
                                "variant": "",
                                "level": level,
                                "mass": mass,
                                "cls": c["cls"],
                                "scores": c["skills"],
                                "trained": c["trained"],
                                "traits": traits,
                                "rogue": level if c["cls"] == "Rogue" else 0,
                                "silver": any(t[:2] == ("skillfloor", "Silver Tongue") for t in traits),
                                "source": digest(c),
                            }
                        )
        finally:
            prep.normal.cache_clear()
    return result


def named(folder):
    for (key, var), route in sorted(admitted().items()):
        require(not route.missing, "open career")
        for level in LEVELS:
            c = named_cards.card(folder, key, level, var)
            require(
                c["levels"] == dict(Counter(route.classes[:level])) and c["level"] == level, "changed career"
            )
            r = literary(c)
            scores = dict(r["skills"])
            for skill, stat in EXTRA.items():
                k = "Sleight of Hand" if skill == "Sleight" else skill
                trained = k in r["trained"]
                pb = c["proficiency"]
                bonus = pb * (int(trained) + int(k in r["expertise"]))
                if not trained and c["levels"].get("Bard", 0) >= 2:
                    bonus += pb // 2
                scores[skill] = c["modifiers"][stat] + bonus + r["extra_skill_modifiers"].get(k, 0)
            require(set(scores) == set(COLUMNS), "unknown named skill")
            yield {
                "key": key,
                "role": "build",
                "variant": var,
                "level": level,
                "mass": 1,
                "cls": "+".join(sorted(c["levels"])),
                "scores": [scores[s] for s in COLUMNS],
                "trained": ["Sleight" if s == "Sleight of Hand" else s for s in r["trained"]],
                "traits": [],
                "rogue": c["levels"].get("Rogue", 0),
                "silver": any(t["name"] == "Silver Tongue" for t in c["features"]),
                "source": digest(c),
            }


def families(rows):
    groups = {}
    for r in rows:
        key = (r["key"], r["role"], r["variant"], r["level"])
        pocket = groups.setdefault(key, Counter())
        a = actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        w = F(str(r["mass"]))
        require(w > 0, "non-positive mass")
        pocket[a] += w
    expected = {(k, role, "", l) for k, role, l in todo()} | {
        (k, "build", v, l) for k, v in admitted() for l in LEVELS
    }
    require(groups.keys() == expected, "missing opening")
    for amounts in groups.values():
        total = sum(amounts.values())
        require(abs(total - 1) < F(1, 10**9), "hand mass")
        for a in amounts:
            amounts[a] /= total
    return groups


def collect(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "use an external empty workspace"
    )
    root.mkdir()
    jobs = [
        Job(
            str(j),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.social_roster",
                "part",
                str(root),
                str(j),
                str(n),
            ),
            env={"DND5R_SOURCE_ONLY_ROSTER": "1"},
            timeout=1200,
        )
        for j in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-700:]))
    rules = hydrate(
        patterns=("resource-manifest.json", "resource-index.sqlite3", "public-scope.csv"),
        destination=root / "rules",
        deep=True,
    )
    folder = root / "cards"
    folder.mkdir()
    named_cards.build_cards(
        folder, only=tuple(sorted({k for k, v in admitted()})), source_dir=rules, original_inputs=True
    )
    rows = [r for i in range(n) for r in json.loads((root / f"{i}.json").read_bytes())]
    rows.extend(named(folder))
    rows.sort(key=lambda x: (x["level"], x["key"], x["variant"], x["source"]))
    print(len(rows), len(families(rows)), digest(rows))
    (root / "openings.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        _, _, folder, index, total = sys.argv
        (Path(folder) / f"{index}.json").write_text(
            json.dumps(export(todo()[int(index) :: int(total)])), encoding="utf8"
        )
    else:
        collect(Path(sys.argv[1]), int(sys.argv[2]))
