"""Verified first-party options distributed outside the main 5etools data tree."""
from functools import lru_cache
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DROPS = "DnDBeyondDrops"
DROPS_PATH = ROOT / "5etools-homebrew/collection/D&D Beyond; D&D Beyond Drops.json"

@lru_cache(None)
def drops():
    data = json.loads(DROPS_PATH.read_text("utf-8-sig"))
    meta = next(s for s in data["_meta"]["sources"] if s["json"] == DROPS)
    if "D&D Beyond" not in meta["authors"]:
        raise ValueError("Drops publisher mismatch")
    return data

def drop_spell_classes(spell):
    lists=spell.get("classes", {})
    return {c["name"] for key in ("fromClassList","fromClassListVariant") for c in lists.get(key, ())
            if c.get("source") in ("XPHB", "EFA", "PHB", "TCE")}

def published_spells(read):
    """Prefer revised rules, retain unreplaced older spell names and native eligibility."""
    lookup = read("generated/gendata-spell-source-lookup.json")
    index = read("spells/index.json")
    result = {}
    # Source priority only settles equal names. It does not make a spell on
    # a subclass/arcanum/feat list a freely prepared class spell.
    priority = ["XPHB","AU","WoW","EFA","FRHoF","RHW","TCE","XGE","FTD","PHB"]
    for source in dict.fromkeys([*priority, *index]):
        if source not in index:
            continue
        for obj in read("spells/"+index[source])["spell"]:
            if obj["source"] != source or obj["name"] in result or source.lower().startswith(("ua","xua")):
                continue
            name = obj["name"]
            associations = lookup.get(source.lower(), {}).get(name.lower(), {})
            owners = set()
            for k in ("class","classVariant"):
                by_edition = associations.get(k,{})
                for edition in ("XPHB","EFA","PHB","TCE"):
                    owners.update(by_edition.get(edition, ()))
            result[name] = (obj,owners)
    for obj in drops().get("spell", ()):
        if obj["name"] in result:
            raise ValueError(("Drops name needs explicit edition resolution",obj["name"]))
        result[obj["name"]] = obj,drop_spell_classes(obj)
    return result
