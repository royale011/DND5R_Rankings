"""Compare replayed CSV bytes across compressors without relaxing published file hashes."""

import gzip
import json
import sys
from pathlib import Path

from .chain_catalog import require
from .live_pilot import sha


def csv_bytes(path):
    data = path.read_bytes()
    return gzip.decompress(data) if path.suffix == ".gz" else data


def compare(reference, rebuilt):
    """For turn_reports using the [filename, count, checksum] table format."""

    def checked(folder):
        meta = json.loads((folder / "evidence.json").read_bytes())
        tables = {}
        for name, n, stamp in meta.pop("tables"):
            require(
                Path(name).name == name
                and name.endswith((".csv", ".csv.gz"))
                and name not in tables
                and n > 0,
                "unknown table",
            )
            file = folder / name
            require(sha(file.read_bytes()) == stamp, "stale archive " + name)
            tables[name] = n
        require(
            tables
            and {p.name for p in folder.iterdir()} == set(tables) | {"evidence.json"},
            "incomplete export",
        )
        return meta, tables

    source, index = checked(reference)
    require(checked(rebuilt) == (source, index), "metadata or row counts changed")
    for name in index:
        require(
            csv_bytes(reference / name) == csv_bytes(rebuilt / name),
            "different CSV " + name,
        )


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
