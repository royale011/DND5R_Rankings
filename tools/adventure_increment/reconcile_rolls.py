"""Replay evidence for the instance-level observer. Old empty tapes give no dice proof."""

from pathlib import Path
import gzip, json, lzma, sys
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from totals import load
from gate_pool import key


def proof(ticket):
    require(
        isinstance(ticket, dict)
        and type(ticket.get("draws")) is int
        and type(ticket.get("initiative")) is int
        and ticket["draws"] >= ticket["initiative"] > 0
        and type(ticket.get("stream")) is str
        and len(ticket["stream"]) == 64
        and set(ticket["stream"]) <= set("0123456789abcdef")
        and ticket["stream"] != digest([]),
        "empty or missing dice evidence",
    )


def packet(parent, tag, index):
    directory = parent / (tag + "-data")
    v = json.loads(gzip.decompress((directory / f"{index}.gz").read_bytes()))
    if "paired" in tag or tag.startswith("reverse"):
        require(
            v["proof"] == digest([item["outputs"] for item in v["rows"]]),
            "changed pair",
        )
    else:
        require(
            v["proof"] == digest([(directory / "plan").read_text(), index, v["rows"]]),
            "changed play",
        )
    return v["rows"]


def pairs(first, second, label):
    rows = []
    entries = []
    for item in load(second / (label + "-data") / "done.json")["packets"]:
        i = item["seq"]
        for old, new in zip(
            packet(first, label, i), packet(second, label, i), strict=True
        ):
            for prior, actual in zip(old["outputs"], new["outputs"], strict=True):
                require(
                    prior[-1] == digest([]) and prior[:2] == actual[:2],
                    "changed play or unsupported former observer",
                )
                t = actual[-1]
                proof(t)
                rows.append(
                    [
                        key(actual[0]),
                        digest(actual[1]),
                        t["draws"],
                        t["initiative"],
                        t["stream"],
                    ]
                )
                entries.append(t["draws"])
    return rows


def choices(first, second, label):
    rows = []
    for n in range(0, 5720 if label == "orderGate" else 15, 20):
        for (before, old), (after, new) in zip(
            packet(first, label, n), packet(second, label, n), strict=True
        ):
            require(before == after, "changed opening")
            for x, y in zip(old, new, strict=True):
                require(
                    x["draws"] == 0 and x["stream"] == digest([]), "different prior"
                )
                proof(y)
                require(
                    x["r"] == y["r"]
                    and x["strategies"] == y["strategies"]
                    and x["priorProof"] == y["priorProof"],
                    "changed decision",
                )
                require(
                    [{**z, "n": 0} for z in y["hits"]] == x["hits"]
                    and all(0 < z["n"] <= y["draws"] for z in y["hits"]),
                    "invalid decision observation",
                )
                rows.append(
                    [
                        key(after),
                        digest(y["r"]),
                        y["draws"],
                        y["initiative"],
                        y["stream"],
                        y["strategies"],
                    ]
                )
    return rows


def check(old, current, out):
    data = {}
    for label in (
        "pairedDirect",
        "pairedCommon",
        "pairedCheck",
        "reverseShared",
        "reverseSeparate",
    ):
        data[label] = pairs(old, current, label)
    require(
        data["pairedDirect"] == data["pairedCommon"]
        and data["reverseSeparate"] == data["reverseShared"],
        "sharing changed streams",
    )
    for label in ("gateMatching", "orderGate"):
        data[label] = choices(old, current, label)
    summary = {}
    for k, r in data.items():
        summary[k] = dict(
            count=len(r),
            total=sum(q[2] for q in r),
            least=min(q[2] for q in r),
            first=min(q[3] for q in r),
            proof=digest(r),
        )
    body = dict(
        rankEligible=False,
        former=digest([]),
        unchangedPlay=True,
        summary=summary,
        rows=data,
    )
    out.write_bytes(lzma.compress(encode(body), preset=1))
    require(
        json.loads(lzma.decompress(out.read_bytes())) == json.loads(encode(body)),
        "readback",
    )
    print(summary, flush=True)


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:4]))
