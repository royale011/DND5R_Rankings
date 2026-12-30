"""Carry the prior H2 firing arcs through every duty and approach.
The exploratory edition applied +5 to exposed PCs in some scout fights.
Reopen the entire road opening, including any exact H3 siblings, if *any*
attack read that modifier, whether or not the hit would change.
"""

import sys
from pathlib import Path

from . import scout_options as options
from . import scout_runs as runner
from . import town_proof as proof
from .chain_catalog import require
from .ritual_trials import load


def patch(files):
    runner.change(
        files,
        runner.TURNS,
        [
            (
                "const through=focus&&!melee?board.cover(spot(person),here()):0;",
                "const through=0;",
            )
        ],
    )


def affected(x):
    for engagement in (x.get("first"), x):
        if not engagement or not engagement["contact"]:
            continue
        for event in engagement["contact"]["operation"]["log"]:
            if event["type"] == "attack":
                require(event["through"] in (0, 5), "unknown cover")
                if event["through"]:
                    return True
    return False


def match_start(previous, x):
    require(previous.get("survey") == x.get("survey"), "different pre-contact choice")
    a, b = [(t.get("first") or t)["contact"] for t in (previous, x)]
    require(
        all(a[k] == b[k] for k in ("party", "guards", "dc", "at", "first")),
        "changed deployment",
    )
    for t, r in zip(a["operation"]["log"], b["operation"]["log"], strict=False):
        if t.get("through"):
            return
        require(t == r, "changed prefix before cover")
    require(a == b, "changed unexposed first fight")


def matches(rows, selected):
    return [dict(x["q"], arcs="post") for x in rows if proof.identity(x) in selected]


def address(work, style, tag):
    target = work / "arcs" / style / tag
    base = (
        options.folder(work, tag)
        if style not in ("offset", "space", "armor")
        else work / ("offset" if style == "space" else style) / tag
    )
    original = base if style == "standard" else work / style / tag
    return base, original, target


def run(work, n, styles):
    for style in styles:
        for tag, k in options.GROUPS:
            home, original, target = address(work, style, tag)
            label = "aid-" + k
            if not (original / (label + ".gz")).exists():
                continue
            main = load(original, label)
            branches = runner.faces(main)
            affected_groups = {proof.identity(x) for x in main if affected(x)}
            for phase, questions in branches.items():
                if questions:
                    leaves = load(original, phase + "-" + k)
                    require([t["q"] for t in leaves] == questions, "missing sibling")
                    affected_groups.update(
                        proof.identity(t) for t in leaves if affected(t)
                    )
            queries = matches(main, affected_groups)
            print("shots", style, tag, k, len(queries), flush=True)
            if not queries:
                continue
            codes = runner.old.edition(home, target, patch)
            xs = runner.old.launch(target, target, label, codes[label], queries, n)
            for phase, questions in runner.faces(xs).items():
                key = phase + "-" + k
                if questions:
                    runner.old.launch(target, target, key, codes[key], questions, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
