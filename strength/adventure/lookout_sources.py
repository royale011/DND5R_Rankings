"""Record rule locations and digests, not the adventure text or its map."""

from . import dens_grid as room
from .field_profiles import require
from .party_edition import document
from .validation import digest


def evidence():
    items = {}

    def pin(file, pointer, expected):
        path = "5etools-src/data/" + file + ".json"
        stamp, node = document(path)
        for part in pointer.split("/")[1:]:
            node = node[int(part)] if isinstance(node, list) else node[part]
        require(
            expected in (node.get("name"), node.get("id")),
            "changed source: " + expected,
        )
        items[expected] = {
            "file": path,
            "sha256": stamp,
            "pointer": pointer,
            "record": digest(node),
            "page": node.get("page"),
        }
        return node

    chamber = "/adventureData/0/data/1/entries/7/entries/"
    for path, name in (
        ("4", "2b7"),
        ("5/entries/5", "2bd"),
        ("6/entries/1", "2bf"),
        ("6/entries/2", "2c1"),
        ("6/entries/5", "2d1"),
        ("6/entries/6", "2d3"),
        ("6/entries/12", "2e4"),
    ):
        pin("adventure/adventure-drde-bts", chamber + path, name)
    for book, path, name in [
        ("xdmg", "3/entries/2/entries/1", "Structured Turns"),
        ("xdmg", "6/entries/5/entries/4", "Passive Checks"),
        ("xdmg", "8/entries/5/entries/4", "Perception and Encounters"),
        ("xdmg", "9/entries/1", "Rolling Initiative"),
        ("xphb", "16/entries/2/entries/2", "Initiative"),
        ("xphb", "16/entries/2/entries/3/entries/2", "Communicating"),
        ("xphb", "16/entries/3/entries/9", "Moving around Other Creatures"),
    ]:
        pin("book/book-" + book, "/bookData/0/data/1/entries/" + path, name)
    for index, name in [
        (40, "Assassin"),
        (178, "Giant Crocodile"),
        (283, "Mage"),
        (332, "Owl"),
        (343, "Pirate"),
        (345, "Pirate Captain"),
    ]:
        m = pin("bestiary/bestiary-xmm", f"/monster/{index}", name)
        if name == "Mage":
            spells = str(m["spellcasting"][0]["will"])
            require(
                "Detect Magic" in spells
                and "Mage Armor" in spells
                and m["passive"] == 14,
                "mage capabilities",
            )
        if name == "Assassin":
            require(m["passive"] == 16 and m["speed"]["walk"] == 30, "observer")
    for i, n in [
        (12, "Arcane Eye"),
        (96, "Detect Magic"),
        (99, "Dimension Door"),
        (180, "Healing Word"),
        (216, "Mage Armor"),
        (232, "Message"),
        (254, "Pass without Trace"),
        (264, "Polymorph"),
        (304, "Shield"),
    ]:
        spell = pin("spells/spells-xphb", f"/spell/{i}", n)
        if i == 96:
            require(
                spell["time"] == [{"number": 1, "unit": "action"}]
                and spell["duration"][0]["concentration"]
                and spell["duration"][0]["duration"] == {"type": "minute", "amount": 10}
                and all(
                    word in spell["entries"][0]
                    for word in ("30 feet", "visible", "Magic", "aura")
                ),
                "detection rules",
            )
    for i, n in [
        (20, "Bright Light"),
        (49, "Darkness"),
        (150, "Magical Effect"),
        (166, "Passive Perception"),
        (180, "Reaction"),
    ]:
        pin("variantrules", f"/variantrule/{i}", n)
    for i, n in [
        (6, "Dash"),
        (23, "Hide"),
        (28, "Magic"),
        (35, "Ready"),
        (37, "Search"),
    ]:
        pin("actions", f"/action/{i}", n)
    pin("class/class-druid", "/classFeature/25", "Wild Shape")
    items["map"] = {k: room.MAP[k] for k in ("source", "sha256")}
    return items
