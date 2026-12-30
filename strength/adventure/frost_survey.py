"""Paired L7 role tests, exact over local selections and balanced role orders.
No fabricated initiative, map, enemy turns or implied chapter completion.
"""

import json
import sys
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import permutations
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import career_continuity as career
from strength.adventure import local_mix as mix
from strength.adventure import local_mix_audit as old
from strength.adventure import opening_checks as checks
from strength.adventure import opening_index as idx
from strength.adventure import spire_delivery as goal
from strength.adventure import spire_link as portal
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import frost_response as rest
else:
    import frost_response as rest

PUBLIC = ROOT / "docs/work-notes/frost-20261226"
W = rest.Window
WINDOWS = {
    "far": W(30, before_injured=False),
    "second": W(30),
    "protected": W(30, protected=True),
    "noSignal": W(30, consent=False),
    "slowed": W(30, slowed=True),
    "step": W(35, before_injured=False),
    "near": W(50, before_injured=False),
    "edge": W(60, before_injured=False),
    "noHand": W(50, before_injured=False, hand=False),
    "cold": W(50, before_injured=False, slowed=True),
    "approach": W(50, before_injured=False, used=5),
    "edgeGrip": W(60, before_injured=False, hand=False),
    "edgePush": W(60, before_injured=False, hand=False, shove=True),
    "nearPush": W(50, before_injured=False, hand=False, shove=True),
    "outside": W(65, before_injured=False),
}
PAIRS = (
    ("far", "second"),
    ("second", "protected"),
    ("second", "noSignal"),
    ("second", "slowed"),
    ("far", "step"),
    ("step", "near"),
    ("near", "edge"),
    ("near", "noHand"),
    ("near", "cold"),
    ("near", "outside"),
    ("near", "nearVial"),
    ("far", "farVial"),
    ("second", "lastEighth"),
    ("second", "emptyPool"),
    ("near", "approach"),
    ("nearVial", "approachVial"),
    ("noHand", "nearPush"),
    ("edgeGrip", "edgePush"),
    ("edgeGripVial", "edgePushVial"),
    ("noHandVial", "nearPushVial"),
)
REF = ("Ref", "")
# Rotate the injured companion over the three teammates. The comparison
# seat (0) remains available in both parties and is not assumed to go first.
ORDERS = tuple((a, b, c) for a, b, c, d in permutations(range(4)) if c != 0)


