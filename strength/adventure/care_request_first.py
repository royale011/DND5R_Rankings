"""Early H6 requests. Eligible before leaving the den, never selected by climbing results."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from strength.adventure import den_reentry_choice as decision
from strength.adventure import den_reentry_hooks as hooks
from strength.adventure import mouth_runs as parent
from strength.adventure import niche_second as second
from strength.adventure.chain_catalog import require
from strength.adventure.convoy_edition import change
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import care_request_edition as ed
from . import care_request_runs as methods


def setup(root, path, phase):
    main = parent.base
    template = main.assemble(path, phase, root / "scout")
    source = second.binding(template, root / "observation", False)
    tool = main.cap.old.road.old
    files = tool.opened(source)
    parent.install(files)
    hooks.install(files)
    change(files, main.BOOK, [("      const route=tryAgain(view);", decision.ACTION)])
    ed.patch(files)
    decisionText = ed.source("care_request_talk.js.inc")
    request = decisionText[
        decisionText.index("      const ours=") : decisionText.index(
            "      const facts={word"
        )
    ]
    # A possibility of outside treatment changes neither who was at the
    # first meeting nor the route already chosen under the first bargain.
    request = request.replace(
        "audience:frontDesk()", "audience:groupAt('h6')&&meeting()"
    )
    change(
        files,
        main.BOOK,
        [
            (
                "    const checkpoint=npc.status(),terms=",
                """    function earlyCare(){
      const reduced=false,word='continue';
"""
                + request
                + """
      const facts={spell:lifesaver(),held:committed()};
      record('care-decision',{facts,order:'first',support:assistance.notice});
    }
    const checkpoint=npc.status(),terms=""",
            ),
            (
                "    if(deal.potion){",
                """    if(deal.care.consent!=='none')earlyCare();
    if(deal.potion){""",
            ),
            ("      const assess=deal.rim;", "      let assess=deal.rim;"),
            (
                "      const peek=dim||assess?.mode==='show';",
                "      let peek=dim||assess?.mode==='show';",
            ),
            (
                """        }else need(!signal.growl&&(signal.members.filter(t=>t.fit).length<3||
            !signal.members.some(t=>t.aid)),'should end after the listen');
        need(step(head,'rim-hide'),'unpaid Hide');""",
                """        }else if(signal.growl||signal.members.filter(t=>t.fit).length>=3&&signal.members.some(t=>t.aid)){
          assess={mode:'listen',policy:'regular'};peek=false;
        }
        if(peek)need(step(head,'rim-hide'),'unpaid Hide');""",
            ),
            (
                "        if(deal.handcall){\n          need(retrace||study.route==='contact'",
                """        if(!retrace&&study.route==='contact')deal.handcall='listen';
        if(deal.handcall){
          need(retrace||study.route==='contact'""",
            ),
        ],
    )
    change(
        files,
        main.ARENA,
        [
            ("!boss||!deal.again||!deal.care", "!boss||!deal.care"),
            (
                "    if(crewMode)roomState.calls=moves;",
                "    if(crewMode||deal.aidOwner)roomState.calls=moves;",
            ),
        ],
    )
    (root / "programs").mkdir(exist_ok=True, parents=True)
    return tool.seal(root / "programs", files)


def eligibility(x):
    rest = next((t for t in x["trace"] if t["type"] == "short-rest"), None)
    if not rest:
        return ""
    party = rest["group"]
    if party[1][1]:
        return "no-cleric"
    if not any(party[1][3]):
        return "spent"
    return ""


def inputs(home, root):
    roster = parent.base.prior.selected()
    for label, path, phase, rows in parent.base.prior.original(home):
        folder = None
        for stamp, x in rows.items():
            reason = eligibility(x)
            if not reason:
                continue
            if not folder:
                folder = setup(root, path, phase)
            require(
                any(t["type"] == "terms" for t in x["trace"]) and not x["q"]["potion"],
                "wrong meeting",
            )
            v = roster[stamp]
            dest = root / "results" / folder.name / (stamp + ".gz")
            yield v, folder, reason, x, dest


def alternatives():
    return {
        "same": methods.policy("none"),
        "slow": methods.policy() | {"slow": True},
        **{
            k: methods.POLICIES[k]
            for k in ("decline", "hostile", "carry", "keep", "here")
        },
    }


def run(home, root, n, pilot=False):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external only",
    )
    jobs = []
    count = Counter()
    for v, folder, reason, x, d in inputs(home, root):
        k = v["level"], v["grid"], v["side"], reason
        if pilot and count[k] >= 1:
            continue
        count[k] += 1
        if d.exists():
            require(
                json.loads(gzip.decompress(d.read_bytes())).keys()
                == alternatives().keys(),
                "stale",
            )
            continue
        d.parent.mkdir(parents=True, exist_ok=True)
        q = x["q"] | {"rim": {"mode": "embers", "policy": "regular"}}
        cmd = [
            *parent.base.cap.runner.source.stone_days.NODE,
            str(folder / parent.base.cap.runner.source.HARNESS),
            str(folder),
            "event",
            json.dumps([{"q": q, "file": str(d), "arms": alternatives()}]),
        ]
        jobs.append(Job(d.stem, cmd, timeout=420, env={"UV_THREADPOOL_SIZE": "1"}))
    require(pilot or sum(count.values()) == 868, "shifted roster")
    print(len(jobs), dict(count), flush=True)
    problems = 0
    for i in range(0, len(jobs), 64):
        for result in run_jobs(jobs[i : i + 64], n):
            if (
                result.error
                or result.timed_out
                or result.exitcode
                or result.stdout_truncated
            ):
                if problems < 5:
                    print(
                        result.key,
                        result.stderr.decode(errors="replace")[:1200],
                        flush=True,
                    )
                problems += 1
        print(min(i + 64, len(jobs)), len(jobs), problems, flush=True)
        require(problems < 12, "repeated error")
    require(not problems, "missing episodes")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), "pilot" in sys.argv)
