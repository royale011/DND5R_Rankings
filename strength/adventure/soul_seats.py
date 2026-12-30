"""A seat swap at a declared checkpoint loses the old seat's spells and training."""

from dataclasses import dataclass, replace
from functools import lru_cache

from . import burden_sheets as weight
from . import soul_snapshot as snap
from .chain_catalog import read, require
from .validation import digest

W, C, L, R = snap.NAMES
SWAPS = ("party", W, L, R, C)
KEY = 100
TRAVEL_CLOTHES = 400
ROPE = 500
BLANKET = 300


@dataclass(frozen=True)
class Seat:
    name: str
    cls: str
    hp: int
    fallen: bool
    stable: bool
    where: str
    speed: int
    strength: int
    base: int
    gear: int
    cache: int
    arc: int
    trained: bool
    guidance: bool
    familiar: bool
    recovery: bool
    slots: tuple
    maximum: tuple
    hd: int

    @property
    def ready(self):
        return self.hp > 0 and not self.fallen

    @property
    def limit(self):
        return self.strength * 1500

    @property
    def can_cast(self):
        return self.cls in ("Wizard", "Warlock", "Cleric")

    def pay(self, rank):
        require(
            self.ready
            and self.can_cast
            and 0 < rank <= len(self.slots)
            and self.slots[rank - 1] > 0,
            "missing ritual payment",
        )
        a = list(self.slots)
        a[rank - 1] -= 1
        return replace(self, slots=tuple(a))


@lru_cache(None)
def kit(cls, level):
    return weight.kit(cls, level)


def load(cls, level):
    k = kit(cls, level)
    # Actual 2E actors carry component pouches. The wizard and warlock kits
    # already include them. Retain the cleric's amulet, too.
    parts = {name: cost for name, _, cost in k["items"]}
    extra = 200 if cls == "Cleric" and "Component Pouch" not in parts else 0
    outfit = parts.get(k["armor"], 0) + parts.get(
        "Traveler's Clothes", parts.get("Robe", 0)
    )
    require(outfit >= 400 and k["normal100"] == 1500 * k["strength"], "unassigned kit")
    return k["strength"], k["load100"] + extra, outfit


def seats(level, prior, doc, swap="party"):
    require(swap in SWAPS and level in (9, 10), "wrong roster")
    positions = {x["id"]: x for x in prior["final"]}
    require(set(positions) == set(snap.NAMES) and positions[C]["dead"], "lost death")
    summaries = {x["id"]: x for x in doc["register"]}
    supplies = dict(doc["supplies"])
    out = {}
    for i, n in enumerate(snap.NAMES):
        p = positions[n]
        m = summaries[n]
        name, hp, slots = prior["actors"][i]
        orig = n.title()
        skill = kit(orig, level)
        require(
            name == n
            and hp == p["hp"]
            and m["slots"] == slots
            and m["exhaustion"] == 0
            and m["freeAt"] <= prior["at"]
            and m["speed"] == 30
            and [int((v - 10) // 2) for v in skill["stats"]] == m["stats"],
            "different living person",
        )
        cls = "Ref" if swap == n else orig
        power, gear, cache = load(cls, level)
        same = cls == orig
        trained = same and "Arcana" in m["trained"]
        arc = m["arc"] if same else 2
        require(
            not same or m["floor"] == 1 and arc == m["stats"][3] + 4 * trained,
            "unpriced skill",
        )
        familiar = (
            same
            and ["Find Familiar", "book-ritual", "longBook"] in m["grants"]
            and "Find Familiar" in m["book"]
            and (n == L or supplies.get("wizard-book") == n)
        )
        guide = (
            same
            and ["Guidance", "direct", None] in m["grants"]
            and "Guidance" in m["known"]
        )
        recovery = (
            cls == "Wizard"
            and supplies.get("wizard-book") == n
            and "recovery" not in m["used"]
        )
        # The team has reached the checkpoint. A noncaster cannot inherit a
        # predecessor's slots, class proficiency, spellbook or recovery pool.
        out[n] = Seat(
            n,
            cls,
            hp,
            p["dead"],
            p["stable"],
            p["at"],
            m["speed"],
            power,
            weight.MASS[i],
            gear,
            cache,
            arc,
            trained,
            guide,
            familiar,
            recovery,
            tuple(m["slots"]) if same else (),
            tuple(m["max"]) if same else (),
            m["hd"],
        )
    return out


def restored(roster):
    p = roster[C]
    require(p.fallen and not p.ready, "not deceased")
    # Sensitivity starting condition: rejoined, conscious and able to act.
    # 1 HP is a conservative project value, not a written amount.
    return {
        i: replace(a, where="table") if a.ready else a for i, a in roster.items()
    } | {C: replace(p, hp=1, fallen=False, stable=False, where="table")}


def recover(a, priority):
    require(a.recovery and a.ready and a.where == "table", "no recovery available")
    slots = list(a.slots)
    budget = 5
    for n in priority:
        while n <= budget and slots[n - 1] < a.maximum[n - 1]:
            slots[n - 1] += 1
            budget -= n
    return replace(a, slots=tuple(slots), recovery=False)


def references():
    chapter = snap.roving
    book = chapter.BOOK
    fields = (
        "5/entries/4/entries/3",
        "5/entries/4/entries/4",
        "5/entries/4/entries/5/entries/3",
        "5/entries/6",
        "5/entries/8",
        "6/entries/9/items/9",
        "9/entries/5",
        "17/entries/1",
    )
    parts = [(book, chapter.ZONE + "/" + p) for p in fields]
    parts.append(("book/book-xphb.json", "/bookData/0/data/6/entries/4/entries/4"))
    for file, obj, ptr in [
        ("variantrules.json", "variantrule", (24, 50, 161, 184, 195, 220)),
        ("actions.json", "action", (21, 35)),
        ("spells/spells-xphb.json", "spell", (135, 143, 171, 180, 352)),
        ("class/class-wizard.json", "classFeature", (14, 15)),
        ("items.json", "item", (257, 364, 1938)),
        ("bestiary/bestiary-xmm.json", "monster", (213,)),
    ]:
        parts.extend((file, f"/{obj}/{x}") for x in ptr)
    return {f + "#" + p: digest(read(f, p)) for f, p in parts}