def sources():
    old.verify()
    return {
        "rule": rest.verify(),
        "inputs": sha((old.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            Path(m.__file__).stem: sha(Path(m.__file__).read_bytes())
            for m in (
                sys.modules[__name__],
                rest,
                rest.grid_policy,
                rest.lifeline_grid,
                goal,
                portal,
                idx,
                mix,
                career,
            )
        },
        "rankEligible": False,
    }


def project(name, role, v, raw, c, view):
    slots = portal.card(c)
    named = role == "build"
    levels = c["levels"]
    known = set(c["known"])
    free = set(c["free"])

    def may(spell, rank):
        return spell in known and checks.capacity(c, rank)

    def positive(spell):
        if spell not in known:
            return False
        if not named:
            return view["prime"] >= 0
        if name.endswith("：远程武器专家") and spell == "Healing Word":
            require(
                spell in raw["spells"]["limited_uses"]["Magic Initiate (Druid)"],
                "unpaid origin",
            )
            return c["stat"][4] >= 0
        owner = view["spell_owners"].get(spell)
        return owner in raw["spellcasting"] and raw["spellcasting"][owner]["mod"] >= 0

    if may("Maze", 8):
        require(
            "Maze" in c["release"]
            and levels.get("Wizard", 0) >= 15
            and slots.slots.count(8) == 1,
            "unverified maze",
        )
    gratis = "Healing Word" in free and positive("Healing Word")
    require(
        not gratis or named and name.endswith("：远程武器专家"),
        "need free casting history",
    )
    celestial = (
        name == "Warlock/Celestial Patron/XPHB"
        or named
        and name == career.celestial.KEY
    )
    if celestial:
        require(levels.get("Warlock", 0) >= 3, "no patron")
    if gratis:
        require(may("Healing Word", 1), "free use without later casting access")
    attacks = (
        3
        if levels.get("Fighter", 0) >= 11
        else 2
        if any(
            levels.get(k, 0) >= 5
            for k in ("Fighter", "Barbarian", "Monk", "Paladin", "Ranger")
        )
        else 1
    )
    return rest.Tools(
        attacks=attacks,
        speed=view["speed"],
        door=may("Dimension Door", 4),
        maze=may("Maze", 8),
        ward=may("Death Ward", 4),
        word=gratis or may("Healing Word", 1) and positive("Healing Word"),
        gratis=gratis,
        touch=may("Cure Wounds", 1) and positive("Cure Wounds"),
        heal=may("Heal", 6),
        lay=levels.get("Paladin", 0) >= 1,
        light=celestial,
        focus=16 if levels.get("Monk") == 16 else 0,
        mercy=name == "Monk/Warrior of Mercy/XPHB",
        surge=levels.get("Fighter", 0) >= 2,
    )


def packets(root):
    require(
        checks.verify()["raw"] == json.loads((root / "manifest.json").read_bytes()),
        "unbound cards",
    )
    with idx.full_vocabulary():
        for k, role, lv, var, g in idx.records(root):
            if lv != 16:
                continue
            if role == "build":
                raw = idx.named_cards.card(root / "cards", k, lv, var)
                require(
                    len(g) == len(g[0][1]) == 1 and g[0][1][0]["proof"] == digest(raw),
                    "wrong career",
                )
                c = career.current(raw)
                yield (k, var), role, [(1, c, idx.sheet(c, True), idx.inputs(c))]
            else:
                opts = idx.options(k, lv, 0, 0)
                chosen = []
                for (q, (raw,)), (mass, (sheet,)) in zip(opts, g, strict=True):
                    require(
                        raw["level"] == 16
                        and q == mass
                        and digest(raw) == sheet["proof"],
                        "review changes: " + k,
                    )
                    chosen.append((q, raw, sheet, raw))
                yield (k, var), role, chosen


def population(root):
    pop, roles = {}, {}
    qty = 0
    for ident, role, opts in packets(root):
        who, v = ident
        choices = Counter()
        for mass, raw, c, view in opts:
            tools = project(who, role, v, raw, c, view)
            choices[tools] += mix.published(mass)
            qty += 1
        require(
            ident not in pop and sum(choices.values()) == 1, "duplicate or missing card"
        )
        pop[ident] = choices
        roles[ident] = role
    require(qty == 4383 and len(pop) == 548, "incorrect roster")
    return pop, roles


def drain(t):
    return replace(
        t,
        light=False,
        lay=False,
        focus=0,
        surge=False,
        gratis=False,
        word=t.word,
    )


@lru_cache(None)
def checks_for(t, h):
    # A positive result proves at least one listed legal sequence. A
    # negative one makes no claim about other reactions or later turns.
    v = {label: bool(rest.methods(t, h, win)) for label, win in WINDOWS.items()}
    for key in (
        "far",
        "near",
        "approach",
        "edgeGrip",
        "edgePush",
        "noHand",
        "nearPush",
    ):
        v[key + "Vial"] = bool(rest.methods(replace(t, potion=True), h, WINDOWS[key]))
    v["lastEighth"] = bool(rest.methods(replace(t, maze=False), h, WINDOWS["second"]))
    v["emptyPool"] = bool(rest.methods(drain(t), drain(h), WINDOWS["second"]))
    v["ward"] = t.ward
    for a, b in (
        ("far", "second"),
        ("second", "protected"),
        ("noSignal", "second"),
        ("slowed", "second"),
        ("far", "step"),
        ("step", "near"),
        ("near", "edge"),
        ("noHand", "near"),
        ("cold", "near"),
        ("lastEighth", "second"),
        ("emptyPool", "second"),
        ("far", "farVial"),
        ("near", "nearVial"),
        ("approach", "near"),
        ("approachVial", "nearVial"),
        ("noHand", "nearPush"),
        ("edgeGrip", "edgePush"),
        ("edgeGripVial", "edgePushVial"),
        ("noHandVial", "nearPushVial"),
    ):
        require(not v[a] or v[b], "lost cheaper route")
    return v


def summarize(pop, roles):
    trios = checks.bin_companions(pop)

    # Collapse repeated pairs only after enumerating all allocations.
    @lru_cache(None)
    def evaluate(t):
        order = Counter()
        next_one = Counter()
        support = Counter()
        for trio, mass in trios.items():
            group = (t, *trio)
            for a, b, p in ORDERS:
                order[group[a], group[b]] += mass / 18
                if a == 0:
                    next_one[group[a], group[b]] += mass / 6
                if b == 0:
                    support[group[a], group[b]] += mass / 6
        result = {}
        for label, table in (("", order), ("first_", next_one), ("follow_", support)):
            require(sum(table.values()) == 1, "position bias")
            for (a, b), p in table.items():
                for k, yes in checks_for(a, b).items():
                    if label and k not in (
                        "far",
                        "second",
                        "protected",
                        "near",
                        "nearVial",
                        "ward",
                    ):
                        continue
                    key = label + k
                    result[key] = result.get(key, F()) + p * int(yes)
        return result

    totals = {}
    for key, profiles in pop.items():
        row = Counter()
        for t, mass in profiles.items():
            for k, z in evaluate(t).items():
                row[k] += z * mass
        totals[key] = row
    entries = []
    raw = []
    ref = totals[REF]
    for key, z in totals.items():
        who, var = key
        raw.append(
            dict(
                identity=who,
                variant=var,
                role=roles[key],
                **z,
                **{k + "Delta": v - ref[k] for k, v in z.items()},
                rankEligible=False,
            )
        )
        if key == REF:
            continue
        for a, b in PAIRS:
            entries.append(
                ledger.flow(
                    "16/frost/" + a + "/" + b,
                    who,
                    var,
                    roles[key],
                    "awake in time",
                    "Ref",
                    (z[a], z[b], ref[a], ref[b]),
                    lambda t: (t, t),
                )
            )
    log = data(old.PUBLIC / "history.csv")
    require(len(log) == 2132, "earlier history changed")
    for k in sorted({r["scope"] for r in entries}):
        q = Counter(v["known"] for v in entries if v["scope"] == k)
        require(sum(q.values()) == 547, "incomplete rows")
        log.append(dict(scope=k, n=547, **{s: q[s] for s in ledger.LABELS}))
    return {"positions": raw, "changes": entries, "history": log}


def sample(pop):
    helper = next(iter(pop["Cleric", ""]))
    for (k, v), profiles in pop.items():
        if k not in (
            "Ref",
            "Wizard",
            "Bard",
            "Cleric",
            "Paladin",
            "Warlock",
            "Monk",
            "Monk/Warrior of Mercy/XPHB",
            "Warlock/Celestial Patron/XPHB",
            "Ranger",
        ) and not k.startswith("build:"):
            continue
        # A compact set of upper witnesses, not a further weighted sample.
        seen = set()
        for t in profiles:
            for cond, s in WINDOWS.items():
                for q in rest.methods(t, helper, s):
                    token = cond, q
                    if token in seen:
                        continue
                    seen.add(token)
                    yield {
                        "identity": k,
                        "variant": v,
                        "condition": cond,
                        "healer": "Cleric",
                        "method": q.method,
                        "cost": "/".join(q.cost),
                        "gap": q.gap,
                        "combined": q.combined,
                        "rankEligible": False,
                    }


def run(root=None, out=None):
    meta = sources()
    if out is not None:
        require(
            not out.exists()
            and all(
                not q.resolve().is_relative_to(ROOT.resolve()) for q in (root, out)
            ),
            "use external root",
        )
        pop, roles = population(root)
        grids = rest.geometry()
        tabs = summarize(pop, roles) | {"routes": list(sample(pop)), "geometry": grids}
        out.mkdir()
        meta["tables"] = [
            save(out, k, rows, compress=k in ("positions", "changes"))
            for k, rows in tabs.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        print([(k, len(t)) for k, t in tabs.items()])
        return
    saved = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = saved.pop("tables")
    require(saved == meta, "input changed")
    for (k, n, h), (file, limit) in zip(
        tables,
        (
            ("positions.csv.gz", 548),
            ("changes.csv.gz", 547 * len(PAIRS)),
            ("history.csv", 2132 + len(PAIRS)),
            ("routes.csv", None),
            ("geometry.csv", 20),
        ),
        strict=True,
    ):
        require(
            k == file
            and n > 0
            and (limit is None or n == limit)
            and n == len(data(PUBLIC / k))
            and sha((PUBLIC / k).read_bytes()) == h,
            "receipt changed",
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
