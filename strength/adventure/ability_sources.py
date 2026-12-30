"""Check the edition and location of every remaining L13 same-card subclass, down to source nodes."""

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from strength.adventure import ability_window as rules
from strength.adventure import (
    inputs,
    paired_loadouts,
    secure_features,
    shared_actions_report,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest

SELECTIONS = {
    "force": (3, "Brute Force", ""),
    "first": (3, "Kick in the Door", ""),
    "hunt": (10, "Monster Kill", ""),
    "heart": (6, "Manifest Blow", "Forged Heart"),
    "turn": (7, "Unyielding Determination", ""),
    "magic": (10, "Magic Resistance", ""),
    "axe": (3, "Viking Weapon Mastery", ""),
    "lives": (3, "Feline Nature", "Nine Lives"),
}
PAIRS = (
    shared_actions_report.PUBLIC / "comparison.csv",
    paired_loadouts.PUBLIC / "pairs.csv",
)
DIRECTORIES = {"5etools-src", "5etools-unearthed-arcana", "5etools-homebrew"}
KEYS = ("className", "name", "source", "classSource", "shortName")


def pending():
    pool = {}
    for label, file in zip(("core", "extended"), PAIRS, strict=True):
        for row in data(file):
            name = row["identity"]
            if row["sameCard"] == "1" and name not in secure_features.PACKAGES:
                require(name not in pool, "duplicate identity")
                pool[name] = label
    require(Counter(pool.values()) == {"core": 64, "extended": 21}, "recheck selection")
    return pool


def path_of(path):
    k = Path(path)
    require(
        not k.is_absolute()
        and k.parts[0] in DIRECTORIES
        and k.suffix == ".json"
        and (ROOT / k).resolve().is_relative_to((ROOT / k.parts[0]).resolve()),
        "non-public source",
    )
    return ROOT / k


def identity(row):
    return "/".join(row[k] for k in KEYS[:3])


def candidates():
    with inputs.full_vocabulary() as (ss, *_):
        return [
            [
                k,
                ss[k].cn,
                ss[k].group,
                ss[k].path.relative_to(ROOT).as_posix(),
                [ss[k].obj[label] for label in KEYS],
                sorted(digest(node) for level, node in ss[k].features if level <= 13),
            ]
            for k in pending()
        ]


def inspect_rows(records):
    @lru_cache(maxsize=6)
    def load(path):
        return json.loads(path_of(path).read_text("utf-8-sig"))

    pool = pending()
    require([t[0] for t in records] == list(pool), "missing same-card entry")
    tags = {row[0]: k for k, row in rules.CARDS.items()}
    require(tags.keys() <= pool.keys(), "untracked ability")
    found = Counter()
    subjects = []
    details = []
    for k, cn, group, path, keys, hashes in records:
        book = load(path)
        pairs = [
            (j, x)
            for j, x in enumerate(book["subclass"])
            if [x.get(q) for q in KEYS] == keys
        ]
        require(len(pairs) == 1, "ambiguous subclass printing")
        idx, ob = pairs[0]
        require(identity(ob) == k, "wrong subclass source")
        tag = tags.get(k, "")
        if tag:
            require(rules.CARDS[tag][1] == ob["shortName"], "wrong school")
        featured = rules.CARDS[tag][2][-1].split("+") if tag else []
        entries = [
            (j, t)
            for j, t in enumerate(book["subclassFeature"])
            if t.get("subclassSource") == ob["source"]
            and t.get("className") == ob["className"]
            and t.get("subclassShortName") == ob["shortName"]
            and t["level"] <= 13
        ]
        require(
            entries and sorted(digest(t) for _, t in entries) == hashes,
            "wrong class feature edition: " + k,
        )
        subjects.append(
            {
                "identity": k,
                "label": cn,
                "group": group,
                "pool": pool[k],
                "source": path,
                "header": f"/subclass/{idx}",
                "reference": ob["classSource"],
                "copied": "_copy" in ob,
                "sha256": digest(ob),
                "nodes": len(entries),
                "probe": tag,
                "review": "gear"
                if tag == "viking"
                else "partial"
                if tag
                else "waiting",
                "rankEligible": False,
            }
        )
        for j, t in entries:
            marks = [
                mark
                for mark in featured
                if SELECTIONS[mark][:2] == (t["level"], t["name"])
            ]
            require(len(marks) <= 1, "ambiguous feature")
            mark = marks[0] if marks else ""
            part = SELECTIONS[mark][2] if mark else ""
            if part:
                require(
                    '"name":"' + part + '"' in json.dumps(t, separators=(",", ":")),
                    "missing sub-option",
                )
            found.update(marks)
            details.append(
                {
                    "identity": k,
                    "pointer": f"/subclassFeature/{j}",
                    "source": t["source"],
                    "level": t["level"],
                    "name": t["name"],
                    "sha256": digest(t),
                    "probe": mark,
                    "option": part,
                    "rankEligible": False,
                }
            )
    require(
        found == Counter(dict.fromkeys(SELECTIONS, 1)),
        "missing or duplicated source node",
    )
    return {"subjects": subjects, "nodes": details}
