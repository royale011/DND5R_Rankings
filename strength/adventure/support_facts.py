"""Verify a supporting action independently from its use and its outcome."""

from dataclasses import dataclass

from .chain_catalog import read, require
from .validation import digest


@dataclass(frozen=True)
class Window:
    resource: str
    actor: str
    target: str
    at: int
    channel: str
    feet: int
    source: bool
    paid: bool
    visible: bool = False
    heard: bool = False
    willing: bool = False
    voice: bool = False
    gesture: bool = False
    path: bool = False
    prior: str = ""
    replace: bool = False
    skill: str = ""

    def check(self):
        require(
            self.actor
            and self.target
            and self.at >= 0
            and self.feet >= 0
            and self.paid
            and self.source,
            "missing grant or payment",
        )
        if self.resource == "Bardic Inspiration":
            require(
                self.actor != self.target
                and self.channel == "bonus"
                and self.feet <= 60
                and (self.visible or self.heard),
                "recipient cannot receive support",
            )
            return self.at + 3600
        require(
            self.resource == "Guidance"
            and self.skill
            and self.channel == "main"
            and self.willing
            and self.path
            and self.voice
            and self.gesture
            and self.feet <= 5,
            "not a legal touch",
        )
        require(not self.prior or self.replace, "prior concentration remains")
        return self.at + 60

    def effective(
        self, target, t, *, failed=False, skill=None, concentrating=False, spent=False
    ):
        expiry = self.check()
        if target != self.target or not self.at <= t < expiry:
            return False
        if self.resource == "Guidance":
            return skill == self.skill and concentrating
        return failed and not spent


def rest(start, until, busy=(), interruptions=()):
    """Consecutive downtime available to ONE person, not a collective reset.
    Caller resolves whether each activity actually precludes resting."""
    require(0 <= start <= until and all(0 <= a <= b for a, b in busy), "invalid clock")
    for a, b in sorted(busy):
        if b <= start or a >= start + 3600:
            continue
        start = max(start, b)
    end = start + 3600
    return (
        end
        if end <= until and not any(start <= t < end for t in interruptions)
        else None
    )


def references():
    files = {
        "actions.json": ["/action/2", "/action/9", "/action/6"],
        "bestiary/bestiary-mm.json": ["/monster/211"],
        "adventure/adventure-pabtso.json": [
            "/adventureData/0/data/1/entries/7/entries/4/entries/4"
        ],
        "class/class-bard.json": ["/classFeature/28", "/classFeature/34"],
        "spells/spells-xphb.json": ["/spell/171"],
        "variantrules.json": [
            "/variantrule/" + str(i) for i in (34, 53, 117, 142, 195, 225)
        ],
        "conditionsdiseases.json": ["/condition/7", "/condition/11"],
        "book/book-xphb.json": [
            "/bookData/0/data/1/entries/16/entries/3/entries/5/entries/2/entries/3/entries/0"
        ],
        "book/book-xsac.json": [
            "/bookData/0/data/0/entries/5/entries/0/entries/0/entries/17"
        ],
        "book/book-xdmg.json": ["/bookData/0/data/2/entries/3/entries/4/entries/2"],
        "adventure/adventure-kftgv.json": [
            "/adventureData/0/data/1/entries/" + p
            for p in ("6/entries/4", "7/entries/2/entries/13", "7/entries/2/entries/14")
        ],
        "adventure/adventure-tftyp-atg.json": [
            "/adventureData/0/data/1/entries/9/entries/26"
        ],
    }
    require(
        "enough movement"
        in str(read("book/book-xphb.json", files["book/book-xphb.json"][0]))
        and read("spells/spells-xphb.json", "/spell/171/range/distance/type") == "touch"
        and read("class/class-bard.json", "/classFeature/34/name")
        == "Font of Inspiration",
        "version changed",
    )
    return {k + "#" + p: digest(read(k, p)) for k, ps in files.items() for p in ps}


def roll(parts, size):
    for j in range(32):
        x = int(digest([*parts, j])[:8], 16)
        if x < (2**32 // size) * size:
            return 1 + x % size
    raise ValueError("rejection limit")
