"""Only the rule pointers and their checksums are published, never the underlying books."""

import json

from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest
from strength.storage import ROOT

BOOK = "5etools-homebrew/collection/Kobold Press; Northlands Worldbook.json"
ROWS = (
    ("actions.json", "action", [2, 31]),
    ("items-base.json", "baseitem", [7, 75, 115, 118, 179, 194]),
    ("items-base.json", "itemProperty", [1, 3, 10, 12, 23, 25]),
    ("items-base.json", "itemMastery", [1, 4, 5, 7]),
    ("class/class-fighter.json", "class", [1]),
    ("class/class-fighter.json", "classFeature", [25, 26, 30, 36, 38, 41]),
    ("conditionsdiseases.json", "condition", [29]),
)


def stamps():
    out = {}
    for doc, key, indices in ROWS:
        for i in indices:
            ptr = f"/{key}/{i}"
            obj = read(doc, ptr)
            require(obj.get("source") == "XPHB", "wrong edition")
            out[f"{doc}#{ptr}"] = digest(obj)
    special = json.loads((ROOT / BOOK).read_bytes())["subclassFeature"][24]
    require(special["name"] == "Viking Weapon Mastery", "wrong bonus")
    out[BOOK + "#/subclassFeature/24"] = digest(special)
    return out


if __name__ == "__main__":
    print(digest(stamps()))
