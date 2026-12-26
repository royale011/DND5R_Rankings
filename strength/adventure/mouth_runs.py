"""Bounded H8 response. Start at the real exposed approach and keep every parent departure."""

import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import niche_play as base
from . import niche_report as previous
from .chain_catalog import require
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
CORE = (
    "listen",
    "noise",
    "wait",
    "tight",
    "aid",
    "advance",
    "edge",
    "muffled",
    "stay",
    "hurry",
    "correct",
    "react",
)
GROUPS = ("sample", "repeat", "roles", "wolf-roles", "wolf-sample", "extra")
STUDIES = dict(
    zip(GROUPS, ("base", "base", "roles", "wolf-roles", "wolf", "extra"), strict=True)
)


def install(files):
    turn, world = base.ARENA, base.BOOK
    change = base.cap.change
    files["adventure/mouth_commands.mjs"] = (HERE / "mouth_commands.mjs").read_bytes()
    files[turn] = (
        b"import {call,respond,vacancy,audible,warn} from './mouth_commands.mjs';\n"
        + files[turn]
    )
    change(
        files,
        turn,
        [
            (
                "    function hero(_,i,rd){",
                (HERE / "mouth_turn.js.inc").read_text()
                + "\n    function hero(_,i,rd){",
            ),
            (
                "      witness('own-movement',{id,speed:p.speed,position:arrived.has(id)?pc[i]:null});",
                """      witness('own-movement',{id,speed:p.speed,position:arrived.has(id)?pc[i]:null});
      if(onWatch(id,rd))return true;""",
            ),
            (
                "      const penalty=!!(t.below&&rung(t.id).dodge)||",
                "      const penalty=!!(crewMode&&t.id===lead&&rung(lead).covered&&able(sheet(lead))&&lit(r.xy))||!!(t.below&&rung(t.id).dodge)||",
            ),
            (
                "        if(!melee)r.spears--;",
                """        if(!melee)r.spears--;
        if(crewMode&&boss){
          attacks.add(r.id);
          announce('clash',r.id,t.below?summit:pc[t.i]);
          noteCall('strike',{id:t.id,guard:r.id,hit:roll.hit,below:!!t.below,covered:!!rung(t.id).covered,by:r.xy.slice(),atMouth:!!climber});
        }""",
            ),
            (
                "          if(queued&&rdBlocked()){",
                """          if(crewMode&&boss&&separate()){
            encounters[which].finished=false;return true;
          }
          if(queued&&rdBlocked()){""",
            ),
            ("      const climber=lipGuard(r);", "      let climber=lipGuard(r);"),
            (
                "      const bill=landing(deal.seed,id,depth,!!spell,why==='missed-descent');",
                """      const bill=landing(deal.seed,id,depth,!!spell,why==='missed-descent');
      if(crewMode&&why==='missed-descent'&&payDown.has(id)){
        const d=face(deal.seed,6,'crag-deal','fall','down',id,payDown.get(id));
        bill.faces=[d];bill.raw=d;bill.amount=spell?0:d;
        noteCall('descent-impact',{id,face:d,attempt:payDown.get(id),reduced:!!spell,damage:bill.amount});
      }""",
            ),
            (
                "      if(!climber&&heard(r))return true;",
                """      if(!climber&&heard(r))return true;
      if(crewMode&&boss&&!climber&&!standing().length&&ahead()&&rung(ahead()).exposed&&!guardAtLip()){
        const move=advance(r,summit,pace,0);
        climber=lipGuard(r);
        noteCall('approach-lip',{id:r.id,atMouth:!!climber,spent:move.used,pace,hp:r.e.hp});
        if(!climber||r.e.hp<=0)return true;
      }""",
            ),
            (
                "        if(!arrived.has(prior)){",
                """        if(!prior&&crewMode){
          noteCall('vacated',{id,stage});return true;
        }
        if(!arrived.has(prior)){""",
            ),
        ],
    )
    change(
        files,
        world,
        [
            (
                "        record('rim-decision',report);",
                """        if(deal.handcall){
          need(study.route==='contact','expected an interrupted look');
          via.brief=study.view.members;
        }
        record('rim-decision',report);""",
            ),
            (
                "    function reportBack(){",
                (HERE / "mouth_home.js.inc").read_text()
                + "\n    function reportBack(){",
            ),
            (
                "    if(!fight('h8')){",
                """    const tookCave=fight('h8');
    if(deal.handcall){
      for(const [id,amount] of Object.entries(npc.interior().downChecks??{})){
        climbs.set('down/'+id,amount);
      }
    }
    if(!tookCave){""",
            ),
            (
                "      const why=r.blocked?",
                """      if(deal.handcall&&r.exit)return end(leaveUnderCover(r));
      const why=r.blocked?""",
            ),
        ],
    )
    body = files[base.cap.LOG].decode()
    i = body.index("for(const {q,file,arms,baseline}of JSON.parse(requests)){")
    files[base.cap.LOG] = (
        body[:i]
        + """for(const {q,file,arms}of JSON.parse(requests)){
    try{
      const histories={};
      for(const handcall of arms)histories[handcall]=during(q.seed,'1A',()=>run({...q,handcall})).result;
      writeFileSync(file+'.writing',gzipSync(JSON.stringify(histories),{level:2}));
      renameSync(file+'.writing',file);
    }catch(e){throw Error(q.seed+' '+q.grid+' '+e.stack);}
}
"""
    ).encode()


