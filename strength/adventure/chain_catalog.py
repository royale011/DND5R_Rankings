"""Source-checked candidate chapters and distinct links within them, without ranking weights."""

import csv
import io
import json
import re
from functools import lru_cache

from .live_pilot import HERE, ROOT, sha
from .validation import digest

DIRECTORY = ROOT / "5etools-src/data"
SHORTLIST = HERE / "chain_candidates.json"
PINS = HERE / "chain_sources.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


@lru_cache(maxsize=6)
def document(file):
    path = DIRECTORY / file
    require(path.resolve().is_relative_to(DIRECTORY) and path.suffix == ".json", "foreign data source")
    return json.loads(path.read_bytes())


def read(file, pointer):
    target = document(file)
    require(pointer.startswith("/"), "not a source pointer")
    for part in pointer[1:].split("/"):
        target = target[int(part)] if isinstance(target, list) else target[part]
    return target


def check_candidates(rows):
    catalogue = {e["id"]: e for e in document("adventures.json")["adventure"]}
    seen = set()
    for row in rows:
        key, book, level = row["id"], row["book"], row["level"]
        require(re.fullmatch("[a-z][a-z-]+", key) and key not in seen, "duplicate scenario")
        seen.add(key)
        require(catalogue[book].get("author") == "Wizards RPG Team", "not an official candidate")
        require(
            type(level) is int and 1 <= level <= 20 and row["stage"] in ("优先", "候选", "待定", "反例"),
            "invalid scope",
        )
        source = "adventure/adventure-" + book.lower() + ".json"
        path = "/adventureData/0/data/" + str(row["chapter"])
        require(read(source, path)["name"] == row["title"], "changed chapter")
        pointer, checksum = row["levelSource"]
        text = read(source, pointer)
        require(
            pointer.startswith(path + "/")
            and sha(text.encode()) == checksum
            and re.search(
                r"\b(?:level " + str(level) + r"|" + str(level) + r"(?:st|nd|rd|th)[- ]level)\b",
                text,
                re.IGNORECASE,
            ),
            "wrong character level: " + key,
        )
        require(
            len(row["events"]) >= 2 and row["goal"] and row["pressure"] and row["caution"],
            "missing task scope",
        )
        pointers = set()
        for part, anchor in row["events"]:
            require(
                part.startswith(path + "/entries/")
                and part not in pointers
                and digest(read(source, part)) == anchor,
                "different source event: " + key,
            )
            pointers.add(part)
    return rows


def source_facts():
    document.cache_clear()
    sources = json.loads(PINS.read_bytes())
    facts = {}
    for k, (path, ref, code) in sources.items():
        value = read(path, ref)
        require(digest(value) == code, "unreviewed source " + k)
        facts[k] = value
    for name, rule in [("help", "Help"), ("dash", "Dash"), ("difficult", "Difficult Terrain")]:
        require((facts[name]["source"], facts[name]["name"]) == ("XPHB", rule), "wrong modern rule")
    priest = facts["priest"]
    npc = facts["Tonalli"]["_copy"]
    require(
        (npc["name"], npc["source"]) == (priest["name"], priest["source"]) == ("Priest", "MM")
        and npc["_templates"] == [{"name": "Mountain Dwarf", "source": "PHB"}]
        and facts["dwarf"]["name"] == "Mountain Dwarf"
        and facts["dwarf"]["source"] == "PHB",
        "wrong NPC ancestry",
    )
    require(facts["dwarf"]["apply"]["_root"]["speed"]["walk"] == 25, "changed NPC movement")
    return facts


def catalog():
    source_facts()
    return check_candidates(json.loads(SHORTLIST.read_bytes()))


def table():
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "等级",
            "书目",
            "章节",
            "主要考验",
            "拟核对的结果",
            "限制与反例",
            "阶段",
            "编号",
            "资料文件",
            "等级原文位置",
            "相关段落",
        ]
    )
    for row in catalog():
        writer.writerow(
            [
                row["level"],
                row["book"],
                row["title"],
                row["pressure"],
                row["goal"],
                row["caution"],
                row["stage"],
                row["id"],
                "5etools-src/data/adventure/adventure-" + row["book"].lower() + ".json",
                row["levelSource"][0],
                " | ".join(x[0] for x in row["events"]),
            ]
        )
    return stream.getvalue().encode("utf-8-sig")
