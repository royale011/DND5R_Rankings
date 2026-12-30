"""Bind a real ancestry to linked openings. Only ordinary spells on the three named progressions."""

from dataclasses import dataclass

from strength.adventure import celestial_growth
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest


@dataclass(frozen=True)
class Growth:
    cls: str
    owner: str
    level: int
    prepared: frozenset[str]
    previous: str | None
    proof: str

    @property
    def seal(self):
        return digest(
            [
                self.cls,
                self.owner,
                self.level,
                sorted(self.prepared),
                self.previous,
                self.proof,
            ]
        )


def record(cls, owner, choices, *, authority):
    """Authority verifies each grant, class list, source, level and available capacity.
    Pass snapshots for each class level, excluding free grants and cantrips.
    A long rest or a new question is not a class level.
    """
    require(
        cls in celestial_growth.TABLES
        and type(owner) is str
        and owner.strip()
        and callable(authority)
        and type(choices) is tuple
        and 1 <= len(choices) <= 20,
        "unsupported history",
    )
    capacity = celestial_growth.source()[cls]
    history = []
    for lv, selected in enumerate(choices, 1):
        require(
            type(selected) is frozenset
            and len(selected) == capacity[lv]
            and all(
                type(t) is str and t.count("|") == 1 and all(t.split("|"))
                for t in selected
            ),
            "incomplete ordinary choices",
        )
        before = history[-1].prepared if lv > 1 else frozenset()
        added = selected - before
        require(
            len(before - selected) <= 1
            and len(added) <= capacity[lv] - capacity[lv - 1] + int(lv > 1),
            "too many replacements",
        )
        evidence = authority(cls, owner, lv, selected, added)
        require(
            type(evidence) is str
            and len(evidence) == 64
            and set(evidence) <= set("0123456789abcdef"),
            "unverified spells",
        )
        history.append(
            Growth(
                cls,
                owner,
                lv,
                selected,
                history[-1].seal if history else None,
                evidence,
            )
        )
    return tuple(history)


def connect(history, *, linked, prior=None, named=False, declared=None):
    """The determination of actual continuity belongs to the adventure, not to a search policy."""
    require(
        type(history) is tuple and history and type(linked) is type(named) is bool,
        "missing assignment",
    )
    for i, t in enumerate(history):
        require(
            isinstance(t, Growth)
            and (t.owner, t.cls, t.level) == (history[0].owner, history[0].cls, i + 1)
            and len(t.prepared) == celestial_growth.source()[t.cls][i + 1]
            and (not i or len(history[i - 1].prepared - t.prepared) <= 1)
            and t.previous == (history[i - 1].seal if i else None),
            "spliced growth",
        )
    require((prior is not None) == linked, "do not reset a played passage")
    if linked:
        require(
            isinstance(prior, Growth)
            and 0 < prior.level <= len(history)
            and history[prior.level - 1].seal == prior.seal,
            "the team actually followed another route",
        )
    if named:
        require(
            type(declared) is str and declared == history[-1].seal,
            "wrong manuscript branch",
        )
    return history[-1]


def celestial(focus=celestial_growth.CHOICES[0], first=celestial_growth.FILL[0]):
    c = celestial_growth
    c.source()
    from strength.adventure.chain_catalog import read

    lists = read("generated/gendata-spell-source-lookup.json", "/xphb")
    require(
        all("Warlock" in lists[n.lower()]["class"]["XPHB"] for n in (*c.MENU, *c.FILL)),
        "different class list",
    )

    def certify(cls, owner, lv, selected, added):
        expected = frozenset(n + "|XPHB" for n in c.ordinary(lv, focus, first))
        require(
            cls == "Warlock"
            and owner == c.KEY
            and selected == expected
            and all(
                0 < c.rank(v.split("|")[0]) <= min(5, (lv + 1) // 2) for v in added
            ),
            "unauthorized grant",
        )
        return digest([c.SOURCE, lv, sorted(expected), c.TABLES[cls]])

    return record(
        "Warlock",
        c.KEY,
        tuple(
            frozenset(n + "|XPHB" for n in c.ordinary(lv, focus, first))
            for lv in range(1, 20)
        ),
        authority=certify,
    )
