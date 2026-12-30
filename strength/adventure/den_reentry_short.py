"""With one fewer traveller, compare an observed absence to a delivered report.
No three-person continuation is pooled with the four-person cohort.
"""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import captive_report, junction_revisit
from strength.adventure import mouth_report as prior
from strength.adventure import mouth_runs as parent
from strength.adventure.chain_catalog import require
from strength.adventure.convoy_edition import change
from strength.adventure.validation import digest, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import den_reentry_hooks as hooks

ARMS = {
    "quiet": {},
    "volunteer": {"told": True},
    "told": {"relay": True},
    "ask": {"cautious": True},
    "prove": {"told": True, "insist": True},
}


def programs(folder, work):
    verify_bundle(folder, folder.name)
    tool = parent.base.cap.old.road.old
    files = tool.opened(folder)
    hooks.install(files)
    change(
        files,
        "adventure/fork_policy.mjs",
        [
            ("capable===4", "capable===3"),
            (
                "report,proof,injury=false",
                "report,proof,injury=false,missing=false,cautious=false",
            ),
            (
                "  if(earlierLosses<2",
                "  if(missing&&(failed||cautious))return 'hesitant';\n  if(earlierLosses<2",
            ),
        ],
    )
    change(
        files,
        parent.base.BOOK,
        [
            (
                "      const view={leader:here.chief",
                """      const priorCrew=log.find(t=>t.type==='leg'&&t.from==='h6').ids;
      const back=mobile().filter(k=>able(actor(k))&&at(k)==='h6');
      const absent=priorCrew.filter(id=>!back.includes(id));
      record('presence',{priorCrew,back,absent});
      const view={missing:!!absent.length,cautious:!!retrace.plan.cautious,leader:here.chief""",
            ),
            (
                "      const route=tryAgain(view);",
                "      const route=word==='hold'&&!plan.insist?'home':tryAgain(view);",
            ),
            (
                "if(held(striker)!=='cleric'&&!step",
                "if(able(actor('cleric'))&&held(striker)!=='cleric'&&!step",
            ),
            (
                "      const leave=report?.edge?.from??s.now;",
                """      if(retrace&&!via.brief)via.brief=order.map(id=>({id,fit:2*actor(id).hp>equipped(id).hp,
              aid:id==='cleric'&&actor(id).slots[0]>0&&actor(id).prepared.has('Healing Word')}));
      const leave=report?.edge?.from??s.now;""",
            ),
        ],
    )
    (work / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(work / "programs", files)


def cohort():
    records = captive_report.data(junction_revisit.PUBLIC / "routes.csv.gz")
    candidates = [
        v
        for v in records
        if v["mode"] == "listen"
        and v["prior"] == "1"
        and v["restHere"] == "1"
        and v["capable"] == "3"
    ]
    require(
        len(candidates) == 18
        and all(r["window"] == "0" and r["life"].count("D") == 1 for r in candidates),
        "not an independent probe",
    )
    return candidates


def teams(home, root):
    versions = {(t["group"], t["leaf"]): t["version"] for t in prior.rows("cases")}
    known = {}
    for v in cohort():
        code = versions[v["group"], v["leaf"]]
        original = home / "programs" / code
        if code not in known:
            known[code] = programs(original, root)
        folder = known[code]
        path = parent.filename(home, v["group"], original, v["leaf"])
        x = json.loads(gzip.decompress(path.read_bytes()))[v["mode"]]
        require(digest(x) == v["archive"], "not the credited outcome")
        yield v, x, folder, root / "results" / folder.name / (v["leaf"] + ".gz")


def plans():
    return {
        k + "-" + str(j): v | {"repeat": j}
        for k, v in ARMS.items()
        for j in range(1, 9)
    }


def run(home, root, n):
    require(not root.resolve().is_relative_to(ROOT) and 1 <= n <= 16, "external only")
    requests = []
    for t, base, folder, path in teams(home, root):
        if path.exists():
            continue
        args = {"q": base["q"], "file": str(path), "arms": plans()}
        path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            *parent.base.cap.runner.source.stone_days.NODE,
            str(folder / parent.base.cap.runner.source.HARNESS),
            str(folder),
            "event",
            json.dumps([args]),
        ]
        requests.append(
            Job(t["leaf"], cmd, timeout=540, env={"UV_THREADPOOL_SIZE": "1"})
        )
    failures = 0
    for result in run_jobs(requests, n):
        if (
            result.error
            or result.timed_out
            or result.exitcode
            or result.stdout_truncated
        ):
            print(result.key, result.stderr.decode(errors="replace")[:1350], flush=True)
            failures += 1
    print(len(requests), failures, flush=True)
    require(not failures, "incomplete short patrol")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
