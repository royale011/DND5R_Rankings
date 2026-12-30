"""Diagnose which member or bonus moved the thirteen-level portal check."""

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

CONTROL = (
    "legacy",
    "declared",
    "guard",
    "guide",
    "arcana",
    "exceptArcana",
    "train",
    "bonuses",
)


def build(root):
    packet = paired.read(root / "packets/99-13.gz")
    home, q = fixed.kit(root, packet, "after")
    dest = root / "diagnosis"
    runtime = dest / "runner"
    if not runtime.exists():
        shutil.copytree(home, runtime)
    fixed.validate(home)
    code = (home / cc.DRIVER).read_text()
    code = replace(
        code,
        "return spec.helperMode==='legacy'?helper:companionSkills(helper);",
        """const fresh=companionSkills(helper);
      switch(spec.helperMode){
      case 'legacy':return helper;
      case 'declared':return fresh;
      case 'guard':return j==='Guard'?fresh:helper;
      case 'guide':return j==='Guide'?fresh:helper;
      case 'train':return {...helper,trained:fresh.trained};
      case 'bonuses':return {...fresh,trained:helper.trained};
      case 'arcana':return {...helper,mod:{...helper.mod,Arcana:fresh.mod.Arcana}};
      case 'exceptArcana':return {...fresh,mod:{...fresh.mod,Arcana:helper.mod.Arcana}};
      default:throw Error('unsupported');
      }""",
    )
    anchor = "const sums=[],paths=[],costs={};"
    code = replace(
        code, anchor, "if(spec.testPlan!=null)policy=spec.testPlan;" + anchor
    )
    (runtime / cc.DRIVER).write_text(code)
    return runtime, dest, q


def one(runtime, spec, arm):
    jobs = [
        dict(j, helperMode=arm, testPlan=a)
        for j in spec["jobs"]
        if j["task"] == 13 and j["team"] == "bard"
        for a in (None, 0, 3)
    ]
    output = cc.invoke(runtime, {**spec, "jobs": jobs})
    selected = []
    for j, r in zip(jobs, output, strict=True):
        x = fixed.extract(j, r)["reference"]
        selected.append([arm, j["testPlan"], j["seed"], x["policy"], x["metrics"]])
    return selected


def run(root, out):
    _engine, _target, _q = build(root)
    jobs = [
        Job(
            arm, [sys.executable, "-B", __file__, str(root), arm, "worker"], timeout=360
        )
        for arm in CONTROL
    ]
    rows = []
    for r in run_jobs(jobs, 6):
        require(
            not r.exitcode and not r.error and not r.timed_out,
            r.stderr.decode(errors="replace")[-512:],
        )
        rows += json.loads(r.stdout)
    rows.sort(key=lambda v: (v[0], -1 if v[1] is None else v[1], v[2]))
    require(
        len(rows) == 48 and len({tuple(r[:3]) for r in rows}) == 48,
        "incomplete conditions",
    )
    cases = json.loads((root / "inspection.json").read_bytes())
    for k, trial, seed, choice, metrics in rows:
        if k in ("legacy", "declared"):
            [base] = [
                r for r in cases if (r[0], r[1], r[2], r[3]) == (13, k, choice, seed)
            ]
            require(
                base[4] == metrics[0] * 100 and base[6] == metrics[1:6],
                "changed reference",
            )
    out.write_bytes(encode({"events": rows, "rankEligible": False}))
    for mode in CONTROL:
        print(
            mode,
            [
                round(sum(r[4][0] * 50 for r in rows if r[0] == mode and r[1] == p), 4)
                for p in (0, 3, None)
            ],
        )


if __name__ == "__main__":
    base = Path(sys.argv[1])
    if len(sys.argv) == 4:
        _, request = fixed.kit(base, paired.read(base / "packets/99-13.gz"), "after")
        print(json.dumps(one(base / "diagnosis/runner", request, sys.argv[2])))
    else:
        run(base, Path(sys.argv[2]))
