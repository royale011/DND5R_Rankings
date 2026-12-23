"""A positive answer does not require the visitors to continue fighting.

No change before Yeemik replies. A second independent decision uses only
the party's own observed losses and current emergency options.
"""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import mouth_runs as base
from strength.adventure.chain_catalog import require
from strength.adventure.convoy_edition import change
from strength.adventure.validation import verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import den_reentry_aid as care
from . import den_reentry_proof as proof
from . import den_reentry_short as short

ACTION = """      const initial=log.find(t=>t.type==='leg'&&t.from==='h6').ids;
      const reduced=initial.some(name=>!mobile().includes(name));
      const recovery=ids.filter(id=>able(actor(id))&&
        (held('red-a')===id||held('red-b')===id||held('chief-draught')===id));
      const unsupported=reduced&&!view.healer&&!recovery.length;
      record('own-decision',{initial,reduced,people:mobile(),recovery,healer:view.healer,unsupported,
        terms:word,reason:unsupported?'no-emergency-support':'same-plan'});
      const route=unsupported||word==='hold'&&!plan.insist?'home':tryAgain(view);"""


def edition(parent, work):
    tool = base.base.cap.old.road.old
    verify_bundle(parent, parent.name)
    files = tool.opened(parent)
    change(
        files,
        base.base.BOOK,
        [
            ("        if(!goWest())return end('repeat-west-open');", care.PATCH),
            (
                "      const route=word==='hold'&&!plan.insist?'home':tryAgain(view);",
                ACTION,
            ),
        ],
    )
    (work / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(work / "programs", files)


def cases(seed, work, dest):
    overlay = {
        c["leaf"]: json.loads(gzip.decompress(path.read_bytes()))
        for c, _, _, path in care.selections(work, "short", work / "rescue")
    }
    for c, old, folder, raw in short.teams(seed, work / "short"):
        # At the first departure the party genuinely had one more member.
        # Do not condition on reaching H6 or rolling a successful check.
        if len(proof.select(old["trace"], "leg")[0]["ids"]) != 4:
            continue
        out = edition(folder, dest)
        prior = json.loads(gzip.decompress(raw.read_bytes()))
        prior.update(overlay.get(c["leaf"], {}))
        chosen = {
            k: x for k, x in prior.items() if k.startswith(("quiet-", "volunteer-"))
        }
        require(len(chosen) == 16, "different plans")
        yield c, out, chosen, dest / "results" / out.name / (c["leaf"] + ".gz")


def run(seed, work, dest):
    require(not dest.resolve().is_relative_to(ROOT), "external only")
    jobs = []
    for row, folder, table, path in cases(seed, work, dest):
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        q = {k: v for k, v in next(iter(table.values()))["q"].items() if k != "fork"}
        args = {
            "q": q,
            "file": str(path),
            "arms": {k: t["q"]["fork"] for k, t in table.items()},
        }
        cmd = [
            *base.base.cap.runner.source.stone_days.NODE,
            str(folder / base.base.cap.runner.source.HARNESS),
            str(folder),
            "event",
            json.dumps([args]),
        ]
        jobs.append(Job(row["leaf"], cmd, timeout=360, env={"UV_THREADPOOL_SIZE": "1"}))
    for v in run_jobs(jobs, 4):
        require(
            not v.error
            and not v.timed_out
            and not v.exitcode
            and not v.stdout_truncated,
            str(v.key) + v.stderr.decode(errors="replace")[:1100],
        )
    print(len(jobs), flush=True)


def independent(seed, work, small):
    from . import den_reentry_proof as verify
    from . import grid_policy
    from .turn_road_review import previous
    from .validation import digest

    by = {(v["leaf"], v["trial"], int(v["copy"])): v for v in small["records"]}
    output = []
    seen = {g: {} for g in grid_policy.MODES}
    for c, folder, before, path in cases(seed, work, work / "decision"):
        group = json.loads(gzip.decompress(path.read_bytes()))
        require(set(group) == set(before), "incomplete elective withdrawal")
        for arm, t in group.items():
            old = before[arm]
            label, i = arm.split("-")
            parent = by[c["leaf"], label, int(i)]
            require(parent["stamp"] == digest(old), "unpaired")
            event = verify.event(t["trace"], "own-decision")
            view = verify.event(old["trace"], "second-choice")
            if not view:
                require(t == old, "changed events before arrival")
            else:
                earlier = t["trace"][: t["trace"].index(event)]
                require(
                    earlier == old["trace"][: old["trace"].index(view)]
                    and view["view"]["word"] == event["terms"] == parent["assent"]
                    and event["initial"] == verify.select(t["trace"], "leg")[0]["ids"]
                    and event["reduced"]
                    and set(event["people"]) == {"wizard", "warlock", "rogue"}
                    and not event["recovery"]
                    and not view["view"]["healer"]
                    and not event["healer"]
                    and event["unsupported"],
                    "changed evidence or choice",
                )
                require(
                    t["turnLedger"] == old["turnLedger"][: len(t["turnLedger"])]
                    and t["cost"] == [v for v in old["cost"] if v[0] < event["time"]]
                    and t["rest"] == old["rest"]
                    and t["receipts"] == old["receipts"]
                    and t["west"] == old["west"]
                    and t["westHistory"] == old["westHistory"]
                    and t["parley"] == "declined-home"
                    and not t["delivered"],
                    "different communication prefix",
                )
            require(
                t["legs"][-1]["at"] == t["cut"] <= verify.CLOCK
                and t["legs"][-1]["to"] == "village"
                and t["legs"][-1]["spent"] == 26400,
                "assumed safety",
            )
            state = previous.book.day.status(t)
            require(
                state == c["life"]
                and t["cargo"] == old["cargo"]
                and not t["rankEligible"],
                "lost goods or travelling seats",
            )
            g = c["grid"]
            seen[g][c["level"], c["seed"], c["side"], arm] = [
                t["legs"][-2:],
                old["west"]["positions"] == t["west"]["positions"],
            ]
            output.append(
                {
                    k: parent[k]
                    for k in (
                        "leaf",
                        "level",
                        "grid",
                        "side",
                        "seed",
                        "trial",
                        "copy",
                        "met",
                        "response",
                        "assent",
                        "route",
                        "life",
                        "hostage",
                        "stamp",
                    )
                }
                | {
                    "program": folder.name,
                    "saved": state,
                    "trigger": int(bool(event)),
                    "arrived": t["cut"],
                    "new": digest(t),
                    "receipt": json.dumps(
                        {"choice": event, "legs": t["legs"][-3:]},
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                }
            )
    require(len(output) == 64, "missing consultation")
    keys = sorted(set().union(*(q.keys() for q in seen.values())))

    def check(_, key, item):
        if not item:
            return
        legs, identical = item
        grid_policy.consistent(
            identical
            and [z["seconds"] for z in legs] == [6000, 14400]
            and [z["to"] for z in legs] == ["junction", "village"],
            "unpaid revisit",
        )

    return output, grid_policy.choose(
        {g: {k: q.get(k) for k in keys} for g, q in seen.items()}, check
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
