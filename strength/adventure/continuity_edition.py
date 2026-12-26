"""Preserve sealed historical fixtures. Isolate each new roster and environment."""

import json
from pathlib import Path

from strength.storage import ROOT

from . import grid_outlook, outlook_ridge_edition, party_edition, reseal_edition
from .aid_edition import seal
from .chain_catalog import require
from .cove_eye_edition import install
from .grid_policy import MODES
from .validation import encode, verify_bundle

HERE = Path(__file__).parent
ASSETS = ROOT / "strength/adventure"
RIDGE = "adventure/outlook_ridge.mjs"
OUTLOOK = "adventure/outlook.mjs"
MAP = "adventure/outlook_geometry.mjs"
LATER = "adventure/reseal.mjs"
SEATS = ("Fighter", "Rogue", "Cleric", "Wizard")


def opened(path):
    return {k: (path / k).read_bytes() for k in verify_bundle(path, path.name)}


def inputs(folder):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external runtime")
    return {
        "ridge": outlook_ridge_edition.build(folder / "ridge"),
        "reseal": reseal_edition.build(folder / "reseal"),
        "same": party_edition.build(folder / "same", [f"{n}:18:0:0:0:0" for n in SEATS]),
    }


def merge(target, source):
    packet = json.loads(target["packet.json"])
    own = {r["sourceId"]: r for r in packet["sources"]}
    for row in source:
        ref = row["ref"]
        old = own.setdefault(ref["sourceId"], ref)
        require(all(old.get(k) == v for k, v in ref.items()), "incompatible source " + ref["sourceId"])
    packet["sources"] = list(own.values())
    target["packet.json"] = encode(packet)


def earlier(folder, versions, mode, cohort):
    require(mode in MODES and cohort in ("history", "same", "control"), "unreviewed entry")
    parent = grid_outlook.build(folder, versions["ridge"], mode)
    files = opened(parent)
    matched = cohort == "same"
    if matched:
        roster = opened(versions["same"])
        for key in (
            OUTLOOK,
            MAP,
            RIDGE,
            "adventure/grid_geometry.mjs",
            "adventure/outlook_policy.mjs",
            "adventure/outlook_ridge_policy.mjs",
            "adventure/objectives.mjs",
            "adventure/card_contracts.mjs",
            "adventure/outlook-rules.json",
            "adventure/outlook-ridge-rules.json",
        ):
            roster[key] = files[key]
        files = roster
        for k in ("outlook", "outlook-ridge"):
            merge(files, json.loads(files[f"adventure/{k}-rules.json"])["rules"].values())
        later = opened(versions["reseal"])
        more = json.loads(later["adventure/reseal-rules.json"])
        merge(files, [more[key] for key in ("goggles", "magic-weapon", "rapier")])
        files["adventure/carry-items.json"] = encode(
            {k: more[k]["ref"]["sourceId"] for k in ("goggles", "magic-weapon")}
        )
        install(files, MAP, [("Bard:[-2,1],Sorcerer:[-3,0]", "Cleric:[-2,1],Fighter:[-3,0]")])
        install(
            files,
            OUTLOOK,
            [
                (
                    "  // litTorch",
                    """  const kit=JSON.parse(readFileSync(new URL('./carry-items.json',import.meta.url)));
  for(const id of ids)items.push({id:'goggles:'+id,holder:id,kind:'plain',uid:'Goggles of Night|XDMG',worn:true,sourceRef:kit.goggles});
  for(const id of ['Fighter','Rogue'])items.push({id:'rapier:'+id,holder:id,kind:'plain',held:false,
    uid:'+3 Rapier|XDMG',sourceRef:kit['magic-weapon']});
  // litTorch""",
                )
            ],
        )
    if cohort != "history":
        original = files[OUTLOOK].decode()
        start = original.index("  // Conditional balances")
        stop = original.index("  const snapshot=", start)
        install(
            files,
            OUTLOOK,
            [
                (
                    original[start:stop],
                    "  // Conditional departure after a completed rest. No legacy debits.\n",
                ),
                (
                    "(id!=='Wizard'||a.used.has('recovery'))",
                    "(id!=='Wizard'||a.used.has('recovery')||a.slots.every((n,i)=>a.p.slots[i]===n))",
                ),
            ],
        )
        text = files[MAP].decode()
        line = next(s for s in text.splitlines() if "missing first-level" in s)
        install(
            files,
            MAP,
            [
                (
                    line,
                    "  actors:'Independent field party. Current opening balances, no assumed previous spells.',",
                )
            ],
        )
    install(
        files,
        OUTLOOK,
        [
            ("  const fuelChecks=", (HERE / "continuity_magic.js.inc").read_text() + "  const fuelChecks="),
            (
                "need(['step','cross','land','ask'",
                "need(['seek-direction','conceal','cast-veil','actual-armor','step','cross','land','ask'",
            ),
        ],
    )
    files.pop(RIDGE)
    files.pop("adventure/outlook_ridge_policy.mjs")
    params = {"cohort": cohort, "grid": mode, "parents": {k: p.name for k, p in versions.items()}}
    for f in ("continuity_field.mjs", "continuity_driver.mjs"):
        files["adventure/" + f] = (HERE / f).read_bytes()
    files["adventure/outpost_gate.mjs"] = (ASSETS / "outpost_gate.mjs").read_bytes()
    files["adventure/continuity.json"] = encode(params)
    return seal(folder, files)
