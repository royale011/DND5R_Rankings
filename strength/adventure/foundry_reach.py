"""After a failed appeal: what can this party actually reach before the enemy moves?"""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import pairwise, product
from math import prod
from pathlib import Path

from strength.adventure import current_openings
from strength.adventure import foundry_parley as voice
from strength.adventure import foundry_release as scene
from strength.adventure import grid_policy as grid
from strength.adventure import opening_checks as cards
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-reach-20261227"
CHAIN = "build:天界宗主魔契师：The Celestial Generalist（跨版本通才）"
CASTER = (0, 8, 0)
CALLS = (
    ("spells/spells-xphb.json", "spell", (133, 135, 207)),
    ("class/class-druid.json", "classFeature", (24, 25)),
    ("optionalfeatures.json", "optionalfeature", (52, 149)),
    ("variantrules.json", "variantrule", (29, 115, 136, 180)),
    ("bestiary/bestiary-xmm.json", "monster", (101, 332)),
    ("bestiary/bestiary-jttrc.json", "monster", (57,)),
    ("trapshazards.json", "hazard", (22,)),
    ("actions.json", "action", (6, 27, 28)),
)
HEALTH = "bestiary/bestiary-xmm.json#/monster/101"
LIMIT = "book/book-xphb.json#/bookData/0/data/7/entries/3/entries/4/entries/1"
SPELL = "spells/spells-xphb.json#/spell/"
CHAPTER = "adventure/adventure-jttrc.json#/adventureData/0/data/4/entries/9/entries/7"


def evidence():
    keys = [f"{name}#/{tag}/{i}" for name, tag, ids in CALLS for i in ids]
    q = {k: read(*k.split("#")) for k in [*keys, LIMIT, CHAPTER]}
    require(
        q[HEALTH]["hp"]["average"] == 4
        and q[HEALTH]["speed"]["walk"] == 30
        and q[SPELL + "135"]["components"]["m"]["cost"] == 1000
        and q[SPELL + "135"]["components"]["m"]["consume"]
        and q[SPELL + "207"]["range"]["distance"]["type"] == "touch"
        and q[SPELL + "207"]["time"] == [{"number": 1, "unit": "bonus"}]
        and "only one spell slot" in str(q[LIMIT])
        and q["actions.json#/action/6"]["source"] == "XPHB"
        and read("class/class-druid.json", "/class/1/classTableGroups/0/rows/3/0") == 2,
        "review trigger or payment",
    )
    q["class/class-druid.json#/class/1/classTableGroups/0/rows/3/0"] = 2
    return {k: digest(v) for k, v in q.items()}


