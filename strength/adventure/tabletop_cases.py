"""Matched panels. Condition membership is fixed independently of the score."""

import json
from copy import deepcopy

from . import signal_ledger as ledger
from . import signal_trials as trials
from . import wing_trials
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest

PUBLIC = ledger.PUBLIC.with_name("tabletop-20261216")
STYLES = ("standard", "private", "open", "extended", "careful", "bold")
MOON = trials.crew.staff.MOON
STARTS = (316412001, 326412001, 356412001, 366412001)


def cases(mode):
    if mode == "bard":
        return [("fixed", "Ref", "owl")]
    return [
        ("fixed", who, plan) for who in ("Druid", MOON) for plan in ("survey", "quiet")
    ] + [("mixed", who, plan) for who in ("Druid", MOON) for plan in ("plain", "aura")]


def seeds():
    return [n for s in STARTS for n in range(s, s + 32)]


def parent():
    path = ledger.PUBLIC / "limit.json"
    data = path.read_bytes()
    require(
        sha(data)
        == json.loads((ledger.PUBLIC / "summary.json").read_bytes())["files"][
            path.name
        ],
        "wrong parent",
    )
    return json.loads(data)


def template(mode, q, team, role, plan, seed, style):
    version = trials.request(q, role, plan, team, "usual", seed, "code")
    cfg = version["world"]["situation"]
    cfg["west"]["frame"] = True
    if mode == "bard":
        cfg.update(
            response="look",
            probe="owl",
            wing=deepcopy(wing_trials.DEFAULT),
            alarm={"shield": False},
        )
    cfg["signal"].update(
        style=style,
        cloak=True,
        volume=50 if style == "loud" else 10,
        responder="cleric" if role == "Ref" or team == "mixed" else "warlock",
    )
    return version


def schedule(mode, keys=None):
    for (m, _, native, group), h in zip(
        trials.crew.schedule(), parent()["plan"][1], strict=True
    ):
        require([m, native] == [h[0], h[2]], "foreign grid")
        rows = []
        for seed in seeds():
            for team, role, plan in cases(mode):
                styles = (
                    ["standard"]
                    if keys is None
                    else keys.get((m, team, role, plan, seed), ())
                )
                for style in styles:
                    q = template(mode, group[0][-1], team, role, plan, seed, style)
                    rows.append((role, plan, style, team, "gate", q))
        yield m, h[-2], native, rows


def identity(m, j):
    return (m, j[3], *j[:2], j[-1]["world"]["seed"])


def fingerprint(mode):
    files = [
        "tabletop_choice.mjs",
        "tabletop_sound.mjs",
        "tabletop_cases.py",
        "tabletop_edition.py",
        "tabletop_run.py",
    ]
    if mode == "bard":
        files.extend(["tabletop_bard.py", "wing_trip.mjs"])
    return {
        "mode": mode,
        "starts": STARTS,
        "protocol": digest(ledger.limit.protocol()),
        "files": {n: sha((HERE / n).read_bytes()) for n in files},
    }
