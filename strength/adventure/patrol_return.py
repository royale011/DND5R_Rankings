"""What did the actual passengers bring home? No spell, destination or second trip is added."""

import csv
import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import patrol_call as call
from . import patrol_sight as sight
from . import secure_portal as travel
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest


def landing(f):
    group = [f.party[i] for i in f.passengers]
    require(f.logbook["slot"] + f.logbook["spentScroll"] == 1, "unpaid return")
    readers = [p for p in group if p.awake and not p.rage and not p.silenced]
    keep = not f.logbook["spentScroll"] and f.owner_scroll in f.passengers
    caster = [p for p in readers if travel.TELEPORT in p.available and any(p.slots[6:])]
    return {
        "spentScroll": f.logbook["spentScroll"],
        "spentSlot": f.logbook["slot"],
        "arrivals": "/".join(str(p.i) for p in group),
        "classes": "/".join(p.name for p in group),
        "hp": "/".join(str(p.hp) for p in group),
        "known": sum(travel.TELEPORT in p.available for p in group),
        "seven": sum(sum(p.slots[6:]) for p in group),
        "scrollRetained": int(keep),
        "withReader": int(keep and f.owner_scroll in [p.i for p in readers]),
        "casters": len(caster),
        "available": int(bool(caster or keep and f.owner_scroll in [p.i for p in readers])),
    }


def run(paths, health, work, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT), "external report")
    public = call.review.PUBLIC
    call.review.public()
    look = json.loads((public / "look/audit.json").read_bytes())
    samples = json.loads((work / "sums.json").read_bytes())
    require(look["raw"] == digest(samples), "unverified look")
    jobs, options, panels, cost = sight.bank.trial.load(paths, health, "whole")
    idx = {(k[0], k[2]): deck for k, deck in jobs}
    selected = {}
    with (public / "call/call.csv").open(encoding="utf-8-sig") as fp:
        for r in csv.DictReader(fp):
            if r["method"] == "inspect" and r["stop"] == "home":
                selected.setdefault(int(r["seed"]), []).append(
                    (r["identity"], r["variant"], "square", "inspect", r)
                )
    saved = travel.frame
    results = []
    received = []

    def capture(f, g, arrived=False):
        require(f is not None and arrived, "changed decision")
        received.append(landing(f))
        return saved(f, g, arrived)

    for (s, seats, trio), (seed, rows) in zip(sorted(sight.bank.trial.cases("whole")), samples, strict=True):
        require(seed == s, "mismatched roster")
        hero = seats.index(0)
        rng = sight.bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
        forms = [""] * 4
        add = selected.pop(s, [])
        cases = [
            (name, "", m, plan, prev)
            for name, m, plan, prev, _ in rows
            if plan in ("hold", "inspect") and prev["stop"] == "home"
        ]
        for i, (name, var, m, plan, prior) in enumerate(add + cases):
            h = crew[hero] = rng.hand(idx[name, var], hero)
            extra = name in sight.bank.trial.more.PACKAGES
            forms[hero] = (
                sight.bank.trial.more.prepared(name, h) if extra else sight.bank.trial.choose(name, h)
            )
            context = crew, forms, hero, s, m, panels[m], cost
            with patch.object(travel, "frame", capture):
                _, details = call.trial(context, extra, plan)
            require(
                all(str(v) == str(prior[k]) for k, v in details.items()) and len(received) == 1,
                "changed landing",
            )
            results.append(
                {
                    "group": "loss" if i < len(add) else "sample",
                    "seed": s,
                    "identity": name,
                    "variant": var,
                    "mode": m,
                    "plan": plan,
                    "norUp": details["norUp"],
                    "norDead": details["norDead"],
                    "safe": details["team"],
                    **received.pop(),
                }
            )
    require(not selected, "missing returns")
    out.mkdir()
    meta = {
        "rankEligible": False,
        "dependencies": {f: sha((public / f).read_bytes()) for f in ("call/call.csv", "look/audit.json")},
        "code": sha(Path(__file__).read_bytes()),
        "file": save(out, "return", results),
    }
    (out / "audit.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(len(results))


if __name__ == "__main__":
    *paths, health, work, dest = map(Path, sys.argv[1:])
    run(paths, health, work, dest)
