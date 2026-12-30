"""Inventory of creature references and reviewed ordinary-block lookups.

A chapter mention is not evidence of contact. This module does not migrate
unique actors, adventure overrides, implicit species traits or rewards.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from functools import cache
from pathlib import Path

from strength.adventure import chapter_menu
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/monster-editions-20261227"
APPENDIX = ("book/book-xmm.json", "/bookData/0/data/3/entries/2/entries/1")
BOOKS = ("XMM", "MM")
# Only the named dependency is checked. There may be more opponents in
# the same chapter or program. These references are not a contact census.
CHECKS = {
    ("1A", "goblin"): ("captive_edition.py", "road"),
    ("1E", "orc"): ("mountain_sources.py", "gate"),
    ("1E", "ogre"): ("mountain_sources.py", "gate"),
    ("1E", "orog"): ("mountain_sources.py", "gate"),
    ("2C", "guard"): ("memory_hearing_rules.py", "wisdom"),
    ("2C", "noble"): ("memory_hearing_rules.py", "wisdom"),
    ("2C", "gargoyle"): ("celestial_six.py", "save"),
    ("axe", "chasme"): ("axe_return.py", "contact"),
    ("pangil", "veteran"): ("pangil_window.py", "initiative"),
    ("4D", "archmage"): ("workshop_rules.py", "bespoke"),
    ("4D", "iron golem"): ("workshop_rules.py", "bespoke"),
}


@cache
def book(edition):
    require(edition in BOOKS, "unsupported compendium")
    cards = read("bestiary/bestiary-" + edition.lower() + ".json", "/monster")
    rows = {x["name"].casefold(): x for x in cards}
    require(
        len(rows) == len(cards) and all(x["source"] == edition for x in cards),
        "ambiguous stat block",
    )
    return rows


@cache
def conversions():
    table = {}
    rows = read(*APPENDIX)["rows"]
    for source, target in rows:
        g = re.fullmatch(r"\{@creature ([^|{}]+)\|XMM\}", target)
        require(g and g[1].casefold() in book("XMM"), "unreviewed conversion")
        # The combined king/queen cell contains two links. The two
        # faerie-dragon cells cover seven colors in their display labels.
        for item in source.split("/"):
            t = re.fullmatch(r"\{@creature ([^|{}]+)\|MM(?:\|([^{}]+))?\}", item)
            require(t and t[1].casefold() in book("MM"), "missing old reference")
            key = t[1].casefold()
            originals = [key]
            if key.startswith("faerie dragon ("):
                label = re.fullmatch(r"Faerie Dragon \(if ([a-z, ]+)\)", t[2] or "")
                require(label, "missing color list")
                colors = (
                    label[1].replace(", or ", ", ").replace(" or ", ", ").split(", ")
                )
                originals = [f"faerie dragon ({v})" for v in colors]
                require(key in originals, "wrong representative")
            for o in originals:
                require(o in book("MM") and o not in table, "ambiguous conversion")
                table[o] = g[1].casefold()
    require(len(rows) == 59 and len(table) == 65, "check updated appendix")
    return table


def match(name):
    old = name.casefold()
    require(old in book("MM"), "not a regular old reference")
    if old in conversions():
        return "appendix", conversions()[old]
    if old in book("XMM"):
        return "same", old
    # Metadata, art, or an equal challenge rating cannot prove a variant.
    return "review", None


def ordinary(name, edition, *, source, variant):
    require(
        edition in BOOKS and source in BOOKS and variant is False,
        "review local rules first",
    )
    key = name.casefold()
    if source == "XMM":
        require(edition == "XMM", "no reverse mapping")
    elif edition == "XMM":
        _, key = match(name)
    require(key in book(edition), "manual adjudication required")
    row = book(edition)[key]
    require("_copy" not in row, "inherited attributes require inspection")
    return row


def modifier(row):
    value = row["cr"]
    if isinstance(value, dict):
        value = value["cr"]
    mult = row.get("initiative", {}).get("proficiency", 0)
    require(
        mult in (0, 1, 2) and set(row.get("initiative", {})) <= {"proficiency"},
        "initiative format",
    )
    return (row["dex"] - 10) // 2 + mult * (2 + max(0, (int(Fraction(value)) - 1) // 4))


def names(body):
    tags = set()
    for tag in re.findall(
        r"\{@creature ([^}]+)}", json.dumps(body, ensure_ascii=False)
    ):
        n, s, *_ = tag.split("|") + [""]
        tags.add((n.casefold(), s.upper() or "MM"))
    return tags


def tables():
    records = chapter_menu.run()["chapters"]
    footprints = []
    uses = defaultdict(list)
    verified = []
    marked = set()
    for t in records:
        if not t["main"]:
            continue
        chapter = read(*t["pointer"].split("#"))
        require(digest(chapter) == t["body"], "chapter moved")
        refs = names(chapter)
        old = sorted(n for n, s in refs if s == "MM")
        modern = sorted(n for n, s in refs if s == "XMM")
        require(set(modern) <= book("XMM").keys(), "modern names")
        labels = Counter(match(n)[0] for n in old)
        flags = (t["level"], t["day"])
        for n in old:
            uses[n].append("/".join(map(str, flags)))
            key = (t["day"], n)
            if key in CHECKS:
                source, field = CHECKS[key]
                script = Path(__file__).parent / source
                marked.add(key)
                verified.append(
                    {
                        "level": t["level"],
                        "day": t["day"],
                        "old": book("MM")[n]["name"],
                        "use": field,
                        "program": source,
                        "version": sha(script.read_bytes()),
                        "rankEligible": False,
                    }
                )
        footprints.append(
            {
                "level": t["level"],
                "day": t["day"],
                "chapter": t["pointer"],
                "old": len(old),
                "same": labels["same"],
                "appendix": labels["appendix"],
                "manual": labels["review"],
                "modern": len(modern),
                "other": len(refs) - len(old) - len(modern),
                "tags": digest(sorted(refs)),
                "rankEligible": False,
            }
        )
    pairs = []
    for old, locations in sorted(uses.items()):
        why, new = match(old)
        first = book("MM")[old]
        second = book("XMM")[new] if new else {}
        pairs.append(
            {
                "old": first["name"],
                "kind": why,
                "candidate": second.get("name", ""),
                "chapters": " ".join(locations),
                "original": digest(first),
                "current": digest(second) if new else "",
                "rankEligible": False,
            }
        )
    require(
        marked == CHECKS.keys() and len(footprints) == 53 and len(pairs) == 291,
        "incomplete audit",
    )
    return {"chapters": footprints, "matches": pairs, "dependencies": verified}


def build(out=None):
    tab = tables()
    meta = {
        "rankEligible": False,
        "default": "XMM",
        "comparison": "MM",
        "program": sha(Path(__file__).read_bytes()),
        "appendix": digest(read(*APPENDIX)),
        "menu": sha((chapter_menu.PUBLIC / "evidence.json").read_bytes()),
    }
    if out is None:
        prev = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = prev.pop("tables")
        require(meta == prev, "changed scope")
        for (k, rows), (name, n, h) in zip(tab.items(), files, strict=True):
            require(
                name == k + ".csv"
                and n == len(rows)
                and sha((PUBLIC / name).read_bytes()) == h
                and data(PUBLIC / name)
                == [{f: str(v) for f, v in r.items()} for r in rows],
                "old catalog",
            )
        return
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "outside checkout",
    )
    out.mkdir()
    meta["tables"] = [save(out, k, rows) for k, rows in tab.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["tables"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
