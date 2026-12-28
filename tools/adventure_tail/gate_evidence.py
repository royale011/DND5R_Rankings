"""Review the two payment records against the historical parent and each other."""

import json
import lzma
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

import branch
import ledger
import play
import review
from balances import Payment

from strength.adventure.chain_catalog import require
from strength.adventure.doomvault_edition import sources
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
PUBLIC = ROOT / "docs/work-notes/slot-tail-20261228"
MODES = ("direct", "forward", "reverse")
IDS = list(range(244, 500))


def prior_comparison():
    # The old witness gives all characters' collective state digest and the
    # cleric's own remaining slots. It cannot prove other characters equal.
    old = ROOT / "docs/work-notes/rejoin-20261228/trials.json.xz"
    require(
        checksum(old) == "6e1279da35154f038c82039b78a02ad7bcc5e624571f1484e9cb8fb0eba3d82b",
        "different six-configuration study",
    )
    previous = json.loads(lzma.decompress(old.read_bytes()))["six"]
    info = {(n, i): v[1] for n, i, v, cut in previous["reference"]["items"]}
    trace = {(n, i): v[1] for n, i, v in previous["other"]}
    slots = rest = 0
    for i in range(244, 372):
        for x, y in combinations(range(6), 2):
            a, b = info[x, i], info[y, i]
            if (a["at"], a["stop"], a["passed"]) != (b["at"], b["stop"], b["passed"]):
                continue
            u, v = trace[x, i], trace[y, i]
            if u[0] == v[0]:
                continue
            if u[3] != v[3]:
                slots += 1
            else:
                rest += 1
    require((slots, rest) == (274, 132), "reference changed")
    return {"differentClericSlots": slots, "otherDifferences": rest}


def source():
    d = sources()
    return {k: [d[k]["ref"], d[k]["sha256"]] for k in ("black-gates", "Dispel Magic")}


def observe(home):
    entries = {}
    for i in IDS:
        sides = []
        for grade in (3, 4):
            d = play.data(home / "direct" / str(i) / f"{grade}.gz")
            log = d["record"]
            require(log["actors"][1][0] == "cleric", "witness changed")
            sides.append(
                {
                    "receipt": ledger.identify(d),
                    "hp": log["actors"][1][1],
                    "magic": [
                        [v[0], v[5], v[7]]
                        for v in log["receipts"]
                        if v[1] == "cleric" and v[2] == "cast-dispel-magic"
                    ],
                    "care": [[v["at"], v["before"], v["after"]] for v in log["cure"]],
                    "body": digest([[v[0], v[1]] for v in log["actors"]]),
                    "rolls": digest(log["rolls"]),
                }
            )
        entries[str(i)] = sides
    return entries


