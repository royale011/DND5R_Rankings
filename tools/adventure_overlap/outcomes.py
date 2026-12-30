"""Check all reference receipts and reconstruct public timings from anonymized evidence."""

from pathlib import Path
import csv, json, sys, hashlib, lzma, gzip
from statistics import median
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from strength.storage import ROOT, checksum

D = ROOT / "docs/work-notes"
B = ("linux16", "windows8")
JOB = "624eb26f366c22a1b139b984c3a1b742896f7625b48a72739533a527ea10cca9"
RECEIPT = "8239d3a7d8a4bd910b0a188b07b189d9c71bf3bce219d9c9ad5b86c1adef3299"


def load(f):
    return json.loads(f.read_bytes())


def xz(f):
    return json.loads(lzma.decompress(f.read_bytes()))


def table(path, records):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def gather(root, target):
    # The host timings intentionally exclude private archives and character inputs.
    study = {
        stage: {
            machine: load(root / (name + ".json"))
            for machine, name in zip(B, names, strict=True)
        }
        for stage, names in [
            ("initial", ("boot-flow", "pilot-pc")),
            ("followup", ("fresh-flow", "replica-pc")),
        ]
    }
    mixed = load(root / "chain1.json")
    day = root / "day"
    court = {}
    for name in (
        "ref",
        "priorRev",
        "courtRun",
        "court7",
        "courtReverse",
        "smokeCompact",
    ):
        folder = day / name
        entry = load(folder / ("rates.json" if name == "ref" else "measured.json"))
        report = entry["report"]
        path = folder / ("2E-" + report["method"])
        checks = [
            [
                f.relative_to(path).as_posix(),
                hashlib.sha256(gzip.decompress(f.read_bytes())).hexdigest(),
            ]
            for f in sorted(path.glob("*/*.gz"))
        ]
        require(
            len(checks) == 104 and digest(checks) == RECEIPT,
            "different decompressed record",
        )
        court[name] = dict(
            report=report,
            log=digest(checks),
            children=[
                r.get("wall", r.get("elapsed"))
                for r in (entry.get("processes") or entry["workers"])
            ],
            scope=checksum(folder / "index.json"),
            driver=checksum(folder / "2E.mjs"),
            total=entry.get("seconds"),
        )
    from batch import file

    old = xz(D / "sight-20261228/returns.xz")["arms"]
    road = {}
    for name in (
        "town",
        "road",
        "oldA",
        "oldB",
        "secondA",
        "secondB",
        "reverseA",
        "reverseB",
        "roadTrace",
        "streetTrace",
        "hotA",
        "hotB",
    ):
        folder = root / "sight" / name
        r = load(folder / "time.json")
        ids = old[r["day"]]
        for v in ids:
            blob = gzip.decompress(file(folder, v[0], v[1]).read_bytes())
            require(
                hashlib.sha256(blob).hexdigest() == v[-1],
                "different earlier observation",
            )
        road[name] = dict(
            earlier=digest([v[-1] for v in ids]),
            **{
                k: r[k]
                for k in (
                    "setup",
                    "seconds",
                    "jobs",
                    "day",
                    "count",
                    "kind",
                    "method",
                    "scope",
                    "packs",
                    "reverse",
                    "rankEligible",
                )
            },
        )
    result = encode(
        dict(boot=study, combined=mixed, court=court, others=road, rankEligible=False)
    )
    require(
        not any(
            t in result.lower()
            for t in (b"nero-", b"/tmp/", b"/home/", b"users/", b"homebrew", b"ssh_")
        ),
        "machine specific data",
    )
    (target / "timings.json.xz").write_bytes(lzma.compress(result))


