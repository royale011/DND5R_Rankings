"""Sources, registered pairings and executable identities for the 3A/1C/2E study."""

from pathlib import Path

from . import (
    gallery_conditions,
    gallery_driver,
    gallery_lanes,
    gallery_trials,
    gallery_wall,
    handoff_aid,
    handoff_arm,
    handoff_backup,
    handoff_cask,
    handoff_door,
    handoff_follow,
    handoff_gates,
    handoff_guard,
    handoff_recover,
    handoff_vault,
    road_drivers,
)
from .chain_catalog import read, require
from .live_pilot import sha
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
ARM = ("post", "chase", "hold")
AID = (*ARM, "unassisted")


def sources():
    books = {}
    for f, paths in (
        (
            "kftgv",
            (
                "5/entries/5",
                "6/entries/4/entries/4",
                "6/entries/4/entries/6",
                "6/entries/5/entries/8/entries/1",
                "7/entries/1/entries/1/items/3",
                "7/entries/2/entries/10/entries/3",
                "7/entries/2/entries/10/entries/4",
                "7/entries/2/entries/14/entries/4",
                "7/entries/2/entries/14/entries/6",
                "8",
            ),
        ),
        (
            "tftyp-dit",
            (
                "4/entries/4",
                "11/entries/6/entries/2/entries/2",
                "5/entries/4/entries/4",
                "9/entries/5/entries/1",
                "9/entries/5/entries/2",
                "9/entries/6/entries/1",
                "9/entries/6/entries/3",
            ),
        ),
    ):
        books["adventure/adventure-" + f + ".json"] = [
            "/adventureData/0/data/1/entries/" + p for p in paths
        ]
    for name in ["rogue", "artificer"]:
        books["class/class-" + name + ".json"] = [
            "/class/1/startingProficiencies",
            "/class/1/startingEquipment",
        ]
    books.update(
        {
            "items.json": ["/item/2383"],
            "actions.json": ["/action/9"],
            "book/book-xphb.json": ["/bookData/0/data/1/entries/17/entries/9"],
            "bestiary/bestiary-mm.json": ["/monster/395"],
            "spells/spells-xphb.json": ["/spell/140", "/spell/217"],
        }
    )
    return {
        file + "#" + ptr: digest(read(file, ptr))
        for file, paths in books.items()
        for ptr in paths
    }


def programs(root):
    def pin(folder):
        verify_bundle(folder, folder.name)
        return folder.name

    p = {}
    for k in ("probe", "touch"):
        p[k] = pin(handoff_cask.build(root, k))
    p["1C"] = pin(gallery_lanes.build(root / "gallery"))
    p["wall"] = pin(gallery_wall.build(root / "gallery"))
    p["2E"] = pin(handoff_vault.build(root / "vault"))
    p["reserve"] = p["rescue"] = pin(handoff_recover.build(root))
    p["door"] = pin(handoff_door.build(root))
    p["pursuit"] = pin(handoff_follow.build(root))
    for k in ARM:
        p["equipped-" + k] = pin(handoff_arm.build(root, k))
    for k in AID:
        p["aid-" + k] = pin(handoff_aid.build(root, k))
    p["guards"] = pin(handoff_guard.build(root))
    return p


def drivers():
    raw = {
        "guards": handoff_guard.driver(),
        "probe": road_drivers.driver("field"),
        "touch": road_drivers.driver("team"),
        "1C": gallery_trials.DRIVER.read_text(),
        "wall": gallery_driver.plan(),
        "2E": handoff_gates.JS.read_text(),
        "rescue": handoff_recover.script(),
        "reserve": handoff_backup.driver(),
        "door": handoff_door.driver(),
        "pursuit": handoff_follow.driver(),
        **{"equipped-" + k: handoff_arm.driver(k) for k in ARM},
        **{"aid-" + k: handoff_aid.driver(k) for k in AID},
    }
    return {k: digest(v) for k, v in raw.items()}


def files():
    names = sorted(
        {
            k.name
            for pattern in (
                "handoff_*.py",
                "handoff_vault.mjs",
                "gallery_*.py",
                "gallery_*.mjs",
                "report_contact.mjs",
                "barracks_*.js.inc",
            )
            for k in HERE.glob(pattern)
        }
    )
    return {k: sha((HERE / k).read_bytes()) for k in names}


def requests():
    yield "guards", (s for m in handoff_guard.MODES for s in handoff_guard.plans(m))
    yield "1C", gallery_trials.assignments()
    yield "wall", gallery_conditions.assignments()
    yield "2E", handoff_gates.plans()
    yield "door", handoff_door.plans()
    yield "pursuit", handoff_door.plans()
    for name, items in [("equipped-", ARM), ("aid-", AID)]:
        for k in items:
            yield name + k, handoff_arm.plans(k)


def identify(v, q, tag, program, script):
    cask = tag in ("probe", "touch")
    require(
        v.get("rankEligible") is False
        and v["spec" if cask else "q"] == q
        and v["runner" if cask else "driver"] == script[tag]
        and v["program" if cask else "edition" if tag in ("1C", "wall") else "code"]
        == program[tag],
        "stale input " + tag,
    )
