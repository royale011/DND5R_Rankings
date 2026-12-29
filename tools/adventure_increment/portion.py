"""Partition predeclared station inputs. Every seal refers to its original worker."""

from pathlib import Path
import inspect, sys, gzip, json
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from field_report import guarded
from totals import load
import target_order


def run(root, label, start, stop, *other):
    require(0 <= start < stop <= 572, "empty partition")
    cases = list(range(start, stop))
    require(len(other) % 2 == 0, "unpaired range")
    for a, b in zip(other[::2], other[1::2], strict=True):
        require(0 <= a < b <= 572 and a > cases[-1], "overlap")
        cases.extend(range(a, b))
    base = inspect.getsource(target_order.run)
    marker = 'cases = [299] if MODE == "witness" else list(range(572))'
    require(base.count(marker) == 1, "schedule changed")
    exec(
        compile(
            base.replace(marker, "cases = " + repr(cases)),
            "<assigned rows>",
            "exec",
        ),
        vars(target_order),
    )
    target_order.run(root, label, "all")


def join(root, dest, labels):
    require(
        not dest.exists() and dest.resolve().is_relative_to("/tmp"), "external folder"
    )
    dest.mkdir()
    packets = {}
    timing = {}
    for label in labels:
        path = root / (label + "-data")
        stamp = (path / "plan").read_text()
        if (path / "timing.json").exists():
            timing[label] = load(path / "timing.json")
            if (
                timing[label].get("status") == "interrupted"
                and (root / (label + ".json")).exists()
            ):
                timing[label]["resumed"] = guarded(root, label)
        else:
            timing[label] = guarded(root, label)
        count = 0
        for file in path.glob("*.gz"):
            i = int(file.stem)
            d = json.loads(gzip.decompress(file.read_bytes()))
            require(
                i not in packets
                and d["i"] == i
                and d["seal"] == stamp
                and d["proof"] == digest([stamp, i, d["rows"]]),
                "changed or duplicate",
            )
            packets[i] = (label, stamp, d["proof"])
            count += 1
        require(count > 0, "empty completion")
    require(sorted(packets) == list(range(572)), "missing starts")
    stamp = digest([packets[i] for i in range(572)])
    (dest / "plan").write_text(stamp)
    (dest / "origins.json").write_bytes(
        encode(dict(members=[packets[i] for i in range(572)], timing=timing))
    )
    for i in range(572):
        label, source, proof = packets[i]
        file = root / (label + "-data") / f"{i}.gz"
        d = json.loads(gzip.decompress(file.read_bytes()))
        require(
            d["seal"] == source
            and d["proof"] == proof == digest([source, i, d["rows"]]),
            "changed data",
        )
        d.update(
            source=source,
            sourceProof=proof,
            seal=stamp,
            proof=digest([stamp, i, d["rows"]]),
        )
        (dest / file.name).write_bytes(gzip.compress(encode(d), 1, mtime=0))
    print(len(packets), stamp)


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(Path(sys.argv[2]), sys.argv[3], *map(int, sys.argv[4:]))
    elif sys.argv[1] == "join":
        join(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:])