def boot_rows(doc):
    table = []
    frames = {}
    ref = xz(D / "native-20261229/short.json.xz")["C"]
    for stage, results in doc.items():
        require(results[B[0]]["hashes"] == results[B[1]]["hashes"], "different source")
        for host, a in results.items():
            before = ref[host]
            require(
                a["cores"] == before["cores"]
                and a["kernel"] == before["kernel"]
                and a["devices"] == [before["devices"][before["chosen"]]]
                and not a["rankEligible"],
                "device or edition changed",
            )
            rows = a["rows"]
            require(len(rows) == (20 if stage == "initial" else 16), "missing clock")
            for v in rows:
                n = v["count"]
                k = v["variant"]
                require(
                    v["cpu"] + v["gpu"] == n
                    and not v["fault"]
                    and not v["retried"]
                    and not v["discarded"]
                    and v["attempted"] == v["gpu"],
                    "incomplete comparison",
                )
                require(
                    frames.setdefault(n, v["proof"]) == v["proof"],
                    "different raw receipts",
                )
                require(
                    0
                    < v["first"]
                    <= v["last"]
                    <= v["total"]
                    <= v["saved"]
                    <= v["verified"]
                    <= v["outer"],
                    "bad chronology",
                )
                if k == "cpu":
                    require(
                        v["qualified"] is None and not v["gpu"], "unexpected bootstrap"
                    )
                else:
                    require(
                        0
                        <= v["readyStart"]
                        <= v["qualified"]
                        <= v["closed"]
                        <= v["total"],
                        "late cleanup",
                    )
                    require(
                        v["gpu"] <= v["remaining"]
                        and 0 <= n - v["cpuBefore"] - v["remaining"] <= 1,
                        "took a working CPU claim",
                    )
                    if k == "only":
                        require(v["gpu"] == n, "not device-only")
                    if k == "serial":
                        require(v["cpuBefore"] == 0, "not serialized")
            for n, variant in sorted(set((r["count"], r["variant"]) for r in rows)):
                g = [r for r in rows if (r["count"], r["variant"]) == (n, variant)]
                require(
                    sorted(q["round"] for q in g)
                    == list(
                        range((4 if stage == "initial" else 3) if n == 1024 else 1)
                    ),
                    "missing pair",
                )
                info = dict(
                    stage=stage, host=host, batches=n, mode=variant, rounds=len(g)
                )
                for k in (
                    "first",
                    "qualified",
                    "cpuBefore",
                    "remaining",
                    "cpu",
                    "gpu",
                    "last",
                    "closed",
                    "verified",
                    "outer",
                    "write",
                    "check",
                ):
                    vals = [x[k] for x in g if x[k] is not None]
                    duration = k not in ("cpuBefore", "remaining", "cpu", "gpu")
                    info[k + ("MS" if duration else "")] = (
                        round(median(vals) / (1e6 if duration else 1), 4)
                        if vals
                        else None
                    )
                table.append(info)
    return table, frames


def report(folder, target):
    data = xz(folder / "timings.json.xz")
    periods, proof = boot_rows(data["boot"])
    records = []
    for key, r in data["court"].items():
        t = r["report"]
        require(
            t["proof"] == JOB
            and t["count"] == 104
            and r["log"] == RECEIPT
            and t["rulers"] == ["alternating", "square"]
            and not t["rankEligible"],
            "changed jury",
        )
        require(
            len(r["children"]) == (12 if key == "courtRun" else 16), "unexpected jobs"
        )
        records.append(
            dict(
                day="2E",
                variant=key,
                order=t["method"],
                count=t["count"],
                seconds=round(t["seconds"], 5),
                workerS=round(sum(r["children"]), 4),
                proof=r["log"],
                rankEligible=False,
            )
        )
    old = xz(D / "sight-20261228/returns.xz")["arms"]
    for key, v in data["others"].items():
        d = v["day"]
        n = 384 if d == "2A" else 192
        require(
            v["count"] == n
            and len(v["jobs"]) == 16
            and not v["rankEligible"]
            and v["earlier"] == digest([z[-1] for z in old[d]]),
            "different levels",
        )
        if v["method"] == "profile":
            continue
        records.append(
            dict(
                day=d,
                variant=key,
                order="reverse" if v["reverse"] else "fast",
                count=n,
                seconds=round(v["seconds"], 5),
                workerS=round(sum(v["jobs"]), 4),
                proof=v["earlier"],
                rankEligible=False,
            )
        )
    mixed = data["combined"]
    combined = []
    require(
        mixed["kernel"] == data["boot"]["initial"][B[0]]["kernel"]
        and not mixed["rankEligible"]
        and len(mixed["measurements"]) == 9,
        "different co-run",
    )
    for label in ("cpu", "serial", "overlap"):
        right = [v for v in mixed["measurements"] if v["mode"] == label]
        require([v["round"] for v in right] == list(range(3)), "lost pairs")
        for v in right:
            require(
                v["events"] == JOB
                and v["log"] == RECEIPT
                and v["count"] == 104
                and v["dice"] == proof[1024]
                and v["gpu"] == (0 if label == "cpu" else 1024),
                "different joined work",
            )
            require(
                v["wall"] >= max(v["vault"], v["numeric"])
                and (
                    v["wall"] >= v["vault"] + v["numeric"]
                    if label != "overlap"
                    else v["wall"] < v["vault"] + v["numeric"]
                ),
                "wrong clock",
            )
        combined.append(
            dict(
                mode=label,
                rounds=3,
                **{
                    k + "S": round(median(v[k] for v in right) / 1e9, 4)
                    for k in ("vault", "numeric", "wall", "cooling")
                },
                rankEligible=False,
            )
        )
    target.mkdir(parents=True, exist_ok=True)
    table(target / "admission.csv", periods)
    table(target / "routes.csv", records)
    table(target / "together.csv", combined)


if __name__ == "__main__":
    if sys.argv[1] == "capture":
        gather(*map(Path, sys.argv[2:4]))
    else:
        report(*map(Path, sys.argv[1:3]))