def feet(a, b, m):
    require(m in grid.MODES and len(a) == len(b) == 3, "unknown grid")
    _, middle, longest = sorted(abs(x - y) for x, y in zip(a, b, strict=True))
    return 5 * (longest + (middle // 2 if m == "alternating" else 0))


def geometry(h):
    # This is one open vertical lane above the west floor, offset one
    # square from the catwalk. The catwalk is beside, not below the host.
    z = h // 5
    require(h in (10, 15, 20), "unknown layout")
    host = (1, 10, z)
    owl = (0, 9, z - 1)
    path = (
        CASTER,
        (0, 9, 0),
        (0, 10, 0),
        (1, 10, 0),
        (1, 11, 0),
        (1, 12, 0),
        *((1, 12, i) for i in range(1, z + 1)),
        (1, 11, z),
    )
    return host, owl, path


def audit(m, h, group):
    host, owl, path = group
    grid.consistent(
        group == geometry(h)
        and all(feet(x, y, m) == 5 for x, y in pairwise(path))
        and feet(path[-1], host, m) == 5
        and feet(owl, host, m) == 5
        and feet(CASTER, owl, m) == h - 5
        and feet(CASTER, host, m) <= 30
        and feet((2, 9, 0), host, m) <= 60
        and len({host, owl, CASTER}) == 3,
        "bad reach",
    )


def step_cost(h):
    return sum(10 if x[2] != y[2] else 5 for x, y in pairwise(geometry(h)[2]))


def offer(
    kind,
    *,
    height,
    clear=True,
    ladder=True,
    shape=0,
    incense=0,
    stored=False,
    reaction=True,
    distant=False,
    room=True,
    slot=True,
    bonus=True,
    action=True,
    slot_used=False,
):
    """One verified ordinary 30-foot turn. 'clear' includes sight of the
    relevant squares, a clear route, V/S and the established Insight cue.
    'incense' is the burning component actually held, never monetary wealth."""
    require(
        kind in ("walk", "wild", "chain", "metamagic", "book")
        and type(shape) is int
        and shape >= 0
        and type(incense) is int
        and incense >= 0
        and all(
            type(z) is bool
            for z in (
                clear,
                ladder,
                stored,
                reaction,
                distant,
                room,
                slot,
                bonus,
                action,
                slot_used,
            )
        ),
        "unsupported payment",
    )
    cost = step_cost(height)
    if not clear or not slot or not bonus or slot_used:
        return None
    if ladder and cost <= 30 * (1 + int(action)):
        return ("ladder", cost)
    if kind == "metamagic" and distant:
        return ("distant", 1)
    if not (action and reaction and room):
        return None
    if stored and kind in ("wild", "book", "chain"):
        return ("recall", 0)
    # 10 feet for a new summon, 30 for a return. Buying a familiar
    # with a spell slot would preclude paying the restoration this turn.
    if height - 5 > 10:
        return None
    if kind == "wild" and shape:
        return ("shape", 1)
    if kind == "chain" and incense >= 1000:
        return ("chain", 1000)
    return None


@cache
def falling(height, protected):
    """Only the explicit airborne control. An uncertain separation
    square is never used as affirmative evidence of exposure."""
    require(height in (0, 10, 15, 20) and type(protected) is bool, "unobserved height")
    result = Counter()
    for roll in product(range(1, 7), repeat=height // 10):
        patient = Casualty(4, 4, True)
        if not protected:
            patient.harm(sum(roll))
        result["dead" if patient.dead else "dying" if patient.dying else "up"] += 1
    return tuple(F(result[s], 6 ** (height // 10)) for s in ("up", "dying", "dead"))


def mark(c, k):
    method = cards.treatment(c)
    other = "Feather Fall" in c["known"] and cards.capacity(c, 1)
    require(not (other and method), "check caster reaction separately")
    kind = "walk"
    if method:
        if k == CHAIN:
            require(
                c["proof"]
                == "4e683a16e8b772b2dc755e5b4e2e3be18aca3542bb28c3cf6f766b00d21bc7f5"
                and "Find Familiar" in c["free"]
                and c["levels"] == {"Paladin": 1, "Warlock": 3}
                and method == "pact",
                "named pact",
            )
            kind = "chain"
        elif c["levels"].get("Druid", 0) >= 2:
            kind = "wild"
        elif c["levels"].get("Sorcerer", 0) >= 2:
            kind = "metamagic"
        elif "Find Familiar" in c["known"]:
            # Not evidence of Chain or of an incense purchase.
            kind = "book"
    return (kind if method else "", c["skill"][7] >= 3, other, c["stat"][1])


@cache
def before(bonuses):
    # One common enemy initiative, ties resolved for the enemy in this
    # control. No bonus except Dexterity, no reroll or swap in this slice.
    return (
        1
        - sum(
            (
                prod(F(max(0, min(20, face + 3 - mod)), 20) for mod in bonuses)
                for face in range(1, 21)
            ),
            F(),
        )
        / 20
    )


CONDITIONS = {
    "stairs": {"height": 10},
    "blocked": {"height": 10, "ladder": False},
    "wild": {"height": 10, "ladder": False, "shape": 1},
    "incense": {"height": 10, "ladder": False, "shape": 1, "incense": 1000},
    "recalled": {"height": 10, "ladder": False, "stored": True},
    "noReaction": {
        "height": 10,
        "ladder": False,
        "shape": 1,
        "incense": 1000,
        "reaction": False,
    },
    "metamagic": {
        "height": 10,
        "ladder": False,
        "shape": 1,
        "incense": 1000,
        "distant": True,
    },
    "higher": {"height": 15, "ladder": False, "shape": 1, "incense": 1000},
    "beyond": {"height": 20, "shape": 1, "incense": 1000},
    "highReturn": {"height": 20, "ladder": False, "stored": True},
}


@cache
def first(team, k):
    cfg = CONDITIONS[k]
    options = (
        [z[3] for z in team if z[0] and offer(z[0], **cfg)]
        if any(z[1] for z in team)
        else []
    )
    rate = before(tuple(sorted(options)))
    protected = any(z[2] for z in team)
    up, down, dead = falling(cfg["height"], protected)
    return (rate, rate * int(protected), rate * up, rate * down, rate * dead)


METRICS = ("opportunity", "covered", "up", "dying", "dead")


def census(root):
    pop = {}
    raw = []
    groups = Counter()
    for k, name, lv, var, grp in current_openings.records(root, 4):
        if lv != 4:
            continue
        raw.append(digest([k, name, lv, var, grp]))
        pop[k, var] = cards.distribution(grp, lambda c, x=k: mark(c, x))
        for _, (c,) in grp:
            tag = mark(c, k)
            if tag[0]:
                groups[tag[0]] += 1
    require(
        len(pop) == 570 and digest(raw) == voice.trail.landing.LEVEL, "changed origin"
    )
    bins = cards.bin_companions(pop)

    @cache
    def make(hero, option):
        result = [F() for name in METRICS]
        for trio, mass in bins.items():
            for i, v in enumerate(first((hero, *trio), option)):
                result[i] += mass * v
        return result

    table = []
    for (k, var), choices in pop.items():
        for key in CONDITIONS:
            values = [F() for name in METRICS]
            for hero, p in choices.items():
                for i, x in enumerate(make(hero, key)):
                    values[i] += p * x
            require(
                sum(values[2:]) == values[0] and 0 <= values[1] <= values[0] <= 1,
                "unpaired opportunity",
            )
            table.append(
                dict(
                    identity=k,
                    variant=var,
                    case=key,
                    **dict(zip(METRICS, values, strict=True)),
                    rankEligible=False,
                )
            )
    return groups, table


def follow():
    # Use the very same failed spoken approaches. The enemy has not had
    # a turn yet. Trigger only on a clear view of the airborne host. A
    # different outcome or a lost initiative remains unmeasured here.
    original = data(scene.PUBLIC / "turns.csv.gz")
    buckets = {}
    openings = Counter()
    for t in original:
        if t["case"] != "show":
            continue
        seed = int(t["seed"])
        roll = scene.Stream(seed)
        actors = {"Druid": 2, "Fiend": 3}
        order = sorted(
            actors,
            key=lambda p: (
                -actors[p] - roll.number("start/" + p, 20),
                roll.number("tie/" + p, 2**32),
            ),
        )
        for who in scene.PARTIES:
            spoken = int(t[who + "_talked"])
            require(spoken == scene.approach(who, "show", seed)[2], "mismatched prompt")
            openings[who, t["mode"]] += 1
            for option in (
                "stairs",
                "blocked",
                "wild",
                "noReaction",
                "beyond",
                "highReturn",
            ):
                kind = offer("wild", **CONDITIONS[option])
                # Retain the Wizard's own payment and reaction independently.
                first_turn = not spoken and order[0] == "Druid"
                did = first_turn and kind is not None
                for b in (int(t["batch"]), 2):
                    z = buckets.setdefault((who, t["mode"], option, b), Counter())
                    z.update(
                        n=1,
                        earlier=int(t[who + "_delivered"]),
                        failed=1 - spoken,
                        canAct=int(first_turn),
                        newCast=int(did),
                        reaction=int(did and kind[0] in ("shape", "recall")),
                        wild=int(did and kind[0] == "shape"),
                        dash=int(did and kind[0] == "ladder"),
                        druid2=int(did),
                        wizard1=int(did),
                        open=1 - int(t[who + "_delivered"]),
                    )
    require(len(openings) == 4 and set(openings.values()) == {1024}, "wrong size")
    return [
        dict(who=who, mode=m, case=k, batch=b, **v, rankEligible=False)
        for (who, m, k, b), v in sorted(buckets.items())
    ]


CHECKS = (
    ("blocked", "wild"),
    ("wild", "incense"),
    ("wild", "stairs"),
    ("incense", "metamagic"),
    ("incense", "recalled"),
    ("higher", "beyond"),
    ("beyond", "highReturn"),
)


def contrast(rows):
    values = {(x["identity"], x["variant"], x["case"]): x for x in rows}
    require(len(values) == len(rows) == len(CONDITIONS) * 570, "different population")
    history = data(voice.PUBLIC / "history.csv")
    detail = []
    for low, high in CHECKS:
        for field in ("opportunity", "up"):
            label = f"4/air/{field}/{low}/{high}"
            tally = Counter()
            for who, v, k in values:
                if k != low or who == "Ref":
                    continue
                seq = [
                    F(values[x, y, z][field])
                    for x, y in ((who, v), voice.REF)
                    for z in (low, high)
                ]
                sample = voice.ledger.flow(
                    label, who, v, "available", field, "Ref", seq, lambda t: (t, t)
                )
                tally[sample["known"]] += 1
                detail.append(sample)
            history.append(
                dict(
                    scope=label,
                    n=sum(tally.values()),
                    **{k: tally[k] for k in voice.ledger.LABELS},
                )
            )
    return detail, history


def build(root=None, out=None):
    cells = {m: {h: geometry(h) for h in (10, 15, 20)} for m in grid.MODES}
    info = grid.choose(cells, audit)
    previous = scene.PUBLIC
    proof = json.loads((previous / "evidence.json").read_bytes())
    t = previous / "turns.csv.gz"
    require(
        sha(t.read_bytes()) == proof["tables"][0][2]
        and sha(Path(scene.__file__).read_bytes()) == proof["program"],
        "rerun the opening",
    )
    meta = {
        "rankEligible": False,
        "grid": info,
        "code": sha(Path(__file__).read_bytes()),
        "sources": evidence(),
        "prior": sha((previous / "evidence.json").read_bytes()),
        "addresses": sha((voice.PUBLIC / "evidence.json").read_bytes()),
        "profiles": voice.trail.landing.LEVEL,
    }
    tail = follow()
    if root is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        tables = old.pop("tables")
        require(
            old.pop("able")
            == {"wild": 188, "walk": 17, "metamagic": 12, "book": 12, "chain": 1}
            and old == meta,
            "changed rules",
        )
        for (name, n, h), (key, count) in zip(
            tables,
            (
                ("route.csv.gz", 570 * len(CONDITIONS)),
                ("continued.csv", 72),
                ("shifts.csv.gz", 569 * 2 * len(CHECKS)),
                ("history.csv", 2078 + 2 * len(CHECKS)),
            ),
            strict=True,
        ):
            require(
                name == key
                and n == count
                and sha((PUBLIC / name).read_bytes()) == h
                and len(data(PUBLIC / name)) == n,
                "changed sample",
            )
        require(
            data(PUBLIC / "continued.csv")
            == [{k: str(v) for k, v in row.items()} for row in tail],
            "wrong parties",
        )
        return
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "outside only",
    )
    able, rows = census(root)
    shifts, history = contrast(rows)
    out.mkdir()
    meta.update(
        able=able,
        tables=[
            save(out, "route", rows, compress=True),
            save(out, "continued", tail),
            save(out, "shifts", shifts, compress=True),
            save(out, "history", history),
        ],
    )
    (out / "evidence.json").write_bytes(encode(meta))
    print(info, able, meta["tables"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