def packages(old, work, groups=GROUPS):
    expected = {
        (x["study"], x["leaf"])
        for x in previous.rows("interrupted")
        if int(x["secondLook"])
    }
    registered = {(x["group"], x["leaf"]): x for x in previous.rows("sequence")}
    tool = base.cap.old.road.old
    seen = set()
    for group in groups:
        folder = old / "second" / group
        for bucket in sorted((folder / "records").iterdir()):
            selected = [
                file
                for file in sorted(bucket.glob("*.gz"))
                if (STUDIES[group], file.stem) in expected
            ]
            if not selected:
                continue
            source = folder / "programs" / bucket.name
            verify_bundle(source, bucket.name)
            files = tool.opened(source)
            install(files)
            (work / "programs").mkdir(parents=True, exist_ok=True)
            program = tool.seal(work / "programs", files)
            for f in selected:
                rec = registered[group, f.stem]
                orig = json.loads(gzip.decompress(f.read_bytes()))["arms"][
                    "embers-regular"
                ]
                require(
                    (STUDIES[group], f.stem) not in seen
                    and rec["program"] == bucket.name
                    and rec["reordered"] == digest(orig),
                    "wrong approach",
                )
                seen.add((STUDIES[group], f.stem))
                yield group, f.stem, orig, program
    require(
        seen == {k for k in expected if k[0] in {STUDIES[g] for g in groups}},
        "missing start",
    )


def filename(work, group, prog, key):
    return work / "results" / group / prog.name / (key + ".gz")


def run(old, root, n, pilot):
    require(
        1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()),
        "external workers",
    )
    previous.verified()
    tasks = []
    used = {}
    for group, key, x, prog in packages(old, root):
        file = filename(root, group, prog, key)
        file.parent.mkdir(parents=True, exist_ok=True)
        if pilot and used.get(group, 0) >= 3:
            continue
        used[group] = used.get(group, 0) + 1
        if file.exists():
            continue
        specs = {"file": str(file), "q": x["q"], "arms": CORE}
        cmd = [
            *base.cap.runner.source.stone_days.NODE,
            str(prog / base.cap.runner.source.HARNESS),
            str(prog),
            "event",
            json.dumps([specs]),
        ]
        tasks.append(
            Job(group + "/" + key, cmd, timeout=420, env={"UV_THREADPOOL_SIZE": "1"})
        )
    print(used, len(tasks), flush=True)
    for i in range(0, len(tasks), 64):
        results = run_jobs(tasks[i : i + 64], n)
        for p in results:
            require(
                not p.error
                and not p.timed_out
                and p.exitcode == 0
                and not p.stdout_truncated,
                f"{p.key}: {p.error} {p.stderr.decode(errors='replace')[:1900]}",
            )
        print("finished", min(len(tasks), i + 64), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), "pilot" in sys.argv)
