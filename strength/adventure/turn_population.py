"""Whole 1A cohort. Reopen only a reachable H6 treatment or a known climb stop."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import ascent_retry as extra
from . import scout_report as scout
from . import turn_capture as cap
from . import turn_delay as delay
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle


def install(files):
    cap.change(
        files,
        cap.LOG,
        [
            (
                "  return {q,survey:trip.survey,",
                "  return {q,allocation:[],survey:trip.survey,",
            )
        ],
    )
    cap.watch(files)
    delay.patch(files)
    extra.install(files)
    cap.change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "if(extended||light<=s.now+360",
                "if(!deal.additional||extended||light<=s.now+360",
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
function exercise(x){
  const d=x.retreat;
  if(!d||d.reason!=='shaft-open')return false;
  const last=x.trace.findLast(t=>t.type==='shaft'&&t.direction==='up');
  return !!last.damage&&last.attempt===x.q.retries+1&&d.before[['wizard','cleric','warlock','rogue'].indexOf(last.who)][0]>3;
}
for(const {q,file} of JSON.parse(requests)){""",
            ),
            (
                """    console.log(JSON.stringify(gzipSync(JSON.stringify(result)).toString('base64')));""",
                """    function next(change){return during(q.seed,'1A',()=>run({...q,...change})).result;}
    const trials={first:result};
    if(result.turnLedger.some(a=>a.name==='h6'&&a.turns.some(t=>t.spells.some(w=>w[1]==='Healing Word')))){
       const waited=next({skipWord:'h6'});
       if(waited.deferred)trials.wait=waited;
       else {
        const {q:a,...x}=result,{q:b,...y}=waited;
        assert.deepEqual(x,y);
       }
    }
    if(exercise(result))trials.more=next({additional:true});
    if(trials.wait&&exercise(trials.wait))trials.both=next({skipWord:'h6',additional:true});
    writeFileSync(file+'.writing',gzipSync(JSON.stringify(trials),{level:2}));
    renameSync(file+'.writing',file);""",
            ),
        ],
    )


def selected():
    rows = [
        x
        for x in scout.rows("leaves")
        if x["method"] == "standard" and x["loss"] in ("", "empty")
    ]

    def key(x):
        return x["seed"], x["grid"], x["level"], x["side"]

    corrected = {key(x) for x in rows if int(x["reverse"])}
    return {
        x["receipt"]: x for x in rows if int(x["corrected"]) == int(key(x) in corrected)
    }


def might(x):
    if extra.case(x):
        return True
    den = next((t for t in x["marks"] if t["label"] == "den"), None)
    if not den:
        require(not x["h6"], "unstamped den")
        return False
    return any(w[0] >= den["at"] and w[2] == "Healing Word" for w in x["cost"])


def original(home):
    roots = selected()
    header = json.loads((scout.PUBLIC / "evidence.json").read_bytes())
    for label, pin in sorted(header["blocks"].items(), reverse=True):
        if "standard/" not in label:
            continue
        tag, phase = label.split("/")[-2:]
        path = (
            home / "arcs" / "standard" / tag
            if label.startswith("arcs/")
            else scout.review.options.folder(home, tag)
        )
        raw = load(path, phase)
        require(
            len(raw) == pin[0]
            and digest(raw) == pin[1]
            and load(path, "links")[phase] == pin[2],
            "unverified parent",
        )
        rows = {}
        for x in raw:
            h = digest(x)
            if h in roots:
                roots.pop(h)
                rows[h] = x
        if rows:
            yield label, path, phase, rows
    require(not roots, "incomplete whole-day sample")


def build(path, phase, root, label):
    code = load(path, "links")[phase]
    base = path / "programs" / code
    verify_bundle(base, code)
    old = cap.old.road.old
    files = old.opened(base)
    install(files)
    (root / "programs").mkdir(exist_ok=True, parents=True)
    program = old.seal(root / "programs", files)
    return program


def dest(root, program, key):
    return root / "samples" / program.name / (key + ".gz")


def run(home, root, n, limit=False):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external physical workers",
    )
    root.mkdir(exist_ok=True, parents=True)
    scout.verified()
    total = 0
    for label, path, phase, rows in original(home):
        selected = {k: x for k, x in rows.items() if might(x)}
        if not selected:
            continue
        program = build(path, phase, root, label)
        jobs = []
        for key, x in selected.items():
            f = dest(root, program, key)
            f.parent.mkdir(exist_ok=True, parents=True)
            if not f.exists():
                jobs.append({"file": str(f), "q": x["q"]})
        if limit:
            jobs = jobs[:2]
        print(label, len(selected), len(jobs), flush=True)
        cmd = [
            *cap.runner.source.stone_days.NODE,
            str(program / cap.runner.source.HARNESS),
            str(program),
            "event",
        ]
        requests = [
            Job(
                str(i),
                [*cmd, json.dumps(jobs[i : i + 2])],
                timeout=360,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
            for i in range(0, len(jobs), 2)
        ]
        count = 0
        for stamp in run_jobs(requests, n) if requests else []:
            require(
                not stamp.timed_out
                and not stamp.error
                and stamp.exitcode == 0
                and not stamp.stdout_truncated,
                f"whole {label} {stamp.key} {stamp.error} {stamp.stderr.decode(errors='replace')[:1700]}",
            )
            count += 1
            if not count % 72:
                print(label, "progress", count * 2, flush=True)
        require(
            count == len(requests) and all(Path(x["file"]).is_file() for x in jobs),
            "missing replay",
        )
        verify_bundle(program, program.name)
        total += len(jobs)
    print("done", total, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), "pilot" in sys.argv)
