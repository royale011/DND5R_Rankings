"""Freeze the actual pre-heist survey, inventory and movements before the first contact."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import roving_report, wing_watch
from .chain_catalog import require
from .continuity_edition import opened
from .validation import digest, encode

PARENT = roving_report.CODES["wingLocal"]


def build(root):
    p = root / "museum-code" / PARENT
    if not p.is_dir():
        p = wing_watch.second(root)
    require(p.name == PARENT, "changed museum")
    opened(p)
    return p


def plans():
    for q in wing_watch.alternatives():
        if q["response"] == 12 and q["focus"] == "display":
            yield q | dict(visit="witness")
            yield q | dict(visit="pair")
            if q["subject"] in ("Fighter", "Ref"):
                yield q | dict(visit="relay")


def script():
    s = wing_watch.driver()

    def patch(old, new):
        nonlocal s
        require(s.count(old) == 1, "unexpected controller " + old[:32])
        s = s.replace(old, new)

    patch("  const carrier=alone?", "  const preferred=alone?")
    patch(
        "  const kits=priority",
        """  const carrier=x.visit==='relay'?priority('sleight').find(i=>i!==preferred&&talents[i].name!=='Ref'):preferred;
  const kits=priority""",
    )
    patch("picks[0]??carrier;", "picks[0]??preferred;")
    patch(
        "  for(const id of ids)assert.ok(move(id,'bay'));",
        """  // Assign only the active party to the two squares in the service hall.
  // Other members leave in public. No free off-screen aid or items.
  if(x.visit!=='witness'){
    for(const i of ids){
      if(i!==opener&&i!==carrier)assert.ok(move(i,'street','public-visit'));
    }
  }
  for(const id of ids)if(local(id).at!=='street')assert.ok(move(id,'bay'));""",
    )
    patch(
        "  for(const id of ids)p.start(id,",
        "  for(const id of ids)if(local(id).at!=='street')p.start(id,",
    )
    patch(
        "  route.departure=p.now();",
        "  route.departure=p.now();\n  if(x.visit!=='witness')return finish('before V9');",
    )
    patch(
        " const info={q,route,duty,",
        """ const team=p.ids.map(i=>[i,p.talents[i],localState(i)]);
 function localState(id){
   const v=p.view(id).observation;
   const {hp,dead,slots}=r.participants.find(x=>x.id===id).state;
   return {at:v.visible.at,match:v.visible.work.match,tool:v.visible.work.tool,hp,dead,slots};
 }
 const motions=r.events.filter(e=>e.type==='world'&&['watch-disturbance','watch-sight','guard-step','watch-intercept'].includes(e.adapterId)&&e.at>=7500&&e.at<=r.at)
 .map(e=>[e.at,e.adapterId,e.information]);
 const info={q,team,motions,route,duty,""",
    )
    return s


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external work directory required",
    )
    code = build(root)
    scriptfile = root / "foyer.mjs"
    js = script()
    if not scriptfile.exists():
        scriptfile.write_text(js)
    require(scriptfile.read_text() == js, "old script")
    d = root / "foyer"
    d.mkdir(exist_ok=True)
    missing = []
    for x in plans():
        p = d / (digest(x) + ".json")
        if not p.exists():
            missing.append(x)
            continue
        old = json.loads(p.read_bytes())
        require(
            old["q"] == x and old["driver"] == digest(js) and old["edition"] == PARENT,
            "foreign entry",
        )
    print(len(missing), "to reconstruct", flush=True)
    batch = 6
    jobs = [
        Job(
            str(i),
            ["node", str(scriptfile), str(code), json.dumps(missing[i : i + batch])],
            timeout=120,
        )
        for i in range(0, len(missing), batch)
    ]
    for t in run_jobs(jobs, n):
        require(
            not (t.error or t.exitcode or t.timed_out or t.stdout_truncated),
            str(t.stderr[:600]),
        )
        a = [json.loads(s) for s in t.stdout.splitlines()]
        require(
            [r["q"] for r in a] == missing[int(t.key) : int(t.key) + batch],
            "wrong party",
        )
        for v in a:
            with (d / (digest(v["q"]) + ".json")).open("xb") as h:
                h.write(encode(v | dict(driver=digest(js), edition=PARENT)))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
