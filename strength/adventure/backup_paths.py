"""Two real preparation-and-payment branches. Geometry below describes conditional
exposure, never a completed scouting trip or a probability of obtaining a destination.
"""

import argparse
import json
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from . import backup_scout as study
from . import grid_audit as route
from . import grid_policy as grid
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = study.trials.prior.PUBLIC.parent / "backup-paths-20261215"
SOURCES = {
    "bestiary/bestiary-xmm": ("monster", (57, 178, 179, 187, 332, 343, 345, 367, 458)),
    "actions": ("action", (23,)),
    "conditionsdiseases": ("condition", (15,)),
    "senses": ("sense", (1, 3)),
    "spells/spells-xphb": ("spell", (12, 99, 200, 264)),
}
BOOK = "adventure/adventure-drde-bts"
ROOT_ZONE = "/adventureData/0/data/1/entries/7/entries"
SCRIPTS = (
    *study.NAMES,
    "backup_paths.py",
    "backup_scout.py",
    "grid_policy.py",
    "grid_audit.py",
    "horizon_map.mjs",
)
RANK = {"Invisibility": 2, "Polymorph": 4}


@lru_cache(None)
def rules():
    pins = {}
    for language in ("src", "cn"):
        base = ROOT / ("5etools-" + language) / "data"
        for name, (section, nos) in SOURCES.items():
            f = base / (name + ".json")
            rows = json.loads(f.read_bytes())[section]
            for i in nos:
                v = rows[i]
                pins[f"{language}/{name}.json#/{section}/{i}"] = digest(v)
            if language == "src" and section == "monster":
                owl = rows[332]
                watcher = rows[458]
                require(
                    owl["name"] == "Owl"
                    and owl["type"] == "beast"
                    and owl["speed"]["fly"] == 60
                    and owl["senses"] == ["Darkvision 120 ft."]
                    and owl["skill"]["stealth"] == "+5"
                    and owl["hp"]["average"] == 1
                    and owl["dex"] == 13
                    and owl["int"] == 2
                    and all(rows[i]["type"] == "celestial" for i in (179, 187)),
                    "changed form rules",
                )
                require(
                    watcher["name"] == "Violet Fungus Necrohulk"
                    and watcher["senses"] == ["Blindsight 60 ft."]
                    and watcher["initiative"]["proficiency"] == 1
                    and watcher["dex"] == 12
                    and str(watcher["cr"]) == "7"
                    and "8d6" in watcher["action"][2]["entries"][0]
                    and "Half damage" in watcher["action"][2]["entries"][0],
                    "different observer",
                )
            if language == "src" and section == "spell":
                require(
                    [rows[i]["name"] for i in nos]
                    == ["Arcane Eye", "Dimension Door", *study.SPELLS]
                    and all(
                        rows[i]["duration"][0].get("concentration")
                        and rows[i]["level"] == RANK[rows[i]["name"]]
                        for i in (200, 264)
                    ),
                    "different concentration terms",
                )
                catalog = sha(f.read_bytes())
        entries = json.loads((base / (BOOK + ".json")).read_bytes())["adventureData"][
            0
        ]["data"][1]["entries"][7]["entries"]
        for key in (4, 5):
            pins[f"{language}/{BOOK}.json#{ROOT_ZONE}/{key}"] = digest(entries[key])
        for i in (1, 2, 5, 6, 9, 12, 13):
            pins[f"{language}/{BOOK}.json#{ROOT_ZONE}/6/entries/{i}"] = digest(
                entries[6]["entries"][i]
            )
        require(entries[6]["entries"][12]["id"] == "2e4", "different tunnel")
    return pins, catalog


