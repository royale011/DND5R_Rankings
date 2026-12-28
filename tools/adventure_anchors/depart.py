"""Isolate a previously unplayable post-rest step without altering the archived route."""

import json
import sys
from pathlib import Path

import aim
import field
import sites

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

HERE = Path(__file__).parent


def rules():
    pins = {}
    for source in ("src", "cn"):
        file = f"5etools-{source}/data/conditionsdiseases.json"
        conditions = json.loads((ROOT / file).read_bytes())["condition"]
        for i, name in ((7, "Exhaustion"), (23, "Prone")):
            r = conditions[i]
            require(r["source"] == "XPHB" and r.get("ENG_name", r["name"]) == name, (i, r["name"]))
            pins[file + f"#/condition/{i}"] = digest(r)
        src = f"5etools-{source}/data/variantrules.json"
        general = json.loads((ROOT / src).read_bytes())["variantrule"]
        for i, name in ((195, "Short Rest"), (34, "Crawling")):
            row = general[i]
            require(
                row["source"] == "XPHB" and row.get("ENG_name", row["name"]) == name, "changed rule"
            )
            pins[src + f"#/variantrule/{i}"] = digest(row)
    return pins


def derive(source, phase, method):
    require(
        source.name == field.PINS["3B"]
        and phase in ("slow", "test", "all")
        and method in ("legacy", "after", "light", "cover"),
        "unexpected scenario",
    )
    parent = source if phase == "slow" else aim.build("3B", source, phase)
    if method == "legacy":
        return parent
    files = opened(parent)
    key = "adventure/plague_cavern_policy.mjs"
    files["adventure/departure.json"] = encode(
        {"mode": method, "sources": rules(), "inherited": parent.name}
    )
    install(
        files,
        key,
        [
            (
                "function groupWalk(h,ids,to){",
                (HERE / "stand.inc").read_text() + "\nfunction groupWalk(h,ids,to){",
            )
        ],
    )
    if method in ("after", "cover"):
        install(
            files,
            key,
            [
                (
                    "  groupWalk(h,team,'grove-door');",
                    "  standTogether(h,false);groupWalk(h,team,'grove-door');",
                )
            ],
        )
    else:
        install(
            files,
            key,
            [
                (
                    "  h.session.advanceTo(h.session.now+3600);",
                    "  const endAt=h.session.now+3600;standTogether(h,true);h.session.advanceTo(endAt);",
                )
            ],
        )
    if method == "cover":
        # A party member has seen another go down and can still see the body.
        # The controller does not read enemy HP, death counters or future turns.
        install(
            files,
            key,
            [
                (
                    "const ranks=enemies.length===2?[5,4,3,2,1,6,7,8]:[8,7,6,5,4,3,2,1];",
                    """const urgent=enemies.length===2&&team.some(id=>{
          const visible=seen(h,W,id);
          return visible&&visible.prone&&visible.wounded&&!visible.dead;
        });
        const ranks=urgent?[8,7,6,5,4,3,2,1]:enemies.length===2?[5,4,3,2,1,6,7,8]:[8,7,6,5,4,3,2,1];""",
                )
            ],
        )
    return seal(source.parent, files)


if __name__ == "__main__":
    candidate = sites.prepare(Path(sys.argv[1]))["3B"]
    for mode in ("legacy", "after", "light"):
        for phase in ("slow", "test", "all"):
            print(mode, phase, derive(candidate, phase, mode).name)
