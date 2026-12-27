"""Confirm both grids and all controls before reporting a second use of the scheduler."""

import gzip
import json
import math
from statistics import mean

import cove as coast
import entire
import windows

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest
from strength.storage import checksum


def chase(data):
    require(
        data["rankEligible"] is False
        and data["source"] == [windows.EXIT, windows.FIGHT, windows.DRAW],
        "unverified hunters",
    )
    require(
        windows.EXIT == checksum(windows.play.PUBLIC / "evidence.json")
        and windows.FIGHT == checksum(windows.Fight.PUBLIC / "evidence.json")
        and len(set(data["states"])) == 16,
        "missing grids",
    )
    blocks = data["storage"]
    require(
        len(blocks) == 128
        and all(b[0] == 800 and 0 < b[2] <= b[1] and 0 < b[3] <= b[1] for b in blocks)
        and digest([b[-1] for b in blocks]) == data["proof"],
        "lost returns",
    )
    amounts = [sum(b[j] for b in blocks) for j in range(4)]
    runs = data["runs"]
    require(
        [x[0] for x in runs] == ["baseline", "memo", "group", "group", "memo", "baseline"]
        and all(x[3] == data["proof"] and x[1] > 0 and math.isfinite(x[1]) for x in runs),
        "different results",
    )
    counts = runs[2][2]
    require(
        counts == runs[3][2] and all(x[2]["resolved"] == counts["resolved"] for x in runs),
        "different branch counts",
    )
    saved = sum(n for k, n in counts.items() if "->" in k)
    output = 6 * counts["resolved"]
    require(0 <= saved < amounts[0] and 0 <= counts["sameExit"] < output, "missing arms")
    return {
        "groups": amounts[0],
        "shared": saved,
        "arms": output,
        "sharedArms": counts["sameExit"],
        "before": amounts[1],
        "regular": amounts[2],
        "compact": amounts[3],
        "seconds": {
            k: mean(x[1] for x in runs if x[0] == k) for k in ("baseline", "memo", "group")
        },
    }


def cove(data, alls):
    p = coast.cove
    require(
        data["rankEligible"] is alls["rankEligible"] is False
        and digest(p.cases()[:64]) == data["source"],
        "wrong itinerary",
    )
    report, _ = entire.historical()
    old = json.loads(gzip.decompress((coast.prior.PUBLIC / "timing.json.gz").read_bytes()))[
        "native"
    ]["linux16"]["2D"]["items"]
    audits = alls["attempts"]
    runs = data["runs"]
    require(
        [(q["audit"], q["fast"]) for q in runs]
        == [
            (True, True),
            (True, False),
            (False, False),
            (False, True),
            (False, True),
            (False, False),
        ],
        "sequence",
    )
    require(
        len(audits) == 2
        and audits[0]["result"] == audits[1]["result"]
        and audits[0]["events"] == audits[1]["events"]
        and all(x["verdict"] == report["observations"] for x in audits),
        "events changed",
    )
    require(
        (audits[1]["program"], audits[1]["backend"]) == (p.ADDRESS, p.NATIVE)
        and audits[0]["program"] != p.ADDRESS
        and audits[0]["backend"] != p.NATIVE,
        "needs independent reference",
    )
    ledger = audits[0]["events"]
    require(
        len(ledger) == 1472 and all(0 < n and len(h) == 64 for n, h in ledger), "audit truncated"
    )
    for q in runs:
        expected = audits[0 if q["fast"] else 1]
        require(
            all(q[k] == expected[k] for k in ("program", "backend"))
            and (alls["driver"] if q["audit"] else checksum(p.NODE)) == q["driver"],
            "unbound executable",
        )
        require(len(q["rows"]) == 16 and 0 < q["seconds"] < 900, "missing run")
        for i, row in enumerate(q["rows"]):
            require(
                row[0] == i
                and row[1] > 0
                and row[2] == old[i]["result"]
                and row[3] == (ledger[i * 4 : i * 4 + 4] if q["audit"] else []),
                "unverified outcome",
            )
    return {
        "itineraries": len(ledger),
        "events": sum(t for t, _ in ledger),
        "panelEvents": sum(t for t, _ in ledger[:64]),
        "clock": {
            m: mean(r["seconds"] for r in runs if not r["audit"] and r["fast"] == f)
            for m, f in [("before", False), ("after", True)]
        },
    }


def extra(data):
    return {"pangil": chase(data["windows"]), "cove": cove(data["sea"], data["bayfull"])}
