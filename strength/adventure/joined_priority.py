"""Counterfactual targeting after personally witnessing the hostile area effect."""

import argparse
from pathlib import Path

from . import joined_trials as baseline
from .cove_eye_edition import install
from .live_pilot import HERE, sha
from .validation import digest


def schedule():
    for q in baseline.schedule():
        if q["variant"] not in ("follow", "stride"):
            continue
        yield {**q, "variant": "focus" if q["variant"] == "follow" else "focus-step"}


def scripts():
    return baseline.scripts()


def child(base):
    files = baseline.native.files(base)
    policy = "adventure/icecrown_finish_policy.mjs"
    install(
        files,
        policy,
        [
            (
                "const backupPlan=support(api,attack,foeIds);",
                """const saw=new Set();
    // Do not infer allegiance from an unrevealed name, a future order or a target's HP.
    const prioritise=(id,list)=>{
      if(z(id)!==F1||!saw.has(id)||!list.includes(S))return list;
      const first=list[0];if(first===S)return list;
      log('retarget',{id,from:first,to:S,feet:dist(id,S)});
      return [S,...list.filter(f=>f!==S)];
    };
    const backupPlan=support(api,attack,foeIds,prioritise);""",
            ),
            (
                "target=foeIds().find(f=>visible(id,f,320))",
                "target=prioritise(id,foeIds().filter(f=>visible(id,f,320)))[0]",
            ),
            (
                "target=foeIds().find(f=>visible(id,f,120))",
                "target=prioritise(id,foeIds().filter(f=>visible(id,f,120)))[0]",
            ),
            (
                "const surge=(center,targets)=>{",
                """const surge=(center,targets)=>{
       if(z(id)===F1)for(const t of ids)if(able(t)&&visible(t,id,120))saw.add(t);""",
            ),
        ],
    )
    install(
        files,
        "adventure/joined_support.mjs",
        [
            ("support(api, attack, foes)", "support(api, attack, foes, prioritise)"),
            ("const target = foes()", "const target = prioritise(id,foes()"),
            ("space.distance(id, b))[0]", "space.distance(id,b)))[0]"),
        ],
    )
    return baseline.native.seal(base.parent, files)


def build(root):
    return {k: child(p) for k, p in baseline.build(root).items()}


def label():
    return {
        "rankEligible": False,
        "source": baseline.label(False),
        "requests": digest(list(schedule())),
        "branch": sha((HERE / "joined_priority.py").read_bytes()),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    baseline.runner.execute(
        a.out.resolve(),
        a.workers,
        "4A",
        label(),
        scripts(),
        build,
        schedule,
        baseline.base.parent.key,
    )
