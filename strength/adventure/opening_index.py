"""Source-bound opening choices by level. Keep alternative bodies together and named routes separate."""

import json
import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.inputs import full_vocabulary
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.portfolio_scan import roster
from strength.adventure.validation import digest, encode
from strength.build_scope import admitted
from strength.damage import named_cards
from strength.function.named_loadout import SKILLS
from strength.function.named_profiles import inputs
from strength.physical_workers import Job, run_jobs
from strength.release import hydrate
from strength.resources.cold_cards import options

LEVELS = tuple(range(1, 21))


def list_jobs():
    return sorted(
        (name, role, level)
        for name, (role, limit) in (roster() | {"Ref": ("replacement", 20)}).items()
        for level in LEVELS
        if limit >= level
    )


def stored(value):
    if isinstance(value, str):
        return [value] if value else []
    require(
        isinstance(value, (tuple, list))
        and all(isinstance(v, str) and v for v in value),
        "unknown storing item",
    )
    return sorted(value)


def sheet(c, named=False):
    if named:
        v = inputs(c)
        skills = [v["skills"][k] for k in SKILLS]
        traits = []
        if any(t["name"] == "Silver Tongue" for t in c["features"]):
            traits.append(
                ["skillfloor", "Silver Tongue", ["Persuasion", "Deception"], 10, False]
            )
        rogue = c["levels"].get("Rogue", 0)
        levels = c["levels"]
        slots = list(v["normal_slots"])
        pact = v["pact"]
        cls = "+".join(sorted(levels))
    else:
        v = c
        cls = v["cls"]
        rogue = v["level"] if cls == "Rogue" else 0
        levels = {cls: v["level"]}
        traits = list(v["skillTraits"])
        skills = v["skills"]
        slots = v["slots"]
        pact = None
    require(
        len(skills) == len(SKILLS)
        and all(type(s) is int for s in skills)
        and sum(levels.values()) == c["level"],
        "missing skill",
    )
    return {
        "cls": cls,
        "levels": levels,
        "skill": skills,
        "traits": traits,
        "trained": sorted(v["trained"]),
        "rogue": rogue,
        "slots": slots,
        "pact": pact,
        "known": sorted(v["known"]),
        "free": sorted(v.get("free", [])),
        "arc": sorted(v.get("arcanum", [])),
        "held": stored(v.get("stored", [])),
        "release": sorted(v.get("ordinary_prepared" if named else "releasable", [])),
        "gear": v.get("gear", []),
        "stat": [
            c["modifiers"][key] for key in ("str", "dex", "con", "int", "wis", "cha")
        ]
        if named
        else list(v["stat"]),
        "proof": digest(c),
    }


def part(root, i, n):
    jobs = list_jobs()[i::n]
    with full_vocabulary() as modules:
        require(list(modules[2].inputs.SKILLS) == list(SKILLS), "different vocabulary")
        with (root / f"{i}.jsonl").open("wb") as f:
            for name, role, level in jobs:
                choices = options(name, level, 0, 0)
                line = [
                    name,
                    role,
                    level,
                    "",
                    [[w, [sheet(a) for a in family]] for w, family in choices],
                ]
                f.write(encode(line) + b"\n")


def issue(root):
    folder = root / "cards"
    folder.mkdir()
    directory = hydrate(
        patterns=(
            "resource-manifest.json",
            "resource-index.sqlite3",
            "public-scope.csv",
        ),
        destination=root / "rules",
        deep=True,
    )
    supported = admitted()
    receipt = named_cards.build_cards(
        folder,
        only=tuple(sorted({k for k, v in supported})),
        source_dir=directory,
        original_inputs=True,
    )
    require(
        receipt["works"] == 9 and receipt["careers"] == 10 and receipt["levels"] == 200,
        "different builds",
    )
    with (root / "named.jsonl").open("wb") as f:
        for (k, v), track in sorted(supported.items()):
            for level in LEVELS:
                c = named_cards.card(folder, k, level, v)
                require(
                    c["levels"] == dict(Counter(track.classes[:level])),
                    "different investment",
                )
                f.write(encode([k, "build", level, v, [[1, [sheet(c, True)]]]]) + b"\n")
    return receipt


def gather(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external root only",
    )
    require(not root.exists(), "new run")
    root.mkdir()
    jobs = [
        Job(
            str(j),
            [sys.executable, "-B", __file__, str(root), str(n), str(j)],
            timeout=1800,
            env={"DND5R_SOURCE_ONLY_ROSTER": "1"},
        )
        for j in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(
            not r.timed_out and not r.error and r.exitcode == 0,
            f"part {r.key}: " + r.stderr.decode()[-843:],
        )
    print("base, subclass, reserve done", flush=True)
    named = issue(root)
    catalog = {}
    for i in (*range(n), "named"):
        with (root / f"{i}.jsonl").open("rb") as f:
            for b in f:
                key, role, lv, var, groups = json.loads(b)
                require(
                    abs(sum(F(str(a)) for a, _ in groups) - 1) < F(1, 10**8)
                    and all(a > 0 and group for a, group in groups),
                    "incorrect family weight",
                )
                coordinate = lv, key, var, role
                require(coordinate not in catalog, "repeated card")
                catalog[coordinate] = b
    expected = {(l, k, "", t) for k, t, l in list_jobs()} | {
        (l, k, v, "build") for k, v in admitted() for l in LEVELS
    }
    require(expected == catalog.keys(), "incomplete parties")
    counts = Counter(x[0] for x in catalog)
    with lzma.open(root / "rows.xz", "wb", preset=3) as f:
        for key in sorted(catalog):
            f.write(catalog[key])
    audit = {
        "sha": sha((root / "rows.xz").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "profiles": len(catalog),
        "levels": sorted(counts.items()),
        "named": named,
        "rankEligible": False,
    }
    (root / "manifest.json").write_bytes(encode(audit))
    print(audit)


def records(root):
    a = json.loads((root / "manifest.json").read_bytes())
    require(
        a["code"] == sha(Path(__file__).read_bytes())
        and a["sha"] == sha((root / "rows.xz").read_bytes())
        and a["rankEligible"] is False,
        "different opening",
    )
    with lzma.open(root / "rows.xz", "rb") as f:
        for line in f:
            yield json.loads(line)


if __name__ == "__main__":
    path = Path(sys.argv[1])
    n = int(sys.argv[2])
    if len(sys.argv) == 3:
        gather(path, n)
    else:
        require(
            not path.resolve().is_relative_to(ROOT.resolve())
            and 0 <= int(sys.argv[3]) < n <= 16,
            "invalid partition",
        )
        part(path, int(sys.argv[3]), n)
