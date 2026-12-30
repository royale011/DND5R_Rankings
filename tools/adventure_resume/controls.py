"""Counterexample: defer the wizard's Dash instead of taking it on entering the cavern."""

import shutil
import sys
from pathlib import Path

import branch
import path_probe
import play

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode


def setup(world, out):
    out.mkdir()
    (out / "programs").mkdir()
    src = world / "programs" / play.read(world / "visit.json")["version"]
    files = opened(src)
    file = "doomvault_approach_policy.mjs"
    original = files[file].decode()
    text = branch.edit(
        original,
        """      if(early&&id==='wizard'&&i===0&&tries===0){
         const now=v.attempts.find(is('dash'));
         if(now)return now;
      }""",
        """      // Stop after walking to area 34. The turn is actually spent.
      if(early && id==='wizard' && i===1 && tries===0)return null;""",
    )
    files[file] = text.encode()
    native = play.read(src / "doomvault.json")["native"]
    shutil.copytree(src.parent / native, out / "programs" / native)
    unit = seal(out / "programs", files)
    (out / "visit.json").write_bytes(encode({"version": unit.name}))
    (out / "visit.mjs").write_bytes((world / "visit.mjs").read_bytes())


def run(world, home):
    setup(world, home)
    ids = [
        level + lane + batch + unit
        for level in (244, 372)
        for lane in (0, 64)
        for batch in (0, 32)
        for unit in (0, 1, 11, 23)
    ]
    for k in ("direct", "forward", "reverse"):
        path_probe.run(home, home / k, ids, k)
        baseline = play.read(home / "direct" / "result.json")
        current = play.read(home / k / "result.json")
        check = [(i, h, a) for i, t, h, a, p in current["items"]]
        require(check == [(i, h, a) for i, t, h, a, p in baseline["items"]], "wrong fallback")
        if k != "direct":
            require(
                all(not p["same"] and p["distinct"] for i, t, h, a, p in current["items"]),
                "synchronisation changed",
            )
    result = []
    for i in ids:
        e = play.data(home / "forward" / (str(i) + ".gz"))
        a, b = [e[key]["record"] for key in ("normal", "earlier")]
        result.append(
            [
                i,
                *[
                    [
                        r["start"]["at"],
                        r["start"]["actors"],
                        r["at"],
                        r["passed"],
                        r["halted"],
                        r["stop"],
                    ]
                    for r in [a, b]
                ],
            ]
        )
    (home / "scope.json").write_bytes(encode(result))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
