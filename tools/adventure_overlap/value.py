"""Capacity receipts, paired per-GiB calibration and unique parked states."""

import csv, sys
from pathlib import Path
from statistics import median, mean
from collections import defaultdict
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT, checksum
from strength.residency import per_gib

if __package__:
    from .outcomes import xz, load, table
else:
    from outcomes import xz, load, table
D = ROOT / "docs/work-notes/native-20261229"


def ingest(source, dest):
    csvfile = source / "2E-memory-samples.csv"
    details = source / "2E-memory-notes.json"
    info = load(details)
    samples = defaultdict(list)
    with csvfile.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            tag = (
                r["reply_mode"],
                int(r["first_position"]),
                r["side"],
                int(r["matching_receipts_in_group"]),
            )
            require(
                int(r["combined_anon_KiB"])
                == int(r["node_anon_KiB"]) + int(r["wrapper_anon_KiB"]),
                "memory scopes",
            )
            samples[tag].append(
                [
                    int(r[k])
                    for k in ("hit", "combined_anon_KiB", "group_sampled_peak_anon_KiB")
                ]
            )
    require([list(k) for k in samples] == info["results"], "changed pilot")
    data = dict(
        parked=[dict(case=k, readings=v) for k, v in samples.items()],
        gc=info["gc"]["observation"],
        scoresKiB=info["scores"]["loadedKiB"] - info["scores"]["baseKiB"],
        sampleFiles=[checksum(csvfile), checksum(details)],
        source=info["driverSHA256"],
        rankEligible=False,
    )
    (dest / "sample.json").write_bytes(encode(data))


def measure(folder):
    d = load(folder / "sample.json")
    hits = []
    peaks = []
    total = 0
    for v in d["parked"]:
        require(
            [a[0] for a in v["readings"]] == [1, 2, 3, 4]
            and len({a[2] for a in v["readings"]}) == 1,
            "not paired",
        )
        total += v["case"][-1]
        hits.extend(a[1] for a in v["readings"])
        peaks.append(v["readings"][0][2])
    require((len(hits), len(peaks), total) == (24, 6, 38), "repeated cost")
    return dict(
        low=min(hits) / 1024,
        average=mean(hits) / 1024,
        high=max(hits) / 1024,
        peak=max(peaks) / 1024,
        releasedHeap=(d["gc"]["before"][0] - d["gc"]["after"][0]) / 1048576,
        releasedAnon=(d["gc"]["before"][2] - d["gc"]["after"][2]) / 1048576,
    )


def report(folder, dest):
    measure(folder)
    demo = load(folder / "sample.json")
    loaded = load(D / "loaded.json")
    rows = {(v["iteration"], v["mode"]): v for v in loaded["records"]}
    require(len(rows) == 20 and len(set(loaded["proof"])) == 2, "changed public roster")
    difference = median(
        rows[i, "load"]["totalMS"] - rows[i, "warm"]["totalMS"] for i in range(10)
    )
    memory = demo["scoresKiB"] * 1024
    records = [
        dict(
            example="scores",
            bytes=memory,
            denominator="measured-anonymous",
            type="paired",
            referenceMS=None,
            differenceMS=difference,
            sPerGiB=per_gib(difference / 1e3, memory),
            rankEligible=False,
        )
    ]
    basis = xz(D / "hosts.json.xz")["subclass"]
    for h, trials in basis.items():
        t = trials["edit"]
        require(
            t["slots"] == 96000
            and t["physical"] == 730
            and t["receipts"]["updated.bin"] == t["receipts"]["independent.bin"],
            "revision",
        )
        ledger = t["slots"] * 52
        records.append(
            dict(
                example=h + "-edit",
                bytes=ledger,
                denominator="payload",
                type="upper-bound",
                referenceMS=t["baseline"] * 1e3,
                differenceMS=t["restore"] * 1e3,
                sPerGiB=per_gib(t["restore"], ledger),
                rankEligible=False,
            )
        )
    previous = load(D.parent / "structures-20261229/spot.json")
    require(
        len(previous["records"]) == 100
        and sum(r["reuse"] for r in previous["records"]) == 10,
        "UA scope",
    )
    # An observation about eligibility is not a memory saving.
    table(dest / "per-gib.csv", records)


if __name__ == "__main__":
    if sys.argv[1] == "capture":
        ingest(*map(Path, sys.argv[2:4]))
    else:
        report(*map(Path, sys.argv[1:3]))
