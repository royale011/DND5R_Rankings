"""Opt-in F2 counterfactuals. A real gift to the designated executor needs no relay."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as native
from . import draw_edition as aligned
from . import draw_trials as draws
from .cove_eye_edition import install
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

STYLES = ("regular", "cautious", "bold")
PATHS = ("relay", "direct", "through", "both")
PANELS = (("first", 61012001), ("second", 62267001))
PINS = {
    "src": "a8cbeaefd7fefe4fd39c7fed56e42c2e9193db63f52a1fbddd9f3b6b5ec47b75",
    "cn": "58f2e6c7cae14a83a693d5a3c111d29eb8319a0aa4867b637b4b0db0a2046178",
}


def source():
    for key, pin in PINS.items():
        a = json.loads((ROOT / f"5etools-{key}/data/book/book-xphb.json").read_bytes())[
            "bookData"
        ][0]["data"][1]["entries"][16]["entries"][3]["entries"][9]
        require(digest(a) == pin and a["page"] == 25, "changed movement rule")
    return "book-xphb.json#/bookData/0/data/1/entries/16/entries/3/entries/9"


def build(root, mode, control, option, style):
    require(option in PATHS and style in STYLES, "unbound chamber")
    base = aligned.build(root, "4A", mode, "care", control)
    if option == "relay" and style == "regular":
        return base
    data = native.files(base)
    native.add(data, "frontier_walk.mjs")
    install(
        data,
        "adventure/aftermath_crown.mjs",
        [("    next,", "    initial:id=>debt.get(id)??0,price,\n    next,")],
    )
    name = "adventure/icecrown_geometry.mjs"
    data[name] = b"import {approach} from './frontier_walk.mjs';\n" + data[name]
    install(
        data,
        name,
        [
            ("const free=(p,z,id)=>", "const free=(p,z,id,pass=[])=>"),
            (
                "id===other||retired.has(other)",
                "id===other||pass.includes(other)||retired.has(other)",
            ),
            (
                "function move(id,x,y,remaining)",
                "function move(id,x,y,remaining,pass=[])",
            ),
            ("k=>free(k,p.zone,id)", "k=>free(k,p.zone,id,pass)"),
            (
                "return {walk,zone,pos",
                """function contact(id,target,pass,left){
        const here=at.get(id),z=here.zone,there=pos(target,z);
        if(z!==real||!there||pass.some(t=>!ids.includes(t)||t===id))throw Error('not in the cleared chamber');
        return approach({start:here,goal:p=>dist(p,there)===5,canPass:p=>free(p,z,id,pass),
            canStop:p=>free(p,z,id),price:walk.price,debt:walk.initial(id),left});
      }
      return {contact,walk,zone,pos""",
            ),
        ],
    )
    install(
        data,
        "adventure/icecrown_npcs.mjs",
        [
            ("const walk=next=>", "const walk=(next,pass=[])=>"),
            (
                "!space.move(id,p.x,p.y,left))break;",
                "!space.move(id,p.x,p.y,left,pass))break;",
            ),
            (
                "extra.pc(id,{choice,spendMain,walk,",
                "extra.pc(id,{choice,spendMain,walk,remaining:()=>left,",
            ),
        ],
    )
    name = "adventure/icecrown_finish_policy.mjs"
    config = (
        "const joint="
        + json.dumps(option in ("through", "both"))
        + ",direct="
        + json.dumps(option in ("direct", "both"))
        + ",style="
        + json.dumps(style)
        + ";"
    )
    data[name] = (
        "import {priority} from './frontier_walk.mjs';\n" + config + "\n"
    ).encode() + data[name]
    install(
        data,
        name,
        [
            (
                "log(kind,{from:fromHolder,to:toHolder,items:crystals,",
                """log(kind,{from:fromHolder,to:toHolder,items:crystals,
          contact:[space.copy(fromHolder),space.copy(toHolder)],feet:dist(fromHolder,toHolder),
          receiver:able(toHolder)&&hand(toHolder),reached:visible(fromHolder,toHolder,5),""",
            ),
            (
                "const giftCandidate=id=>id!==nextExecutor&&",
                "const giftCandidate=id=>(direct||id!==nextExecutor)&&",
            ),
            (
                "const recipient=ids.find(id=>giftCandidate(id)",
                "const recipient=(direct?[nextExecutor,...ids.filter(x=>x!==nextExecutor)]:ids).find(id=>giftCandidate(id)",
            ),
            (
                "if(roomCleared()&&care.help(id,ctx))return;",
                """const ready=roomCleared()&&rescued()&&z(id)===real&&(
           holder()===D&&giftCandidate(id)||holder()===id&&id!==nextExecutor&&hand(id)&&
           able(nextExecutor)&&z(nextExecutor)===real&&hand(nextExecutor));
        const adjacent=ids.some(t=>t!==id&&visible(id,t,5)&&!unit(t).dead&&!unit(t).hp);
        const order=priority(style,{clear:roomCleared(),adjacent,otherJob:!!ctx.choice,ready});
        if(order==='aid-in-place'&&care.help(id,{...ctx,walk:()=>{}})){
            log('early-care',{id});return;
        }
        if(order==='care'&&care.help(id,ctx))return;
        function seek(target,next){
          if(!joint){ctx.walk(next);return;}
          const seats=ids.filter(t=>t!==id&&z(t)===real).map(t=>[t,space.copy(t),!!unit(t).dead]);
          const pass=seats.filter(t=>!t[2]).map(t=>t[0]);
          const start=space.copy(id),left=ctx.remaining(),debt=space.walk.initial(id);
          const path=space.contact(id,target,pass,left),copy=path.slice();
          if(!path.length)return;
          const first=space.walk.records.length;
          ctx.walk(()=>copy.shift(),pass);
          const steps=space.walk.records.slice(first);
          if(steps.length!==path.length)throw Error('truncated transit');
          log('gift-walk',{id,target,start,seats,left,debt,steps,after:ctx.remaining()});
        }""",
            ),
            (
                "if(holder()===D&&giftCandidate(id))ctx.walk(space.stepToTouch);",
                "if(holder()===D&&giftCandidate(id))seek(D,space.stepToTouch);",
            ),
            (
                "ctx.walk(self=>space.next(self,p=>space.dist(p,space.copy(nextExecutor))<=5));",
                "seek(nextExecutor,self=>space.next(self,p=>space.dist(p,space.copy(nextExecutor))<=5));",
            ),
        ],
    )
    return native.seal(base.parent, data)


def inputs(pilot=False):
    historical = (
        [23679207, 32550407, 32550410]
        if pilot
        else sorted({q["seed"] for q in draws.inputs("4A")})
    )
    newer = (
        []
        if pilot
        else [(block, first + j) for block, first in PANELS for j in range(32)]
    )
    for block, seed in [("prior", s) for s in historical] + newer:
        options = (
            [(k, "regular") for k in PATHS]
            if block == "prior"
            else [("relay", "regular"), *(("both", style) for style in STYLES)]
        )
        for mode, control, (version, style) in product(MODES, (False, True), options):
            yield {
                "day": "4A",
                "seed": seed,
                "mode": mode,
                "control": control,
                "plan": "care",
                "opening": "mass",
                "block": block,
                "version": version,
                "style": style,
                "arm": "separate",
            }


def scripts():
    body = draws.scripts()
    key = "aftermath_crown_probe.mjs"
    tag = b"'crystal-gift',"
    require(body[key].count(tag) == 1, "changed custody history")
    body[key] = body[key].replace(tag, tag + b" 'gift-walk','early-care',")
    return body


def label(pilot):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "cases": digest(list(inputs(pilot))),
        "movement": source(),
        "pins": PINS,
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "frontier_crown.py",
                "frontier_walk.mjs",
                "draw_edition.py",
                "draw_scopes.mjs",
                "card_contracts.mjs",
            )
        },
        "observers": {k: sha(v) for k, v in scripts().items()},
    }


def address(q):
    return tuple(q[n] for n in ("mode", "control", "version", "style"))


def validate(q, item, v):
    require(
        item["edition"] == v
        and item["input"] == q
        and item["rankEligible"] is False
        and item["observation"]["words"],
        "mismatched field study",
    )
    return digest(item)


def run(root, workers, pilot):
    require(not root.is_relative_to(ROOT), "use an external workspace")
    dest = root / ("pilot" if pilot else "crown")
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = label(pilot)
    draws.keep(dest / "design.json", encode(info))
    for n, b in scripts().items():
        draws.keep(dest / n, b)
    jobs = list(inputs(pilot))
    versions = {
        key: build(root / "bases", *key) for key in sorted({address(q) for q in jobs})
    }
    draws.keep(
        dest / "programs.json", encode([[*k, p.name] for k, p in versions.items()])
    )
    print(len(jobs), digest(info), flush=True)
    records = []
    for i in range(0, len(jobs), 64):
        batch = []
        items = []
        for q in jobs[i : i + 64]:
            k = digest(q)
            folder = versions[address(q)]
            p = dest / (k + ".json.gz")
            part = dest / (k + ".part")
            items.append((q, p, part, folder.name))
            if p.exists() or part.exists():
                continue
            spec = [{**q, "where": str(part)}]
            batch.append(
                Job(
                    k,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(dest / "run.mjs"),
                        str(folder),
                        "4A",
                        json.dumps(spec),
                    ],
                    timeout=180,
                    env={
                        "DRAW_CHECK": "clean",
                        "DRAW_RULE": "separate",
                        "UV_THREADPOOL_SIZE": "1",
                    },
                )
            )
        if batch:
            for r in run_jobs(batch, workers):
                require(
                    r.exitcode == 0 and not r.error and not r.timed_out,
                    r.key + " " + r.stderr.decode(errors="replace")[-1450:],
                )
        for q, p, part, v in items:
            result = draws.old.load(p if p.exists() else part)
            records.append(validate(q, result, v))
            if not p.exists():
                part.replace(p)
        print("recorded", len(records), flush=True)
    for p in versions.values():
        verify_bundle(p, p.name)
    draws.keep(
        dest / "complete.json", encode({"label": digest(info), "records": records})
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.work.resolve(), args.workers, args.pilot)
