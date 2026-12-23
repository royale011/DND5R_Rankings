"""Evidence for 3A. Keep the exterior routes out of the published rule sources."""

from .chain_catalog import read, require
from .validation import digest


def inputs():
    root = "/adventureData/0/data/1/entries/"
    entries = {
        "2": "Steading of the Hill Giant Chief",
        "3": "Running the Adventures",
        "5/entries/1": "Adventure Start",
        "6/entries/3/entries/0/entries/1": "Doors",
        "6/entries/4": "Random Encounters",
        "7/entries/1": "1. Front Gate and Foyer",
        "7/entries/2": "1B. Tower Guard",
        "7/entries/11": "10. Small Dining Room",
        "8/entries/2/entries/0/entries/1": "Doors",
        "8/entries/2/entries/0/entries/3": "Secret Doors",
        "8/entries/3": "Random Encounters",
        "9/entries/26": "33. Chief's Secret Treasure Room",
    }
    refs = {
        "adventure/adventure-tftyp-atg.json": {root + k: v for k, v in entries.items()},
        "book/book-xphb.json": {
            "/bookData/0/data/1/entries/16/entries/2/entries/3/entries/2": "Communicating",
            "/bookData/0/data/1/entries/16/entries/3/entries/8": "Creature Size",
            "/bookData/0/data/1/entries/16/entries/3/entries/9": "Moving around Other Creatures",
            "/bookData/0/data/2/entries/3/entries/4/entries/6": "Choose Languages",
            "/bookData/0/data/1/entries/16/entries/5": "Cover",
        },
        "book/book-xdmg.json": {
            "/bookData/0/data/1/entries/6/entries/5/entries/2": "Trying Again",
            "/bookData/0/data/1/entries/9/entries/5/entries/6": "Cover",
        },
        "book/book-xge.json": {
            "/bookData/0/data/2/entries/5/entries/1": "Waking Someone"
        },
        "actions.json": {
            "/action/23": "Hide",
            "/action/27": "Influence",
            "/action/37": "Search",
        },
        "conditionsdiseases.json": {
            "/status/2": "Concentration",
            "/condition/29": "Unconscious",
            "/condition/15": "Invisible",
        },
        "variantrules.json": {
            "/variantrule/32": "Cover",
            "/variantrule/53": "Difficult Terrain",
            "/variantrule/166": "Passive Perception",
        },
        "class/class-rogue.json": {"/classFeature/38": "Reliable Talent"},
        "bestiary/bestiary-mm.json": {
            "/monster/86": "Commoner",
            "/monster/221": "Hill Giant",
        },
        "spells/spells-xphb.json": {
            "/spell/185": "Hex",
            "/spell/180": "Healing Word",
            "/spell/200": "Invisibility",
            "/spell/217": "Mage Hand",
            "/spell/171": "Guidance",
            "/spell/99": "Dimension Door",
            "/spell/209": "Light",
        },
        "items.json": {"/item/1177": "Iron Spike"},
    }
    facts = {}
    for file, items in refs.items():
        for ptr, name in items.items():
            record = read(file, ptr)
            require(record["name"] == name, name + " changed")
            facts[file + "#" + ptr] = digest(record)
    return facts
