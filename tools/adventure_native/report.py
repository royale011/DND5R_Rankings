"""Validate paired host receipts before reporting. Never drive a solver with a receipt."""

from __future__ import annotations
import csv
import hashlib
import json
import lzma
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

if __package__:
    from .placement import choose
else:
    from placement import choose

CASES = ("both", "even", "schedule", "queued", "interior", "mem", "sustain", "subclass")
HOSTS = ("linux16", "windows8")
VOLUME = "c4cb897446b7336f6fdc83e7c3cec9dd073e94076e78c5d8586dcac282ee01f4"
VECTOR_ROWS = 48800
VECTOR_WIDTH = 129
BLOCKS = (524288, 10088832, 20115664, 50361600, 201326592, 20115664, 524288)


def verify(test, msg):
    if not test:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def js(path):
    return json.loads(path.read_bytes())


def pack(source, dest):
    # Only numeric measurements, tool versions and proof hashes. No vectors or raw identities.
    data = {
        part: {
            h: js(source / (part + "-" + suffix + ".json"))
            for h, suffix in zip(HOSTS, ("flow", "pc"), strict=True)
        }
        for part in CASES
    }
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True, allow_nan=False)
    verify(
        all(
            text not in raw.lower()
            for text in (
                "/home/",
                "/tmp/",
                "users",
                "nero-",
                "homebrew",
                "ssh",
                "desktop",
            )
        ),
        "local identifier",
    )
    validate(dest, data)
    with (dest / "hosts.json.xz").open("xb") as f:
        f.write(lzma.compress(raw.encode("ascii")))


def table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def median_fields(rows, fields):
    return {x: round(median(r[x] for r in rows), 4) for x in fields.split()}


def memory_rows(part, byhost):
    records = []
    seen = {}
    for host, d in byhost.items():
        verify(d["stamp"] == VOLUME, "different numeric source")
        verify(
            sorted(i for _, group in d["groups"] for i in group)
            == sorted(set(i for _, group in d["groups"] for i in group)),
            "ambiguous cache",
        )
        for arm, raw in d["records"].items():
            rows = defaultdict(list)
            allowed = d["placement"][arm]
            verify(
                len(allowed) == len(set(allowed))
                and len(raw) == (98 if arm == "latency" else 64),
                "affinity or sample count",
            )
            for name, index, cores, round_no, layout, n, cpu, wall, value in raw:
                verify(
                    cores == len(allowed) and n > 0 and cpu >= 0 and wall > 0,
                    "invalid timer",
                )
                # Pointers traverse one or eight different chains. Vector alias
                # results must match across layouts, masks and hosts.
                key = (
                    name,
                    index,
                    cores,
                    round_no,
                    n,
                    layout if name == "linked" else -1,
                )
                verify(
                    seen.setdefault(key, value) == value, "different numerical result"
                )
                rows[name, index, cores, layout].append((round_no, cpu / n, wall / n))
            for (name, index, cores, layout), samples in rows.items():
                linked = name == "linked"
                verify(
                    sorted(t[0] for t in samples) == list(range(7 if linked else 8)),
                    "missing round",
                )
                records.append(
                    dict(
                        batch=part,
                        host=host,
                        mask=arm,
                        workers=cores,
                        pattern=name,
                        series=index,
                        layout=layout,
                        vectorOrLinksBytes=(
                            BLOCKS[index] // 64 * 64
                            if linked
                            else (
                                19299 * 1032 + 195200
                                if layout
                                else VECTOR_ROWS * VECTOR_WIDTH * 8
                            )
                        ),
                        rounds=len(samples),
                        zeroCpu=sum(t[1] == 0 for t in samples),
                        cpuNS=round(median(x[1] for x in samples), 4),
                        wallNS=round(median(x[2] for x in samples), 4),
                    )
                )
    return records


