"""Check the held-out earlier openings from the independent briefing cohort."""

import json
import lzma
import sys
from pathlib import Path

import assemble
import audit_cases
import dispatch
import drivers
import gates
import ledger
import play

from strength.adventure import vault_fresh as other
from strength.adventure import vault_report as report
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.storage import checksum


def prepare(work):
    ledger.check_space(work)
    out = work / "extra"
    out.mkdir()
    name = "doors"
    tasks = list(other.cases(other.rejoin.frozen()))
    batch = [q for q in tasks if q["arm"] == "local"]
    require(
        len(batch) == 64
        and len({(q["level"], q["seed"], q["lane"]) for q in batch}) == 64
        and all(741001 <= v["seed"] <= 741016 for v in batch),
        "missing fresh input",
    )
    path = report.PUBLIC / report.TAPE
    require(checksum(path) == play.read(report.PUBLIC / "evidence.json")["tape"], "unknown start")
    with lzma.open(path) as f:
        raw = {h: v for k, h, v in map(json.loads, f) if k == "fresh"}
    base = other.build(work / "wider/2E")
    require(base.name == report.PROGRAMS["fresh"][1], "wrong gates")
    verify_bundle(base, base.name)
    source = other.driver()
    version = assemble.dungeon(dispatch.derive("2E", base))
    panel = []
    # Build under the same external work directory but isolate the control roster.
    dst = out / "observers"
    dst.mkdir()
    (out / "source.mjs").write_text(source)
    (dst / "doors.mjs").write_text(drivers.lab(out / "source.mjs", dst))
    for q in batch:
        ref = raw[digest(q)]
        require(
            ref["code"] == base.name
            and ref["driver"] == digest(source)
            and not ref["rankEligible"],
            "not witnessed",
        )
        before = {k: v for k, v in ref.items() if k not in ("code", "driver")} | {"q": q}
        panel.append(
            {
                "day": name,
                "request": q,
                "unit": str(version.relative_to(work)),
                "prior": digest(before),
            }
        )
    (out / "catalog.json").write_bytes(encode(panel))
    return out


def run(work, out):
    panel = play.read(out / "catalog.json")
    data = []
    for m, adjust in [
        ("parent", False),
        ("fixed", False),
        ("orders", False),
        ("team", False),
        ("orders", True),
        ("team", True),
    ]:
        tag = m + ("-care" if adjust else "")
        runner = out / tag
        runner.mkdir()
        source = work / panel[0]["unit"]
        if adjust:
            source = gates.careful(source)
        rows = [dict(q, unit=str(source.relative_to(work))) for q in panel]
        entries = [(i, m, 0, ledger.file(runner, i, m, 0)) for i in range(len(rows))]
        calls = play.jobs(work, rows, entries)
        for job in calls:
            require(Path(job.argv[2]).name == "doors.mjs", "unknown observer")
            job.argv[2] = str(out / "observers/doors.mjs")
        answers = gates.run_jobs(calls, 16)
        require(
            all(not (a.error or a.exitcode or a.timed_out or a.stdout_truncated) for a in answers),
            [str(a.stderr.decode()[:720]) for a in answers if a.exitcode][:2],
        )
        group = []
        for i, mode, f, p in entries:
            receipt = play.data(p)
            require(
                receipt["q"] == rows[i]["request"] and receipt["journal"]["mode"] == mode,
                "moved input",
            )
            ledger.validate(receipt["journal"])
            if m == "parent":
                require(digest(receipt["record"]) == rows[i]["prior"], "different parent")
            info = audit_cases.dungeon(receipt)
            group.append([digest(receipt), info])
        data.append([tag, source.name, group])
        print(
            tag,
            len(group),
            sum(row[1]["complete"] for row in group),
            sum(row[1]["dead"] for row in group),
            flush=True,
        )
    (out / "test.json").write_bytes(encode({"panel": panel, "runs": data, "rankEligible": False}))


if __name__ == "__main__":
    base = Path(sys.argv[1])
    run(base, prepare(base))
