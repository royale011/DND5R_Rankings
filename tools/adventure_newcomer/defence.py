"""One explicit 7th-level choice at fixed AC and load. Scoped to rebuilt Champion."""

from contextlib import contextmanager
from unittest.mock import patch
import json, hashlib
from strength.adventure import roles_loadout, burden_sheets
from strength.adventure.chain_catalog import require
from strength.storage import ROOT


@contextmanager
def shield():
    raw = (ROOT / "5etools-src/data/feats.json").read_bytes()
    require(
        hashlib.sha256(raw).hexdigest()
        == "7463fcbe9d5f3d01428b6c3433186c6b5c405d0187d976de2c081f9edcd5fbc2",
        "recheck text",
    )
    feats = json.loads(raw)["feat"]
    for i, name in ((22, "Archery"), (82, "Defense")):
        require(
            (feats[i]["name"], feats[i]["source"], feats[i]["category"])
            == (name, "XPHB", "FS"),
            "unknown style",
        )
    card = burden_sheets.kit("Fighter", 13)
    require(
        card["armor"] == "Studded Leather Armor"
        and card["baseAC"] == 17
        and card["defenseStyle"] == 0
        and not card["shield"],
        "other armour",
    )
    prior = roles_loadout.Member.__init__

    def equip(actor, i, pos, sheet, info, form, *, common=True):
        prior(actor, i, pos, sheet, info, form, common=common)
        if form == "Champion":
            require(
                actor.ac == 17
                and actor.archery
                and actor.level("Fighter") == 13
                and sheet.school == form
                and sheet.stats[1] == 5,
                "different choice",
            )
            actor.ac += 1

    with patch.object(roles_loadout.Member, "__init__", equip):
        yield
