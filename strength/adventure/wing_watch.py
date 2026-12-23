"""V13: compare the same unhidden approach under three watch assumptions.
Stop at the actual southern service passage. No made-up exit to the street.
"""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import court_report
from . import exhibit_duty as prior
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = court_report.ROOMS
MAP = "ce103a3c8cc264eddbfb3d2c1a0507c05a2ffafacf710ad95f275d276bceb3cc"
PICKS = ("beat", "entry", "display")


def evidence():
    src = "adventure/adventure-kftgv.json"
    targets = (
        "5",
        "6/entries/4",
        "7/entries/1",
        "7/entries/2/entries/1",
        "7/entries/2/entries/13",
        "7/entries/2/entries/14",
        "7/entries/2/entries/15",
        "7/entries/2/entries/17",
        "7/entries/2/entries/18",
    )
    return {
        "map12": MAP,
        "src": src,
        "objects": {
            p: digest(read(src, p))
            for p in ("/adventureData/0/data/1/entries/" + t for t in targets)
        },
    }


def files_at(parent):
    require(parent.name == PARENT, "wrong wing")
    f = opened(parent)
    f["wing.json"] = encode(evidence())
    change(
        f,
        "museum.mjs",
        [
            ("seed=924,opening,sound,", "seed=924,focus,response,opening,sound,"),
            (
                "installWatch({card,condition,patrol,opening,",
                "installWatch({card,condition,patrol,focus,response,opening,",
            ),
            ("['bay','street'],", ""),
            (
                "apply(ctx,d){onPedestal=false;if(d.payload.trip)",
                "apply(ctx,d){onPedestal=false;watchRules.atDisplay(ctx.actorId);if(d.payload.trip)",
            ),
            ("duty:watchRules.duty,", "sight:watchRules.sight,duty:watchRules.duty,"),
        ],
    )
    change(
        f,
        "museum_watch.mjs",
        [
            (
                "  const initial=g=>!pair(g)?",
                """  const sight=[];
  const inside=g=>h.focus!=='beat'&&homes[g]==='gallery';
  const initial=g=>inside(g)?'gallery':!pair(g)?""",
            ),
            (
                "    later('watch-intercept',12,{g,target,ticket});",
                """    if(inside(g))sight.push([clock(),'challenge',g,target,at(g)]);
    later('watch-intercept',inside(g)?h.response:12,{g,target,ticket});""",
            ),
            (
                "  function traveled(id,from,to,hidden){",
                """  function atDisplay(target){
    const local=guards.filter(g=>inside(g)&&at(g)==='gallery'&&!busy(g));
    sight.push([clock(),'exchange',local,target,at(target)]);
    if(h.focus==='display'&&local.length&&!pursued(target))challenge(local[0],target);
  }
  function traveled(id,from,to,hidden){""",
            ),
            (
                "    if(at(target)!==zone||!available(target)||pursued(target))return;",
                """    if(zone==='gallery'&&at(target)===zone){
      sight.push([clock(),'entry',guards.filter(g=>at(g)===zone),target,zone]);
      if(h.focus==='display')return;
    }
    if(at(target)!==zone||!available(target)||pursued(target))return;""",
            ),
            (
                "      if(pair(g)){",
                """      if(inside(g)){sight.push([clock(),'post',g,null,at(g)]);continue;}
      if(pair(g)){""",
            ),
            (
                "    if(mode==='combat')stop(",
                """    if(inside(g))sight.push([clock(),mode,g,target,at(g)]);
    if(mode==='combat')stop(""",
            ),
            ("  return {duty,entities,", "  return {duty,sight,atDisplay,entities,"),
            ("['bay','street'],", ""),
        ],
    )
    return f


def driver():
    s = prior.driver()
    start = s.index("  for(const id of ids)if(id!==carrier)move(id,'street');")
    cut = s.index("\n}", start)
    # No assumed delivery. Record the object and actor positions on stopping.
    s = s[:start] + """  return {...route,why:'service passage'};""" + s[cut:]
    s = s.replace(
        "const finish=why=>{p.wait(end);return {...route,why}};",
        "const finish=why=>({...route,why});",
    )
    before = " const info={q,route,duty,"
    require(s.count(before) == 1 and "p.wait(end)" not in s, "driver")
    return s.replace(
        before,
        """ const atStop=r.participants.map(x=>[x.id,x.position.at,x.detained]);
 const info={q,route,duty,sight:r.sight,atStop,stone:r.object,""",
    )


