"""Moonlight Step is a class feature with its own charges and Bonus Action."""

import json

from . import wing_staff as staff
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE

SOURCE = HERE / "placement_grant.json"


def verify_grant():
    record = json.loads(SOURCE.read_bytes())
    refs, _ = staff.refs(staff.MOON)
    (feature,) = [f for f in refs["features"] if f["ref"]["name"] == "Moonlight Step"]
    require(
        record["identity"] == staff.MOON
        and feature["level"] == 10
        and record["ref"] == feature["ref"]
        and feature["ref"]["pointer"] == "/subclassFeature/63",
        "ineligible subclass",
    )
    staff.party.read_ref(record["ref"])
    return record


def current(native):
    item = json.loads((native / "packet.json").read_bytes())["selections"][
        staff.MOON + staff.SUFFIX
    ]
    grant = verify_grant()
    require(
        item["sourceId"] == grant["selection"]
        and grant["ref"] in [x["ref"] for x in item["subclass"]["features"]],
        "different caster",
    )


def apply(files):
    install(
        files,
        "courier_room.mjs",
        [
            (
                "import {locate,inspect,approach as pickPlan}",
                "import {locate,inspect,witness,approach as pickPlan}",
            ),
            (
                "  const sampleAction = h.action(",
                (HERE / "placement_moon.js.inc").read_text()
                + "\n  const sampleAction = h.action(",
            ),
            (
                "    if (depth === 6 && high()",
                """    const jump=find(v,leap.id);
    if(jump)return jump;
    if (depth === 6 && high()""",
            ),
            (
                "chooseAtOpening,adapters: [outside,",
                "chooseAtOpening,adapters: [leap,outside,",
            ),
        ],
    )
    return files
