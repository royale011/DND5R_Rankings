"""Level five exercise. A recorded pre-briefing choice is separate from a rest replacement."""

import json
import subprocess
import sys
from pathlib import Path

from strength.adventure import career_replay as trial
from strength.adventure import field_edition, item_rules, party_edition
from strength.adventure.field_profiles import require
from strength.adventure.module_loot_review import at
from strength.storage import ROOT

from .routine_preparation import FAMILIAR, Assignment, WizardOpening, after_purchase
from .salsvault import BOOK, evidence

HERE = Path(__file__).parent


def plan():
    journal = BOOK + [
        ["Enhance Ability", "Misty Step"],
        ["Invisibility", "Knock"],
        ["Clairvoyance", "Hypnotic Pattern"],
    ]
    opening = WizardOpening(
        frozenset(n for line in journal for n in line),
        frozenset(
            [
                "Clairvoyance",
                "Comprehend Languages",
                "Enhance Ability",
                "Hypnotic Pattern",
                "Invisibility",
                "Mage Armor",
                "Misty Step",
                "Shield",
                "Silvery Barbs",
            ]
        ),
        frozenset(),
        9,
    )
    opts = after_purchase(
        opening, Assignment(), before=frozenset([FAMILIAR, "Clairvoyance"]), after=frozenset([FAMILIAR])
    )
    (drop,) = set(opts.keep.ordinary) - set(opts.reconsider.ordinary)
    require(
        set(opts.reconsider.ordinary) - set(opts.keep.ordinary) == {"Clairvoyance"}, "different study case"
    )
    return journal, opts, drop


def build(work):
    require(not work.is_relative_to(ROOT), "outside checkout only")
    journal, opts, drop = plan()
    pin = evidence()
    doc = json.loads((ROOT / "5etools-src/data/spells/spells-xphb.json").read_bytes())
    spell = at(doc, pin["Clairvoyance"]["ptr"])
    m = spell["components"]["m"]
    require(
        m["cost"] == 10000
        and spell["range"]["distance"] == {"type": "miles", "amount": 1}
        and spell["time"] == [{"number": 10, "unit": "minute"}],
        "wrong survey print",
    )
    # This is expressly a fresh level-five PC following the optional PHB
    # allowance, not wealth for an ongoing module or a free magic award.
    sources = item_rules.build_catalog(ROOT)["starting_characters"]
    (start,) = [x for x in sources if x["levels"][0] == 5]
    cash = start["base_gp"] + start["die_multiplier_gp"]
    require(cash == 525, "starting guide changed")
    p = "Wizard:5:0:0:2:0"
    growth = [[n + ("|SCC" if n == "Silvery Barbs" else "|XPHB") for n in row] for row in journal]
    work.mkdir()
    base = party_edition.build(
        work,
        [p, "Rogue:5:0:0:0:0"],
        growth_choices={p: dict(growth=growth, prepared=list(opts.keep.ordinary))},
    )
    field_edition.verify(base)
    x = subprocess.run(
        ["node", "--v8-pool-size=1", str(HERE / "glass_eye.mjs"), str(base)],
        input=trial.encode(dict(pick=p, drop=drop, material=m, expected=opts.keep.ordinary, rules=pin)),
        capture_output=True,
        timeout=90,
    )
    require(not x.returncode, x.stderr.decode(errors="replace")[-1500:])
    rows = json.loads(x.stdout)
    for r in rows:
        r.update(cashCp=cash * 100, unspentCp=cash * 100 - r["condition"]["eye"])
    return dict(
        rankEligible=False,
        subject=p,
        parent=base.name,
        known=opts.keep.ordinary,
        alternative=opts.reconsider.ordinary,
        drop=drop,
        rows=rows,
    )


if __name__ == "__main__":
    work = Path(sys.argv[1]).resolve()
    result = build(work)
    (work / "survey.json").write_bytes(trial.encode(result))
    for r in result["rows"]:
        print(r["condition"]["key"], r["take"], r["observed"], r["actions"], r["slots"])
