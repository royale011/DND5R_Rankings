"""V9/V10. Check the public sketch, public comparison, five-minute beat and paid listening."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import gallery_conditions, gallery_driver, gallery_wall
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

BASE = "0943b0b714892d2ff87fc116cb70b6f81dd3b3ea9db72ad82db190e838a8cedd"
SKETCH = "d9d940f471ffe9fceb29d64a9a010fcd2d79a1ccae88b1d59e54fd2f009f4cf7"
START = ("ore", "archaeology", "split")
POLICIES = ("immediate", "listen", "quiet")
PEOPLE = ("Ref", "Rogue", "Artificer", "Fighter")


def evidence():
    src = "adventure/adventure-kftgv.json"
    ptr = "/adventureData/0/data/1/entries/"
    refs = {
        ptr + i: digest(read(src, ptr + i))
        for i in (
            "5",
            "6/entries/4",
            "6/entries/5",
            "7/entries/2/entries/10",
            "7/entries/2/entries/11",
            "7/entries/2/entries/14",
        )
    }
    require("007-01-004.players-map.webp" in str(read(src, ptr + "5")), "sketch")
    for i in (10, 11):
        require(
            "every 5 minutes" in str(read(src, ptr + "7/entries/2/entries/" + str(i))),
            "patrol frequency",
        )
    return {"source": src, "texts": refs, "sketch": SKETCH}


def build(work):
    base = gallery_wall.build(work)
    require(base.name == BASE, "wrong museum")
    files = opened(base)
    files["duty.json"] = encode(evidence())
    change(
        files,
        "museum.mjs",
        [
            ("end=14400", "end=21600"),
            ("seed=924,patrol='pair'", "seed=924,opening,sound,patrol='pair'"),
            (
                "installWatch({card,condition,patrol,",
                "installWatch({card,condition,patrol,opening,sound,",
            ),
            ("...watchRules.sense(z)", "...watchRules.sense(z,actorId)"),
            (
                "findings:room.letters,loan:",
                "duty:watchRules.duty,findings:room.letters,loan:",
            ),
            (
                "20:00 admission, 22:00 closing, exclusive midnight cutoff. The source gala starts earlier.",
                "18:00 gala, 20:00 closing, exclusive midnight cutoff.",
            ),
        ],
    )
    change(
        files,
        "museum_watch.mjs",
        [
            ("pulseStart = 9000", "pulseStart = 16200"),
            (
                "['ore','bay'],['bay','street']",
                "['ore','archaeology'],['ore','bay'],['bay','street']",
            ),
            (
                "  const entities=[...guards.map(id=>({kind:'passenger',id,zone:id+'-post'})),",
                """  const pair=g=>g==='ore-guard'||g==='ore-partner';
  const initial=g=>!pair(g)?g+'-post':h.opening==='split'?(g==='ore-guard'?'ore':'archaeology'):h.opening;
  const across=z=>z==='ore'?'archaeology':'ore';
  const duty=[],listen=new Map(),ear=new Map();
  const entities=[...guards.map(id=>({kind:'passenger',id,zone:initial(id)})),""",
            ),
            (
                "      const shift=h.patrol",
                """      if(pair(g)){
        duty.push([clock(),g,'post',at(g)]);
        order(g,'routine',across(at(g)),300);continue;
      }
      const shift=h.patrol""",
            ),
            (
                "    const next=to===homes[g]?g+'-post':homes[g];",
                """    if(pair(g)&&['ore','archaeology'].includes(to)){
      duty.push([clock(),g,s.phase,to]);
      const ticket=++serial,goal=across(to);
      stages.set(g,{phase:'routine',goal,ticket});
      later('guard-step',300,{g,ticket,to:goal});
      return;
    }
    const next=to===homes[g]?g+'-post':homes[g];""",
            ),
            (
                "  const paths=o=>",
                """  // Conditional acoustic model. Two moving sentries can be distinguished
  // at this one junction. A silent corridor is no proof that the hall is empty.
  action('listen-at-door',306,o=>o.visible.at==='bay'&&o.now>=close&&o.now+306<end?[{}]:[],{
    sourceRef:project,begin:()=>apply(),resolve:()=>apply(),apply(ctx){
      const id=ctx.actorId;
      if(ctx.phase==='begin'){listen.set(id,clock());return;}
      const start=listen.get(id);
      if(at(id)!=='bay'||clock()!==start+306)throw Error('missing listener');
      const changes=h.sound?duty.filter(([t,g,phase])=>phase==='routine'&&t>start&&t<=clock()):[];
      const heard=changes.length===2&&changes[0][0]===changes[1][0]&&changes.every(e=>e[3]==='archaeology');
      ear.set(id,{at:clock(),heard});listen.delete(id);
      duty.push([clock(),id,'listen',heard]);
    }
  });
  const paths=o=>""",
            ),
            ("  return {entities,berths,", "  return {duty,entities,berths,"),
            (
                "    sense(z){return {guards:",
                "    sense(z,id){return {lastSteps:ear.get(id)??null,guards:",
            ),
        ],
    )
    return seal(work, files)


def driver():
    s = gallery_driver.plan()
    for old, new in [
        (
            "  p.wait(close+x.delay);",
            """  p.wait(close);
  if(x.decision!=='immediate'){
    for(let window=0;window<2;window++){
      assert.ok(take(p,opener,'listen-at-door'));
      if(local(opener).lastSteps?.heard)break;
    }
  }
  route.departure=p.now();""",
        ),
        (
            " const h=openMuseum(q),p=h.player;",
            " const h=openMuseum({...q,sound:q.decision==='listen'}),p=h.player;",
        ),
        (
            " const info={q,route,",
            """ const cutoff=route.departure??r.at;
 const duty=r.duty.filter(e=>e[0]<=cutoff+150);
 const info={q,route,duty,""",
        ),
    ]:
        require(s.count(old) == 1, "unknown driver")
        s = s.replace(old, new)
    return s


def plans():
    for q in gallery_conditions.assignments():
        if not (
            q["subject"] in PEOPLE
            and q["kit"] == "class"
            and q["patrol"] == "pair"
            and q["otherWall"]
            and not q["delay"]
            and not q["glass"]
            and q["plan"] == "relay"
        ):
            continue
        # First four pre-registered openings from each of the two previous batches.
        if q["seed"] % 100 not in range(10, 14):
            continue
        for start in START:
            for policy in POLICIES:
                yield q | dict(opening=start, decision=policy)


def execute(root, n, limit=None):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    folder = root / "museum"
    folder.mkdir(exist_ok=True)
    bundle = build(root / "museum-code")
    script = root / "observe.mjs"
    if not script.exists():
        script.write_text(driver())
    require(script.read_text() == driver(), "old controller")
    stamp = digest(driver())
    missing = []
    for q in list(plans())[:limit]:
        path = folder / (digest(q) + ".json")
        if path.exists():
            row = json.loads(path.read_bytes())
            require(
                row["q"] == q
                and row["edition"] == bundle.name
                and row["driver"] == stamp,
                "mismatch",
            )
        else:
            missing.append(q)
    print(bundle.name, len(missing), flush=True)
    jobs = [
        Job(
            str(i),
            ["node", str(script), str(bundle), json.dumps(missing[i : i + 6])],
            timeout=150,
        )
        for i in range(0, len(missing), 6)
    ]
    for i in range(0, len(jobs), n * 3):
        for result in run_jobs(jobs[i : i + n * 3], n):
            if (
                result.error
                or result.timed_out
                or result.exitcode
                or result.stdout_truncated
            ):
                raise ValueError([result.key, result.error, result.stderr[:890]])
            group = [json.loads(x) for x in result.stdout.splitlines()]
            require(
                [r["q"] for r in group]
                == missing[int(result.key) : int(result.key) + 6],
                "lost watch",
            )
            for v in group:
                with (folder / (digest(v["q"]) + ".json")).open("xb") as stream:
                    stream.write(encode(v | dict(edition=bundle.name, driver=stamp)))
        if i % (n * 30) == 0:
            print(i, len(jobs), flush=True)


if __name__ == "__main__":
    execute(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        int(sys.argv[3]) if len(sys.argv) > 3 else None,
    )
