"""A new town adapter. Keep the sealed 1A proof and its actual HD spends reproducible."""

from collections import defaultdict
from pathlib import Path

from strength.adventure import town_loss
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha

HERE = Path(__file__).parent
CHAPTER = "/bookData/0/data/1/entries/17/entries/9/entries/3/entries/1"


def rule():
    clause = read("book/book-xphb.json", CHAPTER)
    gloss = read("variantrules.json", "/variantrule/142")
    require(
        clause["name"] == gloss["name"] == "Knocking Out a Creature"
        and "at the end of which that condition ends" in clause["entries"][0]
        and "first aid" in str(gloss),
        "review KO timing",
    )


def adapt(files):
    """Apply after town_loss.patch in a fresh, not-yet-sealed edition."""
    rule()
    book = town_loss.BOOK
    require(
        book in files and "adventure/knockout_period.mjs" not in files,
        "expected robbery child",
    )
    before = files[book].decode()
    begin = before.index(
        "      const done=h.party.rests.finish(id);",
        before.index("const recoveries=loss.recoveries=[];"),
    )
    target = before[begin : before.index("    // Depart on the same six-second", begin)]
    require(
        "after[2]<before[2]" in target
        and "regained-hit-points" in target
        and target.count("recoveries.push") == 1,
        "changed replay",
    )
    files["adventure/knockout_period.mjs"] = (HERE / "knockout_period.mjs").read_bytes()
    town_loss.change(
        files,
        book,
        [
            (
                "need(npc.knockout(id)&&actor(id).hd>0,'no hit die for knockout');",
                "need(npc.knockout(id)&&actor(id).hd>=0,'bad hit dice');",
            ),
            (
                target,
                """      const result=finishKO(h.party.rests,id,from,()=>({hp:actor(id).hp,dead:actor(id).dead,hd:actor(id).hd}));
      const after=body()[i];
      need(result && after[0]===before[0]+result.gain && before[2]-after[2]===result.spent,'wrong recovery');
      need(npc.endKnockout(id,s.now,result.reason)&&able(actor(id)),'still down');
      recoveries.push({id,from,to:s.now,before,after,receipt:result.event.id});
    }
""",
            ),
        ],
    )
    files[book] = (
        b"import {complete as finishKO} from './knockout_period.mjs';\n" + files[book]
    )


def branch(files):
    town_loss.patch(files)
    adapt(files)


def audit():
    rule()
    source = ROOT / "docs/work-notes/town-20261222"
    table = source / "leaves.csv.gz"
    import json

    proof = json.loads((source / "evidence.json").read_bytes())
    require(sha(table.read_bytes()) in str(proof["tables"]), "different table")
    groups = defaultdict(set)
    rows = 0
    for t in data(table):
        if int(t["wakeCount"]) == 0:
            continue
        rows += 1
        require(
            int(t["wakeCount"]) == 4
            and int(t["recoveryDice"]) == int(t["level"]) * 4
            and int(t["recoveryHp"]) >= 4,
            "unverified recovery",
        )
        groups[tuple(t[k] for k in ("level", "side", "grid", "seed"))].add(
            (t["recovered"], t["recoveryDice"], t["recoveryHp"])
        )
    require(all(len(t) == 1 for t in groups.values()), "mixed previous event")
    return rows, len(groups)


if __name__ == "__main__":
    print(audit())
