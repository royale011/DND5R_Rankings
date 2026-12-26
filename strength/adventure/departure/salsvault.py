"""New module holdout for a preparation decision. S1 reading only, no scoring."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from strength.adventure import career_replay as trial
from strength.adventure import field_edition, party_edition
from strength.adventure.field_profiles import require
from strength.adventure.module_loot_review import at
from strength.storage import ROOT

from .routine_preparation import (
    ATTACK,
    LANGUAGE,
    Assignment,
    WizardOpening,
    prepare_wizard,
)

HERE = Path(__file__).parent
PICK = "Wizard:2:0:0:1:0"
BOOK = [
    ["Comprehend Languages", "Detect Magic", "Find Familiar", "Mage Armor", "Magic Missile", "Shield"],
    ["Burning Hands", "Silvery Barbs"],
]


def evidence():
    data = json.loads((HERE / "salsvault_pins.json").read_bytes())
    sources = {}
    for name, v in data.items():
        if v["path"] not in sources:
            raw = (ROOT / "5etools-src/data" / v["path"]).read_bytes()
            sources[v["path"]] = (json.loads(raw), sha256(raw).hexdigest())
        doc, v["document"] = sources[v["path"]]
        require(trial.sha(at(doc, v["ptr"])) == v["sha"], "source drift: " + name)
    return data


def assignments():
    by_sheet = frozenset(n for row in BOOK for n in row)
    p = WizardOpening(
        by_sheet,
        frozenset(["Burning Hands", LANGUAGE, "Mage Armor", "Shield", "Silvery Barbs"]),
        frozenset(),
        5,
    )
    base = {}
    for duty, assignment in [
        ("regular", Assignment()),
        ("translation", Assignment(True)),
        ("shared", Assignment(True, True)),
    ]:
        change = prepare_wizard(p, assignment, unavailable=frozenset({"Find Familiar"}))
        base[duty] = list(change.ordinary)
    require(
        base["shared"] == base["regular"]
        and set(base["regular"]) ^ set(base["translation"]) == {LANGUAGE, ATTACK},
        "unstable duty",
    )
    return base


def cases():
    result = []
    for duty, prepared in assignments().items():

        def add(label, **changes):
            c = dict(
                name=duty + "/" + label,
                duty=duty,
                pick=PICK,
                expected=prepared,
                ahead=False,
                material=True,
                book=True,
                requested=True,
                reader=duty == "shared",
                studySeconds=180,
                quiet=True,
                retreat=True,
                sentries=True,
                visible=True,
                touch=True,
                budget=None,
                feet=25,
            )
            c.update(changes)
            result.append(c)

        add("read")
        add("pass", requested=False)
        add("no-return", retreat=False)
        add("immediate", quiet=False)
        add("empty-chamber", quiet=False, sentries=False)
        add("no-book", book=False)
        add("lost-contact", reader=False)
        add("cannot-pay", book=False, material=False)
        add("no-touch", touch=False)
        add("dark", visible=False)
        add("precast", ahead=True)
        for t in (77, 78, 120, 179, 180, 677, 678):
            add("budget-" + str(t), budget=t)
        for t in (120, 300):
            add("study-" + str(t), studySeconds=t)
    return result


def episode(parent, group):
    field_edition.verify(parent)
    packed = trial.encode(dict(rules=evidence(), cases=group))
    data = subprocess.run(
        ["node", "--v8-pool-size=1", str(HERE / "salsvault.mjs"), str(parent)],
        input=packed,
        timeout=150,
        capture_output=True,
    )
    require(not data.returncode, data.stderr.decode(errors="replace")[-1000:])
    observations = json.loads(data.stdout)
    require([r["name"] for r in observations] == [r["name"] for r in group], "missing case")
    return observations


def summon(parent, prepared):
    payload = trial.encode(dict(pick=PICK, rules=evidence(), expected=prepared))
    res = subprocess.run(
        ["node", "--v8-pool-size=1", str(HERE / "familiar_departure.mjs"), str(parent)],
        input=payload,
        timeout=150,
        capture_output=True,
    )
    require(not res.returncode, res.stderr.decode(errors="replace")[-1100:])
    return json.loads(res.stdout)


def run(work):
    require(not work.resolve().is_relative_to(ROOT), "external scratch")
    work.mkdir()
    roles = assignments()
    parents = {}
    outputs = []
    source = {}
    familiars = []
    roles["pet"] = sorted(set(roles["regular"]) - {"Burning Hands"} | {"Find Familiar"})
    for name in ("regular", "translation", "pet"):
        picks = [PICK, "Rogue:2:0:0:0:0", "Fighter:2:0:0:0:0"]
        growth = [[n + ("|SCC" if n == "Silvery Barbs" else "|XPHB") for n in row] for row in BOOK]
        parent = party_edition.build(
            work, picks, growth_choices={PICK: dict(growth=growth, prepared=roles[name])}
        )
        data = json.loads((parent / "packet.json").read_bytes())["selections"][PICK]["sourcePacket"]
        require(data["ordinaryPrepared"] == roles[name], "different preparation")
        p = data["profile"]
        source[name] = dict(
            journal=data["journal"],
            id=data["parent"],
            profile={k: v for k, v in p.items() if k not in ("known", "ritual", "longBook", "releasable")},
        )
        parents[name] = parent.name
        if name in ("regular", "pet"):
            rows = summon(parent, roles[name])
            require(summon(parent, roles[name]) == rows, "unrepeatable cost")
            familiars.extend(rows)
        if name == "pet":
            continue
        branches = [r for r in cases() if r["expected"] == roles[name]]
        result = episode(parent, branches)
        require(episode(parent, branches[::-1]) == result[::-1], "order dependent or different replay")
        outputs.extend(result)
    require(
        source["regular"] == source["translation"] == source["pet"],
        "different parent, acquisitions or profile",
    )
    return dict(
        rankEligible=False,
        parents=parents,
        choices=roles,
        sourceHash=trial.sha(source["regular"]),
        rules=evidence(),
        cases=cases(),
        results=outputs,
        familiars=familiars,
    )


if __name__ == "__main__":
    work = Path(sys.argv[1]).resolve()
    data = run(work)
    (work / "salsvault.json").write_bytes(trial.encode(data))
    for x in data["results"]:
        print(x["name"], x["method"], x["elapsed"], x["slots"], x["readBy"], bool(x["alert"]))
