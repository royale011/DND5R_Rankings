"""A narrow source-bound option on the 10th-level base Barbarian only."""

import json
import argparse
import subprocess
from fractions import Fraction as F
from pathlib import Path
from . import party_edition, respite_roles as roles
from .field_profiles import require
from .live_pilot import ROOT, HERE, write, sha
from .validation import encode, digest, verify_bundle

BUILD = "7e1c422a654ab6aef392e9181e53663ebf5b85ad51a969bcf8ef32eb174ac9c9"
PICKS = [f"Barbarian:10:0:0:{i}:0" for i in range(2)]
DRIVER = HERE / "respite_rage.mjs"


def validate():
    source = json.loads(
        (ROOT / "5etools-src/data/class/class-barbarian.json").read_bytes()
    )
    refs = {}
    for i, lock in [
        (25, "c927943a19f6eccefd70c3eb4258b7a7f348ac536c3df1835000208cd220c690"),
        (31, "7759d25439fce6b328bb376fcc5fadb20ce6ab8eba4f07100a8db3322a7d6c1f"),
    ]:
        feature = source["classFeature"][i]
        require(digest(feature) == lock, "changed Barbarian feature")
        refs[feature["name"]] = lock
    table = source["class"][1]["classTableGroups"][0]
    require(
        digest(table)
        == "ace3040f963ce5bea7e08ced66898c37807b804953e4b8e523e5aa1f7e5c6cf4"
        and table["rows"][9][table["colLabels"].index("Rages")] == "4",
        "changed capacity",
    )
    return refs


def evaluate(native, build):
    packet = json.loads((build / "packet.json").read_bytes())
    ref = json.loads(roles.ACTORS.read_bytes())
    (level,) = [n for n in ref["levels"] if n["level"] == 10]
    rows = roles.field.read_level(native, level)
    options = {r["f"]: r for r in rows if r["key"] == "Barbarian"}
    require(
        set(options) == {0, 1} and set(packet["selections"]) == set(PICKS),
        "wrong options",
    )
    tag, blank, peer, _ = next(roles.field.arrangements(rows))
    require(tag == "mixed", "expected mixed team")
    others = tuple(map(roles.card, (*blank["helpers"], peer["actor"])))
    allocations = []
    for f, pick in enumerate(PICKS):
        option = options[f]
        sel = packet["selections"][pick]
        profile = sel["profile"]
        require(
            sel["familyWeight"] == option["weight"]
            and profile["stat"][0] == 5
            and profile["stat"][5] == -1
            and profile["pb"] == 4
            and {"Intimidation", "Athletics"} <= set(profile["trained"]),
            "unexpected build",
        )
        athletics, persuasion, intimidation = roles.card(option["actor"])
        require(
            (athletics.modifier, persuasion.modifier, intimidation.modifier)
            == (9, -1, 3)
            and intimidation.trained
            and athletics.trained
            and not athletics.advantage
            and not intimidation.advantage
            and athletics.floor == intimidation.floor == 1,
            "mismatched skills",
        )
        empowered = intimidation._replace(
            modifier=intimidation.modifier - profile["stat"][5] + profile["stat"][0],
            advantage=True,
        )
        base = (athletics, persuasion, intimidation)
        active = (athletics._replace(advantage=True), persuasion, empowered)
        group = []
        for bars, habit in roles.PLANS:
            for name, person in [
                ("reference", roles.card(blank["actor"])),
                ("save", base),
                ("rage", active),
            ]:
                values, plan = roles.allocate((person, *others), bars, habit)
                if name == "rage":
                    require(
                        plan[0] == 0 and plan[1] == 2 or 0 in plan[2:4],
                        "unrelated paid action",
                    )
                group.append(
                    dict(
                        bars=bars,
                        habit=habit,
                        mode=name,
                        plan=plan,
                        probabilities=[str(x) for x in values],
                    )
                )
        allocations.append(group)
    require(
        allocations[0] == allocations[1]
        and sum(F(str(r["weight"])) for r in options.values()) == 1,
        "different inputs need separate tables",
    )
    return allocations[0]


def run(native, work):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT),
        "use new external work",
    )
    refs = validate()
    folder = party_edition.build(work, PICKS)
    verify_bundle(folder, BUILD)
    require(folder.name == BUILD, "unverified actor revision")
    measures = evaluate(native, folder)
    proof = json.loads(
        subprocess.check_output(
            ["node", "--v8-pool-size=1", DRIVER, folder], cwd=ROOT, timeout=60
        )
    )
    verify_bundle(folder, BUILD)
    require(
        [r["pick"] for r in proof] == PICKS
        and all(
            r["refresh"]["after"] == 1
            and r["receipts"] == [[6 + 12 * i, 4 - i, 3 - i] for i in range(4)]
            for r in proof
        ),
        "payment cycle",
    )
    result = dict(
        rankEligible=False,
        edition=BUILD,
        sources=refs,
        program={
            k.name: sha(k.read_bytes())
            for k in [
                DRIVER,
                Path(__file__),
                Path(roles.__file__),
                HERE / "respite_assignment.py",
            ]
        },
        resourceChecks=proof,
        opportunities=measures,
    )
    write(work / "rage.json", encode(result))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("native", type=Path)
    p.add_argument("work", type=Path)
    a = p.parse_args()
    print(digest(run(a.native, a.work)))
