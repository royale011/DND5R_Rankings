"""Audit selection on the approach, upstream of fighting or taking the two gems.
Compare hearing or a credible glimpse with an explicit discovery. A passive
score is never an extra independent roll at every square along the path.
"""

import argparse
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from . import cove_routes as routes
from . import grid_policy as grid
from . import harbor_matching as rolls
from . import shuttle_repeat as confirmation
from . import shuttle_report as ledger
from . import shuttle_trials as departure
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = routes.PUBLIC.parent / "cove-detection-20261215"
MOD = 7
GUARDS = {"B1": [367], "B2": [178, 343, 345], "B4": [229], "B6": [343, 283, 40]}


def sources():
    pins = {}
    for k in ("src", "cn"):
        root = ROOT / ("5etools-" + k) / "data"
        entries = json.loads((root / "adventure/adventure-drde-bts.json").read_bytes())[
            "adventureData"
        ][0]["data"][1]["entries"][7]["entries"]
        pp = json.loads((root / "book/book-xphb.json").read_bytes())["bookData"][0][
            "data"
        ][10]["entries"][1]["entries"][109]
        check = json.loads((root / "book/book-xdmg.json").read_bytes())["bookData"][0][
            "data"
        ][1]["entries"][8]["entries"][5]["entries"][2]
        hide = json.loads((root / "actions.json").read_bytes())["action"][23]
        require(
            hide["source"] == "XPHB" and check["id"] == "09d",
            "changed perception rules",
        )
        monsters = json.loads((root / "bestiary/bestiary-xmm.json").read_bytes())[
            "monster"
        ]
        pins[k] = {
            "action": digest(hide),
            "passive": digest(pp),
            "notice": digest(check),
            "sentries": {
                str(j): digest(monsters[j]) for ids in GUARDS.values() for j in ids
            },
            "rooms": [digest(entries[6]["entries"][i]) for i in (1, 2, 4, 6)],
            "lighting": digest(entries[5]),
        }
        if k == "src":
            require(
                monsters[40]["skill"]["perception"] == "+6"
                and monsters[345]["skill"]["perception"] == "+5",
                "different watchers",
            )
            highest = {
                area: max(monsters[i]["passive"] for i in ids)
                for area, ids in GUARDS.items()
            }
            require(
                highest == {"B1": 13, "B2": 15, "B4": 12, "B6": 16},
                "changed passive scores",
            )
    return pins, highest


def chance(dc, passive=(), *, observed=False, search=None):
    """Remain unnoticed under a declared condition, given a successful Hide.
    One motivated Search, if specified, follows unprompted observation.
    """
    require(dc >= 15, "no successful Hide")
    if observed or any(score >= dc for score in passive):
        return F(0)
    if search is None:
        return F(1)
    return F(sum(v + search < dc for v in range(1, 21)), 20)


def approaches(highest):
    sea = highest["B1"], highest["B2"]
    allrooms = (*sea, highest["B6"])
    return {
        "without-channel": {},
        "outer": {"passive": sea},
        "outer-vault": {"passive": allrooms},
        "distracted-vault": {"passive": (*sea, highest["B6"] - 5)},
        "assassin-search": {"passive": allrooms, "search": 6},
        "plainly-seen": {"observed": True},
    }


def scan(seeds):
    tally = Counter(rolls.face(n, "cove", "Stealth", 1) for n in seeds)
    require(
        len(set(seeds)) == len(seeds) == 1024 and set(tally) == set(range(10, 21)),
        "changed conditional cohort",
    )
    return tally


def distribution(tries):
    """Stop at the first DC 15 success. Repetition here requires safe time
    and a known failure, never the value of a successful check."""
    require(type(tries) is int and tries > 0, "no turn")
    return {
        v: F(1, 20) * sum(F(7, 20) ** n for n in range(tries)) for v in range(8, 21)
    }


def render():
    pins, maximum = sources()
    trials = approaches(maximum)
    rows = []
    exact = []
    for (m, _, _, a), (other, _, _, b) in zip(
        departure.groups(), confirmation.groups(), strict=True
    ):
        require(m == other and m in grid.MODES, "wrong control")
        selected = scan([v["world"]["seed"] for v in a + b])
        for die in range(1, 21):
            rows.append(
                dict(
                    grid=m,
                    die=die,
                    total=die + MOD,
                    hidden=die >= 8,
                    selected=selected[die],
                    **{
                        k: chance(die + MOD, **args) if die >= 8 else None
                        for k, args in trials.items()
                    }
                )
            )
        for group, weights in {
            "conditional-archive": {k: F(n, 1024) for k, n in selected.items()},
            "single": distribution(1),
            "second-if-failed": distribution(2),
            "given-success": {k: F(1, 13) for k in range(8, 21)},
        }.items():
            for label, args in trials.items():
                hidden = sum(weights.values())
                clear = sum(
                    weight * chance(die + MOD, **args)
                    for die, weight in weights.items()
                )
                exact.append(
                    {
                        "grid": m,
                        "group": group,
                        "condition": label,
                        "noHide": 1 - hidden,
                        "detected": hidden - clear,
                        "stillHidden": clear,
                    }
                )
    out = {"faces.csv": csv(rows), "conditions.csv": csv(exact)}
    out["summary.json"] = encode(
        {
            "rankEligible": False,
            "scope": "conditional-first-discovery-only",
            "passive": maximum,
            "sources": pins,
            "parent": sha((ledger.PUBLIC / "summary.json").read_bytes()),
            "approach": sha((routes.PUBLIC / "summary.json").read_bytes()),
            "programs": {
                f: sha((HERE / f).read_bytes())
                for f in (
                    "harbor_roles.mjs",
                    "harbor_matching.py",
                    "cove_detection.py",
                    "cove_bearing.mjs",
                )
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    out = render()
    require(
        set(out) == {v.name for v in path.iterdir()}
        and all((path / n).read_bytes() == v for n, v in out.items()),
        "changed comparison",
    )
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path)
    a = p.parse_args()
    if a.generate:
        path = a.generate
        require(
            not path.exists() and not path.resolve().is_relative_to(ROOT),
            "external destination required",
        )
        for key, b in render().items():
            write(path / key, b)
    else:
        print(verify()["scope"])
