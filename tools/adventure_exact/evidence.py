"""Export only numerical measurements. No player text, local capacity, caches or source extracts."""

import csv
import sys
from pathlib import Path

from sizing import estimates, raw

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).parent


def publish(run, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "separate evidence directory",
    )
    out.mkdir()
    files = {}

    def save(name, content):
        target = out / name
        target.write_bytes(encode(content))
        files[name] = checksum(target)

    def table(name, data):
        with (out / name).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=[*data[0], "rankEligible"], lineterminator="\n"
            )
            writer.writeheader()
            for r in data:
                writer.writerow({**r, "rankEligible": False})
        files[name] = checksum(out / name)

    articles = raw(run / "estimate/space.json")
    costs = articles["profiles"]
    save("prices.json", costs)
    queue = raw(run / "schedule/counts.json")
    require(
        queue["positions"] == articles["positions"]
        and queue["subjects"] == 568
        and queue["parties"] == 211898544
        and not queue["rankEligible"],
        "lost schedule",
    )
    save("positions.json", queue)
    check = estimates(costs, articles["spare"], scratch=articles["scratchScenario"])
    require(all(articles[k] == q for k, q in check.items()), "wrong space summary")
    table("size.csv", articles["measured"])
    save("road.json", raw(run / "road/comparison.json"))
    speed = raw(run / "estimate/speed.json")
    require(speed["timings"]["events"] == 1143343, "incomplete paired event audit")
    save("speed.json", speed)
    vecna = raw(run / "vecna/measure.json")
    require(
        len(vecna) == 10 and all(row["count"] == 144 and row["workers"] == 16 for row in vecna),
        "changed roles",
    )
    for role in ("full", "Wizard", "Bard", "Paladin", "Rogue"):
        pair = [row for row in vecna if row["role"] == role]
        require(
            {q["width"] for q in pair} == {4, 9} and len({q["trace"] for q in pair}) == 1,
            "changed execution",
        )
    save("vecna.json", vecna)
    crown = raw(run / "crown/timing.json")
    for field in ("measure", "alternate"):
        group = crown[field]
        require(
            len({q["complete"] for q in group}) == 1
            and all(
                q["rows"] == 21736 and q["rankEligible"] is False and q["groups"] == 6
                for q in group
            ),
            "different payment",
        )
    save("crown.json", crown)
    compact = raw(run / "frames/slabs.json")
    save("frames.json", compact)
    save("native.json", raw(run / "native/traffic.json"))
    main = raw(run / "basis/measured.json")
    builds = raw(run / "basis/builds.json")
    require(main["comparison"]["maximum_difference_pp"] == 0, "numerical drift")
    save("vectors.json", {"previous": main, "archivedBuilds": builds, "rankEligible": False})
    save("storage.json", raw(run / "sizes/measure.json"))
    stamps = {
        p.name: checksum(p) for p in sorted(HERE.iterdir()) if p.suffix in (".py", ".inc", ".mjs")
    }
    (out / "checks.json").write_bytes(
        encode({"files": files, "programs": stamps, "rankEligible": False})
    )
    print(len(stamps), "programs", len(files), "summaries")


if __name__ == "__main__":
    publish(*map(Path, sys.argv[1:]))
