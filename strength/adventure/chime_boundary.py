"""Independent replays at every divergent spell payment."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from .chain_catalog import require
from .stone_days import NODE, jobs
from .validation import encode, verify_bundle

HERE = Path(__file__).parent


def records(work, stage, k):
    p = work / stage
    return [
        json.loads(gzip.decompress((p / ((m + ("-" + k if stage != "base" else "")) + ".gz")).read_bytes()))
        for m in ("strict", "chapter")
    ]


def run(work, n):
    require(not work.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external replay")
    out = work / "boundary"
    out.mkdir()
    from .chime_report import SETS

    for f in ("base", "pressure", "confirm", "knock"):
        for k in SETS[f]:
            a, b = records(work, f, k)
            qs = [
                {"i": i, "q": y["q"]}
                for i, (x, y) in enumerate(zip(a["trials"], b["trials"], strict=True))
                if y["won"] != x["won"]
            ]
            if not qs:
                continue
            files = [work / "assembled" / x["program"] for x in (a, b)]
            for p in files:
                verify_bundle(p, p.name)
            data = jobs([*NODE, str(HERE / "chime_boundary.mjs"), *map(str, files)], qs, n, 8)
            require([r["i"] for r in data] == [r["i"] for r in qs], "wrong comparison")
            (out / (f + "-" + k + ".gz")).write_bytes(gzip.compress(encode(data), mtime=0))
            print(f, k, len(qs), sum(v["changed"] for v in data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
