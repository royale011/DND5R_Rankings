"""Pangil: separate investigation, armed threats and an actual return.

The firing window deliberately holds the dragon's attacks and other dangers
fixed. It tests whether each method can break four distinct objects in time.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import (
    burden_sheets,
    current_openings,
    inputs,
)
from strength.adventure import chapter_endings as ends
from strength.adventure import grid_policy as grid
from strength.adventure import monster_editions as monsters
from strength.adventure import nightsea_terms as council
from strength.adventure import opening_checks as cards
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.mission_registry import current
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

PUBLIC = ROOT / "docs/work-notes/pangil-20261227"
BOOK = "adventure/adventure-jttrc.json"
BASE = "/adventureData/0/data/10/entries/"
LEVEL = "c5ad041a8394dcbe615fbfbbaf00f4bae4d44f88e82f1de6c216555e3a0a68af"
CELLS = ((7, 6), (14, 5), (14, 13), (4, 15))
START = ((9, 17), (10, 17), (10, 16), (9, 16))
TEAM = ("Fighter", "Rogue", "Wizard", "Druid")
TRICKS = {
    "Wizard": ("Fire Bolt", "Mage Hand", "Light", "Prestidigitation", "Ray of Frost"),
    "Druid": ("Druidcraft", "Produce Flame", "Starry Wisp", "Guidance"),
}
SPELLS = "spells/spells-xphb.json"
SEEDS = tuple(i + n for i in (48503000, 48614000) for n in range(512))


@cache
def veteran(edition):
    # The chapter supplies the per-hunter damage and arrival trigger.
    # Use the ordinary card only for fields it leaves to that card.
    stat = monsters.ordinary("Veteran", edition, source="MM", variant=False)
    require(
        "100/400" in str(stat["action"][-1])
        and stat["action"][-1]["name"] == "Heavy Crossbow",
        "recheck the flight boundary",
    )
    return monsters.modifier(stat)


def sources():
    sources = [
        (BOOK, BASE + s) for s in ("3/entries/8", "4/entries/4", "5/entries/6", "6")
    ]
    for key, ids, tag in (
        ("variantrules.json", (19, 32, 38), "variantrule"),
        ("feats.json", (22,), "feat"),
        ("class/class-fighter.json", (26, 27, 30), "classFeature"),
        ("class/class-rogue.json", (24, 29, 38), "classFeature"),
        ("bestiary/bestiary-jttrc.json", (14,), "monster"),
        ("bestiary/bestiary-mm.json", (405,), "monster"),
        ("bestiary/bestiary-xmm.json", (465,), "monster"),
        ("items-base.json", (115, 177), "baseitem"),
        (
            SPELLS,
            (103, 117, 140, 143, 145, 168, 172, 273, 293, 295, 325, 341, 372),
            "spell",
        ),
    ):
        sources.extend((key, "/" + tag + "/" + str(i)) for i in ids)
    chart = read(BOOK, BASE + "5/entries/6/entries/4/entries/0/images/0")
    require(
        chart["grid"] == {"type": "square", "size": 54, "offsetX": 5, "offsetY": -3}
        and chart["width"] == 1050
        and chart["height"] == 1425,
        "different map",
    )
    for cls, names in TRICKS.items():
        file = "class/class-" + cls.lower() + ".json"
        ptr = "/class/1/cantripProgression/9"
        require(read(file, ptr) == len(names) == len(set(names)), "unknown selection")
        sources.append((file, ptr))
        for name in names:
            ptr = "/xphb/" + name.lower() + "/class/XPHB/" + cls
            src = "generated/gendata-spell-source-lookup.json"
            require(read(src, ptr) is True, "wrong cantrip list")
            sources.append((src, ptr))
    return {p + "#" + v: digest(read(p, v)) for p, v in sources}


@cache
def members():
    result = {}
    with inputs.full_vocabulary():
        for name in (*TEAM, "Ref"):
            c = options(name, 10, 0, 0)[0][1][0]
            kit = burden_sheets.kit(name, 10)
            require(
                kit["normal100"] >= kit["load100"]
                and c["speed"] >= 30
                and c["pb"] == 4,
                "movement or bonus",
            )
            items = {z[0] for z in kit["items"]}
            if name in ("Ref", "Fighter", "Rogue"):
                require(
                    {"Longbow" if name == "Fighter" else "Shortbow", "Arrows (20)"}
                    <= items
                    and not kit["shield"]
                    and c["stat"][1] == (2 if name == "Ref" else 5),
                    "unearned weapon",
                )
            if name in TRICKS:
                require(
                    not set(c["known"]).intersection(TRICKS[name])
                    and c["stat"][3 if name == "Wizard" else 4] == 5,
                    "review cantrips",
                )
            if name == "Rogue":
                require(
                    "Perception" in c["trained"] and c["skills"][5] == 10,
                    "invalid observation",
                )
            if name == "Wizard":
                require(c["skills"][4] == 9, "unverified Arcana")
            result[name] = (digest(c), digest(kit), c["stat"][1])
    return result


def feet(m, p, q):
    a, b = sorted(abs(x - y) for x, y in zip(p, q, strict=True))
    return 5 * (b + (a // 2 if m == "alternating" else 0))


@cache
def move(m):
    # Only the Druid needs the 60-foot line. One clear step north
    # suffices from this opening. No entry into corrupted ground.
    old = START[-1]
    if max(feet(m, old, x) for x in CELLS) <= 60:
        return START
    return (*START[:-1], (9, 15))


def audit(m, idx, spots):
    ranges = (80, 80, 120, 60)
    grid.consistent(
        spots == move(m)
        and len(set(spots)) == 4
        and spots[idx][1] >= 15
        and feet(m, spots[idx], START[idx]) <= 5
        and all(feet(m, spots[idx], cell) <= ranges[idx] for cell in CELLS),
        "invalid object reach",
    )


@cache
def cover(p, q):
    # A controlled four-by-four footprint on the ground under the dragon.
    # Test the centre line to the chosen object. Actual
    # altitude is not supplied, so no-cover is retained as its own control.
    low, high = F(0), F(1)
    for a, b in zip(p, q, strict=True):
        if a == b:
            if not 15 <= a * 2 <= 23:
                return 0
        else:
            t, u = sorted((F(15 - 2 * a, 2 * (b - a)), F(23 - 2 * a, 2 * (b - a))))
            low = max(low, t)
            high = min(high, u)
    return 2 if low < high else 0


@dataclass(frozen=True)
class Stand:
    arrived: int
    warning: bool = False
    hold: str = "observe"
    stopped: int | None = None

    def __post_init__(self):
        ends.moment(self.arrived)
        ends.check(self.warning)
        require(
            self.arrived >= 1 and self.hold in ("none", "observe", "hold"), "arrival"
        )
        if self.stopped is not None:
            ends.moment(self.stopped)
            require(self.stopped >= self.arrived, "unknown threat")

    def incoming(self, round_, unable=frozenset()):
        ends.moment(round_)
        spared = self.warning and (
            self.hold == "hold" or self.hold == "observe" and round_ == self.arrived
        )
        return ends.hunters(
            arrived=round_ >= self.arrived,
            stood_down=spared or self.stopped is not None and round_ >= self.stopped,
            unable=unable,
        )


def attack(stream, role, r, seat, shot, *, ac, steady, threatened=False, potent=False):
    require(
        role in (*TEAM, "Ref")
        and ac in (17, 19)
        and (not steady or role == "Rogue")
        and (not potent or role == "Druid"),
        "attack profile",
    )
    label = f"shot/{r}/{seat}/{shot}"
    face = stream.number(label, 20)
    if steady != threatened:
        other = stream.number(label + "/adv", 20)
        face = max(face, other) if steady else min(face, other)
    tohit = 6 if role == "Ref" else 11 if role == "Fighter" else 9
    if face == 1 or face != 20 and face + tohit < ac:
        return 0, None
    count, die, bonus, kind = {
        "Wizard": (2, 10, 0, "fire"),
        "Druid": (2, 8, 5 if potent else 0, "radiant"),
        "Ref": (1, 6, 2, "piercing"),
        "Rogue": (1, 6, 5, "piercing"),
        "Fighter": (1, 8, 5, "piercing"),
    }[role]
    return stream.dice(
        label + "/damage", count * (2 if face == 20 else 1), die
    ) + bonus, kind


def strike(
    m, seed, replaced, *, covered, study, pressure=None, speak=True, edition="XMM"
):
    names = tuple("Ref" if n == replaced else n for n in TEAM)
    require(
        replaced in (*TEAM, "none")
        and m in grid.MODES
        and type(covered) is type(study) is bool,
        "unknown party",
    )
    stream = Stream(seed)
    spots = START if replaced == "Druid" else move(m)
    active = members()
    turn = sorted(
        range(4),
        key=lambda i: (
            -active[names[i]][2] - stream.number(f"init/{i}", 20),
            stream.number(f"tie/{i}", 2**32),
        ),
    )
    # Only an observer with the stated opening evidence spends a study
    # action. The party can attach importance to four visible sources of
    # the vines without learning the actual AC or weaknesses.
    scout = "Rogue" if "Rogue" in names else "Wizard"
    reacting = pressure is not None
    require(
        (not reacting or isinstance(pressure, Stand)) and type(speak) is bool,
        "invalid hearing",
    )
    # The printed hunters are five Veterans with a common initiative.
    if reacting:
        turn = sorted(
            range(5),
            key=lambda i: (
                -(veteran(edition) if i == 4 else active[names[i]][2])
                - stream.number(f"init/{i}", 20),
                stream.number(f"tie/{i}", 2**32),
            ),
        )
    # A real witness can describe the link. The face is designated in
    # advance, leaving the others to act; a refusal ends this argument.
    spokesman = "Rogue" if "Rogue" in names else "Ref"
    last_appeal = truce = 0
    remaining = 150
    danger = False
    hp = [30] * 4
    arrows = [20] * 4
    hits = []
    surge = aim = checks = 0
    linked = False
    clock = 0
    for r in range(1, 9):
        for index in turn:
            if index == 4:
                if not truce:
                    remaining -= pressure.incoming(r)
                if remaining <= 0:
                    danger = True
                    break
                continue
            n = names[index]
            if (
                reacting
                and speak
                and n == spokesman
                and linked
                and not last_appeal
                and r >= pressure.arrived
            ):
                last_appeal = r
                die = stream.number("final plea/" + n, 20)
                total = max(10, die) + 4 if n == "Rogue" else die + 2
                if total >= 20:
                    truce = r
                continue
            if study and r == 1 and n == scout:
                checks = 1
                linked = (
                    stream.number("inspect/" + n, 20) + 9
                    if n == "Wizard"
                    else max(10, stream.number("inspect/" + n, 20)) + 10
                ) >= 14
                continue
            swings = 2 if n == "Fighter" else 1
            if n == "Fighter" and r == 1:
                surge = 1
                swings += 2
            for j in range(swings):
                t = next(i for i in (3, 2, 0, 1) if hp[i])
                # Targets are objects. A Rogue can aim but cannot add a
                # Sneak Attack. No bonus for a mastery that affects creatures.
                if n in ("Fighter", "Ref", "Rogue"):
                    require(arrows[index] > 0, "empty quiver")
                    arrows[index] -= 1
                steady = n == "Rogue"
                if steady:
                    require(spots[index] == START[index], "moved before aim")
                    aim += 1
                ac = 17 + (cover(spots[index], CELLS[t]) if covered else 0)
                damage, kind = attack(stream, n, r, index, j, ac=ac, steady=steady)
                if not damage:
                    continue
                hits.append((t, damage, kind))
                hp[t] = max(
                    0, hp[t] - damage * (2 if kind in ("fire", "radiant") else 1)
                )
                if not any(hp):
                    clock = r
                    break
            if clock:
                break
        if clock or danger:
            break
    require(
        tuple(hp) == ends.blisters(hits) and min(arrows) >= 0, "unverified destruction"
    )
    return {
        "last": clock,
        "surge": surge,
        "aim": aim,
        "arrows": 80 - sum(arrows),
        "step": feet(m, START[3], spots[3]) if names[3] == "Druid" else 0,
        "examined": checks,
        "link": int(linked),
        "broken": hp.count(0),
        "asked": int(bool(last_appeal)),
        "truce": int(bool(truce)),
        "down": int(danger),
        "volley": (150 - remaining) // 50,
    }


def race():
    cases = {}
    for m in grid.MODES:
        cases[m] = {i: move(m) for i in range(4)}
    info = grid.choose(cases, audit)
    results = {}
    for covered, study in ((False, False), (True, False), (True, True)):
        for m, who in product(grid.MODES, ("none", *TEAM)):
            for i, seed in enumerate(SEEDS):
                result = strike(m, seed, who, covered=covered, study=study)
                last = result["last"]
                for b in (i // 512, 2):
                    totals = results.setdefault((m, covered, study, who, b), Counter())
                    totals.update(result)
                    totals.update(
                        n=1,
                        byTwo=int(0 < last <= 2),
                        byThree=int(0 < last <= 3),
                        byFour=int(0 < last <= 4),
                        byFive=int(0 < last <= 5),
                        bySix=int(0 < last <= 6),
                        later=int(last > 6),
                        unfinished=int(not last),
                    )
    observations = []
    for (m, covered, study, who, b), row in sorted(results.items()):
        require(
            row["n"] == (1024 if b == 2 else 512)
            and row["bySix"] + row["later"] + row["unfinished"] == row["n"],
            "lost opener",
        )
        observations.append(
            dict(
                mode=m,
                half=covered,
                study=study,
                replaced=who,
                batch=b,
                **row,
                rankEligible=False,
            )
        )
    return info, observations


def pursuit(edition="XMM"):
    results = {}
    for name, pledge, talk in (
        ("arrived", Stand(1), True),
        ("ignore", Stand(1), False),
        ("agreed", Stand(1, True, "hold"), True),
        ("pause", Stand(1, True, "observe"), True),
        ("early", Stand(3), True),
        ("straight", Stand(4), True),
    ):
        for m, who in product(grid.MODES, ("none", *TEAM)):
            for i, seed in enumerate(SEEDS):
                row = strike(
                    m,
                    seed,
                    who,
                    covered=True,
                    study=True,
                    pressure=pledge,
                    speak=talk,
                    edition=edition,
                )
                ready = int(row["last"] > 0)
                require(
                    not (ready and row["down"])
                    and row["volley"] <= 3
                    and row["truce"] <= row["asked"] <= row["link"],
                    "early response",
                )
                for b in (i // 512, 2):
                    bucket = results.setdefault((m, name, who, b), Counter())
                    bucket.update(
                        n=1,
                        clear=ready,
                        down=row["down"],
                        outside=1 - ready - row["down"],
                        clearBefore=int(0 < row["last"] < pledge.arrived),
                        afterWarning=ready * row["truce"],
                        asked=row["asked"],
                        truce=row["truce"],
                        volley=row["volley"],
                        arrows=row["arrows"],
                        last=row["last"],
                        link=row["link"],
                    )
    out = []
    for (m, name, who, b), bucket in sorted(results.items()):
        require(
            bucket["n"] == bucket["clear"] + bucket["down"] + bucket["outside"]
            and bucket["n"] == (1024 if b == 2 else 512),
            "unobserved state",
        )
        out.append(
            dict(
                mode=m, stance=name, replaced=who, batch=b, **bucket, rankEligible=False
            )
        )
    return out


def speaker(c):
    persuasion = council.profile(c)[0]
    return (
        persuasion,
        *(
            (
                c["skill"][idx],
                name in c["trained"],
                name in c["trained"] and c["rogue"] >= 7,
                False,
            )
            for idx, name in ((5, "Perception"), (6, "Survival"), (4, "Arcana"))
        ),
    )


@cache
def prelude(team, aid):
    # Same companion draws and limited roles. Wind reserved for requests
    # only. One supported question before the fight and no free Help in it.
    tactic = "mean" if aid else "plain"
    direct, _ = council.chance(team, (2,), 16, tactic)
    tracks, _ = council.chance(team, (1, 2), 14, tactic)
    pause, paid = council.chance(team, (0,), 18, tactic)
    # The choice of checking the eyes or addressing the hunters actually
    # costs the appropriate actions. These rates are conditional on time.
    inspect, _ = council.chance(team, (1, 3), 14, "plain")
    argue, spent = council.chance(team, (0,), 20, tactic)
    early = tracks * pause
    final = inspect * argue
    return (
        direct,
        tracks,
        early,
        tracks * paid,
        inspect,
        final,
        inspect * spent,
        early + (1 - early) * final,
        (1 - early) * final,
    )


COLUMNS = (
    "trail",
    "boots",
    "hold",
    "earlyWind",
    "proof",
    "standDown",
    "lateWind",
    "ifHonored",
    "secondAfterMiss",
)


def study(root):
    roster = {}
    raw = []
    for k, role, lv, v, grp in current_openings.records(root, 10):
        if lv != 10:
            continue
        raw.append(digest([k, role, lv, v, grp]))
        roster[k, v] = cards.distribution(grp, speaker)
    require(digest(raw) == LEVEL and len(roster) == 566, "changed ten")
    groups = cards.bin_companions(roster)

    @cache
    def one(t, aid):
        u = [F() for _ in COLUMNS]
        for trio, mass in groups.items():
            for i, value in enumerate(prelude((t, *trio), aid)):
                u[i] += mass * value
        return u

    rows = []
    factors = {}
    for (k, v), options_ in roster.items():
        for aid in (False, True):
            out = [F() for _ in COLUMNS]
            for t, share in options_.items():
                for i, value in enumerate(one(t, aid)):
                    out[i] += share * value
            view = dict(zip(COLUMNS, out, strict=True))
            require(
                view["hold"] <= view["boots"] <= 1
                and view["standDown"] <= view["proof"] <= 1
                and view["standDown"] <= view["ifHonored"] <= 1,
                "wrong condition",
            )
            factors[k, v, aid] = view
            rows.append(
                dict(identity=k, variant=v, help=aid, **view, rankEligible=False)
            )
    history = data(council.PUBLIC / "history.csv")
    changes = []
    for prev, then, old, new in (
        ("trail", "trail", False, True),
        ("hold", "hold", False, True),
        ("standDown", "standDown", False, True),
        ("standDown", "ifHonored", True, True),
    ):
        label = "10/tree/" + prev + "/" + then
        counts = Counter()
        for k, v in roster:
            if k == "Ref":
                continue
            seq = [
                factors[name, ver, y][metric]
                for name, ver in ((k, v), ("Ref", ""))
                for y, metric in ((old, prev), (new, then))
            ]
            row = ledger.flow(label, k, v, "trees", then, "Ref", seq, lambda u: (u, u))
            counts[row["known"]] += 1
            changes.append(row)
        history.append(
            dict(
                scope=label,
                n=sum(counts.values()),
                **{k: counts[k] for k in ledger.LABELS},
            )
        )
    return {"path": rows, "effects": changes, "history": history}


@dataclass(frozen=True)
class Resolution:
    cleared: int | None
    secured: int | None
    died: int | None
    found: int | None
    received: int | None
    witness: str | None

    def __post_init__(self):
        for t in (self.cleared, self.secured, self.died, self.found, self.received):
            if t is not None:
                ends.moment(t)
        require(
            self.secured is None
            or self.cleared is not None
            and self.cleared <= self.secured
            and (self.died is None or self.secured < self.died),
            "no live rescue",
        )
        require(
            self.cleared is None or self.died is None or self.cleared < self.died,
            "cannot free a corpse",
        )
        if self.received is None:
            require(self.witness is None, "missing report")
        else:
            require(
                self.found is not None
                and self.found <= self.received
                and self.witness in ("party", "dragon", "messenger")
                and any(
                    t is not None and t <= self.received
                    for t in (self.died, self.cleared)
                ),
                "no credible account",
            )
            if self.witness == "dragon":
                require(
                    self.cleared is not None
                    and self.cleared <= self.received
                    and (self.died is None or self.died > self.received),
                    "lost speaker",
                )

    def facts(self, now):
        ends.moment(now)

        def seen(t):
            return t is not None and t <= now

        return ends.pangil_facts(
            alive=not seen(self.died),
            cleared_alive=seen(self.cleared),
            secured=seen(self.secured),
            accepted=seen(self.received),
            accounted=seen(self.found),
            closed=False,
        )


def cases():
    examples = {
        "alive": Resolution(18, 24, None, 30, 4800, "dragon"),
        "wounded": Resolution(18, None, None, 18, None, None),
        "pursuit": Resolution(18, None, 24, 18, 4800, "party"),
        "earlier": Resolution(18, 24, 150, 18, 4800, "messenger"),
        "hunters": Resolution(None, None, 18, 6, 4800, "party"),
        "lost": Resolution(None, None, 18, None, None, None),
    }
    out = []
    for tag, event in examples.items():
        for n in (6, 18, 24, 150, 4800):
            result = event.facts(n)
            span = current(10, "pangil").value(result)
            out.append(
                dict(
                    branch=tag,
                    at=n,
                    **result,
                    low=span.low,
                    high=span.high,
                    rankEligible=False,
                )
            )
    return out


def build(root=None, out=None):
    meta = {
        "rankEligible": False,
        "source": sources(),
        "edition": {k: veteran(k) for k in monsters.BOOKS},
        "resolver": sha(Path(monsters.__file__).read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "terms": sha(Path(council.__file__).read_bytes()),
        "path": LEVEL,
        "members": members(),
        "prior": sha((council.PUBLIC / "evidence.json").read_bytes()),
        "target": current(10, "pangil").signature,
    }
    info, groups = race()
    meta["grid"] = info
    tests = {
        "groups": groups,
        "timing": cases(),
        "hunters": pursuit(),
        "hunters-2014": pursuit("MM"),
    }
    if root is None:
        prior = json.loads((PUBLIC / "evidence.json").read_bytes())
        saved = prior.pop("tables")
        require(encode(meta) == encode(prior), "new conditions")
        for (name, count, h), (key, n) in zip(
            saved,
            (
                ("groups.csv", 90),
                ("timing.csv", 30),
                ("hunters.csv", 180),
                ("hunters-2014.csv", 180),
                ("path.csv.gz", 1132),
                ("effects.csv.gz", 2260),
                ("history.csv", 2109),
            ),
            strict=True,
        ):
            require(
                name == key
                and count == n
                and sha((PUBLIC / name).read_bytes()) == h
                and len(data(PUBLIC / name)) == n,
                "bad row",
            )
        for name, rows in tests.items():
            require(
                data(PUBLIC / (name + ".csv"))
                == [
                    {k: str(v) if v is not None else "" for k, v in r.items()}
                    for r in rows
                ],
                "different results",
            )
        return
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "outside only",
    )
    tests.update(study(root))
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k in ("path", "effects")) for k, v in tests.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print(info, meta["tables"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
