"""Isolated integrity benchmark. No score publication or edits to an existing edition."""

import fnmatch
import json
import shutil
import sys
import time
from pathlib import Path

from strength import compile_vectors, release
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import PUBLIC, ROOT, checksum, current_release

GIB = 1 << 30
RESERVE = 300 * GIB


def check(path, needed, keep):
    free = shutil.disk_usage(path).free
    require(free >= keep + needed, "pause before writing: insufficient disk")
    return free


def main(source, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(source.resolve()),
        "use fresh external output",
    )
    current = current_release(source)
    ref = current_release(PUBLIC)
    require(
        checksum(current / "release.json") == checksum(ref / "release.json"), "different release"
    )
    parts = json.loads((current / "release.json").read_bytes())["files"]
    score = ("baseline.sqlite3", "score-basis.sqlite3")
    domains = compile_vectors.DOMAIN_FILES
    selected = [f for f in parts if any(fnmatch.fnmatchcase(f, p) for p in (*score, *domains))]
    bound = sum(parts[f]["bytes"] for f in selected)
    require(bound + 3 * GIB < 14 * GIB, "new archive, review budget")
    check(source, 0, RESERVE)
    same = source.stat().st_dev == out.parent.stat().st_dev
    keep = RESERVE if same else 8 * GIB
    check(out.parent, bound + 3 * GIB, keep)
    out.mkdir(mode=0o700)
    first = time.perf_counter()
    for path, patterns in ((out / "terms", domains), (out / "compare", score)):
        release.hydrate(source, patterns, version=current.name, destination=path, deep=True)
    read = time.perf_counter() - first
    print("input", current.name, bound, len(selected), read, flush=True)
    check(out, 2 * GIB, keep)
    start = time.perf_counter()
    stats = compile_vectors.compile_bank(out / "terms", out / "rebuilt")
    middle = time.perf_counter()
    print("rebuilt", middle - start, stats, flush=True)
    check(out, GIB, keep)
    test = compile_vectors.compare_bank(out / "rebuilt", out / "compare")
    require(test["maximum_difference_pp"] == 0, "comparison is not exact")
    measured = {
        "version": current.name,
        "archive": sum(v["bytes"] for v in parts.values()),
        "selectedBytes": bound,
        "files": len(selected),
        "compile": stats,
        "comparison": test,
        "readSeconds": read,
        "compileSeconds": middle - start,
        "compareSeconds": time.perf_counter() - middle,
        "scoreBytes": (out / "rebuilt/score-basis.sqlite3").stat().st_size,
        "rankEligible": False,
    }
    (out / "measured.json").write_bytes(encode(measured))
    print(test, flush=True)


def careers(source, out):
    import os

    from strength import build_careers
    from strength.scoring import Scores

    extra = (
        "damage-13-base-*",
        "damage-build-*",
        "damage-independent-builds-ready.json",
        "review-index.sqlite3",
    )
    official = (build_careers.ROSTER, build_careers.MATRIX, "build-score-ready.json")
    version = current_release(source).name
    keep = RESERVE if out.stat().st_dev == source.stat().st_dev else 8 * GIB
    check(out, 2 * GIB, keep)
    print("hydrate builds", version, flush=True)
    extras = release.hydrate(source, extra, version=version, destination=out / "inputs", deep=True)
    other = release.hydrate(
        source, official, version=version, destination=out / "before", deep=True
    )
    folder = out / "named"
    folder.mkdir()
    for loc in (out / "terms", extras):
        for f in loc.iterdir():
            if f.name not in ("release.json", "local-state.json") and not f.name.endswith(
                ("-wal", "-shm")
            ):
                os.link(f, folder / f.name)
    shutil.copyfile(out / "rebuilt/baseline.sqlite3", folder / "baseline.sqlite3")
    start = time.perf_counter()
    proof = build_careers.build(folder)
    elapsed = time.perf_counter() - start
    a, b = [
        Scores(loc, build_careers.MATRIX, baseline_name=build_careers.ROSTER)
        for loc in (other, folder)
    ]
    require(
        a.by_key.keys() == b.by_key.keys() and a.evaluate() == b.evaluate(), "changed career scores"
    )
    n = 0
    for key, tag in a.by_key.items():
        for level in range(1, tag.level_limit + 1):
            for e in ("standard", "setting"):
                for team in ("mixed", "bard"):
                    terms = a.level_terms(key, level, e, team)
                    require(
                        terms == b.level_terms(key, level, e, team), "different build coordinates"
                    )
                    n += len(terms)
    details = {
        "seconds": elapsed,
        "positions": n,
        "archivedCareers": proof["careers"],
        "output": (folder / build_careers.MATRIX).stat().st_size,
        "rankEligible": False,
    }
    (out / "builds.json").write_bytes(encode(details))
    print(details, flush=True)


if __name__ == "__main__":
    paths = list(map(Path, sys.argv[1:]))
    main(*paths)
    careers(*paths)