def verify_cast(r, q, mode):
    name = q["policy"]["detour"]
    spell = r["cast"]
    role = r["original"]
    receipt = r["told"]
    require(
        r["rankEligible"] is False
        and r["seed"] == q["world"]["seed"]
        and r["label"] == q["label"] == "confirmation"
        and q["world"]["survey"] is False
        and r["at"] == r["guide"] == "cove"
        and role["role"] == "Bard"
        and role["level"] == 10
        and role["cover"] == "total"
        and role["stealth"] == 10
        and role["speed"] == 30
        and role["hp"] > 0
        and r["custody"]
        == {
            "at": "cove",
            "holder": "rogue",
            "id": "B6-gem",
            "kind": "item",
            "zone": None,
        },
        "incorrect original actor or item",
    )
    require(
        receipt["who"] == "rogue"
        and receipt["to"] == "warlock"
        and r["started"] + 6 == receipt["at"]
        and receipt["id"] != spell["id"]
        and receipt["at"] == spell["at"] == r["paid"] == role["next"] - 6
        and r["route"][-1] == [r["started"], "cove"],
        "missing report or clock",
    )
    walk = [place for _, place in r["route"]]
    since = walk.index("cove")
    outward = [b for _, b in route.atlas("original", mode)["floor"]]
    grid.consistent(
        walk[since + 1 :] == outward + outward[-2::-1] + ["cove"],
        "unverified first journey",
    )
    info = r["printed"]
    require(
        name == spell["spell"] == info["name"] == r["concentration"]
        and info["sha256"] == rules()[1]
        and info["path"] == "5etools-src/data/spells/spells-xphb.json"
        and info["pointer"] == "/spell/" + ("264" if name == "Polymorph" else "200")
        and r["channel"] == "main"
        and set(role["prepared"]) >= {name, "Dimension Door"}
        and r["canReturn"]
        and spell["until"] == r["paid"] + 3600,
        "unavailable resource",
    )
    owl = name == "Polymorph"
    rank = RANK[name]
    require(
        spell["form"] == ("Owl" if owl else None)
        and r["temporaryHP"] == int(owl)
        and r["rank"] == rank
        and min(r["after"]) >= 0
        and len(r["before"]) == len(r["after"]) == 9
        and all(
            previous - current == int(i == rank)
            for i, (previous, current) in enumerate(
                zip(r["before"], r["after"], strict=True), 1
            )
        ),
        "unpaid or cumulative spell",
    )
    return {
        "at": r["paid"],
        "spell": name,
        "slot": rank,
        "levelFourPlus": sum(r["after"][3:]),
        "stealth": 5 if owl else role["stealth"],
        "flight": 60 if owl else 0,
        "darkvisionFromSpell": 120 if owl else 0,
        "temporaryHP": r["temporaryHP"],
        "trace": digest(r),
    }


def hide(mod, attempts):
    require(type(attempts) is int and attempts >= 1, "no eligible Hide action")
    return 1 - F(sum(face + mod < 15 for face in range(1, 21)), 20) ** attempts


def initiative(scout, enemy):
    """One roll for identical creatures. Keep ties separate for the DM."""

    def rolls(style):
        require(style in ("plain", "advantage", "disadvantage"), "invalid condition")
        if style == "plain":
            return Counter(range(1, 21))
        choose = min if style == "disadvantage" else max
        return Counter(choose(i, j) for i in range(1, 21) for j in range(1, 21))

    a = rolls(scout)
    b = rolls(enemy)
    result = Counter()
    for x, p in a.items():
        for y, q in b.items():
            diff = x + 1 - (y + 4)
            result["owl" if diff > 0 else "creatures" if diff < 0 else "tie"] += p * q
    return {k: F(n, result.total()) for k, n in result.items()}


def potential(mode):
    """Only test coverage at the B12 checkpoint. A total screen blocks
    blindsight. Missing information about cover is not an open approach."""
    d = route.atlas("original", mode)
    index = next(i for i, k in enumerate(d["eye"]) if k[1] == "B12")
    place = d["paths"][d["eye"][index]][-1]
    grid.consistent(place == [250, 100, 0], "different B12 approach")
    samples = []
    for z in range(0, 40, 5):
        scout = [place[0], place[1], z]

        def nearest(x, y, scout=scout):
            return min(
                route.span(route.diff([x + i, y + j, 0], scout), mode)
                for i in (0, 5)
                for j in (0, 5)
            )

        west, east = nearest(215, 50), nearest(275, 105)
        for cover in ("screened", "unknown", "exposed"):
            visible = (
                None
                if cover == "unknown"
                else cover == "exposed" and min(west, east) <= 60
            )
            samples.append(
                {
                    "grid": mode,
                    "elevation": z,
                    "westFeet": west,
                    "eastFeet": east,
                    "cover": cover,
                    "visibleToAtLeastOne": visible,
                    "temporaryHPLostIfCaught": 1 if visible else None,
                    "delivery": None,
                }
            )
    return samples


