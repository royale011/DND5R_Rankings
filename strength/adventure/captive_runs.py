"""Equal matched starts. Subsidiary policies branch only at their first legal opportunity."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import captive_edition as ed
from . import well_home
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

SIDES = well_home.main.SIDES
BASE = {
    "rule": "melee",
    "choice": "stay",
    "flight": "living",
    "talk": "hostile",
    "wake": 180,
    "path": "traps",
}
POLICIES = {
    "ordinary": (None, {}),
    "blunt": ("ordinary", {"rule": "blunt"}),
    "able": ("ordinary", {"flight": "fighting"}),
    "adapt": ("blunt", {"rule": "blunt", "choice": "adapt"}),
    "close": ("ordinary", {"choice": "approach"}),
    "unguided": ("ordinary", {"path": "unguided"}),
    "clear": ("ordinary", {"path": "clear"}),
    "silent": ("ordinary", {"talk": "silent"}),
}
BASIC = tuple(POLICIES)


def expand(name):
    return {**BASE, **POLICIES[name][1]}


def trigger(name, x):
    c = x["checkpoint"]
    if name == "ordinary":
        return True
    if name == "blunt":
        return bool(c["capture"])
    if name == "able":
        return any(not m["run"] for m in c["flight"])
    if name == "adapt":
        return bool(c.get("canAdapt"))
    if name == "close":
        return bool(c.get("canApproach"))
    if name == "unguided":
        return c.get("escort", {}).get("passed", False)
    if name == "clear":
        return c["clear"] is not None
    if name == "silent":
        return bool(c.get("guard"))
    raise ValueError("unexpected comparison")


def inputs(side):
    return ed.grid.panel.cases("exit", side)


def addr(x):
    return ed.grid.panel.address(x["q"])


def questions(side, name, prior):
    return [
        dict(q, captive=expand(name))
        for q in inputs(side)
        if prior is None or trigger(name, prior[ed.grid.panel.address(q)])
    ]


def combine(side, name, prior, rows):
    qs = questions(side, name, prior)
    require([t["q"] for t in rows] == qs, "missing or incorrect starts")
    result = {} if prior is None else dict(prior)
    result.update((addr(x), x) for x in rows)
    require(list(result) == [ed.grid.panel.address(q) for q in inputs(side)], "missing pairs")
    return result


def run(home, out, n, which=BASIC):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external cache and physical cores"
    )
    out.mkdir(exist_ok=True)
    links = load(home, "links")
    require(links == well_home.public()["programs"], "different well run")
    codes = {k: ed.build(out / "programs", home / "programs" / p).name for k, p in links.items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "use new directory for changed run")
    else:
        record(out, "links", codes)
    datasets = {}
    for name in which:
        for side in SIDES:
            parent = POLICIES[name][0]
            prior = datasets.get((parent, side))
            require(parent is None or prior is not None, "missing parent")
            qs = questions(side, name, prior)
            key = name + "-" + side
            print(key, len(qs), flush=True)
            if not (out / (key + ".gz")).exists():
                rows = ed.grid.play(out, codes, qs, side, n)
                record(out, key, rows)
            else:
                rows = load(out, key)
            panel = combine(side, name, prior, rows)
            if name in ("ordinary", "blunt"):
                datasets[name, side] = panel
            print(key, digest(rows), sum(x["delivered"] for x in panel.values()), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:] or BASIC)
