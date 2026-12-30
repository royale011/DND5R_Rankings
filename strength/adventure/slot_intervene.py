"""One expenditure to protect an injured *standing* front character in 1A."""

import sys
from pathlib import Path

from . import slot_road as prior
from .chain_catalog import require
from .ritual_trials import load


def patch(files):
    prior.patch(files)
    prior.road.change(
        files,
        prior.road.TURNS,
        [
            ("const n=deal.stockUse;", "const n='two';"),
            (
                "if(n==='front'&&front&&decision.reason==='conserve'){",
                """if(front&&decision.wounded>0&&decision.reason==='conserve'&&
          !observed.allocation.some(x=>x.reason==='front')){""",
            ),
        ],
    )


def eligible(t):
    return t["front"] and t["reason"] == "conserve" and t["wounded"] > 0


def enrolled(work, old):
    stable = work / "road/two"
    xs = load(stable, prior.TAG)
    require(prior.road.faces(xs)["next"] == [], "new unapproved visit")
    if prior.road.faces(xs)["faces"]:
        xs += load(stable, "faces-main")
    keys = {
        (x["q"]["grid"], x["q"]["seed"])
        for x in xs
        if any(eligible(m) for m in x["allocation"])
    }
    return [
        dict(q, stockUse="intervene")
        for q in prior.inputs(prior.read_prior(old), "two")
        if (q["grid"], q["seed"]) in keys
    ]


def launch(old, root, n):
    where = root / "intervene"
    src = old / "whole/together"
    codes = prior.road.old.edition(src, where, patch)
    qs = enrolled(root, old)
    main = prior.road.old.launch(where, where, prior.TAG, codes[prior.TAG], qs, n)
    for phase, questions in prior.road.faces(main).items():
        if questions:
            key = phase + "-main"
            prior.road.old.launch(where, where, key, codes[key], questions, n)


if __name__ == "__main__":
    launch(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
