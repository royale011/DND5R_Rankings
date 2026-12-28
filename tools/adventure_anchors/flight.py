"""Measure pinned scenario lengths consistently. The time to an open outcome remains separate."""

import sys
from pathlib import Path

import aim
import field
import sites

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def run(sources, work, tags):
    original = sites.prepare(sources)
    require({k: v.name for k, v in original.items()} == field.PINS, "new roster")
    for k in tags or list(original):
        speed = aim.build(k, original[k])
        outputs = []
        plans = [("original", original[k]), ("candidate", speed)]
        if k == "4E@19":
            plans[1:1] = [
                ("clock", aim.build(k, original[k], "time")),
                ("shared", aim.build(k, original[k], "shared")),
            ]
        alt = list(reversed(plans))
        for i, (phase, p) in enumerate(plans + alt):
            qs = field.panel(k)
            if i >= len(plans):
                qs.reverse()
            dst = work / k / str(i)
            result = field.trial(dst, k, p, qs)
            if outputs:
                field.same(outputs[0], result)
            result["method"] = phase
            outputs.append(result)
        (work / k / "complete.json").write_bytes(encode({"trials": outputs, "rankEligible": False}))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
