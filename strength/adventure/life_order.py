"""Diagnostic only. Cross one pre-arranged opening with an ally-only Aura ablation."""

import argparse
import json
from pathlib import Path

from . import life_room as room
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

ARMS = (("first", "self"), ("wait", "self"), ("wait", "normal"), ("wait", "reference"))


def edition(root, path, time, effect):
    version = path
    if effect == "self":
        # This intervention measures the contribution of the outward bonus.
        # Deliberately not a playable decision. Leave the Paladin's own +5.
        body = room.base.files(path)
        install(
            body,
            "life_guard.mjs",
            [
                (
                    "const aura = id => is('Paladin')",
                    "const aura = id => id===seat && is('Paladin')",
                )
            ],
        )
        version = room.base.seal(path.parent, body)
    code = room.driver()
    if time == "wait":
        install(
            code,
            "driver.mjs",
            [
                (
                    "    spend(find('Lay on Hands'));",
                    """    // Agreed in advance: first position covers itself on the first turn.
    // No access to the other station, its initiative, or any future die.
    if (t.round===0 && id==='wizard') {
      assert.ok(spend(find('life-dodge')));
      h.end();
      return;
    }
    spend(find('Lay on Hands'));""",
                )
            ],
        )
    return version, room.base.seal(root, code) / "driver.mjs"


def replay(root, out, workers):
    require(
        not out.exists() and not out.is_relative_to(ROOT), "outside workspace required"
    )
    out.mkdir()
    versions = {
        v[1]: v[2] for v in json.loads((root / "life.json").read_bytes())["batches"]
    }
    batches = []
    for time, effect in ARMS:
        member = "Ref" if effect == "reference" else "Paladin"
        parent = root / "bases/workshop_exit" / versions[member]
        version, caller = edition(out, parent, time, effect)
        verify_bundle(version, version.name)
        inputs = room.confirmation(member)
        rows = room.stone_days.jobs(
            [*room.stone_days.NODE, str(caller), str(version)], inputs, workers, 2
        )
        verify_bundle(version, version.name)
        require([r["q"] for r in rows] == inputs, "missing cases")
        write(out / (time + "-" + effect + ".jsonl"), room.stone_days.lines(rows))
        batches.append([time, effect, version.name, caller.parent.name, digest(rows)])
        print(time, effect, len(rows), flush=True)
    write(out / "order.json", encode({"batches": batches, "rankEligible": False}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    replay(a.root.resolve(), a.out.resolve(), a.workers)
