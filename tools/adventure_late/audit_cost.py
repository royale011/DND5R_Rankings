"""Reconstruct optional payment branches from the signed independent observations."""

import csv
import io
import json
import sys
from collections import Counter
from pathlib import Path

import crossing

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
DEST = ROOT / "docs/work-notes/late-20261229"
MODES = ("plain", "dice", "faces", "backwards", "packed", "swap", "single")


def table(items):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, list(items[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(items)
    return stream.getvalue().encode("utf-8-sig")


def files():
    return {
        f.name: checksum(f)
        for f in sorted(HERE.iterdir())
        if f.suffix in (".py", ".inc", ".mjs")
    }


def read(p):
    return json.loads(p.read_bytes())


def gather(j):
    return {
        "programs": files(),
        "source": crossing.SOURCE,
        "rankEligible": False,
        "cave": [
            read(j / k / "result.json")
            for k in (
                "speed9/2E-fast",
                "status9/2E-fast",
                "status9/2E-reverse",
                "statusFinal/2E-fast",
                "speed9/2E-reverse",
            )
        ],
        "ferry": {m: read(j / ("ferry-" + m) / "stats.json") for m in MODES},
    }


def classes(results, mode):
    seen = set()
    shapes = set()
    traces = set()
    labels = Counter()
    entries = sorted(results, reverse=mode in ("backwards", "swap"))
    for (
        slot,
        face,
        die,
        signature,
        first,
        rolled,
        paid,
        delivered,
        at,
        stamp,
    ) in entries:
        key = slot, face, die
        require(
            key not in traces and len(stamp) == 64 and len(signature) == 64,
            "missing or reused branch ID",
        )
        traces.add(key)
        subtotal = max(first, face, 10) + 6
        charge = die if subtotal < 20 else 0
        ok = subtotal + charge >= 20
        require(
            rolled == charge
            and paid == int(ok and bool(charge))
            and delivered == (750 if ok else 500),
            "incorrect price or resource use",
        )
        group = "none" if not rolled else "spend" if paid else "return"
        token = (slot, face if mode == "dice" else None, group)
        if mode == "plain":
            labels["live"] += 1
        elif mode in ("packed", "swap") and not rolled and (slot, face) in seen:
            labels["unused"] += 1
        else:
            labels[group if token in shapes else "live"] += 1
            shapes.add(token)
        if not rolled:
            seen.add((slot, face))
    return dict(labels)


def derive(data):
    require(
        data["programs"] == files()
        and not data["rankEligible"]
        and data["source"] == crossing.SOURCE,
        "version",
    )
    bank = crossing.expected()
    deck = []
    for label in MODES:
        readback = data["ferry"][label]
        cohort = bank["team-alone" if label == "single" else "team-support"]
        stats = classes(cohort, label)
        require(
            readback["mode"] == label
            and not readback["rankEligible"]
            and readback["slots"] == sum(stats.values()) == len(cohort)
            and len(readback["work"]) == 16
            and readback["seconds"] >= max(readback["work"]) > 0
            and digest(sorted(cohort)) == readback["proof"]
            and readback["summary"] == stats,
            "different ordered receipts",
        )
        deck.append(
            {
                "policy": label,
                "cases": len(cohort),
                "work": stats["live"],
                "unused": stats.get("unused", 0),
                "seconds": round(readback["seconds"], 4),
                "processSeconds": round(sum(readback["work"]), 4),
                "uses": sum(r[5] > 0 for r in cohort),
                "spent": sum(r[6] for r in cohort),
                "delivered": sum(r[7] for r in cohort) / len(cohort),
                "proof": readback["proof"],
                "rankEligible": False,
            }
        )
    before = read(ROOT / "docs/work-notes/dispatch-20261228/times.json")["raw"]["2E"][
        "original"
    ]
    party = []
    for label, q in zip(
        ("previous", "verify", "updated", "updated", "previous"),
        data["cave"],
        strict=True,
    ):
        require(
            q["day"] == "2E"
            and not q["rankEligible"]
            and q["count"] == 104
            and q["proof"] == before["proof"]
            and q["rulers"] == ["alternating", "square"]
            and q["queries"]["segments"] == 52
            and q["queries"]["prefixEvents"] == 73112,
            "2E validation",
        )
        party.append(
            {
                "study": label,
                "n": q["count"],
                "order": q["method"],
                "seconds": round(q["seconds"], 4),
                "previousEvents": q["queries"]["prefixEvents"],
                "proof": q["proof"],
                "rankEligible": False,
            }
        )
    require(
        [r["order"] for r in party] == ["fast", "fast", "reverse", "fast", "reverse"],
        "wrong independent dispatch order",
    )
    return {"crossing.csv": table(deck), "chamber.csv": table(party)}


def check(folder):
    for name, payload in derive(read(folder / "measurements.json")).items():
        require((folder / name).read_bytes() == payload, "different reading")
    print("verified 2E and all seven 4C panels")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        j, dest = map(Path, sys.argv[1:])
        data = gather(j)
        tables = derive(data)
        require(not dest.exists() or not list(dest.iterdir()), "new output")
        dest.mkdir(parents=True, exist_ok=True)
        for name, payload in tables.items():
            (dest / name).write_bytes(payload)
        (dest / "measurements.json").write_bytes(encode(data))
        check(dest)
    else:
        check(Path(sys.argv[1]) if len(sys.argv) == 2 else DEST)
