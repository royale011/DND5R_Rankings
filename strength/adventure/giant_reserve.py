"""Conditional backup on the same route. Attending a rendezvous requires a real trip."""

import json
import sys
from pathlib import Path

from strength.adventure import giant_choices as tasks
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/giant-reserve-20261227"
BOOK = tasks.posts
LOCAL = "adventure/road_pair.mjs"
LOCATION = "The scout returned without a confirmed listener at camp"


def build_child(work, parent):
    body = opened(parent)
    install(
        body,
        LOCAL,
        [
            (
                "const [,,hand,guide]=pcs;",
                """let [reserve,,hand,guide]=pcs;
  const west=['camp'];let waiting=false;""",
            ),
            (
                "    if(r!==hand||clock()<=10290||wait==='ready')return false;",
                """    if(clock()<=10290||wait==='ready')return false;
    if(r===reserve){
      if(v.foes.some(t=>t.visible&&!t.sleepObserved&&!t.stuporObserved)||
          v.allies.some(t=>t.visible&&t.down))return false;
      if(west.length){
        if(!r.reserveAgreed){
          if(r.node!=='junction')return false;
          r.reserveAgreed=true;
          note({action:'reserve departed',id:r.id,from:r.xy});
        }
        navigate(r,west,budget);
      }else if(!waiting){
        // Leave the east edge and the route into camp clear.
        const spot=[600,-910,0];
        moveBody(r,spot,budget,{area:'camp'});
        if(distance(r.xy,spot)<EPS)waiting=true;
      }
      return true;
    }
    if(r!==hand)return false;""",
            ),
            (
                "    if(wait!=='camp'){",
                """    if(wait!=='camp'&&waiting&&r.area==='camp'&&reserve.area==='camp'&&
         !reserve.actor.dead&&reserve.actor.hp>0&&distance(r.xy,reserve.xy)<=30&&
         !blockedSound(r.xy,reserve.xy)&&!silenceAt(reserve.xy)&&!silenceAt(r.xy)){
       // The guide can see a listener, but receives no information about
       // why the first receiver is absent. Both can act only on the roll call.
       hand=reserve;
       staging=true;wait='camp';
       note({action:'stand-by',id:hand.id,point:hand.xy});
    }
    if(wait!=='camp'){""",
            ),
            (
                "wait='ready';hand.delegate=true;",
                "wait='ready';hand.delegate=hand!==reserve;",
            ),
        ],
    )
    return seal(work / "units", body)


def near_cover(work, parent):
    files = opened(parent)
    install(
        files,
        BOOK.base.TURN,
        [
            (
                "if(!nook&&!boulder){missing('No verified hiding position');return false;}",
                """if(!nook&&!boulder){
       const cover=[585,-35,0],from=r.xy.slice();
       // One paid detour to the already identified roadside cover.
       // Do not infer a usable spot elsewhere on the way.
       if(r.id!=='rogue'||r.usedBoulder||!knowledge.get(r.id).places.has('junction')||
          !['outside','camp'].includes(r.area)||distance(from,cover)>budget+EPS){
          missing('No verified hiding position');return false;
       }
       r.usedBoulder=true;
       const paid=moveBody(r,cover,budget,{area:'outside'});
       if(!able(r.actor)||r.actor.prone||distance(r.xy,cover)>EPS||paid>budget+EPS||
          rows.some(n=>n.team==='steading'&&visible(n,r))){
          missing('Exposed on detour to roadside cover');return false;
       }
     }""",
            ),
        ],
    )
    return seal(work / "units", files)


def marked(work):
    for edition in BOOK.PACKS:
        for q in tasks.specs("rotate"):
            path = work / edition / "dispatch" / (digest(q) + ".json")
            require(path.is_file(), "incomplete rotation")
            native = json.loads(path.read_bytes())
            if LOCATION in native["report"]["gaps"]:
                yield edition, q, native, "magus"
            if "No verified hiding position" in native["report"]["gaps"]:
                yield edition, q, native, "field"


def replay(work, n):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external only")
    result = []
    for ed, q, orig, role in marked(work):
        stage = tasks.contact(work / "units", work / "units" / BOOK.PACKS[ed], ed)
        require(orig["program"] == stage.name, "changed first proposal")
        unit = build_child(work, stage) if role == "magus" else near_cover(work, stage)
        spec = {**q, "role": role}
        BOOK.live.road_trials.execute(work / ed, n, unit, role, "reserve", [spec])
        item = json.loads(
            (work / ed / "reserve" / (digest(spec) + ".json")).read_bytes()
        )
        require(
            item["program"] == unit.name
            and item["runner"] == digest(BOOK.road_drivers.driver(role))
            and item["spec"] == spec
            and not item["rankEligible"]
            and item["prefix"] == orig["prefix"]
            and item["mark"] == orig["mark"]
            and item["message"] == orig["message"]
            and item["moves"] == orig["moves"],
            "changed battle",
        )
        row = item["report"]
        require(
            row["forces"] == orig["report"]["forces"],
            "unexpected change to interception",
        )
        delivered = BOOK.road_audit.transfer(item)
        stream = BOOK.road_audit.examine(item, "probe")
        if delivered:
            BOOK.road_records.teamcheck(stream, row["receipt"]["from"], item)
        first = next((x for x in stream if x["action"] == "describe route"), None)
        who = "wizard" if role == "magus" else "warlock"
        detours = [
            t
            for t in item["examination"]["travel"]
            if t[1] == "rogue"
            and t[3] == [585, -35, 0]
            and t[0] >= orig["report"]["at"] - 6
        ]
        if role == "field" and delivered:
            require(
                detours
                and any(
                    x["action"] == "Hide" and x["at"] >= detours[0][0] and x["passed"]
                    for x in stream
                ),
                "unverified hiding",
            )
        caster = next(x for x in item["mark"]["actors"] if x[0] == who)
        outgoing = next(x for x in row["actors"] if x[0] == who)
        require(
            all(a >= b for a, b in zip(caster[4], outgoing[4], strict=True)),
            "free slots",
        )
        result.append(
            {
                "version": ed,
                "condition": role,
                "detour": detours[0][4] if detours else 0,
                "seed": q["q"]["seed"],
                "window": q["q"]["window"],
                "stop": row["stop"],
                "heard": first["at"] if first else None,
                "recipient": first["to"] if first else None,
                "before": int(bool(orig["report"]["receipt"])),
                "after": int(delivered),
                "when": row["at"],
                "hp": caster[1],
                "spent": sum(caster[4]) - sum(outgoing[4]),
                "unresolved": len(row["gaps"]),
                "hint": digest(orig),
                "result": digest(item),
                "rankEligible": False,
            }
        )
    return result


def build(out=None, work=None, n=1):
    meta = {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "prior": sha((tasks.PUBLIC / "evidence.json").read_bytes()),
    }
    if out is None:
        stored = json.loads((PUBLIC / "evidence.json").read_bytes())
        f, c, h = stored.pop("table")
        require(
            stored == meta
            and f == "reserve.csv"
            and c > 0
            and c == len(data(PUBLIC / f))
            and sha((PUBLIC / f).read_bytes()) == h,
            "changed dispatch",
        )
        return
    require(
        work and not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "outside",
    )
    results = replay(work, n)
    require(results, "nothing to compare")
    out.mkdir()
    meta["table"] = save(out, "reserve", results)
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["table"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
