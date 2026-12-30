"""Read the same full-world receipts with/without a Node CPU sampling run."""

from pathlib import Path
from collections import Counter
from time import perf_counter_ns as now
import sys, subprocess
from strength.adventure.validation import digest, encode
from strength.adventure.chain_catalog import require
from gate_pool import accepted
from totals import load


def compare(edition, folder, out):
    require(not out.exists() and out.resolve().is_relative_to("/tmp"), "fresh")
    out.mkdir()
    src = folder / "run.mjs"
    pack = edition / (edition / "address").read_text().strip()
    data = load(folder / "all.json")
    # Different combinations and entirely new heroes. No selection by observed difficulty.
    items = [data[i * 22 + i] for i in range(22)]
    expected = None
    samples = []
    for i in range(2):
        trial = items[:: 1 if i == 0 else -1]
        q, a = out / (str(i) + ".input"), out / (str(i) + ".result")
        q.write_bytes(encode(trial))
        profile = (
            ["--cpu-prof", "--cpu-prof-interval=1500", "--cpu-prof-dir=" + str(out)]
            if not i
            else []
        )
        tick = now()
        subprocess.run(
            ["node", "--v8-pool-size=1", *profile, src, pack, q, a], check=True
        )
        played = now()
        t = load(a)
        require([r[0] for r in t] == trial, "lost order")
        for query, receipt in t:
            accepted(query, receipt)
        if expected is None:
            expected = t
        else:
            require(t[::-1] == expected, "leaked state")
        samples.append([played - tick, now() - played])
    [path] = out.glob("*.cpuprofile")
    tape = load(path)
    freq = Counter()
    for node in tape["nodes"]:
        frame = node["callFrame"]
        k = Path(frame["url"]).name, frame["functionName"], frame["lineNumber"] + 1
        freq[k] += node.get("hitCount", 0)
    result = dict(
        input=digest(items),
        program=pack.name,
        samples=samples,
        output=digest(expected),
        total=sum(freq.values()),
        cpu=[[*k, n] for k, n in freq.most_common(45)],
        rankEligible=False,
    )
    (out / "breakdown.json").write_bytes(encode(result))
    print(result["total"], samples, freq.most_common(10))


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:4]))