def audit(data):
    rows, archive = review.index(review.load(review.DEST))
    require(set(data) == set(MODES), "missing comparator")
    base = data["direct"]["meta"]
    require(base["raw"] == Path(rows[244]["unit"]).name and not base["rankEligible"], "wrong vault")
    require(
        base["original"] == "14f71c8956ffb6dec65211e2c4e4b42018432f71308906e947d7edd19055aa32",
        "unexpected observer",
    )
    costs = {}
    measurements = {}
    original = {}
    table = []
    for mode in MODES:
        read = data[mode]
        require(
            not read["bad"]
            and read["rankEligible"] is False
            and read["mode"] == mode
            and read["meta"] == base
            and read["workers"] == 16
            and read["width"] == 4
            and read["seconds"] > 0,
            "bad workload",
        )
        require(
            [i for i, info, out in read["items"]] == (IDS[::-1] if mode == "reverse" else IDS),
            "wrong ordering",
        )
        counters = Counter()
        times = []
        render = []
        reference = []
        for i, info, out in read["items"]:
            request = rows[i]["request"]
            require(
                rows[i]["day"] == "doors" and len(out) == 2 and info["offered"] in (0, 1),
                "unrecognised request",
            )
            h, j, *_ = archive[i, "parent", 0]
            require(
                [h, digest(j)] == out[0][:2]
                and original.setdefault(i, (info["offered"], out, info))[:2]
                == (info["offered"], out),
                "changed route or payment",
            )
            for stamp, decisions, balance, passed, at in out:
                require(
                    len(stamp) == len(decisions) == 64
                    and type(passed) is bool
                    and type(at) is int
                    and at >= 0
                    and len(balance) == 9
                    and all(type(n) is int and n >= 0 for n in balance),
                    "invalid account",
                )
            notes = data["direct"]["details"][str(i)]
            require([e["receipt"] for e in notes] == [o[0] for o in out], "different resources")
            if info["offered"]:
                for k, side in enumerate(notes):
                    require(side["magic"][0][1:] == ["g31", 3 + k], "wrong statement")
            if info["kind"] == "joint":
                for name in ("body", "hp", "care", "rolls"):
                    require(notes[0][name] == notes[1][name], "incompatible continuation")
            kind = info["kind"]
            if info["offered"]:
                require(
                    info["tail"] >= info["render"] >= 0 and out[0][0] != out[1][0],
                    "missing receipt",
                )
                times.append(info["tail"])
            else:
                require(out[0] == out[1], "diverged without an offer")
            if mode == "direct":
                require(
                    kind == "control"
                    and not info["reason"]
                    and (info["secondTail"] is not None) == bool(info["offered"]),
                    "reference not independent",
                )
            elif kind == "joint":
                require(
                    info["offered"] == 1
                    and info["reason"] is None
                    and info["render"] > 0
                    and info["reads"] > 0,
                    "no witness",
                )
                require(
                    out[0][3:] == out[1][3:]
                    and out[0][1] == out[1][1]
                    and Payment(3, 4).restore(out[0][2]) == tuple(out[1][2]),
                    "changed consequence or lost slot",
                )
                render.append(info["render"])
                reference.append(original[i][2]["secondTail" if mode == "forward" else "tail"])
            elif kind == "same":
                require(not info["offered"] and info["reason"] is None, "removed available option")
            else:
                require(
                    kind == "replay"
                    and info["offered"]
                    and info["reason"]
                    in ("options", "reserve", "exhausted", "unconfirmed", "incomplete")
                    and info.get("secondTail", 0) > 0,
                    "missing fallback",
                )
            counters[info["reason"] or kind] += 1
            if mode == "forward":
                table.append(
                    {
                        "id": i,
                        "level": request["level"],
                        "seed": request["seed"],
                        "grid": request["lane"],
                        "offered": info["offered"],
                        "action": kind,
                        "reason": info["reason"] or "",
                        "hp3": notes[0]["hp"],
                        "hp4": notes[1]["hp"],
                        "care3": notes[0]["care"][0][2] if notes[0]["care"] else "",
                        "care4": notes[1]["care"][0][2] if notes[1]["care"] else "",
                        "third3": out[0][2][2],
                        "fourth3": out[0][2][3],
                        "third4": out[1][2][2],
                        "fourth4": out[1][2][3],
                        "end3": out[0][4],
                        "end4": out[1][4],
                        "delivery3": int(out[0][3]),
                        "delivery4": int(out[1][3]),
                    }
                )
        costs[mode] = read["seconds"]
        measurements[mode] = {
            "counts": dict(counters),
            "offered": len(times),
            "shared": len(render),
            "renderMs": sum(render),
            "otherMs": sum(reference),
        }
    require(
        len(table) == 256
        and {x["grid"] for x in table} == {"square", "alternating"}
        and measurements["direct"]["offered"] > 0
        and all(measurements[k]["shared"] for k in MODES[1:]),
        "missing paired proof",
    )
    result = {
        "seconds": costs,
        "measurements": measurements,
        "entries": len(table),
        "prior": prior_comparison(),
        "changedHP": sum(x["hp3"] != x["hp4"] for x in table),
        "changedTime": sum(x["end3"] != x["end4"] for x in table),
        "changedDelivery": sum(x["delivery3"] != x["delivery4"] for x in table),
        "rankEligible": False,
    }
    return result, table


def files(data):
    summary, table = audit(data)
    html = (
        (HERE / "panel.html.in")
        .read_bytes()
        .replace(b"__SUMMARY__", encode(summary).replace(b"<", b"\\u003c"))
        .replace(b"__CELLS__", encode(table).replace(b"<", b"\\u003c"))
    )
    return {
        "summary.json": encode(summary),
        "payments.csv": review.csv_bytes(table),
        "compare.html": html,
    }


def manifest(folder):
    return {
        "tools": {
            p.name: checksum(p)
            for p in sorted(HERE.iterdir())
            if p.suffix in (".mjs", ".py", ".inc", ".in") and p.name != "checks.py"
        },
        "sources": source(),
        "baseline": checksum(review.DEST / "index.json"),
        "pool": branch.CACHE,
        "rankEligible": False,
        "outputs": {
            k: checksum(folder / k)
            for k in ["summary.json", "payments.csv", "runs.json.xz", "compare.html"]
        },
    }


def pack(home, out):
    ledger.check_space(out, 1 << 26)
    data = {k: play.read(home / k / "index.json") for k in MODES}
    data["direct"]["details"] = observe(home)
    summary = files(data)
    out.mkdir()
    for k, content in summary.items():
        (out / k).write_bytes(content)
    (out / "runs.json.xz").write_bytes(lzma.compress(encode(data), preset=4))
    (out / "index.json").write_bytes(encode(manifest(out)))
    return verify(out)


def verify(folder):
    require(manifest(folder) == play.read(folder / "index.json"), "benchmark moved")
    data = json.loads(lzma.decompress((folder / "runs.json.xz").read_bytes()))
    for key, b in files(data).items():
        require((folder / key).read_bytes() == b, "different " + key)
    return data


if __name__ == "__main__":
    if len(sys.argv) == 3:
        pack(*map(Path, sys.argv[1:]))
    else:
        verify(Path(sys.argv[1]) if len(sys.argv) > 1 else PUBLIC)
