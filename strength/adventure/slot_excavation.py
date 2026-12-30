"""2A must arrive within working reach of the excavation, not any part of an aiming square."""

from .chain_catalog import require
from .continuity_edition import install
from .grid_policy import consistent


def bind(files):
    path = "adventure/giants_turns.mjs"
    install(
        files,
        path,
        [
            (
                " const allocation=resourceDecisions();",
                " const allocation=resourceDecisions(),excavation=[];",
            ),
            (
                "costs:allocation.ledger,",
                "costs:()=>({...allocation.ledger(),excavation}),",
            ),
            ("{...r,xy},goal);", "{...r,xy},goal.excavation?pit:goal);"),
            (
                " function giantTurn(r){",
                """ function closeForWork(r,budget,first){
  const old=r.xy.slice(),gap=range(r,pit);
  // Keep preferred sides as a tiebreak only. Charge the actual path and
  // retain all interception, occupied-space, and turn conditions.
  move(r,{xy:r.id==='ildmane'?[-10,15]:[10,15],width:15,excavation:true},budget,{desired:5});
  excavation.push({id:r.id,round,at:frame.now,kind:first?'locate':'close',
     from:old,to:r.xy.slice(),gap,end:range(r,pit),budget});
 }
 function giantTurn(r){""",
            ),
            (
                "move(r,{xy:r.id==='ildmane'?[-10,15]:[10,15],width:15},r.moveBudget);",
                "closeForWork(r,r.moveBudget,true);",
            ),
            (
                "move(r,r.id==='ildmane'?[-10,15]:[10,15],r.moveBudget+currentSpeed(r));",
                "closeForWork(r,r.moveBudget+currentSpeed(r),false);",
            ),
            (
                "  if(fragment.work<10){",
                """  excavation.push({id:r.id,round,at:frame.now,kind:fragment.work<10?'dig':'pull',
     point:r.xy.slice(),distance:range(r,pit),work:fragment.work});
  if(fragment.work<10){""",
            ),
        ],
    )


def distance(mode, p):
    # Explicit enumeration of all 3x3 pairs; no shared center conversion.
    def gap(x, y):
        a, b = sorted([abs(x), abs(y)])
        return b + (5 * (a // 10) if mode == "alternating" else 0)

    span = (-5, 0, 5)
    return min(
        gap(p[0] + i - u, p[1] + j - v)
        for i in span
        for j in span
        for u in span
        for v in span
    )


def verify(mode, row):
    work = 0
    seen = set()
    for m in row["budget"]["excavation"]:
        k = (m["id"], m["round"])
        require(k not in seen, "duplicate giant action")
        seen.add(k)
        if m["kind"] in ("close", "locate"):
            before, after = distance(mode, m["from"]), distance(mode, m["to"])
            consistent((before, after) == (m["gap"], m["end"]), "wrong dig distance")
            consistent(m["kind"] == "locate" or before > 5, "ran instead of working")
            if m["from"] != m["to"]:
                consistent(
                    any(
                        v[0] == m["round"]
                        and v[2] == m["id"]
                        and v[3:5] == [m["from"], m["to"]]
                        and v[7] <= m["budget"]
                        for v in row["geo"]["moves"]
                    ),
                    "unpaid approach",
                )
        else:
            consistent(
                distance(mode, m["point"]) == m["distance"] <= 5, "dug beyond reach"
            )
            require(
                m["work"] == work
                and m["kind"] == ("dig" if work < 10 else "pull")
                and work <= 10,
                "skipped work",
            )
            work += 1
    if row["fragment"] in ("carried", "loose"):
        require(work == 11, "unpaid extraction")
    return work
