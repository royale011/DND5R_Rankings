"""For the first changed delivery, read both actual combat traces. No targeting hints."""

import sys
from pathlib import Path
from unittest.mock import patch

import care_revision as driver

from strength.adventure.chain_catalog import require
from strength.adventure.fort_field import Field
from strength.adventure.validation import digest, encode


def capture(pack, point, seal, allocation, expected):
    recorder = driver.Recorder()
    note = Field.note
    logs = []

    def watch(battle, *parts):
        if (
            recorder.tracking
            and recorder.phase == "fort"
            and recorder.slots[-1][0][1:2] == (point[2],)
            and recorder.slots[-1][0][3] == point[1]
            and parts[0] in ("hurt", "heal")
            and parts[1] in range(4)
        ):
            logs.append([battle.tick, *parts])
        return note(battle, *parts)

    with (
        patch.object(Field, "note", watch),
        patch.object(driver, "Recorder", lambda: recorder),
    ):
        rows = dict(driver.play(pack, [point[0]], seal, allocation))
    row, events = rows[point]
    require(digest([row, events]) == expected, "changed while observing")
    data = driver.measure(row, events, point[0], pack[-1])
    return dict(
        evidence=expected,
        log=logs,
        result={
            k: data[k]
            for k in (
                "delivered",
                "lateReceipt",
                "protected",
                "safe",
                "dead",
                "open",
                "slots",
                "falls",
                "raised",
                "recoveredTurn",
            )
        },
    )


def verify(source, root, base, work, out):
    evidence = driver.read(work / "revision.json")
    pack, seal = driver.prepare(source, root, base)
    require(
        seal == evidence["source"]["original"]
        and digest(evidence["source"]) == evidence["seal"],
        "pair",
    )
    case = next(a for a in evidence["records"] if a["delta"].get("delivered"))
    point = tuple(case["point"])
    before = capture(pack, point, seal, driver.support13.initial_shares, case["before"])
    after = capture(
        pack, point, evidence["seal"], driver.support13.shares, case["after"]
    )
    with out.open("xb") as f:
        f.write(encode(dict(eligible=False, point=point, before=before, after=after)))
    print(point, before["result"], after["result"])


if __name__ == "__main__":
    verify(*(Path(s) for s in sys.argv[1:]))
