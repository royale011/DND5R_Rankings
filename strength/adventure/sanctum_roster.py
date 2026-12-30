"""Rebuild and verify the selected level-18 cards from the same frozen origin as chapter 9."""

import json

from strength.adventure import burden_sheets, continuity_edition
from strength.adventure.chain_catalog import require
from strength.adventure.field_profiles import packet_rows
from strength.adventure.field_profiles import stamp as reference_stamp
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest

if __package__:
    from . import sanctum_clash as clash
else:
    import sanctum_clash as clash


def project_card(value, skills):
    card = value["profile"]
    spells = (
        "Heal",
        "Healing Word",
        "Mass Heal",
        "Cure Wounds",
        "Magic Missile",
        "Shield",
        "Mage Armor",
        "Wall of Force",
        "Maze",
        "Invisibility",
        "Wish",
    )
    d = {
        k: card[k]
        for k in (
            "cls",
            "hp",
            "speed",
            "ac",
            "pb",
            "dc",
            "stat",
            "save",
            "slots",
            "atts",
            "level",
        )
    }
    d["stealth"] = card["skills"][skills.index("Stealth")]
    d["trained"] = "Stealth" in card["trained"]
    d["perception"] = card["skills"][skills.index("Perception")]
    d["alertSkill"] = "Perception" in card["trained"]
    d["survival"] = card["skills"][skills.index("Survival")]
    d["survivalTrained"] = "Survival" in card["trained"]
    d["medicine"] = card["skills"][skills.index("Medicine")]
    d["abilities"] = {
        k: (
            "native"
            if any(
                v["resource"] == k and v["acquisition"] == "acquired"
                for v in value.get("direct", [])
            )
            else "local"
        )
        for k in spells
        if k in card["known"]
    }
    d["mastery"] = "Magic Missile" in card["mastery"]
    d["stock"] = {
        v["resource"]: v["maximum"]
        for v in value.get("martial", {}).get("resources", [])
    }
    d["source"] = digest(card)
    return d


def prepare(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external cache")
    root.mkdir(exist_ok=True)
    catalog = json.loads(clash.FILE.read_bytes())
    parents = {k: root / k / label for k, label in catalog["parents"].items()}
    if not all(t.is_dir() for t in parents.values()):
        require(all(not t.exists() for t in parents.values()), "provide a clean cache")
        require(continuity_edition.inputs(root) == parents, "changed origin")
    roster = continuity_edition.opened(parents["same"])
    raw = json.loads(roster["packet.json"])
    rows = {
        t["profile"]["cls"]: project_card(t, raw["world"]["skills"])
        for t in raw["selections"].values()
    }
    (ref,) = packet_rows("Ref", 18, None)
    require(ref["source"] == catalog["reserve"], "unpaid reference")
    rows["Ref"] = project_card(json.loads(json.dumps(ref)), raw["world"]["skills"])
    require(reference_stamp(ref["profile"]) == ref["digest"], "changed reference")
    rows["Ref"]["source"] = ref["digest"]
    require(rows == clash.cards(), "unverified selection")
    for who in ("Fighter", "Rogue"):
        require(
            ("Shortsword", 1, 200)
            in [tuple(t) for t in burden_sheets.kit(who, 18)["items"]],
            "missing sword",
        )
    return {
        g: continuity_edition.earlier(root, parents, g, "same")
        for g in clash.watch.MODES
    }
