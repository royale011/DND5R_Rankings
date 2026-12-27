"""One real Warlock 5 slot menu. Independent controls are not additional career shares."""

import json
import sys
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import chapter_menu
from strength.adventure import current_openings as roster
from strength.adventure import grid_policy as grid
from strength.adventure import opening_checks as cards
from strength.adventure import quest_returns as give
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/celestial-six-20261227"
KEY = roster.career.celestial.KEY
CHOICES = roster.career.celestial.CHOICES
A = "adventure/adventure-kftgv.json"
AB = "/adventureData/0/data/7/entries/"
M = "adventure/adventure-jttrc.json"
MB = "/adventureData/0/data/6/entries/"
SPELL = "spells/spells-xphb.json"
SLOTS = ("Dispel Magic", "Fly", "Hypnotic Pattern", "Remove Curse")


def facts():
    refs = [
        (A, AB + p)
        for p in (
            "7",
            "8/entries/4",
            "8/entries/5",
            "8/entries/8",
            "8/entries/9",
            "8/entries/10",
            "9",
        )
    ]
    refs.extend((M, MB + p) for p in ("3/entries/2", "4/entries/5", "8"))
    refs.extend(
        (SPELL, "/spell/" + str(i))
        for i in (79, 103, 148, 163, 191, 200, 202, 217, 241, 331)
    )
    refs.extend(
        (
            ("bestiary/bestiary-mm.json", "/monster/79"),
            ("bestiary/bestiary-mm.json", "/monster/151"),
            ("bestiary/bestiary-xmm.json", "/monster/92"),
            ("variantrules.json", "/variantrule/115"),
            ("trapshazards.json", "/hazard/22"),
        )
    )
    give.verify()
    require(
        read(SPELL, "/spell/191/name") == "Hypnotic Pattern"
        and read("bestiary/bestiary-mm.json", "/monster/79/save/wis") == "+5"
        and read("bestiary/bestiary-mm.json", "/monster/151/wis") == 11,
        "review saves",
    )
    refs.append(
        ("book/book-xphb.json", "/bookData/0/data/7/entries/3/entries/4/entries/1")
    )
    return {f + "#" + p: digest(read(f, p)) for f, p in refs}


def choice(root):
    pack = root / "cards"
    result = {}
    for pick in CHOICES:
        chain = []
        for lvl in (5, 6, 7):
            old = roster.index.named_cards.card(pack, KEY, lvl, "default")
            x = roster.career.current(old, focus=pick)
            chain.append(roster.index.sheet(x, True))
            if lvl == 6:
                require(
                    x["spellcasting"]["Warlock"]["dc"] == 14
                    and x["modifiers"]["con"] == 3
                    and x["modifiers"]["wis"] == 0
                    and "wis" in x["save_training"]
                    and x["levels"] == {"Warlock": 5, "Paladin": 1},
                    "save",
                )
        c = chain[1]
        require(
            set(CHOICES) & set(c["known"]) == {pick}
            and "Counterspell" in c["known"]
            and c["skill"][3] == -1
            and c["skill"][0] == 2
            and c["pact"]["count"] == 2
            and c["pact"]["rank"] == 3
            and not any(c["slots"][1:])
            and "Jump" in c["free"]
            and "Misty Step" in c["known"],
            "unverified sixth level",
        )
        result[pick] = chain
    require(
        all(len({digest(q[i]) for q in result.values()}) == 1 for i in (0, 2)),
        "uncontrolled career",
    )
    return result


def tools(c):
    return (
        tuple(s in c["known"] and cards.capacity(c, 3) for s in SLOTS),
        "Feather Fall" in c["known"] and cards.capacity(c, 1),
        c["skill"][3],
    )


def as_team(team):
    availability, fall, check = zip(*team, strict=True)
    spells = tuple(int(any(group)) for group in zip(*availability, strict=True))
    identify = F(max(0, min(20, 21 + max(check) - 14)), 20)
    # Falling is immediate. Two paid spells on the pattern caster's
    # turn require two distinct casters. No free cast is assumed.
    separate = any(
        a[2] and any(yes and j != i for j, yes in enumerate(fall))
        for i, a in enumerate(availability)
    )
    return (*spells, spells[0] * identify, int(separate), spells[2] * int(any(fall)))


