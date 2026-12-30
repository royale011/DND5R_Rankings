"""One explicit pre-briefing build. Do not infer a prevalence from this branch."""

import json
from copy import deepcopy

from . import icecrown_edition
from . import party_battle_edition as party
from . import plague_choices as prior
from .field_profiles import require


def journal():
    lv = prior.invocation_journal()
    for n in (17, 18, 19):
        lv["levels"].append(
            {
                "level": n,
                "gained": [{"invocation": "Gaze of Two Minds|XPHB"}] if n == 18 else [],
                "replaced": [],
            }
        )
        lv["cantripHistory"].append({"level": n, "gained": [], "replaced": []})
    return lv


def build(root):
    root.mkdir(exist_ok=True, parents=True)
    picks = icecrown_edition.PICKS
    p = party.build(
        root,
        picks,
        cantrip_choices={picks[2]: deepcopy(prior.CANTRIPS[prior.PICKS[2]])},
        invocation_choices={picks[2]: journal()},
    )
    packet = json.loads((p / "packet.json").read_bytes())
    selection = packet["selections"][picks[2]]
    require("tome" in selection, "unproved invocation")
    return p
