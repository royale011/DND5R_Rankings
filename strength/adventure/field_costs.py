"""Isolate known ownership and one-use competition on the same per-level cards."""

from __future__ import annotations

import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from . import field_challenges as ck
from . import field_followup as use
from . import field_origins, field_receipts
from .field_experiments import convert, read_level
from .field_profiles import require
from .live_pilot import ROOT, sha


def source_budget(cls, expected):
    path = ROOT / f"5etools-src/data/class/class-{cls.lower()}.json"
    data = path.read_bytes()
    require(sha(data) == expected, "unreviewed feature table")
    (row,) = [s for s in json.loads(data)["class"] if s["source"] == "XPHB" and s["name"] == cls]
    return row["classTableGroups"][0]["rows"]


def arcane_trade(actor):
    # One paid Scholar choice. The two checks belong to different adventures.
    skills = convert(actor)
    study, magic = skills["Investigation"], skills["Arcana"]
    pb = actor["pb"]
    require(
        study.trained
        and magic.trained
        and study.modifier == magic.modifier + pb
        and not any([study.advantage, magic.advantage])
        and study.floor == magic.floor == 1,
        "cannot move Scholar between these skills",
    )
    return dict(
        investigation=str(ck.probability(study, 15)),
        ifArcana=str(ck.probability(study._replace(modifier=study.modifier - pb), 15)),
        ritual=str(ck.probability(magic, 20)),
        ifExpert=str(ck.probability(magic._replace(modifier=magic.modifier + pb), 20)),
    )


def paired_support(speaker, scribe, bard, die):
    """Only one more inspiration may be granted. Two distinct adjacent allies."""
    require(bard["inspire"] >= 1, "no remaining grant")
    p, cost, rolls = use.inspiration(bard, speaker, 20, die)
    q, next_cost, next_rolls = use.inspiration(bard, scribe, 15, die)
    require(cost == next_cost == 1, "no valid grant")
    a, b = ck.probability(speaker, 20), ck.probability(scribe, 15)
    return dict(
        available=1,
        remaining=0,
        baseline=[str(a), str(b)],
        early=[str(p), str(b)],
        held=[str(a), str(q)],
        consumed=[str(rolls), str(next_rolls)],
    )


def first_speech(skill, *, permitted, ready):
    """Honeyed Words only. No other die or guidance granted in this arm."""
    p = ck.probability(skill, 20)
    # A single d20 retry with advantage keeps the other failed original die.
    single = ck.probability(skill._replace(advantage=False), 20)
    added = (1 - p) * single if permitted and ready else F(0)
    # The use is lost only if the reroll actually turned failure into success.
    return p + added, added


