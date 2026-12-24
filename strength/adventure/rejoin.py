"""Resolve old 2E interruptions from the last earned event; never impute a rescue."""

import json
import lzma
import sys
from pathlib import Path

from strength import physical_workers

from . import handoff_door, roving
from . import soul_reopen as prior
from . import soul_watch as base
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent
CODE = prior.PROGRAMS["strict-watch"][0]


def build(root):
    path = root / "vault" / CODE
    if not path.exists():
        path = base.build(root, True)
    require(path.name == CODE, "changed sources")
    f = opened(path)
    m = "doomvault.mjs"
    change(
        f,
        m,
        [
            (
                "  adapters.push(mutation('read-quarter'",
                (HERE / "rejoin_world.js.inc").read_text()
                + "  adapters.push(mutation('read-quarter'",
            ),
            (
                "held:[...held.get(actorId)],prone:",
                "assessed:knownStatus(actorId),held:[...held.get(actorId)],prone:",
            ),
            (
                "    rest:ids=>{rest(ids);",
                "    lookout,lastChance,rest:ids=>{rest(ids);",
            ),
            (
                "if(a.stable&&!lifeRecovery.has(id)){",
                """if(a.stable&&!lifeRecovery.has(id)){
          if(id==='kelson'&&full&&!full.view('kelson').laboratoryCeasefire)continue;""",
            ),
        ],
    )
    app = "doomvault_approach.mjs"
    orig = f[app].decode()
    x = orig.index("    return target==='kelson'&&able('kelson')")
    y = orig.index("  function agree(", x)
    change(
        f,
        app,
        [
            (
                orig[x:y],
                """    return target==='kelson'&&able('kelson')&&(cooperating()||flight||body('phaia').dead);
  }
""",
            )
        ],
    )
    policy = "doomvault_approach_policy.mjs"
    data = f[policy].decode()
    x = data.index("  if(!act('wizard',true,post===")
    y = data.index("  if(!march(p,['white32-rim'", x)
    a = data.index("  if(!chooseOne(p,'cleric',is('cast-healing-word',{target:'kelson'")
    b = data.index("  if(!select(p,'wizard','interview'", a)
    change(
        f,
        policy,
        [
            (data[x:y], (HERE / "rejoin_door.js.inc").read_text()),
            (data[a:b], (HERE / "rejoin_lab.js.inc").read_text()),
            (
                "export function reachLaboratory",
                (HERE / "rejoin_care.js.inc").read_text()
                + "\nexport function reachLaboratory",
            ),
        ],
    )
    change(
        f,
        app,
        [
            (
                "fallen.length*2<=originals.length||level!==0",
                "fallen.length*2<=originals.length||level!==0&&!(level===1&&w.proposal.skipRise&&['Wight','Gnoll'].includes(group.kind))",
            )
        ],
    )
    observed = (
        'p.view("wizard").visible.assessed.some(([i,state])=>i===id&&state==="dead")'
    )
    change(
        f,
        policy,
        [
            (
                "  if(!march(p,['area31','g31-rim'])){",
                f"  if(!march(p,['area31','g31-rim'],party.filter(id=>!{observed}))){{",
            ),
            (
                "const living=others.filter(id=>!p.view",
                f"const living=others.filter(id=>!{observed}&&!p.view",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    script = base.driver()
    for tag in [
        "const {reachLaboratory,",
        " const watches=[];let stop=reachLaboratory(p,{",
        " const start={at:p.result().at,actors:actors()",
        " return {q,watches,",
    ]:
        require(script.count(tag) == 1, "different trial " + tag)
    return (
        script.replace(
            " const phases=[];",
            """ const phases=[];
 if(!stop&&q.passKey&&p.view(W).visible.assessed.some(([g,s])=>g===C&&s==='dead'))rescue='relay';""",
        )
        .replace("proposal:{lane:q.lane", "proposal:{skipRise:q.quietClock,lane:q.lane")
        .replace("const {reachLaboratory,", "const {fallenWindow,reachLaboratory,")
        .replace(
            " const watches=[];let stop=reachLaboratory(p,{",
            """ const branch=[];
 const check=stage=>{
   const snap=day.result();
   branch.push({stage,at:snap.at,actors:actors(),key:snap.keys.find(k=>k.id===key).position,
     positions:snap.positions.filter(s=>[W,C,A,'rogue'].includes(s.id)),alert:snap.alerts});
 };
 const watches=[];let stop=reachLaboratory(p,{check,white:q.white,quietClock:q.quietClock,""",
        )
        .replace(
            " const start={at:p.result().at,actors:actors()",
            """ if(stop)stop=fallenWindow(p,stop,{check,quietClock:q.quietClock})??stop;
 const start={at:p.result().at,actors:actors()""",
        )
        .replace(
            " return {q,watches,",
            """ const treatment=r.history.filter(e=>['stable-recovery','attended','kept-watch','assessment'].includes(e.kind));
 const communications=r.communication.filter(e=>e.method==='contact-stone');
 const turns=audit.filter(e=>e.type==='completion'&&[W,C,A,'rogue'].includes(e.actorId))
    .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.target??e.declaration?.to??e.declaration?.item??e.declaration?.gate??null,e.declaration?.rank??null]);
 const carried=r.positions.find(x=>x.id==='kelson');
 return {q,branch,turns,carried,treatment,communications,watches,""",
        )
    )


def frozen():
    evidence = json.loads((prior.PUBLIC / "evidence.json").read_bytes())
    require(
        evidence["programs"]["strict-watch"] == [CODE, digest(base.driver())]
        and evidence["counts"]["strict-watch"] == 256,
        "control",
    )
    with lzma.open(prior.PUBLIC / prior.TAPE) as f:
        store = {k: x for name, k, x in map(json.loads, f) if name == "strict-watch"}
    records = {}
    for q in base.cases(roving.sources()):
        row = store[digest(q)]
        require(row["code"] == CODE and row["driver"] == digest(base.driver()), "stale")
        records[q["level"], q["seed"], q["lane"]] = row | {"q": q}
    require(len(records) == 256, "not paired")
    return records


def cases(records):
    for v in records.values():
        for white in (
            ("recover", "relay", "fight")
            if v["stop"] == "white gate permission"
            else ("recover",)
        ):
            q = v["q"] | {"white": white, "quietClock": False, "passKey": False}
            yield q
            if v["stop"] == "Kelson":
                yield q | {"passKey": True}
                # Reproduce a named clock contrast from the prior review.
                # Both world choices are fixed outside the player policy.
                if (q["level"], q["seed"]) == (9, 12):
                    yield q | {"quietClock": True}


def execute(root, n, code, script, tag, qs):
    old = physical_workers.OUTPUT_LIMIT
    try:
        physical_workers.OUTPUT_LIMIT = max(old, 512 * 1024)
        handoff_door.execute(root, n, code, script, tag, qs)
    finally:
        physical_workers.OUTPUT_LIMIT = old


if __name__ == "__main__":
    root = Path(sys.argv[1])
    n = int(sys.argv[2])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(frozen()))
    execute(root, n, code, driver(), "joining", jobs)
