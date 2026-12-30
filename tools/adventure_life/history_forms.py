"""Use physical careers and encounter-specific evidence, never a frequency of wishing."""

from __future__ import annotations

import json
import os
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.local_mix import published
from strength.adventure.mission_registry import current
from strength.adventure.validation import digest, encode, verify_bundle

if __package__:
    from .intervention_opening import opening
else:
    from intervention_opening import opening

LIFE = "Cleric/Life Domain/XPHB"
BASE = "Cleric"
SEATS = (LIFE, BASE, "Ref")
SITES = ("4D", "4E", "throne")
RULES = (
    "Aid",
    "Death Ward",
    "Healing Word",
    "Mass Healing Word",
    "Bless",
    "Heal",
    "Mass Heal",
    "Cure Wounds",
    "Mass Cure Wounds",
    "Power Word Fortify",
    "Divination",
    "Greater Restoration",
    "Revivify",
    "Fly",
    "Wish",
    "Counterspell",
)


def physical(profile):
    return digest({k: v for k, v in profile.items() if k not in {"readyDI", "greater"}})


def status(profile):
    return {
        (False, False): "cooling",
        (True, False): "ordinary",
        (True, True): "grand",
    }[profile["readyDI"], profile["greater"]]


def conditions(*, known=None, first_twenty=False, elapsed=0, independent=False):
    """Enumerate effective balances. No branch represents a preferred spell."""
    return opening(
        level=20,
        known=known,
        first_twenty=first_twenty,
        independent=independent,
        elapsed=elapsed,
    ).dues


def scenario(due, rests):
    require(
        type(due) is int and 0 <= due <= 8 and type(rests) is int and rests >= 0,
        "bad clock",
    )
    return "ready" if due <= rests else "cooling"


def roles(lv, team, cohort, previous):
    groups = defaultdict(list)
    for key, row in team.items():
        name = row["identity"]
        if name not in SEATS:
            continue
        profile = row["profile"]
        require(profile["level"] == lv and name != "Ref", "bad cleric")
        h = physical(profile)
        groups[(name, h)].append((key, row))
    grouped = {s: [] for s in SEATS[:2]}
    for (name, h), hands in groups.items():
        menu = {status(v["profile"]): (k, v) for k, v in hands}
        require(len(menu) == len(hands) == 3, "ambiguous legacy key")
        weights = {flag: published(v["familyWeight"]) for flag, (k, v) in menu.items()}
        total = sum(weights.values(), F(0))
        require(
            {k: v / total for k, v in weights.items()}
            == dict(grand=F(1, 10), cooling=F(2, 5), ordinary=F(1, 2)),
            "archival source changed",
        )
        old = next(
            m
            for m in previous["subject" if name == LIFE else "base"]
            if m["physical"] == h
        )
        require(F(old["portion"]) == total, "lost weight")
        saved = {i: (f, F(w), code, uid) for i, f, w, code, uid in old["branches"]}
        branches = {}
        for phase, (key, v) in menu.items():
            card = v["profile"]
            require(
                saved[v["family"]]
                == (phase, weights[phase], digest(card), v["sourceId"]),
                "unbound identity",
            )
            cls = v["classFeatures"]
            require(
                {"Divine Intervention", "Greater Divine Intervention"}
                <= {x["name"] for x in cls},
                "not owned",
            )
            branches[phase] = dict(
                key=key,
                source=v["sourceId"],
                profile=digest(card),
                oldWeight=str(weights[phase]),
            )
        grouped[name].append(dict(id=h, weight=str(total), old=branches))
    for name, items in grouped.items():
        require(
            len(items) == 6 and sum(F(x["weight"]) for x in items) == 1,
            "incomplete twenty",
        )
        require(
            {z["profile"]: z["oldWeight"] for x in items for z in x["old"].values()}
            == dict(cohort[name][lv - 1]),
            "lost original bins",
        )
        items.sort(key=lambda x: x["id"])
    return grouped


