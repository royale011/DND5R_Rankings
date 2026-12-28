"""Bounded resident workers. Keep slot numbers, process checks and full individual receipts."""

import json
from itertools import batched
from time import perf_counter

import branch
import disk
import ledger
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def prepare(world, day):
    # Reuse the cumulative SHA only through the last exact block of
    # append-only events. Distinct object ids always invalidate the suffix.
    code = (world / (day + ".mjs")).read_text()
    script = branch.edit(
        code,
        "const hash = (values) => {",
        """const span=128;
let recent=[],points=[];
const hash = (values) => {""",
    )
    script = branch.edit(
        script,
        """  const digest = createHash('sha256').update('[');
  for (let i = 0; i < values.length; i++) {""",
        """  let n=0;
  while(n<values.length&&n<recent.length&&recent[n]===values[n])++n;
  const keep=Math.floor(n/span);
  points.length=keep;
  recent=values.slice();
  const digest=keep?points[keep-1].copy():createHash('sha256').update('[');
  for (let i = keep*span; i < values.length; i++) {""",
    )
    script = branch.edit(
        script,
        "    digest.update(records.get(v));",
        """    digest.update(records.get(v));
    if ((i+1)%span===0)points.push(digest.copy());""",
    )
    return script


def run(world, dest, ids, mode="team", archive=None, width=4, fast=True, workers=16, blocks=None):
    ledger.check_space(dest, 1 << 29)
    require(
        mode in ("fixed", "team") and len(ids) == len(set(ids)) > 0 and 1 <= width <= 16,
        "unsupported cohort",
    )
    dest.mkdir(parents=True)
    rows, prior = review.index(review.load(review.DEST))
    days = {rows[i]["day"] for i in ids}
    require(len(days) == 1 and days <= {"doors", "2E"}, "mixed workers")
    day = days.pop()
    setup = play.read(world / "setup.json")
    meta = setup[day]
    prog = world / "programs" / meta["unit"]
    verify_bundle(prog, meta["unit"])
    script = world / (day + ".mjs")
    target = dest / "observer.mjs"
    sources = {}
    if blocks:
        require(archive and fast, "compressed driver needs the indexed parent")
        disk.validate_program(world, meta, day)
        sources = blocks(world, day, archive, dest, target)
        require(set(ids) == sources.keys(), "wrong packet catalog")
    elif archive:
        disk.validate_program(world, meta, day)
        info = play.read(archive / "index.json")
        require(
            info["setup"] == setup and info["mode"] == "parent" and not info["bad"], "wrong anchors"
        )
        sources = {
            i: {"file": str(archive / str(i) / "frame.z"), "address": item["packet"]["address"]}
            for i, s, item in info["items"]
        }
        require(set(ids) <= sources.keys(), "unverified or missing anchor")
        # Keep the original driver key. Reusing sha work changes only
        # reporting cost. Cross-check every complete transcript below.
        target.write_text(prepare(world, day) if fast else script.read_text())
        for name in ("parcel.mjs", "packing.mjs"):
            (dest / name).write_bytes((world / name).read_bytes())
    else:
        target.write_text(prepare(world, day) if fast else script.read_text())
    jobs = []
    groups = list(batched(ids, width))
    for group in groups:
        messages = []
        for i in group:
            out = dest / str(i)
            out.mkdir()
            q = rows[i]["request"]
            msg = (
                {"mode": mode, "source": sources[i], "meta": meta, "verify": False}
                if archive
                else {"modes": [mode], "resume": False}
            )
            messages.append(dict(msg, folder=str(out), q=q))
        args = ["node", "--v8-pool-size=1", str(target), str(prog), encode(messages).decode()]
        jobs.append(
            Job(
                str(group[0]),
                args,
                env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
                timeout=420,
            )
        )
    t = perf_counter()
    records = run_jobs(jobs, workers)
    seconds = perf_counter() - t
    results = []
    for group, record in zip(groups, records, strict=True):
        require(
            not (record.error or record.timed_out or record.exitcode or record.stdout_truncated),
            record.stderr.decode(errors="replace")[-1100:],
        )
        details = [json.loads(v) for v in record.stdout.splitlines()]
        for i, item in zip(group, details, strict=True):
            data = play.data(dest / str(i) / ("result.gz" if archive else mode + ".gz"))
            h, j, *_ = prior[i, mode, 0]
            require(ledger.identify(data) == h and data["journal"] == j, "different worker result")
            results.append([i, item["ms"], h, digest(j)])
    summary = {
        "wall": seconds,
        "items": results,
        "width": width,
        "fast": fast,
        "frames": bool(archive),
        "workers": workers,
        "mode": mode,
        "script": checksum(target),
        "rankEligible": False,
    }
    (dest / "index.json").write_bytes(encode(summary))
    print(dest.name, width, fast, len(results), round(seconds, 4), flush=True)
