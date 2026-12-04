"""Printed exceptions to ordinary spell acquisition, with fixed campaign-independent picks."""
from functools import cache

ARCANE_ORDER = "Magus/Arcane Order/Magus2024"
OCCULTIST = "Monster Hunter/Occultist Guild/GrimHollowPG24"
DARK_PETITIONER = "Rogue/Dark Petitioner/ChroniclesOfEberron"
EMPTY = frozenset()

# The two paid-for identities of Occult Savant persist until a listed swap.
# Each choice is outside the ordinary Magus list and the Arcane Order's fixed table.
SAVANT = (
    (7, ("Web", "Detect Thoughts")),
    (9, ("Hypnotic Pattern", "Detect Thoughts")),
    (13, ("Hypnotic Pattern", "Arcane Eye")),
    (17, ("Passwall", "Arcane Eye")),
)
MYSTIC_CANTRIPS = frozenset(("Minor Illusion", "Mind Sliver"))
DARK_CANTRIPS = frozenset(("Guidance", "True Strike", "Message"))
RITUALS = (
    (10, ("Silence", "Augury")),
    (14, ("Silence", "Water Walk")),
)


def _selected(growth, level):
    return next((frozenset(names) for gate, names in reversed(growth) if level >= gate), EMPTY)


def special_grants(key, level, mode="", related=False):
    """Extra always-prepared leveled spells. Named grants elsewhere can be unioned safely."""
    if key == ARCANE_ORDER:
        return _selected(SAVANT, level)
    if key == OCCULTIST and level >= 15:
        return frozenset(("Counterspell",))
    return EMPTY


def ritual_choices(key, level, mode="", related=False):
    """The two learned rituals may be chosen for normal preparation; casting requires preparation."""
    return _selected(RITUALS, level) if key == OCCULTIST else EMPTY


def free_once(key, level, mode="", related=False):
    """A single free casting per Long Rest, in addition to normal slot casting."""
    return frozenset(("Counterspell",)) if key == OCCULTIST and level >= 15 else EMPTY


@cache
def _cleric_spells():
    from books import book_spells
    from dpr.resource_matrix.model import spell_data
    return frozenset(n for n, (_, classes) in spell_data().items() if "Cleric" in classes) | frozenset(
        book_spells("ChroniclesOfEberron", "Cleric"))


def _dark_eligible(level, name, record):
    if level < 3 or name not in _cleric_spells() or not record:
        return False
    rank = 1 + (level >= 7) + (level >= 13) + (level >= 19)
    return 0 < record["level"] <= rank


def allowed_new(key, level, name, record):
    """Check an ordinary new slot. Other classes continue through their existing eligibility filter."""
    if key != DARK_PETITIONER:
        return True
    return _dark_eligible(level, name, record) and (level == 3 or record.get("school") in ("E", "I"))


def allowed_replacement(key, level, name, record):
    """On a later Rogue level only one prior spell can be exchanged, from any Cleric school."""
    return key != DARK_PETITIONER or level > 3 and _dark_eligible(level, name, record)


def fixed_cantrips(key, level, default):
    """Resolve subclass cantrips before independent feat, ancestry and item grants."""
    if key == DARK_PETITIONER:
        if level < 3:
            return EMPTY
        return DARK_CANTRIPS | (frozenset(("Spare the Dying",)) if level >= 10 else EMPTY)
    ordinary = frozenset(default)
    if key == ARCANE_ORDER and level >= 3:
        return ordinary | MYSTIC_CANTRIPS
    return ordinary


def audit():
    from books import assets
    from casting_book import grant_rows, legal_list, slots
    from dpr.resource_matrix.model import spell_data
    from library import catalogue, write
    data = spell_data()
    subjects = catalogue()[0]
    own = legal_list(ARCANE_ORDER, "", False)
    traveler = assets(subjects[DARK_PETITIONER].book, "spell")["Traveler's Enigma"]
    assert (traveler["page"], traveler["level"], traveler["school"]) == (97, 3, "I")
    assert not MYSTIC_CANTRIPS & own and all(data[n][0]["level"] == 0 and "Wizard" in data[n][1] for n in MYSTIC_CANTRIPS)
    named = {n for _, how, n in grant_rows(ARCANE_ORDER) if how == "always"}
    for gate, pair in SAVANT:
        maximum = max(i for i, qty in enumerate(slots(ARCANE_ORDER, gate, ""), 1) if qty)
        assert len(set(pair)) == 2 and not set(pair) & (own | named)
        assert all("Wizard" in data[n][1] and 0 < data[n][0]["level"] <= maximum for n in pair)
    rows = []
    for key in (ARCANE_ORDER, OCCULTIST, DARK_PETITIONER):
        for level in range(1, 21):
            grants = special_grants(key, level)
            rituals = ritual_choices(key, level)
            free = free_once(key, level)
            cans = fixed_cantrips(key, level, ())
            if key == ARCANE_ORDER and level > 7:
                assert len(grants - special_grants(key, level-1)) <= 1
            if rituals:
                assert len(rituals) == 2 and not rituals & grants
                assert all(data[n][0].get("meta", {}).get("ritual") for n in rituals)
                if level == 10:
                    assert all(data[n][1] & {"Cleric", "Druid", "Wizard"} for n in rituals)
                elif level == 14:
                    assert len(rituals - ritual_choices(key, 13)) == 1
                else:
                    assert rituals == ritual_choices(key, level-1)
            if key == DARK_PETITIONER:
                assert not free and not rituals and not grants
                assert len(cans) == (0 if level < 3 else 3 if level < 10 else 4)
                assert "Traveler's Enigma" not in cans
                assert allowed_new(key, level, "Traveler's Enigma", traveler) == (level >= 13)
                assert allowed_new(key, level, "Healing Word", data["Healing Word"][0]) == (level == 3)
                assert allowed_replacement(key, level, "Healing Word", data["Healing Word"][0]) == (level >= 4)
            if key != OCCULTIST or level < 15:
                assert not free
            assert free <= grants
            parts = [" / ".join(sorted(x)) for x in (grants, rituals, free, cans)]
            rows.append((key, level, *parts, len(grants), len(rituals), int(bool(free))))
    write("spell-growth-extras-controls.csv",
          ["身份", "等级", "额外常备环法术", "习得仪式备选", "长休一次免槽", "具名额外或固定戏法",
           "额外常备数", "仪式知识数", "免槽次数"], rows)
    print("已复核三个身份各20级、首获与替换学派及出版物法表。")


if __name__ == "__main__":
    audit()
