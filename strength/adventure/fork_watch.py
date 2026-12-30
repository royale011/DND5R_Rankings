"""Conditional inspection by the last H8 guard. No extra combatant."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import fork_follow as c
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = c.f


def binding(home, dst):
    require(not dst.resolve().is_relative_to(ROOT.resolve()), "external")
    root = dst / "programs"
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for variant, source in (("split", "care"), ("night", "night")):
        for tag, version in load(home / source, "links").items():
            before = home / source / "programs" / version
            verify_bundle(before, version)
            files = opened(before)
            f.change(
                files,
                "adventure/ambush_turns.mjs",
                [
                    (
                        "    heardNews(){roomState.warned=true;},",
                        """    walkWatch(from,to){
      const r=figure('guard-b');
      need(r.zone===from&&r.e.hp>0&&!r.escaped,'illegal watcher');
      r.zone=to;
    },
    vacantPost(){return figure('guard-b').zone==='threshold'&&sentries.every(t=>!t.e.hp);},
    heardNews(){roomState.warned=true;},""",
                    )
                ],
            )
            f.change(
                files,
                "adventure/ambush.mjs",
                [
                    (
                        "  function beforeDen(){",
                        (f.HERE / "fork_watch.js.inc").read_text() + "  function beforeDen(){",
                    ),
                    ("    wait(campAt);", "    if(!trip.inspection)planWatch();\n    wait(campAt);"),
                    ("  const edges=[", "  const edges=[['threshold','h7',180],"),
                    (
                        "    const crew=atWork().filter(k=>!actor(k).dead);",
                        """    if(place==='junction'&&trip.exit&&!trip.inspection)planWatch();
    const crew=atWork().filter(k=>!actor(k).dead);""",
                    ),
                ],
            )
            f.change(
                files,
                "adventure/well_practice.mjs",
                [("return {q,firstWest:", "return {q,inspection:trip.inspection,firstWest:")],
            )
            codes[variant + "-" + tag] = seal(root, files).name
    if not (dst / "links.gz").exists():
        record(dst, "links", codes)
    require(codes == load(dst, "links"), "changed watch")
    return codes


def tasks(home):
    for s, l in product(f.SIDES, (1, 2)):
        for plan in ("split", "night"):
            if plan == "split":
                rows = [x for x in c.events(home, ("split", "scout", s, l)) if x["west"]]
            else:
                rows = [
                    x
                    for label in ("aid", "faces")
                    for x in load(home / "night", f"together-scout-{s}-{l}-{label}")
                ]
            for kind in ("aid", "faces"):
                key = plan + "-" + kind + "-" + ("main" if s == "full" else str(l))
                yield (
                    f"{plan}-{s}-{l}-{kind}",
                    s,
                    l,
                    plan,
                    key,
                    [x for x in rows if ("d4" in x["q"]) == (kind == "faces")],
                )


def inspect(x, y):
    t = y["inspection"]
    start = (11 if x["q"]["route"] == "split" else 35) * 3600
    require(
        t["watcher"] == "guard-b"
        and t["start"] == start
        and t["missing"]
        and t["told"] == start + 210
        and y["west"]["at"] > t["told"]
        and any(z["at"] < start and z["to"] == "junction" and z["from"] == "threshold" for z in y["legs"]),
        "patrol timing",
    )
    require(
        [(k["at"] - start, k["from"], k["to"]) for k in t["actions"]]
        == [
            (12, "h8", "h7"),
            (72, "h7", "threshold"),
            (132, "threshold", "threshold"),
            (192, "threshold", "h7"),
            (204, "h7", "h8"),
            (210, "h8", "h8"),
        ],
        "shortcut",
    )
    require(
        all(
            y[k] == x[k]
            for k in (
                "q",
                "contact",
                "cargo",
                "exit",
                "look",
                "obstacles",
                "h6",
                "ready",
                "opponents",
                "roadFacts",
            )
        )
        and all(y["west"].get(k) == s for k, s in x["west"].items())
        and set(y["west"]).difference(x["west"])
        <= {"people", "positions", "remainingGuard", "remainingSnake"}
        and not any(t["hp"] for t in c.v.op(y)["end"]["enemies"])
        and y["chiefState"]["warned"],
        "earlier change",
    )
    for row in y["roomLog"]:
        if row[1]["action"] == "inner-entry":
            require(row[1]["warned"] and row[1]["active"].count("guard-b") == 1, "extra guard")
    if t["prior"] or not x["chief"]:
        require(
            x["delivered"] == y["delivered"] and x["crew"] == y["crew"] and x["cut"] == y["cut"],
            "unrelated change",
        )


def run(home, n):
    require(1 <= n <= 16, "physical")
    dest = home / "patrol"
    versions = binding(home, dest)
    for tag, s, l, plan, key, parent in tasks(home):
        rows = c.launch(dest, tag, versions[key], [x["q"] for x in parent], n)
        for x, y in zip(parent, rows, strict=True):
            inspect(x, y)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
