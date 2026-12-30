"""A single observed placement alternative. No weighting across alternate maps."""

import sys
from pathlib import Path

from . import scout_options as choices
from . import scout_runs as field
from .chain_catalog import require


def sample():
    return {v for j, v in enumerate(field.census.table.seeds["all"]) if j % 128 < 16}


def patch(files):
    field.change(
        files,
        field.TURNS,
        [
            (
                "make('Goblin','watch-a','threshold',[12,14,0])",
                "make('Goblin','watch-a','threshold',[13,14,0])",
            ),
            (
                "const home=[[12,14],[13,15],[16,16]];",
                "const home=[[13,14],[13,15],[16,16]];",
            ),
            (
                "const from=r.xy.slice(0,2),to=home[j];",
                "const from=r.xy.slice(0,2);let to=home[j];",
            ),
            (
                "          path=board.walk({grid:deal.grid,start:from,budget:600,occupied,",
                """          // A sentry can occupy a different square while its old post is occupied.
          if(occupied.some(p=>board.range(deal.grid,p,to)===0)){
            const spare=board.walk({grid:deal.grid,start:from,budget:600,occupied,blocked:[],goal:p=>board.atPost(p)&&board.range(deal.grid,p,home[j])===5});
            need(spare.need===spare.paid,"no spare sentry post");to=spare.end;
          }
          path=board.walk({grid:deal.grid,start:from,budget:600,occupied,""",
            ),
        ],
    )
    field.change(
        files,
        field.BOOK,
        [
            (
                "    // A witnessed movement starts initiative",
                """    // Only choose on a clean look. A seen scout must roll initiative either way.
    if(deal.recon==='space'&&!incident.seen&&litPlan&&help&&crew.length===3&&
       crew.every(m=>2*m.hp>m.max&&m.ranged)&&observation.length===3&&
       observation.every(m=>board.range(deal.grid,corner,m.at)>5)){
      status.plan='commit';
    }
    // A witnessed movement starts initiative""",
            )
        ],
    )


def select(qs):
    seeds = sample()
    return [
        dict(q, recon="offset")
        for q in qs
        if q["seed"] in seeds and q.get("refit", {}).get("arm", "empty") == "empty"
    ]


def eligible(x):
    s = x.get("survey")
    if not s or s["outbound"]["seen"]:
        return False
    return (
        s["light"]
        and s["help"]
        and len(s["members"]) == len(s["report"]) == 3
        and all(2 * m["hp"] > m["max"] and m["ranged"] for m in s["members"])
        and all(
            max(abs(i - 11), abs(j - 13)) > 1 for i, j in (r["at"] for r in s["report"])
        )
    )


def adapt(xs):
    return [dict(x["q"], recon="space") for x in xs if eligible(x)]


def run(work, n):
    qs = field.plan(work)
    for parent, k in choices.GROUPS:
        src = choices.folder(work, parent)
        offset = work / "offset" / parent
        codes = field.old.edition(src, offset, patch)
        requests = select(qs[parent, k])
        for style in ("offset", "space"):
            if not requests:
                break
            tag = "aid-" + k
            out = work / style / parent
            rows = field.old.launch(out, offset, tag, codes[tag], requests, n)
            for phase, variation in field.faces(rows).items():
                label = phase + "-" + k
                if variation:
                    field.old.launch(out, offset, label, codes[label], variation, n)
            if style == "offset":
                require(
                    all(
                        x.get("survey", {}).get("plan") == "signal-back"
                        for x in rows
                        if eligible(x)
                    ),
                    "changed before reading layout",
                )
                requests = adapt(rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
