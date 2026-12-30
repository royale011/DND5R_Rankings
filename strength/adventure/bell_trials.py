"""Matched Vecna goals, one-level foresight about an observable handoff."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import bell_episode as child
from . import ritual_results as prior
from . import ritual_trials as old
from .chain_catalog import require
from .validation import digest, verify_bundle

ALL = ("wait", "guard", "take", "ready", "release", "switch", "cautious", "secure", "relay")
# Ordered pairs are predeclared. A late recovery waits for the knockout.
# The nearby response can retrieve within reach on a conscious ally's turn.
PAIRS = {
    "both": (ALL, ("take", "switch", "relay")),
    "chime": (("wait", "take", "switch", "relay"), ()),
    "observe": (("wait", "switch"), ()),
}
CROSS = {
    "sight": PAIRS,
    "change": {"both": (("wait", "take", "switch", "relay"), ()), "chime": (("wait", "switch"), ())},
}
# A second enemy script tests how the extra attacks affect the choice.
LIGHT = ("wait", "take", "switch", "relay")


def inputs(key, seeds):
    source = {(v["seed"], v["npcPolicy"], v["attention"]): v for v in old.cases(key, seeds)}
    return [
        dict(source[s, npc, info], strategy=plan, rescue=style)
        for info, arms in CROSS[key].items()
        for style, plans in zip(("late", "near"), arms, strict=True)
        for plan in plans
        for npc in (
            ("rotten-fate", "dagger")
            if info == "both" and style == "late" and plan in LIGHT
            else ("rotten-fate",)
        )
        for s in sorted(seeds)
    ]


def strict(q):
    return q["attention"] == "both" and q["rescue"] == "late" and q["strategy"] == "switch"


def parents(work, meta):
    require(old.load(work, "manifest") == meta["programs"], "wrong parent")
    return {k: work / "assembled" / meta["children"][h] for k, h in meta["programs"].items()}


def run(work, out, n):
    require(
        1 <= n <= 16 and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (work, out)),
        "external work areas and physical workers",
    )
    meta = prior.public()
    refs = parents(work, meta)
    out.mkdir()
    root = out / "assembled"
    root.mkdir()
    for key in CROSS:
        family = "finish" if key == "sight" else "count"
        for arm in old.ARMS:
            prefix = old.load(work, arm)
            require(digest(prefix) == meta["traces"][arm], "different opening")
            seeds = {x["q"]["seed"] for x in prefix if x["entered"]}
            qs = inputs(key, seeds)
            main, control = [child.edition(root, refs[f"{arm}/{family}/{rule}"]) for rule in old.READINGS]
            rows = old.trial.execute(main, qs, n)
            indices = [i for i, q in enumerate(qs) if strict(q)]
            other = old.trial.execute(control, [qs[i] for i in indices], n)
            checks = [
                {"i": i, "q": qs[i]}
                for i, x in zip(indices, other, strict=True)
                if x["won"] != rows[i]["won"]
            ]
            proof = (
                old.trial.jobs(
                    [
                        *old.trial.NODE,
                        str(old.trial.base.HERE / "chime_boundary.mjs"),
                        str(control),
                        str(main),
                    ],
                    checks,
                    n,
                    4,
                )
                if checks
                else []
            )
            batch = {"programs": [main.name, control.name], "rows": rows, "controls": other, "proof": proof}
            for p in (main, control):
                verify_bundle(p, p.name)
            old.record(out, arm + "-" + key, batch)
            print(
                arm,
                key,
                len(seeds),
                len(qs),
                len(other),
                [
                    sum(
                        r["won"]
                        for r in rows
                        if r["q"]["strategy"] == t
                        and r["q"]["attention"] == "both"
                        and r["q"]["npcPolicy"] == "rotten-fate"
                        and r["q"]["rescue"] == "late"
                    )
                    for t in LIGHT
                ],
                digest(batch),
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
