"""Tie and AC controls. Keep natural enemy distance, action order and actual costs."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as archive
from . import frontier_crown_report as crown
from . import grid_policy as grid
from . import rescue_audit as audit
from . import rescue_focus as plan
from . import rescue_report as base
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = base.PUBLIC / "rescue-focus-20261215"
SEATS = {"Wizard": (-1, 2), "Cleric": (0, 1), "Warlock": (0, 2), "Rogue": (-1, 1)}
FOE = {"lich-west": (-4, 11), "lich-east": (4, 11)}


def raw(work):
    root = work / "trials"
    seal = json.loads((root / "complete.json").read_bytes())
    label = plan.label(False)
    require(
        encode(label) == (root / "plan.json").read_bytes()
        and seal["label"] == digest(label)
        and all((root / n).read_bytes() == b for n, b in plan.scripts().items()),
        "altered input",
    )
    programs = json.loads((root / "actors.json").read_bytes())
    for *_, v in programs:
        verify_bundle(work / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(plan.inputs(), seal["records"], strict=True):
        row = plan.trial.build.earlier.draws.old.load(root / (digest(q) + ".json.gz"))
        require(digest(row) == pin, "substituted target run")
        rows.append(row)
    return programs, old.condense("4A", rows), rows


def inspect(mode, k, r):
    crown.inspect(mode, k, r)
    if k == ("coverage",):
        return
    q = r["request"]
    audit.follow.cost(q, r)
    x = r["armor"]
    mage = q["request"]["armor"]
    opening = r["begin"]["team"]
    require(
        x["at"] == r["camp"]["entry"]
        and x["entry"] == x["at"] + 6
        and x["entry"] <= r["now"] <= x["entry"] + 144
        and "Mage Armor" in r["begin"]["prepared"][0]
        and x["before"] == 13
        and x["ac"] == 13 + 3 * int(mage)
        and bool(x["proof"]) == mage
        and x["first"] == 4
        and x["remaining"] == opening[0][7][0] == 4 - int(mage),
        "unauthorized defense",
    )
    # Verify the prior long rest and ward ending at armor.at. The extra
    # personal cast has its own completion and its own later entry clock.
    start = opening[0]
    at_camp = [[*start[:7], [x["first"], *start[7][1:]]], *opening[1:]]
    audit.camp(q, {**r, "now": x["at"], "begin": {**r["begin"], "team": at_camp}})
    audit.check_policy(q, {**r, "camp": {**r["camp"], "entry": x["entry"]}})
    target = None
    for e in r["events"]:
        if e["kind"] == "nearest":
            choices = e["observed"]
            pos = FOE[e["id"]]
            require(
                e["owner"] == e["id"] and len({a for a, _ in choices}) == len(choices),
                "unidentified attacker",
            )
            for actor, n in choices:
                point = SEATS[actor]
                grid.consistent(
                    n
                    == crown.audit.span(
                        mode, [5 * (point[0] - pos[0]), 5 * (point[1] - pos[1]), 0]
                    ),
                    "inconsistent nearest target",
                )
            direction = -1 if q["request"]["reverse"] else 1
            expected = min(
                choices,
                key=lambda z: (z[1], direction * crown.PARTY.index(z[0])),
                default=[None],
            )[0]
            require(expected == e["chosen"], "changed more than ties")
            target = expected
        if e["kind"] == "attack" and e["action"] == "Eldritch Burst":
            require(e["target"] == (target or crown.DRAGON), "different target")
            if target == audit.W:
                require(
                    e["ac"] == x["ac"]
                    and e["hit"]
                    == (
                        e["face"] == 20 or e["face"] != 1 and e["face"] + 12 >= x["ac"]
                    ),
                    "ignored armor",
                )
            target = None


def render(versions, hist, rows):
    programs = {tuple(k): v for *k, v in versions}
    require(len(programs) == len(versions) == 4, "different actors")
    groups = {m: {} for m in grid.MODES}
    for q, row in zip(plan.inputs(), rows, strict=True):
        plan.trial.build.earlier.crown.validate(q, row, programs[plan.trial.address(q)])
        r = row["observation"]
        archive.verify_words(q, "separate", r["words"])
        k = (
            q["seed"],
            q["control"],
            q["policy"],
            q["request"]["reverse"],
            q["request"]["armor"],
        )
        require(k not in groups[q["mode"]], "duplicate sample")
        groups[q["mode"]][k] = {**r, "request": q}
    status = grid.choose(
        {m: {**v, ("coverage",): (hist[m], v)} for m, v in groups.items()}, inspect
    )
    cases = []
    counts = defaultdict(Counter)
    summary = []
    for x in rows:
        q = x["input"]
        r = x["observation"]
        m = q["mode"]
        if m in status["quarantined"]:
            continue
        seat = "Ref" if q["control"] else "Cleric"
        code, v = base.economics(q, r)
        selected = [e for e in r["events"] if e["kind"] == "nearest"]
        first = next((e["chosen"] for e in selected if e["chosen"]), None)
        v.update(
            n=1,
            armorSlot=int(q["request"]["armor"]),
            wizardFirst=int(first == audit.W),
            ties=sum(
                e["chosen"] is not None
                and sum(d == min(u for _, u in e["observed"]) for _, d in e["observed"])
                > 1
                for e in selected
            ),
        )
        tag = (
            seat,
            q["policy"],
            "reverse" if q["request"]["reverse"] else "usual",
            r["armor"]["ac"],
        )
        if not cases:
            cols = ["grid", "block", "seat", "preparation", "tieOrder", "AC"]
            cases.append([*cols, "seed", "crew", "firstTarget", *v])
            summary.append([*cols, *v])
        cases.append([m, q["block"], *tag, q["seed"], code, first, *v.values()])
        for b in (q["block"], "combined"):
            counts[m, b, *tag].update(v)
    for tag, total in sorted(counts.items()):
        require(
            total["n"] == (64 if tag[1] == "combined" else 32), "incomplete starters"
        )
        summary.append([*tag, *[total[k] for k in summary[0][6:]]])
    data = {
        **archive.pack("4A", versions, hist, rows),
        "cases.csv": table(cases),
        "groups.csv": table(summary),
        "plan.json": encode(plan.label(False)),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "grid": status,
        "files": {n: sha(b) for n, b in data.items()},
        "check": sha((HERE / "rescue_focus_report.py").read_bytes()),
        "policy": sha((HERE / "rescue_audit.py").read_bytes()),
    }
    data["summary.json"] = encode(result)
    return data


def verify(folder=PUBLIC):
    files = render(*archive.restore(folder, "4A"))
    require(
        set(files) == {f.name for f in folder.iterdir()}
        and all((folder / k).read_bytes() == v for k, v in files.items()),
        "inconsistent targeting report",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT), "new output"
        )
        files = render(*raw(work))
        for k, v in files.items():
            write(out / k, v)
        result = json.loads(files["summary.json"])
    else:
        result = verify(a.verify)
    print(result["runs"], result["grid"])
