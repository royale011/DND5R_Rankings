"""Capabilities of the fixed participant used in both the old and published task decks."""
from functools import lru_cache
import re


def reaction_defense(card, prepared, original):
    return original


def historical_cantrip(cls, level, window, name):
    # The first thirteen sheets stored leveled preparations separately. Their
    # chosen guide/damage cantrips were encoded in the task rules themselves.
    if name == "Guidance":
        return cls in ("Cleric", "Druid", "Artificer", "Warlock")
    if name == "Mending":
        return (cls == "Artificer" or cls in ("Cleric", "Wizard") and level >= 10
                or cls == "Wizard" and window == 3)
    return False


@lru_cache(maxsize=65536)
def has_cantrip(card, name):
    from recon_cards import WINDOWS
    if name == "Guidance" and getattr(card, "paid", "") == "Fey Pact":
        return True
    if card.base_access(name) not in ("", "换备"):
        return True
    if hasattr(card, "sheet_data"):
        # The paid publication has actual cantrip slots. An inherited feature
        # granting its own cantrips (such as Tome) has a separate budget.
        if name in card.sheet_data[5]:
            return True
        if not card.core or card.sheet_data[5]:
            return card.cls == "Warlock" and name == "Guidance" and card.base_access("Find Familiar") == "书契"
    return historical_cantrip(card.cls, card.lv, WINDOWS.index(card.window), name)


@lru_cache(maxsize=65536)
def familiar_available(card):
    # The task specifies a scout already in position. A druid's Wild Companion
    # and a prepared or book-ritual Find Familiar meet the same deadline.
    return (bool(card.base_access("Find Familiar", ritual=True))
            or card.cls == "Druid" and card.lv >= 2)


@lru_cache(maxsize=65536)
def scribe_proficient(card):
    return card.trained("Arcana") or has_tool(card, "Calligrapher's Supplies")


@lru_cache(maxsize=65536)
def has_tool(card, tool):
    choices={"Artificer":("Thieves' Tools","Tinker's Tools"),"Rogue":("Thieves' Tools",),
             "Treasure Hunter":("Thieves' Tools",),"Expert Sidekick":("Thieves' Tools",),
             "Scholar":("Calligrapher's Supplies","Herbalism Kit")}
    trained=set(choices.get(card.cls, ())) | set(getattr(card, "tool_proficiencies", ()))
    if hasattr(card, "source") and not card.core:
        from casting_book import base_subject
        for entry in base_subject(card.cls).obj.get("startingProficiencies",{}).get("tools",()):
            if isinstance(entry,str) and not any(w in entry.casefold() for w in ("choose","choice","one of","any")):
                trained.update(re.findall(r"\{@item ([^}|]+)",entry) or (entry,))
    return any(name.casefold().split("|")[0]==tool.casefold() for name in trained)


def action_permissions(profile, window):
    """Serialize choices for a field/day runner operating on archived sheets."""
    publication = profile.get("publication", {})
    explicit = set(publication.get("cantrip", ())) | set(profile.get("known", ()))
    cls, level = profile["cls"], profile["level"]
    use_legacy = not publication or not publication.get("cantrip") and cls in {
        "Artificer", "Bard", "Cleric", "Druid", "Sorcerer", "Warlock", "Wizard"}
    return {
        "guidance": ("Guidance" in explicit or profile.get("paidFeat") == "Fey Pact"
                     or use_legacy and historical_cantrip(cls, level, window, "Guidance")
                     or cls == "Warlock" and "Find Familiar" in profile.get("mastery", ())),
        "mending": "Mending" in explicit or use_legacy and historical_cantrip(cls, level, window, "Mending"),
        "familiar": ("Find Familiar" in explicit or "Find Familiar" in profile.get("ritual", ())
                     or cls == "Druid" and level >= 2),
        "scribeProficient": ("Arcana" in profile.get("trained", ())
                             or "Calligrapher's Supplies" in profile.get("toolProficiencies", ())),
    }
