"""Compare the original full audit, the projected event sequence, and the timing run."""

import json
import sys
import time
from pathlib import Path

from strength.adventure import light_road, road_reuse
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs

ARCHIVE = ROOT / "docs/work-notes/capacity-20261227/audit.json"
TAIL = Path(__file__).with_name("light_events.mjs")


def validate(events, fast, archive):
    """All sixteen original ledger hashes, all visible decisions and terminal states."""
    require(
        events["rankEligible"] is False
        and archive["rankEligible"] is False
        and events["ref"]["script"] == archive["derived"] == light_road.BASE,
        "changed original program",
    )
    require(
        len(archive["rows"]) == 16
        and len(fast) == 16
        and len({events[k]["script"] for k in ("ref", "thin", "full")}) == 3,
        "incomplete trace",
    )
    count = 0
    for i, (origin, ref, compact, full, summary) in enumerate(
        zip(
            archive["rows"],
            events["ref"]["rows"],
            events["thin"]["rows"],
            events["full"]["rows"],
            fast,
            strict=True,
        )
    ):
        require(
            all(
                v[0] == i and v[2] == origin["record"] and v[1] > 0
                for v in (ref, compact, full)
            )
            and summary["result"] == origin["record"],
            "changed outcome",
        )
        require(
            full[3] == [{"stamp": origin["stamp"], "count": origin["events"]}],
            "different detailed history",
        )
        require(
            ref[3] == compact[3] and len(compact[3]) == 1,
            "different compact events or balances",
        )
        x = compact[3][0]
        require(
            x["count"] == origin["events"]
            and 0 < x["boundaryCount"] < x["encounterEvents"] <= x["count"]
            and all(len(x[k]) == 64 for k in ("events", "outcome")),
            "lost native boundary",
        )
        count += x["count"]
    return count


def run(guided, out, n):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16,
        "new external directory and physical cores",
    )
    out = out.resolve()
    out.mkdir(parents=True)
    cases = road_reuse.receipts(guided)
    parent = road_reuse.build(
        guided / "units" / road_reuse.parent.posts.PACKS["XMM"], out
    )
    lite = light_road.build(parent, out)
    detailed = light_road.build(parent, out, compact=False)
    archive = json.loads(ARCHIVE.read_bytes())
    events = {"rankEligible": False}
    for purpose, path in (
        ("ref", parent),
        ("thin", lite),
        ("full", detailed),
        ("run", lite),
    ):
        verify_bundle(path, path.name)
        script = out / (purpose + ".mjs")
        template = road_reuse.parent.posts.road_drivers.driver("field")
        if purpose == "full":
            template = road_reuse.parent.witness()
        if purpose in ("thin", "ref"):
            template += TAIL.read_text()
        script.write_text(template)
        jobs = [
            Job(
                str(i),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(script),
                    str(path),
                    json.dumps(case["spec"]),
                ],
                env={"CONTACT_CONTROL": "continue"},
                timeout=800,
            )
            for i, case in enumerate(cases)
        ]
        t = time.perf_counter()
        batch = run_jobs(jobs, n)
        wall = time.perf_counter() - t
        rows = []
        for i, (x, v) in enumerate(zip(batch, cases, strict=True)):
            require(
                not x.exitcode
                and not x.error
                and not x.timed_out
                and not x.stdout_truncated,
                "failed " + purpose + " " + str(i),
            )
            value, *rest = map(json.loads, x.stdout.splitlines())
            require(encode(value) == encode(v), "field result drift")
            rows.append([i, x.elapsed, digest([value]), rest])
        record = {"script": path.name, "wall": wall, "rows": rows}
        (out / (purpose + ".json")).write_bytes(encode(record))
        if purpose != "run":
            events[purpose] = record
        print(purpose, wall, flush=True)
    print(validate(events, [{"result": row[2]} for row in rows], archive))
    (out / "events.json").write_bytes(encode(events))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), int(sys.argv[3]))