def read(path):
    pilot, bindings = json.loads((path / "complete.json").read_bytes())
    require(pilot is False, "not the independent group")
    data = []
    for (m, c, base, native, jobs), (mode, ref, uid, child, pins) in zip(
        study.groups(), bindings, strict=True
    ):
        require((m, c, base) == (mode, ref, uid), "unknown variant")
        for v in (child, native):
            verify_bundle(path / v, v)
        rows = []
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            a, b, v = json.loads((path / f"{child}-{i}.json").read_bytes())
            require(
                a == digest(jobs[i : i + 64])
                and digest(v) == pin == b
                and len(v) == 64,
                "wrong action order",
            )
            rows.extend(v)
        data.append(
            [child, json.loads((path / child / "manifest.json").read_bytes()), rows]
        )
    return data


def render(data):
    source = study.trials.prior.PUBLIC
    index = json.loads((source / "inputs.json").read_bytes())
    batches = {mode: {} for mode in grid.MODES}
    for (mode, ref, base, native, jobs), spec, (child, manifest, rows) in zip(
        study.groups(), index["groups"], data, strict=True
    ):
        original = {**spec[6], **spec[-1]}
        require(
            digest(original) == base
            and digest(manifest) == child
            and spec[3] == native
            and set(manifest) == set(original) | set(study.NAMES)
            and {k for k, v in manifest.items() if original.get(k) != v}
            == {"contest_day.mjs", "storm_cove_policy.mjs", *study.NAMES}
            and all(manifest[k] == sha((HERE / k).read_bytes()) for k in study.NAMES),
            "unrelated implementation",
        )
        for i, (q, r) in enumerate(zip(jobs, rows, strict=True)):
            key = ref, r["seed"], q["policy"]["detour"]
            require(key not in batches[mode], "duplicate effort")
            if i % 2:
                require(
                    rows[i - 1]["prior"] == r["prior"]
                    and rows[i - 1]["before"] == r["before"]
                    and rows[i - 1]["route"] == r["route"],
                    "different prefix",
                )
            batches[mode][key] = q, r
    results = {}

    def check(m, k, item):
        results[m, k] = verify_cast(item[1], item[0], m)

    sel = grid.choose(batches, check)
    phases = []
    points = []
    for m, group in batches.items():
        if m in sel["quarantined"]:
            continue
        points.extend(potential(m))
        for k in group:
            ref, seed, _ = k
            phases.append(dict(grid=m, ref=int(ref), seed=seed, **results[m, k]))
    dice = ["plain", "advantage", "disadvantage"]
    chances = [
        dict(owlRoll=a, groupRoll=b, **initiative(a, b)) for a in dice for b in dice
    ]
    files = {
        "casts.json": encode(data),
        "attempts.csv": csv(phases),
        "exposure.csv": csv(points),
        "initiative.csv": csv(chances),
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "scope": "payments-and-conditional-exposure",
            "grid": sel,
            "spells": len(phases),
            "seeds": len({r["seed"] for r in phases}),
            "sources": rules()[0],
            "hide": {
                str(mod): {str(n): str(hide(mod, n)) for n in (1, 3)} for mod in (5, 10)
            },
            "code": {k: sha((HERE / k).read_bytes()) for k in SCRIPTS},
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    result = render(json.loads((path / "casts.json").read_bytes()))
    require(
        set(result) == {f.name for f in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in result.items()),
        "changed partial routes",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        path, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external output only",
        )
        data = render(read(path))
        for k, v in data.items():
            write(out / k, v)
        meta = json.loads(data["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["spells"], meta["hide"])
