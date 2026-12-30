"""Archive an exact, reversible dictionary of simultaneous state records."""

import gzip
import json
import subprocess
import sys
import time
from pathlib import Path
from shutil import disk_usage

from vault import BLOCK, GIB, check, codec, unpack

from strength.adventure import capacity_native as steps
from strength.adventure import mission_replay as mission
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent


def restore(blob):
    values, rows, contract = json.loads(blob)

    def unit(i):
        require(type(i) is int and 0 <= i < len(values), "wrong frame")
        return values[i]

    for row in rows:
        for e in row["audit"]:
            for k in ("before", "after"):
                if k not in e:
                    continue
                f = e[k]
                if isinstance(f, list):
                    require(len(f) == 1, "malformed frame")
                    e[k] = unit(f[0])
                else:
                    e[k] = {tag: unit(i) for tag, i in f.items()}
    return rows + [{"contract": contract}]


def launch(year, driver, program, i, out, mode):
    order = mission.batch(year, i)
    req = {"day": year, "cases": [mission.plan.request(year, *v) for v in order]}
    begin = time.perf_counter()
    data = subprocess.check_output(
        ["node", "--v8-pool-size=1", driver, year, program], input=encode(req), timeout=500
    )
    t = time.perf_counter() - begin
    if mode == "plain":
        record = [json.loads(s) for s in data.splitlines()]
        print(t, digest(record))
        return
    out.write_bytes(data)
    print(t, len(data))


def main(raw, dest):
    require(
        not dest.exists() and not dest.resolve().is_relative_to(ROOT.resolve()), "separate output"
    )
    dest.mkdir()
    verified = json.loads(gzip.decompress((steps.report.PUBLIC / "timing.json.gz").read_bytes()))[
        "native"
    ]["linux16"]
    result = []
    for day in ("3D", "4B"):
        original = mission.plan.PROGRAMS[day]
        text = original.read_text()
        seam = "for (const c of plan.cases) console.log(JSON.stringify({case:c, ...play(c)}));"
        pre, end = text.split(seam)
        require(end.strip() == "console.log(JSON.stringify({contract}));", "changed witness")
        alternate = dest / (day + ".mjs")
        alternate.write_text(pre + (HERE / "slabs.inc").read_text())
        episode = raw / day / mission.plan.ADDRESSES[day]
        verify_bundle(episode, episode.name)
        for mode in ("dictionary", "plain", "verify"):
            check(disk_usage(dest).free, GIB, 8 * GIB)
            script = original if mode == "plain" else alternate
            calls = [
                Job(
                    str(i),
                    [
                        sys.executable,
                        "-B",
                        __file__,
                        "child",
                        day,
                        str(script),
                        str(episode),
                        str(i),
                        str(dest / (day + mode + str(i))),
                        mode,
                    ],
                    env={"EXACT_WRITE_TEST": str(int(mode == "verify"))},
                    timeout=510,
                )
                for i in range(16)
            ]
            start = time.perf_counter()
            answers = run_jobs(calls, 16)
            wall = time.perf_counter() - start
            measured = 0
            total = bytearray()
            for i, (q, ref) in enumerate(zip(answers, verified[day]["items"], strict=True)):
                require(
                    q.exitcode == 0 and not q.error and not q.timed_out,
                    (day, i, q.stderr.decode(errors="replace")[-460:]),
                )
                dur, tail = q.stdout.decode().split()
                measured += float(dur)
                if mode == "plain":
                    require(tail == ref["result"], "changed original")
                else:
                    content = (dest / (day + mode + str(i))).read_bytes()
                    require(len(content) == int(tail), "short output")
                    if mode == "verify":
                        require(
                            content == (dest / (day + "dictionary" + str(i))).read_bytes(),
                            "non-deterministic pack",
                        )
                    total.extend(content)
            item = {
                "topic": day,
                "mode": mode,
                "wall": round(wall, 6),
                "sum": round(measured, 5),
                "rankEligible": False,
            }
            if total and mode == "dictionary":
                item["bytes"] = len(total)
                for level in (1, 3, 9):
                    length = 0
                    for i in range(0, len(total), BLOCK):
                        block = bytes(total[i : i + BLOCK])
                        z = codec(block, level)
                        require(unpack(z, len(block)) == block, "encoding loss")
                        length += len(z)
                    item[str(level)] = length
            print(item, flush=True)
            result.append(item)
        # The timing above excludes the slow proof. Recompare all full wire values,
        # and re-run the existing chapter adjudicator after reconstruction.
        witnessed = 0
        for i, ref in enumerate(verified[day]["items"]):
            control = (raw / ("rows-" + day) / str(i)).read_bytes()
            res = restore((dest / (day + "dictionary" + str(i))).read_bytes())
            require(
                encode(res) == control and digest(res) == ref["result"], "state or event mismatch"
            )
            wire = b"\n".join(encode(x) for x in res) + b"\n"
            judged = mission.judge(day, mission.batch(day, i), wire)
            witnessed += len(judged)
        require(witnessed == 96, "unpaired")
        (dest / "slabs.json").write_bytes(encode(result))


if __name__ == "__main__":
    if sys.argv[1] == "child":
        launch(
            sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), Path(sys.argv[6]), sys.argv[7]
        )
    else:
        main(*map(Path, sys.argv[1:]))
