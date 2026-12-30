"""1E skill branches conditional on reaching each area. No free rope, resets or guard bypass."""

from __future__ import annotations

import argparse
import json
from fractions import Fraction as F
from functools import lru_cache
from math import prod
from pathlib import Path

from . import chain_checks as chain, decision_policy, decision_trials as roles
from . import field_challenges as checks, field_experiments as field, field_report
from . import mission_plan, mountain_entry as entry
from .field_profiles import require
from .live_pilot import ROOT, sha, write, encode
from .validation import verify_bundle

FIELDS = ("Athletics", "Perception", "Survival")
COLUMNS = (
    "survival",
    "passive",
    "locateB",
    "firstBare",
    "firstRope",
    "allBare",
    "allRope",
    "anySaveBare",
    "anySaveRope",
)


def profile(actor):
    return tuple(checks.Check(*actor["skills"][k]) for k in FIELDS)


@lru_cache(8192)
def outcomes(party):
    climb, sight, guide = zip(*party, strict=True)

    def solo(skill, options):
        # One attempt by one assigned member. No automatic Aid or bonus spells.
        plan = decision_policy.choose(((skill, options),), compare=False, practised=True, assist=False)
        return checks.probability(plan.check, 10)

    passive = F(int(any(checks.passive(s) >= 15 for s in sight)))
    choices = [tuple(entry.descent(s, anchored=anchored) for s in climb) for anchored in (False, True)]
    return (
        solo("Survival", guide),
        passive,
        passive or solo("Perception", sight),
        *(rows[0][0] for rows in choices),
        *(prod(r[0] for r in rows) for rows in choices),
        *(1 - prod(1 - r[2] for r in rows) for rows in choices),
    )


def seats(native):
    receipts = json.loads(chain.RECEIPTS.read_bytes())
    info = receipts["levels"][2]
    require(info["level"] == 3, "need level 3")
    rows = field.read_level(native, info)
    source = {(r["key"], r["variant"], r["f"], r["a"]): r for r in rows if r["key"] != "Ref"}
    samples = {}
    for tag, ref, peer, slots in field.arrangements(rows):
        require([list(s) for s in slots] == info["reference"][tag]["slots"], "unmatched support")
        team = "mixed" if tag == "mixed" else "bard"
        mass = (
            F(1) if tag == "mixed" else sum(F(str(source["Bard", "same", f, a]["weight"])) for f, a in slots)
        )
        helpers = tuple(map(profile, (*ref["helpers"], peer["actor"])))
        baseline = outcomes((profile(ref["actor"]), *helpers))
        for (key, variant, _, a), row in source.items():
            require(a == 0, "unresolved alternative")
            weight = F(str(row["weight"])) if row["weight"] is not None else F(1)
            actual = outcomes((profile(row["actor"]), *helpers))
            sample = tuple(x for pair in zip(actual, baseline, strict=True) for x in pair)
            samples.setdefault((key, variant, team), []).append((weight * mass, sample))
    out = [("key", "variant", "team", *(name + arm for name in COLUMNS for arm in ("Party", "Reference")))]
    for key in sorted(samples):
        out.append((*key, *field_report.weighted(samples[key])))
    require(
        len({k for k, _, _ in samples}) == info["subjects"]
        and all((k, v, t) in samples for k, v, _ in samples for t in ("mixed", "bard")),
        "lost role",
    )
    return roles.table(out), info


def supply(rogue):
    """An alternative starting package does not silently amend the combat fixture."""
    from strength.resources import cold_cards
    from .storm_edition import CARDS_SHA

    cold_cards.modules()
    import cards

    witness = "docs/work-notes/base-class-trial/cards.py"
    require(
        Path(cards.__file__).resolve() == ROOT / witness and sha((ROOT / witness).read_bytes()) == CARDS_SHA,
        "changed advancement",
    )
    c = cards.Card(rogue["identity"], rogue["level"])
    mod = c.mod("Sleight", "dex")
    require(
        c.cls == "Rogue"
        and c.lv == 3
        and not c.gear
        and c.trained("Sleight")
        and not c.expert("Sleight")
        and c.stat("dex") == rogue["profile"]["stat"][1]
        and mod == c.stat("dex") + c.prof == 5,
        "changed knot operator",
    )
    pins = {
        "start": (
            "class/class-rogue.json",
            "/class/1/startingEquipment",
            "15e84d8e47bca9f97160a9afe8b7c92c408e010d1b5307459f6c392f3a225ca2",
        ),
        "pack": (
            "items.json",
            "/item/364",
            "a2d87aaeb89c831caec379e387aa0ad3b4e3bad2d04714608a219153b9793c2d",
        ),
        "rope": (
            "items.json",
            "/item/1938",
            "2c90804d532448e6a1bf7dde699baef71caece92f25efdc3f324572a39c1fa3f",
        ),
        "market": (
            "adventure/adventure-tftyp-tfof.json",
            "/adventureData/0/data/1/entries/4/entries/5/entries/1/entries/0",
            "c9978c17f467e24ea81130dbfed070e95240e96e5f156542e86167d2ba5695c0",
        ),
    }
    rows = {}
    for key, (path, pointer, seal) in pins.items():
        row = json.loads((ROOT / "5etools-src/data" / path).read_bytes())
        for token in pointer.split("/")[1:]:
            row = row[int(token)] if type(row) == list else row[token]
        require(sha(encode(row)) == seal, "changed purchase source")
        rows[key] = row
    require(
        any(r.get("item") == "burglar's pack|xphb" for r in rows["start"]["defaultData"][0]["A"])
        and "rope|xphb" in rows["pack"]["packContents"]
        and rows["rope"]["value"] == 100
        and rows["rope"]["weight"] == 5,
        "bad initial equipment path",
    )
    # No assumed retry, unrecorded purchase, magical assistance or anchor.
    return dict(
        sources=pins,
        build=witness,
        sourceHash=CARDS_SHA,
        itemCp=100,
        itemLb=5,
        fixtureGrantsRope=False,
        requiresAdequateRopeAndAnchor=True,
        dexteritySleight=mod,
        oneKnot=str(checks.probability(checks.Check(mod), 10)),
    )


