"""H8 staging, observation, exposed entry and paid withdrawal on the paired 1A routes."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import ascent_retry as extra
from . import turn_capture as cap
from . import turn_population as prior
from .chain_catalog import require
from .ritual_trials import load
from .validation import verify_bundle

HERE = Path(__file__).parent
BOOK = "adventure/ambush.mjs"
ARENA = cap.TURNS
STUDY = ("listen", "blind", "embers", "warm", "show", "direct", "silent")
LABELS = tuple((k, "regular") for k in STUDY if k != "direct") + (
    ("direct", "condition"),
    ("embers", "press"),
    ("listen", "press"),
    ("embers", "careful"),
)


def anchor(x):
    return next((m for m in x["trace"] if m["type"] == "breach"), None)


def inject(files):
    extra.install(files)
    files["adventure/niche_rules.mjs"] = (HERE / "niche_rules.mjs").read_bytes()
    files[BOOK] = (
        b"import {survey as inspectRim} from './niche_rules.mjs';\n" + files[BOOK]
    )
    cap.change(
        files,
        BOOK,
        [
            (
                "if(extended||light<=s.now+360",
                "if(!deal.additional||extended||light<=s.now+360",
            ),
            (
                "  localTask('cross-lip','movement',",
                """  for(const label of ['rim-hide','rim-listen','rim-peek']){
    localTask(label,'project:PaBTSO.1A.H8/'+label,id=>!!deal.rim&&
      staging?.head===id&&staging.shade&&held(striker)===id&&light>s.now&&
      staging.below[id]?.ready&&staging.below[id].depth===5,
      ()=>apply(),ctx=>record(label,{id:ctx.actorId,start:ctx.startedAt,feet:label==='rim-peek'?10:0}),6,'exclusive');
  }
  localTask('cross-lip','movement',""",
            ),
            (
                "['shaft-open','climb-aid-open'].includes(stopped)",
                "['shaft-open','climb-aid-open','rim-withdraw'].includes(stopped)",
            ),
        ],
    )
    text = files[BOOK].decode()
    low = text.index(
        "      const leave=s.now;", text.index("      // The final 5 ft is paid")
    )
    high = text.index("      record('breach',", low)
    files[BOOK] = (
        text[:low] + (HERE / "niche_approach.js.inc").read_text() + "\n" + text[high:]
    ).encode()
    cap.change(
        files,
        ARENA,
        [
            (
                "    custody,frontLog:",
                """    rimState:()=>({warning:roomState.warned||!!deal.alert,floor:data.floor.h8,
      guards:fighters('h8').filter(r=>!r.out).map(r=>({id:r.id,kind:r.name,at:r.xy.slice()}))}),
    custody,frontLog:""",
            ),
            (
                "    const flag=boss&&(roomState.warned||!!deal.alert),flank=",
                """    const knowsAmbush=i=>shaftState?.rim?.lead===ids[i]&&shaftState.rim.alert;
    const flag=boss&&(roomState.warned||!!deal.alert),flank=""",
            ),
            (
                "member?flag&&10+day.party[i].p.mod.Perception<14",
                "member?flag&&!knowsAmbush(i)&&10+day.party[i].p.mod.Perception<14",
            ),
            (
                "chief&&flag&&frame.boundary.round===1&&10+a.p.mod.Perception<14",
                "chief&&flag&&!knowsAmbush(i)&&frame.boundary.round===1&&10+a.p.mod.Perception<14",
            ),
            (
                "klarg&&flag&&rd===1&&10+day.party[t.i].p.mod.Perception<14",
                "klarg&&flag&&!knowsAmbush(t.i)&&rd===1&&10+day.party[t.i].p.mod.Perception<14",
            ),
        ],
    )
    cap.change(
        files,
        cap.LOG,
        [
            (
                "  return {q,survey:trip.survey",
                "  return {q,allocation:[],survey:trip.survey",
            )
        ],
    )
    cap.watch(files)
    cap.change(
        files,
        cap.LOG,
        [
            (
                "const {result}=during(q.seed,'1A',()=>run(q));",
                "const result=baseline?during(q.seed,'1A',()=>run(q)).result:null;",
            )
        ],
    )
    cap.change(
        files,
        cap.LOG,
        [
            (
                "for(const q of JSON.parse(requests)){",
                """import {writeFileSync,renameSync} from 'node:fs';
import {decide as prefer} from './niche_rules.mjs';
for(const {q,file,arms,baseline}of JSON.parse(requests)){""",
            ),
            (
                "    console.log(JSON.stringify(gzipSync(JSON.stringify(result)).toString('base64')));",
                """    const proof={baseline:baseline?result:null,arms:{},same:{}};
    for(const [mode,policy] of arms){
      const key=mode+'-'+policy;
      const alternate=Object.entries(proof.arms).find(([k,x])=>{
        const v=x.trace.find(t=>t.type==='rim-decision');
        if(!v||v.study.mode!==mode)return false;
        // A preference only enters the world via this one decision.
        return v.study.route==='contact'||(v.study.route==='back')===prefer(v.study.view,policy);
      });
      if(alternate){proof.same[key]=alternate[0];continue;}
      const x=during(q.seed,'1A',()=>run({...q,rim:{mode,policy}})).result;
      proof.arms[key]=x;
    }
    writeFileSync(file+'.writing',gzipSync(JSON.stringify(proof),{level:2}));
    renameSync(file+'.writing',file);""",
            ),
        ],
    )


def assemble(base, phase, root):
    old = prior.cap.old.road.old
    code = load(base, "links")[phase]
    src = base / "programs" / code
    verify_bundle(src, code)
    files = old.opened(src)
    inject(files)
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return old.seal(root / "programs", files)


def address(root, prog, key):
    return root / "records" / prog.name / (key + ".gz")


def extras():
    from . import turn_population_report as report

    return {
        t["receipt"]
        for t in report.rows("receipts")
        if t["mode"] == "more" and int(t["breach"])
    }


def panel():
    from .town_tables import seeds

    # Both blocks, all levels, both grids, both seats. Chosen by index,
    # before grouping by the outcome of either team's combat.
    return {
        k
        for block in ("A", "B")
        for i, k in enumerate(sorted(seeds[block]))
        if i % 4 == 1
    }


def select(home, stage):
    special = extras()
    subset = panel()
    for label, path, phase, rows in prior.original(home):
        picked = {}
        for key, x in rows.items():
            eligible = anchor(x)
            if stage == "extra":
                if key in special:
                    picked[key] = x
            elif (
                eligible
                and eligible["shade"]
                and ((x["q"]["seed"] in subset) == (stage == "sample"))
            ):
                picked[key] = x
        if picked:
            yield label, path, phase, picked


def scenarios(stage):
    require(stage in ("sample", "extra", "repeat"), "unknown phase")
    if stage == "repeat":
        return (("listen", "regular"), ("embers", "regular"))
    return LABELS


def run(home, root, n, stage):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external workers",
    )
    jobs = []
    arms = scenarios(stage)
    prior.scout.verified()
    for label, path, phase, picked in select(home, stage):
        program = assemble(path, phase, root)
        cmd = [
            *cap.runner.source.stone_days.NODE,
            str(program / cap.runner.source.HARNESS),
            str(program),
            "event",
        ]
        for key, x in picked.items():
            file = address(root, program, key)
            file.parent.mkdir(exist_ok=True, parents=True)
            if file.exists():
                continue
            q = dict(x["q"], additional=True) if stage == "extra" else x["q"]
            spec = {
                "q": q,
                "file": str(file),
                "arms": arms,
                "baseline": stage == "extra",
            }
            jobs.append(
                Job(
                    key,
                    [*cmd, json.dumps([spec])],
                    timeout=480,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        print(label, stage, len(picked), len(jobs), flush=True)
    for i in range(0, len(jobs), 144):
        for s in run_jobs(jobs[i : i + 144], n):
            require(
                not s.timed_out
                and not s.error
                and s.exitcode == 0
                and not s.stdout_truncated,
                f"{stage} {s.key} {s.error} {s.stderr.decode(errors='replace')[:1400]}",
            )
        print(stage, "progress", min(i + 144, len(jobs)), len(jobs), flush=True)
    print(stage, "complete", len(jobs), flush=True)


if __name__ == "__main__":
    for stage in sys.argv[4:]:
        run(Path(sys.argv[1]), Path(sys.argv[2]) / stage, int(sys.argv[3]), stage)