def plans():
    for q in prior.plans():
        if q["opening"] == "ore" and q["decision"] == "listen":
            for focus in PICKS:
                for response in (12,) if focus == "beat" else (6, 12):
                    yield q | dict(focus=focus, response=response)


def build(root):
    folder = root / "museum-code"
    p = folder / PARENT
    return seal(folder, files_at(p if p.exists() else prior.build(folder)))


def alternative(parent):
    require(parent.name == FIRST, "wrong prior")
    f = opened(parent)
    change(
        f,
        "museum_watch.mjs",
        [
            (
                "  function atDisplay(target){",
                """  // Pursuit in a different room does not hide a visible target here.
  function localPursuit(target,zone){
    return guards.some(g=>at(g)===zone&&phase(g)==='challenging'&&stages.get(g).target===target);
  }
  function atDisplay(target){""",
            ),
            (
                "&&local.length&&!pursued(target)",
                "&&local.length&&!localPursuit(target,'gallery')",
            ),
            (
                "    if(at(target)!==zone||!available(target)||pursued(target))return;",
                """    if(at(target)!==zone||!available(target)||(zone==='gallery'?localPursuit(target,zone):pursued(target)))return;""",
            ),
            (
                "    const ticket=++serial;\n    stages.set(g,{phase:'challenging',target,ticket,trail:null});",
                """    const ticket=++serial;
    if(inside(g))sight.push([clock(),'other',guards.filter(i=>stages.get(i).target===target&&busy(i)).map(i=>[i,at(i),phase(i)]),target,at(target)]);
    stages.set(g,{phase:'challenging',target,ticket,trail:null});""",
            ),
        ],
    )
    return f


def alternatives():
    for q in prior.plans():
        if q["opening"] == "ore" and q["decision"] == "listen":
            for focus in ("entry", "display"):
                for response in (6, 7, 12, 13):
                    yield q | dict(focus=focus, response=response)


FIRST = "ea5e6147618381610659a650798a7a65209552065691c523dbc3ff1792c5e3a5"


def second(root):
    folder = root / "museum-code"
    return seal(folder, alternative(build(root)))


def run(root, n, local):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "work outside checkout",
    )
    code = second(root) if local else build(root)
    d = root / ("wingLocal" if local else "wing")
    d.mkdir(exist_ok=True)
    path = root / "wing.mjs"
    s = driver()
    if not path.exists():
        path.write_text(s)
    require(path.read_text() == s, "different driver")
    pending = []
    for q in alternatives() if local else plans():
        f = d / (digest(q) + ".json")
        if f.exists():
            v = json.loads(f.read_bytes())
            require(
                v["q"] == q and v["edition"] == code.name and v["driver"] == digest(s),
                "wrong case",
            )
        else:
            pending.append(q)
    print(code.name, len(pending), flush=True)
    jobs = [
        Job(
            str(i),
            ["node", str(path), str(code), json.dumps(pending[i : i + 5])],
            timeout=150,
        )
        for i in range(0, len(pending), 5)
    ]
    for step in range(0, len(jobs), 2 * n):
        for r in run_jobs(jobs[step : step + 2 * n], n):
            if r.exitcode or r.error or r.timed_out or r.stdout_truncated:
                raise ValueError(r.stderr[:700])
            values = [json.loads(s) for s in r.stdout.splitlines()]
            require(
                [v["q"] for v in values] == pending[int(r.key) : int(r.key) + 5],
                "missing wing",
            )
            for v in values:
                with (d / (digest(v["q"]) + ".json")).open("xb") as stream:
                    stream.write(encode(v | dict(driver=digest(s), edition=code.name)))
        print(step, len(jobs), flush=True)


if __name__ == "__main__":
    for local in (False, True):
        run(Path(sys.argv[1]), int(sys.argv[2]), local)
