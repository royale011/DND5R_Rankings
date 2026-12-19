"""Additional rules for a relief party. Bind to the same official sources as the observers."""

from . import lookout_sources
from .field_profiles import require
from .party_edition import document
from .validation import digest


def evidence():
    result = lookout_sources.evidence()
    for file, path, name in (
        (
            "book/book-xphb",
            "bookData/0/data/1/entries/17/entries/9/entries/4",
            "Death Saving Throws",
        ),
        (
            "book/book-xphb",
            "bookData/0/data/1/entries/17/entries/9/entries/5",
            "Stabilizing a Character",
        ),
        (
            "book/book-xphb",
            "bookData/0/data/7/entries/3/entries/4/entries/1",
            "One Spell with a Spell Slot per Turn",
        ),
        ("actions", "action/21", "Help"),
        ("class/class-wizard", "classFeature/20", "Memorize Spell"),
        ("spells/spells-xphb", "spell/200", "Invisibility"),
        ("spells/spells-xphb", "spell/351", "Teleportation Circle"),
        *(
            ("conditionsdiseases", "condition/" + str(i), n)
            for i, n in (
                (11, "Grappled"),
                (13, "Incapacitated"),
                (15, "Invisible"),
                (23, "Prone"),
                (29, "Unconscious"),
            )
        ),
    ):
        file = "5etools-src/data/" + file + ".json"
        pin, item = document(file)
        for part in path.split("/"):
            item = item[int(part)] if isinstance(item, list) else item[part]
        require(
            item["name"] == name and item.get("source", "XPHB") == "XPHB",
            "changed source: " + name,
        )
        result[name] = {
            "file": file,
            "sha256": pin,
            "pointer": "/" + path,
            "record": digest(item),
            "page": item.get("page"),
        }
    return result
