"""Probe the effect of a reachable object attack, not a free adventuring-day item."""

import argparse
import json
from pathlib import Path

from . import life_room as room
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent


def arm(parent):
    files = room.base.files(parent)
    cfg = json.loads(files["workshop.json"])
    path = "5etools-src/data/items-base.json"
    row = json.loads((ROOT / path).read_bytes())["baseitem"][157]
    require(
        row["name"] == "Rapier"
        and row["source"] == "XPHB"
        and row["weaponCategory"] == "martial"
        and row["dmg1"] == "1d8"
        and row["dmgType"] == "P"
        and "F|XPHB" in row["property"],
        "different loan",
    )
    cfg["rules"]["Rapier"] = {
        "ref": path + "#/baseitem/157",
        "row": row,
        "sha256": digest(row),
    }
    if cfg["picks"][1].startswith("Barbarian:"):
        path = "5etools-src/data/class/class-barbarian.json"
        source = json.loads((ROOT / path).read_bytes())
        extra = source["classFeature"][34]
        require(
            extra["name"] == "Extra Attack"
            and extra["level"] == 5
            and extra["source"] == "XPHB"
            and source["class"][1]["classTableGroups"][0]["rows"][16][1]["value"] == 4,
            "wrong martial table",
        )
        cfg["rules"]["Extra Attack"] = {"ref": path + "#/classFeature/34", "row": extra}
    files["workshop.json"] = encode(cfg)
    files["life_blade.mjs"] = (HERE / "life_blade.mjs").read_bytes()
    install(
        files,
        "life_guard.mjs",
        [
            ("import assert", "import {blade} from './life_blade.mjs';\nimport assert"),
            (
                "      bonus('Lay on Hands'",
                "      blade(c,simple,log,swing),\n      bonus('Lay on Hands'",
            ),
        ],
    )
    return room.base.seal(parent.parent, files)


def driver():
    files = room.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "    items: [dagger],",
                """    items: [dagger,{id:'blade',holder:'cleric',held:['Fighter','Barbarian','Ref'].includes(q.who),
      kind:'plain',uid:'Rapier|XPHB',sourceRef:'5etools-src/data/items-base.json#/baseitem/157'}],
    adjacent:{wizard:'pillar-west',cleric:'pillar-west',warlock:'pillar-west'},""",
            ),
            (
                "    switch (decision) {",
                """    const strike=!carry && !spell && t.round<=3 && !stoppedHere(here) && find('strike-column');
    if(strike)decision='attack';
    switch (decision) {
      case 'attack':
        assert.ok(spend(strike));
        if(t.round===3 || stoppedHere(h.player.view(id).observation.visible))move();
        break;""",
            ),
            ("['lay','wind'", "['blade','lay','wind'"),
        ],
    )
    return files


def run(root, out, workers, pilot=False):
    require(
        not out.exists() and not out.is_relative_to(ROOT), "outside workspace required"
    )
    out.mkdir()
    runner = room.base.seal(out, driver()) / "driver.mjs"
    batches = []
    for order, who, version, source, check in json.loads(
        (root / "life.json").read_bytes()
    )["batches"]:
        if order != "care":
            continue
        path = arm(root / "bases/workshop_exit" / version)
        requests = [
            q
            for q in room.requests(who, order, 2 if pilot else 64)
            if q["layout"] == "near"
        ]
        rows = room.stone_days.jobs(
            [*room.stone_days.NODE, str(runner), str(path)], requests, workers, 2
        )
        verify_bundle(path, path.name)
        require([b["q"] for b in rows] == requests, "wrong setting")
        write(out / (order + "-" + who + ".jsonl"), room.stone_days.lines(rows))
        batches.append([order, who, path.name, digest(requests), digest(rows)])
        print(who, len(rows), flush=True)
    write(
        out / "life.json",
        encode(
            {
                "program": runner.parent.name,
                "batches": batches,
                "pilot": pilot,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.root.resolve(), a.out.resolve(), a.workers, a.pilot)
