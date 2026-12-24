"""Did the exiled giant see the exit? A bounded, optional search on actual reappearance."""

import sys
from pathlib import Path

from . import horizon_exile as retreat
from . import horizon_tail as tail
from . import rejoin
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent


def build(root):
    p = root / "vault" / tail.PARENT
    if not p.exists():
        p = retreat.build(root)
    require(p.name == tail.PARENT, "changed exile")
    f = opened(p)
    f["tracking.json"] = encode(
        [
            read("actions.json", "/action/37"),
            read(
                "book/book-xdmg.json",
                "/bookData/0/data/1/entries/8/entries/7/entries/6",
            ),
        ]
    )
    mark = "  function install({adapters,ordinary,mutation,yes}){"
    change(
        f,
        "doomvault_approach.mjs",
        [
            (mark, (HERE / "horizon_tracks.js.inc").read_text() + "\n" + mark),
            (
                "    movement(npcAction,yes);",
                "    installSearch(npcAction,yes);\n    movement(npcAction,yes);",
            ),
            (
                "  function arrived(id){",
                """  function arrived(id){
    if(pcIds.includes(id)&&at(id)==='white32-rim')tracks.add(id);""",
            ),
            (
                "        sent=null;note('exile-return',payload);",
                """        sent=null;note('exile-return',payload);
        if(!intruders.some(i=>able(i)&&visible(subject,i))){
          checkDue=clock()+6;enqueue(checkDue);
        }""",
            ),
            (
                "          const prior=area(id);",
                "          if(id===subject&&clock()===spentAt)continue;\n          const prior=area(id);",
            ),
            ("      tickExile();", "      tickExile();\n      pursue();"),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        retreat.driver()
        .replace("proposal:{exile:q.exile", "proposal:{trace:q.trace,exile:q.exile")
        .replace(
            " return {q,banish,",
            """ const signs=r.history.filter(e=>e.kind.startsWith('sign-')||
    e.kind==='guard-move'&&e.actor==='troll35');
 const chase=audit.filter(e=>e.type==='completion'&&e.actorId==='troll35').map(e=>[e.at,e.adapterId,e.channel]);
 return {q,signs,chase,banish,""",
        )
    )


def cases(records):
    for trace in ("test", "clear"):
        for q in retreat.cases(records, ["local"]):
            if q["seed"] % 4 == 0:
                yield q | {"trace": trace, "arm": "tracks-" + trace}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "trails", list(cases(rejoin.frozen()))
    )
