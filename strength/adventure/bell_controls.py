"""Change target priority alone. Separately measure the next action window for Mage Hand."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import bell_trials as trials
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest, verify_bundle


def variant(root, base, delay=False):
    files = opened(base)
    install(
        files,
        "adventure/bell_policy.mjs",
        [
            (
                "export const strategies = {",
                """export const strategies = {
  focus: {target:'relay', action:'none'},""",
            ),
        ],
    )
    if delay:
        # This diagnostic stops at the next possible Magic action. Do
        # not confer possession, permanent loss, or an automatic victory.
        install(
            files,
            trials.child.parent.NPC,
            [
                ("  function npcTurn(){", "  let windowRound=null;\n  function npcTurn(){"),
                (
                    "    manipulate(true);",
                    """    if(windowRound!==null){
      note('hand-next',{round,x,hand,windowRound});
      return;
    }
    if(floor()!==null&&Math.abs(x-floor())<=30){
      windowRound=round;
      const before=hand;hand='empty';
      note('hand-window',{round,x,before,ground:floor(),stow:before==='dagger'});
      return;
    }
    manipulate(true);""",
                ),
            ],
        )
        install(
            files,
            "adventure/chime_target.mjs",
            [
                (
                    "    b.defense=",
                    """    b.window=seen.filter(e=>['hand-window','hand-next','knocked-out','dropped-item',
            'picked-item','rebuke-resolution'].includes(e.kind));
    b.defense=""",
                ),
            ],
        )
    return seal(root, files)


def eligible(x):
    q = x["q"]
    return (
        q["strategy"] == "take"
        and q["attention"] == "both"
        and q["rescue"] == "late"
        and q["npcPolicy"] == "rotten-fate"
        and any(e["kind"] == "access-window" and e["before"] and e["gap"] <= 30 for e in x["defense"])
    )


def queries(rows):
    return [
        {**r["q"], "strategy": "focus"}
        for r in rows
        if r["q"]["strategy"] == "switch" and r["q"]["rescue"] == "late" and r["q"]["attention"] != "observe"
    ]


def run(work, n):
    require(
        1 <= n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external work and physical cores"
    )
    out = work / "contrast"
    out.mkdir()
    for key in trials.CROSS:
        for arm in trials.old.ARMS:
            name = arm + "-" + key
            earlier = trials.old.load(work, name)
            root = work / "assembled"
            base = root / earlier["programs"][0]
            p = variant(root, base)
            x = trials.old.trial.execute(p, queries(earlier["rows"]), n)
            payload = {"program": p.name, "rows": x}
            if arm == "full" and key == "sight":
                study = variant(root, base, True)
                q = [r["q"] for r in earlier["rows"] if eligible(r)]
                payload.update(
                    handProgram=study.name, windows=trials.old.trial.execute(study, q, n) if q else []
                )
                verify_bundle(study, study.name)
            verify_bundle(p, p.name)
            trials.old.record(out, name, payload)
            print(name, len(x), digest(payload), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
