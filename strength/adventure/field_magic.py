"""Source-bound Tome preparations. Only the stated uncontested checks can benefit."""

import argparse
import json
import subprocess
from pathlib import Path

from . import field_challenges, field_edition, field_pacts, party_battle_edition
from .field_experiments import check_sources
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write

TASKS = {
    3: ("Nature", 12),
    5: ("Survival", 12),
    7: ("Investigation", 15),
    9: ("Perception", 15),
    10: ("Athletics", 12),
    11: ("Athletics", 14),
    12: ("Persuasion", 13),
    17: ("Arcana", 20),
}


def execute(work, history, level):
    picks = [f"{key}:{level}:0:0:0:0" for key in ("Wizard", "Cleric", "Warlock", "Rogue")]
    path = work / f"{history['strategy']}-{level}"
    path.mkdir()
    choice = {k: v[:level] for k, v in history["choice"].items()}
    current = history["history"][level - 1]
    require(
        history["tomeIntent"] and field_pacts.validate_history(choice)[-1] == current,
        "no witnessed Tome branch",
    )
    invocations = [x["invocation"].split("|")[0] for x in current["known"]]
    skill, dc = TASKS[level]
    task = dict(
        level=level,
        picks=picks,
        journal=choice,
        invocations=invocations,
        skill=skill,
        dc=dc,
        book=history["tomeIntent"],
    )
    write(path / "task.json", encode(task))
    bundle = party_battle_edition.build(
        path, picks, cantrip_choices={picks[2]: current["cantrips"]}, invocation_choices={picks[2]: choice}
    )
    field_edition.verify(bundle)
    proc = subprocess.run(
        ["node", HERE / "field_book.mjs", bundle, path / "task.json"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        timeout=120,
    )
    field_edition.verify(bundle)
    receipt = json.loads(proc.stdout)
    check = receipt["check"]
    roll = receipt["rolled"]
    require(
        len(roll["rolls"]) == 1 + int(check["advantage"] != (level == 12))
        and all(1 <= r <= 20 for r in roll["rolls"])
        and 1 <= roll["guidance"] <= 4
        and max((min if level == 12 else max)(roll["rolls"]), check["floor"]) + check["mod"]
        == roll["natural"]
        and (roll["natural"] + roll["guidance"] >= dc) == roll["success"],
        "unbound roll or skill",
    )
    require(
        check["skill"] == skill
        and check["dc"] == dc
        and receipt["afterTransfer"] is False
        and receipt["at"] < receipt["checkedAt"] < receipt["until"],
        "unwitnessed boost",
    )
    s = field_challenges.Check(check["mod"], check["floor"], check["advantage"])
    return dict(
        level=level,
        branch=history["strategy"],
        bundle=bundle.name,
        declarations=task,
        receipt=receipt,
        noBonus=str(field_challenges.probability(s, dc, attitude="hostile" if level == 12 else "plain")),
        withGuidance=str(
            field_challenges.probability(s, dc, 4, attitude="hostile" if level == 12 else "plain")
        ),
    )


def run(path, levels):
    require(not path.is_relative_to(ROOT) and not path.exists(), "new external work directory required")
    path.mkdir(parents=True)
    rules = check_sources()
    histories = field_pacts.build_histories()
    cases = []
    for level in levels:
        for option in histories["builds"]:
            if option["tomeIntent"]:
                cases.append(execute(path, option, level))
                print(level, option["strategy"], cases[-1]["withGuidance"], flush=True)
    write(
        path / "book.json",
        encode(
            dict(
                histories=histories,
                cases=cases,
                rankingEligible=False,
                rules=rules,
                programs={
                    n: sha((HERE / n).read_bytes())
                    for n in ("field_magic.py", "field_book.mjs", "field_pacts.py", "field_challenges.py")
                },
            )
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--levels", type=int, nargs="+", default=list(TASKS), choices=list(TASKS))
    a = parser.parse_args()
    run(a.work.resolve(), a.levels)