def expedition(base):
    bundle = base / mission_plan.ADDRESSES["1E"]
    verify_bundle(bundle, bundle.name)
    packet = json.loads((bundle / "packet.json").read_bytes())
    binding = json.loads((bundle / "adventure/mountain-binding.json").read_bytes())
    scores = [packet["selections"][p]["profile"] for p in binding["picks"]]
    require(
        len(scores) == 4 and all(not p["skillTraits"] and p["level"] == 3 for p in scores),
        "changed fixed cards",
    )
    picks = [packet["world"]["skills"].index(f) for f in FIELDS]
    party = tuple(
        tuple(
            checks.Check(p["skills"][i], trained=f in p["trained"])
            for f, i in zip(FIELDS, picks, strict=True)
        )
        for p in scores
    )
    report = dict(
        actors=binding["picks"],
        template=bundle.name,
        skills=party,
        gear=sorted(binding["gear"]),
        exact=dict(zip(COLUMNS, map(str, outcomes(party)), strict=True)),
    )
    for anchored, name in ((False, "bare"), (True, "anchored")):
        chances = [
            entry.direct_check(s[0].modifier, p["save"][0], anchored=anchored)
            for s, p in zip(party, scores, strict=True)
        ]
        cleared = prod(a for a, _ in chances)
        require(
            str(cleared) == report["exact"]["allRope" if anchored else "allBare"],
            "face enumeration disagrees",
        )
        roster = tuple(p["cls"] for p in scores)
        # Exhaust the 16 patterns of binary first attempts, not a route to the surface.
        by_event = F(0)
        for mask in range(16):
            arrivals = []
            weight = F(1)
            for i, (p, _) in enumerate(chances):
                made = bool(mask & (1 << i))
                weight *= p if made else 1 - p
                if made:
                    arrivals.append(entry.Crossing(roster[i], "B", "7", i, f"completed-descent-{i}"))
            if entry.entrance(roster, arrivals)["entrance"]:
                by_event += weight
        require(by_event == cleared, "wrong entrance attribution")
        report[name] = dict(allFirst=str(cleared), atLeastOneFall=str(1 - prod(1 - b for _, b in chances)))
    require("Rope" not in report["gear"], "fixture acquired new equipment")
    report["alternativeKit"] = supply(packet["selections"]["Rogue:3:0:0:0:0"])
    report["oneKnotThenFirstDescent"] = str(
        F(report["alternativeKit"]["oneKnot"]) * F(report["anchored"]["allFirst"])
    )
    return report


def build(base, native, out):
    require(not out.exists() and not out.is_relative_to(ROOT), "new external directory required")
    pins = entry.verify_rooms()
    fixed = expedition(base)
    data, info = seats(native)
    report = dict(
        criterion=entry.REVISION,
        rankEligible=False,
        level=3,
        rooms=pins,
        generation={
            Path(m.__file__).name: sha(Path(m.__file__).read_bytes())
            for m in (entry, decision_policy, checks, field, field_report, roles)
        },
        script=sha(Path(__file__).read_bytes()),
        native=info["native"],
        options=info["options"],
        subjects=info["subjects"],
        paired=sha(data),
        expedition=fixed,
    )
    write(out / "chimney.csv", data)
    write(
        out / "chimney.json",
        (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(),
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["base", "native", "out"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(build(args.base.resolve(), args.native.resolve(), args.out.resolve())["expedition"])
