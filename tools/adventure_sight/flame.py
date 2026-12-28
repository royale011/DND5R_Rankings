"""Fold Node CPU samples to local function names. No user paths or runtime arguments."""

import json
import lzma
import pstats
import re
import sys
from collections import Counter
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def name(frame):
    url = frame["url"]
    file = Path(url).name if url and (url.startswith(("node:", "file:"))) else ""
    file = file.split("?")[0].removesuffix(".mjs")
    file = re.sub("[^a-zA-Z0-9_-]+", "", file)[:45]
    symbol = frame["functionName"]
    if not re.fullmatch(r"[a-zA-Z0-9$_.#() <>-]{0,88}", symbol):
        symbol = ""
    return (
        (file + "." if file else "")
        + (symbol or "(anonymous)")
        + (("@" + str(frame["lineNumber"] + 1)) if file and not symbol else "")
    )


def stacks(root):
    result = Counter()
    files = sorted(root.glob("*.cpuprofile"))
    require(len(files) == 16, "missing worker profile")
    for file in files:
        doc = json.loads(file.read_bytes())
        nodes = {r["id"]: name(r["callFrame"]) for r in doc["nodes"]}
        parents = {s: k["id"] for k in doc["nodes"] for s in k.get("children", ())}
        for leaf, count in Counter(doc["samples"]).items():
            path = []
            while leaf:
                v = nodes[leaf]
                if v != "(root)":
                    path.append(v)
                leaf = parents.get(leaf)
            result[tuple(reversed(path)) or ("system",)] += count
    return result


def fold(root, tag):
    paths = stacks(root)
    names = sorted({k for p in paths for k in p})
    codes = {v: i for i, v in enumerate(names)}
    flat = Counter()
    tree = Counter()
    parents = Counter()
    for stack, n in paths.items():
        flat[stack[-1]] += n
        if "structuredClone" in stack[-1] or stack[-1].endswith(".remember"):
            parents[stack[-3:]] += n
        for t in set(stack):
            tree[t] += n
    print(
        tag,
        paths.total(),
        len(paths),
        "own",
        [(k, round(v / paths.total() * 100, 2)) for k, v in flat.most_common(17)],
        flush=True,
    )
    print("parents", parents.most_common(5), flush=True)
    return {
        "functions": names,
        "paths": [[n, *[codes[x] for x in k]] for k, n in sorted(paths.items())],
        "total": paths.total(),
    }


def analyse(folder, label):
    raw = {}
    for day in ("2A", "3A"):
        raw[day] = fold(folder / (label + "-" + day), day)
        stats = pstats.Stats(str(folder / (label + "-parent-" + day + ".prof")))
        times = Counter()
        for (file, line, k), (calls, rec, tt, ct, callers) in stats.stats.items():
            key = Path(file).name if file.endswith(".py") else "runtime"
            times[key] += tt
        print(day, round(stats.total_tt, 4), times.most_common(4), flush=True)
        raw[day]["coordinator"] = {"total": stats.total_tt, "clock": dict(times)}
    (folder / (label + "-frames.xz")).write_bytes(lzma.compress(encode(raw), preset=2))


if __name__ == "__main__":
    analyse(Path(sys.argv[1]), sys.argv[2])
