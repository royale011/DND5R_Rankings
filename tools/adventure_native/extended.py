"""An extended window, distinct from the first two-machine comparison."""

from pathlib import Path
import sys, json, lzma

if __package__:
    from .report import verify, table
    from .routing import qualify
else:
    from report import verify, table
    from routing import qualify


def analyze(folder, target):
    initial = json.loads(lzma.decompress((folder / "gpu.json.xz").read_bytes()))[
        "linux16"
    ]
    run = json.loads(lzma.decompress((folder / "extended.json.xz").read_bytes()))
    for k in ("devices", "chosen", "profiles", "kernel", "compiler", "flags", "cores"):
        verify(initial[k] == run[k], "recheck device")
    for tag, p in run["proof"].items():
        verify(
            all(
                p[k] == initial["proof"][tag][k]
                for k in ("frame", "raw", "jobs", "trials")
            ),
            "changed tape",
        )
    m = run["mixture"]
    rows = m["records"]
    verify(
        len(rows) == 256
        and len({row["proof"] for row in rows}) == 1
        and all(
            r["cases"] == 36
            and r["packets"] == 288
            and r["peakQueue"] <= 2
            and r["temp"] < 91
            and 0 < r["finalMS"] < r["totalMS"]
            for r in rows
        ),
        "partial or altered run",
    )
    modes = ("cpu", "sequential", "reserve", "share")
    results = []
    for first, last in [(0, 64), (0, 16), (16, 32), (32, 48), (48, 64)]:
        sets = {
            mode: [
                dict(r, verified=True)
                for r in rows
                if r["mode"] == mode and first <= r["round"] < last
            ]
            for mode in modes
        }
        verify(
            all(
                [r["round"] for r in group] == list(range(first, last))
                for group in sets.values()
            ),
            "missing rounds",
        )
        trial = qualify(sets)
        results.append(
            dict(
                start=first,
                until=last,
                **{mode: round(trial["wallMS"][mode], 4) for mode in modes},
                maxC=max(v["temp"] for a in sets.values() for v in a),
                selected=trial["pick"],
                reason=trial["reason"],
                rankEligible=False,
            )
        )
    table(target / "extended.csv", results)
    return m["durationMS"] / 1000


if __name__ == "__main__":
    print(analyze(*map(Path, sys.argv[1:3])))