def build(root):
    addr = json.loads((root / "bound/20.json").read_bytes())["version"]
    bundle = root / "bound" / addr
    verify_bundle(bundle, addr)
    packet = json.loads((bundle / "packet.json").read_bytes())
    lineup = json.loads((bundle / "adventure/lineup.json").read_bytes())
    prior = json.loads((root / "cooldowns.json").read_bytes())
    require(prior["pin"] == addr, "different bound source")
    q = json.loads((root / "full-queue.json").read_bytes())
    selected = packet["selections"]
    grouped = roles(20, selected, q["cohort"], prior)
    partner = {v["key"]: x["id"] for x in grouped[BASE] for v in x["old"].values()}
    opportunities = []
    for i, (seed, slot, crew) in enumerate(lineup["companions"]):
        old, order, names = q["openings"][i]
        require(seed == old and order[slot] == 0 and crew[slot] is None, "wrong seed")
        occupied = []
        for k, pick in enumerate(crew):
            if k != slot:
                require(selected[pick]["identity"] == names[order[k] - 1], "companion")
                if pick in partner:
                    occupied.append([k, pick, partner[pick]])
        require(len(occupied) <= 1, "unregistered companion mix")
        opportunities.append([i, seed, slot, occupied])
    require(
        len(opportunities) == 572 and sum(bool(v[-1]) for v in opportunities) == 132,
        "coverage",
    )
    anchor = {k: current(20, k).signature for k in SITES}
    require(prior["output"] == anchor, "wrong endpoint")
    base = read("class/class-cleric.json", "/classFeature/39")
    greater = read("class/class-cleric.json", "/classFeature/45")
    require(
        "2d4" in str(greater)
        and {str(k): digest(a) for k, a in [(39, base), (45, greater)]}
        == prior["abilities"],
        "changed recovery",
    )
    # Keep the partner's own history aligned in all three arms. Only a
    # fresh independent start defaults to ready. The room19 and milestone
    # rows describe continuous visits, not a default inventory.
    reg = []
    for day in SITES:
        for scope, fresh, rested in (
            [("room19", False, 1), ("independent", False, 0)]
            if day == "4D"
            else [
                ("milestone", True, 0),
                ("milestone-rested", True, 1),
                ("independent", False, 0),
                ("mid-20", False, 0),
            ]
        ):
            entry = opening(
                level=20,
                first_twenty=fresh,
                independent=scope == "independent",
                elapsed=rested,
            )
            states = entry.dues
            reg.append(
                dict(
                    day=day,
                    goal=anchor[day],
                    entry=scope,
                    openingChoices=states,
                    unweighted=True,
                    evidence=entry.basis,
                    sensitivityAtEntry=["3/5", "2/5"]
                    if entry.basis == "mid-20"
                    else None,
                    firstHour=["ready", "cooling"] if len(states) > 1 else ["ready"],
                )
            )
    checkSpells = {
        x["name"]: x
        for x in read("spells/spells-xphb.json", "/spell")
        if x["name"] in RULES
    }
    require(set(checkSpells) == set(RULES), "missing spells")
    expected = {x["ref"]["name"]: x["ref"] for x in packet["index"]["spells"]}
    for name, row in checkSpells.items():
        ref = expected[name]
        require(
            row == read("spells/spells-xphb.json", ref["pointer"]), "different print"
        )
    return dict(
        edition=addr,
        protocol="life-use-history-v2",
        groups=grouped,
        companions=opportunities,
        regimes=reg,
        source=anchor,
        spells={
            n: [s["level"], digest(s), expected[n]["sourceId"]]
            for n, s in checkSpells.items()
        },
        eligible=False,
    )


if __name__ == "__main__":
    root = Path(os.environ["LC"])
    out = Path(os.environ["PHASE"])
    data = build(root)
    (out / "forms.json").write_bytes(encode(data))
    print(
        digest(data),
        len(data["companions"]),
        [(x["entry"], x["openingChoices"]) for x in data["regimes"]],
    )