def compare(root, orders):
    pop = {}
    for n, role, lv, v, branches in roster.records(root, 6):
        if n == KEY:
            require(branches[0][1][0] == orders[CHOICES[0]][1], "other assigned branch")
        if n in cards.party_edition.REVIEWED or n == "Ref":
            pop[n, v] = cards.distribution(branches, tools)
    require(len(pop) == 14, "all companions")
    (ref,) = pop["Ref", ""]
    triples = cards.bin_companions(pop)
    out = []
    for name in (*CHOICES, "Ref"):
        profile = ref if name == "Ref" else tools(orders[name][1])
        sums = [F()] * 7
        for trio, mass in triples.items():
            for i, x in enumerate(as_team((profile, *trio))):
                sums[i] += mass * x
        out.append(
            dict(
                pick=name,
                **dict(
                    zip(
                        (
                            "dispel",
                            "fly",
                            "pattern",
                            "removeCurse",
                            "findAndDispel",
                            "patternAndFeather",
                            "bothOnRoster",
                        ),
                        sums,
                        strict=True,
                    )
                ),
                rankEligible=False,
            )
        )
    return out


def field(m, stage, positions):
    # C12 is 30 feet up and C18 is 45. C15's sill height is not given.
    # Only the witnessed clear landing is eligible, not a solid parapet.
    start, top = positions
    grid.consistent(
        start == (0, 0, 0)
        and top == (0, 0, stage // 5)
        and stage in (30, 35, 45)
        and stage == 5 * abs(top[-1] - start[-1]),
        "wrong floor",
    )


def reach(pick, *, height, visible, space, grip, focus, charges, move):
    require(
        pick in CHOICES
        and height in (30, 35, 45)
        and all(type(x) is bool for x in (visible, space, grip, focus))
        and type(charges) is int
        and 0 <= charges <= 2
        and type(move) is int
        and move >= 0,
        "missing route conditions",
    )
    if visible and space and height <= 30 and move >= 10:
        return "Jump", charges
    if visible and space and height <= 30 and charges:
        return "Misty Step", charges - 1
    if pick == "Fly" and charges and focus and (space or grip) and visible:
        return "Fly", charges - 1
    # A frosted window does not reveal a safe landing behind the pane.
    return "pending", charges


@dataclass(frozen=True)
class Trunk:
    focus: str
    detected: bool
    roll: int
    charges: int = 2
    helper: int | None = None
    remote: str = "none"
    opened: int = 12
    warned: bool = False
    save_bonus: int = 3

    def __post_init__(self):
        require(
            self.focus in CHOICES
            and type(self.detected) is type(self.warned) is bool
            and (not self.warned or self.remote == "none")
            and self.remote in ("none", "hand", "operator")
            and type(self.save_bonus) is int
            and self.save_bonus in (2, 3)
            and type(self.roll) is int
            and 1 <= self.roll <= 20
            and type(self.charges) is int
            and 0 <= self.charges <= 2
            and type(self.opened) is int
            and self.opened >= 0
            and (self.helper is None or type(self.helper) is int and self.helper >= 0),
            "invalid attempt",
        )

    def event(self):
        # Earliest controlled window starts at arrival in C15. Six seconds
        # per operation in this clock, never a free result from the hall.
        dispel = (
            (self.detected or self.warned)
            and self.focus == "Dispel Magic"
            and self.charges > 0
            and self.remote == "none"
        )
        start = self.opened + 6 * int(dispel)
        failed = (
            not dispel and self.remote != "hand" and self.roll + self.save_bonus < 14
        )
        deadline = start + 28800 if failed else None
        when = (
            max(self.helper, start) + 6
            if failed and self.helper is not None
            else None
            if failed
            else start + 6
        )
        return {
            "used": int(dispel),
            "slot": self.charges - int(dispel),
            "failed": failed,
            "barredUntil": deadline,
            "retrieved": when,
            "by": ("ally" if failed else "owner") if when is not None else None,
            "stillArmed": self.remote == "hand",
        }


def confirm(at, result, *, clear, client=None):
    # A companion must actually be present to take over. Only a genuine
    # transfer to Frody settles this control, after the living guard is dealt with.
    require(
        type(at) is int
        and at >= 0
        and type(clear) is bool
        and (client is None or type(client) is int and client >= 0),
        "transfer clock",
    )
    acquired = result["retrieved"]
    if client is not None:
        require(clear and acquired is not None and client > acquired, "unfinished exit")
    if acquired is None or acquired > at:
        return None
    require(result["by"] in ("owner", "ally"), "missing custodian")
    chain = []
    if client is not None and at >= client:
        chain.append(give.Transfer("Golden Axe", result["by"], "Frody", client, True))
    return give.physical("axe", result["by"], chain, intact=True)


def windows():
    rows = []
    for pick, peer, charges, remote in product(
        CHOICES, (None, 36), (0, 1, 2), ("none", "hand", "operator", "warned")
    ):
        counter = {
            k: 0
            for k in (
                "discovered",
                "used",
                "turned",
                "possessed",
                "by18",
                "by24",
                "by42",
                "triggerLeft",
            )
        }
        for see, roll in product(range(1, 21), repeat=2):
            trunk = Trunk(
                pick,
                see - 1 >= 14,
                roll,
                charges,
                peer,
                "none" if remote == "warned" else remote,
                warned=remote == "warned",
            )
            result = trunk.event()
            counter["discovered"] += int(trunk.detected)
            counter["used"] += result["used"]
            counter["triggerLeft"] += int(result["stillArmed"])
            counter["turned"] += int(result["failed"])
            if result["retrieved"] is not None:
                counter["possessed"] += 1
                for limit in (18, 24, 42):
                    counter["by" + str(limit)] += int(result["retrieved"] <= limit)
        rows.append(
            dict(
                pick=pick,
                peer=peer,
                slots=charges,
                opener=remote,
                n=400,
                **counter,
                rankEligible=False,
            )
        )
    return rows


def sleep(*, target, height, sees, feather):
    # One available cast, one uninterrupted minute. No later attacks
    # or shaking someone awake in this control. A single willing ally
    # has a reaction on the caster's turn and sees the falling targets.
    require(
        target in ("gate", "chasme")
        and type(height) is int
        and height in (0, 5, 10, 30, 45)
        and type(sees) is type(feather) is bool,
        "invalid target",
    )
    dice = 2 if target == "chasme" else 1
    n = 1 if target == "chasme" else 3
    save = 5 if target == "chasme" else 0
    p = F(13 - save, 20) ** dice if sees else F()
    drop = p if height >= 10 else F()
    sustained = p if feather or height < 10 else F()
    return {
        "target": target,
        "height": height,
        "sees": sees,
        "featherAvailable": feather,
        "affected": p,
        "damageBreak": 0 if feather else drop,
        "keptPerTarget": sustained,
        "extraReaction": 1 - (1 - drop) ** n if feather else F(),
        "allHeld": sustained**n,
        "rankEligible": False,
    }


def build(root=None, out=None):
    proof = {
        "code": sha(Path(__file__).read_bytes()),
        "locations": facts(),
        "inputs": digest(chapter_menu.run()["scope"]),
        "career": sha(Path(roster.career.celestial.__file__).read_bytes()),
        "rankEligible": False,
    }
    spaces = {
        m: {h: ((0, 0, 0), (0, 0, h // 5)) for h in (30, 35, 45)} for m in grid.MODES
    }
    proof["grid"] = grid.choose(spaces, field)
    groups = {
        "trunk": windows(),
        "pattern": [
            sleep(target=t, height=h, sees=v, feather=k)
            for t, h, v, k in product(
                ("gate", "chasme"), (0, 5, 10, 30, 45), (False, True), (False, True)
            )
        ],
    }
    views = []
    for h, v, s, g in (
        (30, True, True, False),
        (30, False, True, False),
        (35, True, False, True),
        (45, True, True, False),
    ):
        for pick, remaining in product(CHOICES, (0, 1, 2)):
            method, left = reach(
                pick,
                height=h,
                visible=v,
                space=s,
                grip=g,
                focus=True,
                charges=remaining,
                move=30,
            )
            views.append(
                {
                    "height": h,
                    "targetVisible": v,
                    "space": s,
                    "hoverLane": g,
                    "focus": pick,
                    "atStart": remaining,
                    "route": method,
                    "remaining": left,
                    "rankEligible": False,
                }
            )
    groups["approach"] = views
    if root is None:
        stored = json.loads((PUBLIC / "evidence.json").read_bytes())
        tables = stored.pop("tables")
        require(len(stored.pop("variants")) == 3 and proof == stored, "changed input")
        for (name, n, h), (k, expected) in zip(
            tables,
            (("trunk", 72), ("pattern", 40), ("approach", 36), ("crew", 4)),
            strict=True,
        ):
            require(
                name == k + ".csv"
                and n == expected
                and h == sha((PUBLIC / name).read_bytes())
                and len(data(PUBLIC / name)) == n,
                "different openings",
            )
            if k in groups:
                require(
                    data(PUBLIC / name)
                    == [
                        {c: str(v) if v is not None else "" for c, v in t.items()}
                        for t in groups[k]
                    ],
                    "bad option",
                )
        return
    require(
        out is not None
        and not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "outside",
    )
    profiles = choice(root)
    groups["crew"] = compare(root, profiles)
    proof["variants"] = {k: [t["proof"] for t in g] for k, g in profiles.items()}
    out.mkdir()
    proof["tables"] = [save(out, k, g) for k, g in groups.items()]
    (out / "evidence.json").write_bytes(encode(proof))
    print(proof["tables"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
