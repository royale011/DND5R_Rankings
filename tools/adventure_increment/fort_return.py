"""Validate every Windows continuation before publishing a diagnostic readout."""

from pathlib import Path
import gzip, sys, hashlib, zipfile, json, os
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from order_report import verify
from pair_plan import sha
from totals import load


def recover(root, src, out, kind, start=0, stop=572):
    sparse = kind == "resume"
    if sparse:
        kind = "all"
    require(0 <= start < stop <= 572, "range")
    require(
        kind in ("witness", "all") and out.resolve().is_relative_to("/tmp"), "scope"
    )
    package = src / "input.zip"
    key = sha(package)
    with zipfile.ZipFile(package) as z:
        pin = z.read("entry.json")
        bind = json.loads(pin)
        for name in (
            "target_order.py",
            "priority.py",
            "power_grants.py",
            "caster13.py",
            "rotate13.py",
        ):
            require(
                bind["study/" + name] == sha(Path(__file__).with_name(name)),
                "different observer",
            )
        for n in ("fieldCold", "fieldC"):
            for i in range(572):
                file = f"{n}-data/{i}.gz"
                require(bind[file] == sha(root / file), "changed comparison")
    mark = hashlib.sha256(pin + kind.encode()).hexdigest()
    i = 299 if kind == "witness" else start
    bound = 300 if kind == "witness" else stop
    out.mkdir(exist_ok=True)
    address = out / "plan"
    if address.exists():
        require(address.read_text() == mark, "incompatible recovery")
    else:
        require(not any(out.iterdir()), "dirty folder")
        address.write_text(mark)
    confirmed = []
    parts = []
    while i < bound:
        if sparse and not (src / f"{kind}{i}.json").exists():
            i += 1
            continue
        header = src / f"{kind}{i}.json"
        d = load(header)
        require(
            d["trialOnly"]
            and d["mode"] == kind
            and d["first"] == i
            and d["program"] == key
            and d["stamp"] == mark
            and 0 < d["count"] == len(d["work"])
            and i + d["count"] <= bound,
            "worker envelope",
        )
        body = header.with_suffix(".gz").read_bytes()
        require(hashlib.sha256(body).hexdigest() == d["checksum"], "transport")
        pos = 0
        for number, size, h in d["work"]:
            item = body[pos : pos + size]
            pos += size
            require(number == i and hashlib.sha256(item).hexdigest() == h, "sequence")
            obj = json.loads(gzip.decompress(item))
            require(
                obj["i"] == i
                and obj["seal"] == mark
                and digest([mark, i, obj["rows"]]) == obj["proof"],
                "weak evidence",
            )
            if kind == "witness":
                reference = json.loads(
                    gzip.decompress((root / "fortMatched-data/299.gz").read_bytes())
                )
                require(
                    encode(reference["rows"]) == encode(obj["rows"]),
                    "different decisions, credentials or outcomes",
                )
            f = out / f"{i}.gz"
            if f.exists():
                require(f.read_bytes() == item, "colliding record")
            else:
                with f.open("xb") as stream:
                    stream.write(item)
                    stream.flush()
                    os.fsync(stream.fileno())
                require(f.read_bytes() == item, "readback")
            confirmed.append([i, obj["rows"]])
            i += 1
        require(pos == len(body), "transport residue")
        parts.append({k: v for k, v in d.items() if k != "work"})
    if sparse:
        require(
            parts and len(list(src.glob("all*.json"))) == len(parts),
            "missing or overlapping groups",
        )
        # Only the joined table can attest to the whole rotation.
    elif kind == "witness" or (start, stop) == (0, 572):
        verify("station", confirmed, kind == "witness")
    else:
        require(
            [i for i, _ in confirmed] == list(range(start, stop)), "incomplete cohort"
        )
        # Per-profile coverage is checked again on the joined 572 openings.
    ticks = sum(q["wall"] for q in parts)
    data = dict(
        portion=kind,
        work=ticks,
        trialOnly=True,
        elapsed=max(p["localReceived"] for p in parts)
        - min(p["localStart"] for p in parts),
        parts=parts,
        memberDigest=digest(confirmed),
    )
    (out / "timing.json").write_bytes(encode(data))
    print(
        kind, len(confirmed), data["memberDigest"], ticks / 1e9, data["elapsed"] / 1e9
    )


if __name__ == "__main__":
    recover(*map(Path, sys.argv[1:4]), sys.argv[4], *map(int, sys.argv[5:7]))
