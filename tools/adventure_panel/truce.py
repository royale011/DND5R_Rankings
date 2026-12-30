"""4B. Diagnostic skill substitutions, with the original full screening and confirmation budgets."""

import json
import shutil
import sys
from pathlib import Path

import fixed
import paired
from milestones import replace

from strength.adventure import companion_days as cc
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

MODES = ("legacy", "declared", "talk", "exceptTalk", "guardTalk", "guideTalk")


def trial(root, ix, lv):
    p = paired.read(root / f"packets/{ix:02}-{lv:02}.gz")
    h, q = fixed.kit(root, p, "after")
    jobs = [
        dict(job, helperMode=mode)
        for job in q["jobs"]
        if job["task"] == 16
        for mode in MODES
    ]
    answers = cc.invoke(root / "truce" / h.name, {**q, "jobs": jobs})
    known = {}
    for k in ("after", "onlyRules"):
        r = paired.read(root / f"data/{ix:02}-{lv:02}-{k}.gz")
        for d, t, s, v in r["results"]:
            if d == 16:
                known[k, t, s] = next(iter(v.values()))
    out = []
    for j, v in zip(jobs, answers, strict=True):
        role = j["seats"][0]
        read = fixed.extract(j, v)[role]
        team, seed, mode = j["team"], j["seed"], j["helperMode"]
        if mode in MODES[:2]:
            base = known["after" if mode == "declared" else "onlyRules", team, seed]
            require(
                read == {k: v for k, v in base.items() if k != "values"},
                "different reference",
            )
        out.append(
            [p["name"], lv, team, seed, mode, read["policy"], read["metrics"][:6]]
        )
    return out


def run(root, out):
    jobs = []
    for ix in [14, 15, 99]:
        p = paired.read(root / f"packets/{ix:02}-17.gz")
        home = root / "revision" / p["after"]
        target = root / "truce" / home.name
        fixed.validate(home)
        if not target.exists():
            shutil.copytree(home, target)
        code = replace(
            (home / cc.DRIVER).read_text(),
            "return spec.helperMode==='legacy'?helper:companionSkills(helper);",
            """const fresh=companionSkills(helper);
    const old=helper.mod.Persuasion,value=fresh.mod.Persuasion;
    const shift={...helper,mod:{...helper.mod,Persuasion:value}};
    switch(spec.helperMode){
    case 'legacy':return helper;
    case 'declared':return fresh;
    case 'talk':return shift;
    case 'exceptTalk':return {...fresh,mod:{...fresh.mod,Persuasion:old}};
    case 'guideTalk':return j==='Guide'?shift:helper;
    case 'guardTalk':return j==='Guard'?shift:helper;
    default:throw Error('unsupported control');
    }""",
        )
        (target / cc.DRIVER).write_text(code)
        for lv in range(17, 21):
            jobs.append(
                Job(
                    f"{ix}-{lv}",
                    [sys.executable, "-B", __file__, str(root), str(ix), str(lv)],
                    timeout=900,
                )
            )
    rows = []
    for r in run_jobs(jobs, 5):
        require(
            not r.error and not r.timed_out and not r.exitcode,
            r.stderr.decode(errors="replace")[-620:],
        )
        rows.extend(json.loads(r.stdout))
    require(len(rows) == 288, "lost trials")
    for k in [paired.PEOPLE[v] for v in (14, 15, 99)]:
        print(
            k,
            [
                round(
                    sum(r[6][0] * 100 for r in rows if r[0] == k and r[4] == m) / 16, 4
                )
                for m in MODES
            ],
        )
    out.write_bytes(encode({"rows": sorted(rows), "rankEligible": False}))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        print(json.dumps(trial(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))))
    else:
        run(*map(Path, sys.argv[1:]))