def validate(folder, data):
    records = js(folder / "record.json")
    proof = js(folder / "digests.json")
    verify(
        sha((folder / "digests.json").read_bytes()) == records["proof"]
        and not records["rankEligible"],
        "receipt changed",
    )
    verify(
        len(records["cases"]) == len(proof) == 232
        and records["total"] == sum(x[1] for x in proof.values()) == 577496,
        "wrong coverage",
    )
    for i, r in enumerate(records["cases"]):
        verify(
            r["events"] == proof[str(i)][1]
            and r["label"] == i
            and r["scoreUnits"] == 27500 * r["safe"] + 45 * r["admitted"],
            "wrong score",
        )
    strategy = js(folder / "strategy.json")
    verify(set(data) == set(CASES), "missing experiment")
    summaries = []
    hardware = []
    journal = []
    for part in CASES:
        byhost = data[part]
        verify(set(byhost) == set(HOSTS), "missing host")
        left, right = byhost.values()
        for key in ("node", "inputs", "hashes"):
            if key in left:
                verify(left[key] == right[key], "different input " + key)
        if part in ("mem", "sustain"):
            hardware.extend(memory_rows(part, byhost))
        for host, v in byhost.items():
            verify(
                v["rankEligible"] is False
                and (v["platform"], v["cores"])
                == (("linux", 16) if host == HOSTS[0] else ("win32", 8)),
                "unexpected host",
            )
            if part in ("mem", "sustain"):
                continue
            if part == "subclass":
                edit = v["edit"]
                verify(
                    (
                        edit["slots"],
                        edit["eligible"],
                        edit["changedFaces"],
                        edit["physical"],
                        edit["first"],
                    )
                    == (96000, 20280, 15210, 730, 24015),
                    "different intervention",
                )
                verify(
                    0
                    < edit["restore"]
                    <= edit["filtered"]
                    <= edit["preview"]
                    <= edit["ready"]
                    < edit["includingProof"],
                    "wrong timeline",
                )
                verify(
                    strategy["hashes"]
                    == {key: v[key]["receipts"] for key in ("edit", "strategy")}
                    and edit["receipts"]["updated.bin"]
                    == edit["receipts"]["independent.bin"],
                    "independent replay",
                )
                warm, reused = v["tuning"]
                pick, why = choose(warm["history"], warm["default"], "totalMS")
                verify(
                    pick == warm["choice"] == reused["choice"]
                    and why == warm["reason"]
                    and warm["scope"] == reused["scope"]
                    and reused["reason"] == "reused",
                    "changed plan",
                )
                continue
            if part in ("both", "even", "schedule"):
                if part == "schedule":
                    verify(
                        sha((folder / "timed.txt").read_bytes())
                        == v["inputs"]["timed.txt"],
                        "different budget queue",
                    )
                for f in (
                    "actors.txt",
                    "all.txt",
                    "digests.json",
                    "batch.txt",
                    "single.txt",
                ):
                    verify(
                        sha((folder / f).read_bytes()) == v["inputs"][f],
                        "changed fixture",
                    )
                pairs = defaultdict(list)
                for r in v["rows"]:
                    verify(
                        r["count"]
                        == {"batch": 32, "single": 1, "all": 232, "timed": 32}[
                            r["series"]
                        ],
                        "wrong count",
                    )
                    verify(
                        r["totalMS"] > 0
                        and abs(
                            r["totalMS"] - r["processMS"] - r["syncMS"] - r["readMS"]
                        )
                        < 1e-6,
                        "lost time",
                    )
                    if r["series"] == "all":
                        verify(r["bytes"] == 69770055, "different output")
                    pairs[r["cores"], r["series"], r["arm"]].append(r)
                for (cores, series, arm), rows in sorted(pairs.items()):
                    verify(
                        len(rows)
                        == (
                            3
                            if series == "timed"
                            else 1
                            if series == "all" and part == "both"
                            else 4
                        ),
                        "incomplete pair",
                    )
                    summaries.append(
                        dict(
                            batch=part,
                            host=host,
                            workers=cores,
                            series=series,
                            mode=arm,
                            rounds=len(rows),
                            **median_fields(rows, "processMS syncMS readMS totalMS"),
                        )
                    )
                continue
            for f in ("actors.txt", "all.txt", "digests.json"):
                verify(
                    sha((folder / f).read_bytes()) == v["hashes"][f],
                    "different queue input",
                )
            a, b = v["retry"]
            verify(
                a["count"] == 32
                and b["count"] == 200
                and a["bytes"] + b["bytes"] == 69770055,
                "missing restart",
            )
            for n in sorted({8, v["cores"]}):
                for mode in ("files", "group", "background"):
                    rows = [
                        r for r in v["records"] if r["mode"] == mode and r["cores"] == n
                    ]
                    verify(
                        sorted(r["iteration"] for r in rows) == list(range(6)),
                        "bad schedule",
                    )
                    verify(
                        all(
                            r["bytes"] == 69770055
                            and r["count"] == 232
                            and r["files"] == (232 if mode == "files" else 15)
                            and 0
                            < r["firstMemoryMS"]
                            <= r["firstCommitMS"]
                            <= r["firstVerifiedMS"]
                            <= r["totalMS"]
                            and r["pending"] <= 2
                            and r["queuedBytes"] <= 64 << 20
                            and abs(r["totalMS"] - r["savedMS"] - r["finalCheckMS"])
                            < 1e-6
                            for r in rows
                        ),
                        "wrong queue receipt",
                    )
                    speed = (
                        round(median(160000 / r["middle160MS"] for r in rows), 2)
                        if part == "interior"
                        else None
                    )
                    journal.append(
                        dict(
                            batch=part,
                            host=host,
                            workers=n,
                            mode=mode,
                            rounds=6,
                            **median_fields(
                                rows,
                                "firstMemoryMS firstCommitMS firstVerifiedMS savedMS drainMS busyQueueMS finalCheckMS totalMS",
                            ),
                            middlePerSecond=speed,
                            peakProcess=max(r["peakBytes"] for r in rows),
                            peakPending=max(r["pending"] for r in rows),
                            peakQueuedBytes=max(r["queuedBytes"] for r in rows),
                        )
                    )
    return summaries, hardware, journal


def report(folder, out):
    results = validate(
        folder, json.loads(lzma.decompress((folder / "hosts.json.xz").read_bytes()))
    )
    out.mkdir(parents=True, exist_ok=True)
    for filename, rows in zip(
        ("time.csv", "memory.csv", "journal.csv"), results, strict=True
    ):
        table(out / filename, rows)


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:3]))
