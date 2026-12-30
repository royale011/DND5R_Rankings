"""Account for every received task including transmission and primary-side validation."""

from pathlib import Path
import sys, json, gzip, hashlib
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from totals import load
from pair_plan import sha


def readout(path):
    paths = sorted(path.glob("*.json"), key=lambda p: int(p.stem))
    program = sha(path / "input.zip")
    time0 = previous = 0
    stages = []
    execution = 0
    n = 0
    for p in paths:
        r = load(p)
        require(
            program == r["program"]
            and r["first"] == n == int(p.stem)
            and len(r["work"]) == r["count"]
            and r["trialOnly"],
            "changed packets",
        )
        raw = p.with_suffix(".gz").read_bytes()
        require(hashlib.sha256(raw).hexdigest() == r["checksum"], "lost archive")
        pos = 0
        for k, ns, h, bytes_ in r["work"]:
            rows = gzip.decompress(raw[pos : pos + bytes_])
            require(
                sha_block(rows) == h and int(k) == n and ns > 0,
                "unexpected returned job",
            )
            pos += bytes_
            n += 1
        require(pos == len(raw) and r["localStart"] >= previous, "unexpected overlap")
        previous = r["localVerified"]
        require(
            r["wall"] > 0 and previous >= r["localStart"] + r["wall"], "mixed clocks"
        )
        note = dict(
            first=r["first"],
            batches=r["count"],
            remoteNS=r["wall"],
            cores=r["cores"],
            deviceReading=r["gpuPeak"],
            bytes=len(raw),
            sha=r["checksum"],
            node=r["node"],
            roundTripNS=previous - r["localStart"],
        )
        if note["first"] == 0:
            witness = note
            continue
        if not time0:
            time0 = r["localStart"]
        execution += r["wall"]
        stages.append(note)
    require(n == 287 and witness["batches"] == 1, "unmeasured Windows work")
    return dict(
        witness=witness,
        queue=stages,
        remoteNS=execution,
        toLastConfirmedNS=previous - time0,
        program=program,
        rankEligible=False,
    )


def sha_block(data):
    return hashlib.sha256(data).hexdigest()


def result(root, path, out):
    summary = readout(path)

    def canonical(label):
        d = json.loads(
            gzip.decompress((root / (label + "-data") / "0.gz").read_bytes())
        )
        plan = (root / (label + "-data") / "plan").read_text()
        require(digest([plan, 0, d["rows"]]) == d["proof"], "unverified cases")
        for q, answers in d["rows"]:
            for s in answers:
                require(s.pop("ns") > 0, "time")
        return d["rows"]

    rows = canonical("gateMatching")
    require(rows == canonical("pcSpot") and len(rows) == 15, "cross-host mismatch")
    summary.update(
        witnessDigest=digest(rows), separateRuns=sum(len(z) for q, z in rows)
    )
    out.write_bytes(encode(summary))
    print(
        summary["remoteNS"] / 1e9,
        summary["toLastConfirmedNS"] / 1e9,
        summary["separateRuns"],
    )


if __name__ == "__main__":
    result(*map(Path, sys.argv[1:4]))