def competitor_checks(projection, sheet, proofs):
    from . import feat_evidence, inputs

    require({7, 17} <= {r["level"] for r in sheet["levels"]}, "both level 7 and level 17 are required")
    fey = (ROOT / feat_evidence.DROPS).read_bytes()
    require(
        sha(fey) == feat_evidence.DROPS_SHA
        and json.loads(fey)["feat"][1]["entries"][-1]["name"] == "Honeyed Words",
        "check the Fey Pact benefit",
    )
    with inputs.full_vocabulary() as modules:
        templates = {n: modules[1].Card("Wizard", n) for n in (7, 17)}
    bard = source_budget("Bard", "6a5529d642061f3b8c84304051b0c2fe61c1040e930ad39275396460fb9dcf27")
    fighter = source_budget("Fighter", "00ade2185686e9bb289b06071bd9cd2bff33c9565bfa6f71f176b2f2c51a2fa3")
    spellbook = (ROOT / "5etools-src/data/class/class-wizard.json").read_bytes()
    require(
        sha(spellbook) == "a9a751eee25b43742ddf73d459ddea1839214fde676c69c4455ccd1bf9955e70"
        and json.loads(spellbook)["classFeature"][17]["name"] == "Scholar",
        "missing Scholar",
    )
    manifest = json.loads((proofs / "manifest.json").read_bytes())
    require(manifest["program"] == sha(Path(field_origins.__file__).read_bytes()), "stale origins")
    sensitivity = {}
    social = []
    travel = Counter()
    for row in sheet["levels"]:
        level = row["level"]
        if level not in (7, 17):
            continue
        people = read_level(projection, row)

        def first(cls):
            (record,) = [x for x in people if x["key"] == cls and x["a"] == x["f"] == 0]
            return record["actor"]

        model = templates[level]
        s = convert(first("Wizard"))
        require(
            model.trained("Investigation")
            and model.expert("Investigation")
            and model.trained("Arcana")
            and not model.expert("Arcana")
            and all(model.mod(k, "int") == s[k].modifier for k in ("Investigation", "Arcana")),
            "unwitnessed Scholar choice",
        )
        sensitivity[str(level)] = arcane_trade(first("Wizard"))
        if level != 7:
            continue
        pc = first("Fighter")
        require(
            pc["rank"] == {"Fighter": 7} and int(pc["wind"]) == int(fighter[6][0]), "unbound Tactical Mind"
        )
        study = convert(pc)["Investigation"]
        social_skill = convert(pc)["Persuasion"]._replace(advantage=True)
        wind = {
            label: {
                k: str(v)
                for k, v in vars(use.tactical(social_skill, 20, study, 15, uses=n, save=wait)).items()
            }
            for label, n, wait in [
                ("full", pc["wind"], False),
                ("none", 0, False),
                ("early", 1, False),
                ("held", 1, True),
            ]
        }
        die = bard[6][0]["toRoll"][0]["faces"]
        donor = first("Bard")
        require(donor["inspire"] == max(1, donor["cha"]), "unbound Bardic Inspiration")
        allies = paired_support(
            convert(first("Warlock"))["Persuasion"]._replace(advantage=True),
            convert(first("Rogue"))["Investigation"],
            donor,
            die,
        )
        data = (proofs / "7.json").read_bytes()
        require(sha(data) == manifest["files"]["7"], "wrong purchased filings")
        signed = {
            (x["key"], x["f"], x["a"]): x
            for x in field_receipts.verified(json.loads(data), 7)
            if "Guidance" in x["found"] and x["found"]["Guidance"]["origin"] == "fey-pact-cantrip"
        }
        for r in people:
            if r["key"] == "Ref":
                continue
            actor = r["actor"]
            # Compare the same observed document check under three handoff schedules.
            if r["f"] == r["a"] == 0:
                p = ck.probability(convert(actor)["Investigation"], 14)
                travel["roles"] += 1
                for order in ("serial", "on-receipt", "same-round"):
                    for dash in (False, True):
                        sample = use.delivery(actor["speed"], dash=dash, overlap=order)
                        label = f"{order}/{int(dash)}"
                        if sample["delivered"]:
                            travel[label + "/timely"] += 1
                            travel[label + "/expected"] += p
            x = signed.pop((r["key"], r["f"], r["a"]), None)
            if not x:
                continue
            require(x["input"] == r["source"] and r["digest"] == x["profile"], "foreign Fey Pact")
            require(
                actor["rank"] == {"Bard": 7}
                and all(actor["skills"][k][3] for k in ("Persuasion", "Nature", "Arcana")),
                "unwitnessed background skills",
            )
            s = convert(actor)["Persuasion"]._replace(advantage=True)
            base, _ = first_speech(s, permitted=True, ready=False)
            retry, spent = first_speech(s, permitted=True, ready=True)
            social.append(
                dict(
                    key=r["key"],
                    f=r["f"],
                    a=r["a"],
                    digest=r["digest"],
                    base=str(base),
                    withRetry=str(retry),
                    rerollEntireCheck=str(1 - (1 - base) ** 2),
                    rerolled=str(1 - base),
                    spent=str(spent),
                )
            )
        require(not signed, "missing matching actor")
    return dict(
        scholar=sensitivity,
        tacticalMind=wind,
        pairedInspiration=allies,
        paidSpeakers=social,
        courier={k: str(v) for k, v in sorted(travel.items())},
    )
