"""2E, share a paid and observed prefix, never the answers. Fall back by whole batch."""

from __future__ import annotations
from pathlib import Path
from dataclasses import replace
import sys, time, json, gzip, hashlib
from regroup import groups
import cases
from strength.adventure.aid_edition import seal
from strength.adventure.chain_catalog import require
from strength.adventure.verified_bytes import read_edition as opened
from strength.adventure.validation import encode, digest
from strength.storage import checksum

HERE = Path(__file__).resolve().parent
PROOF = "624eb26f366c22a1b139b984c3a1b742896f7625b48a72739533a527ea10cca9"
STUDY = "223496314fe1c5f48404627d6fa9d63652e583f1bd920b48ef9194a4dce2c628"
SCRIPT = "cf1e6b46c81e64439a5d3657df6afcc03cf8d85f626dbb4192827c6f86381ec5"
SIGNED_LOG = "8239d3a7d8a4bd910b0a188b07b189d9c71bf3bce219d9c9ad5b86c1adef3299"


def single(s, a, b):
    require(s.count(a) == 1, ("unexpected scope", a))
    return s.replace(a, b)


def runner(s):
    main = s[: s.index("for (const test of JSON.parse(raw)){")]
    main = single(main, "function trial(q){", "function trial(q,restored,hold){")
    main = single(
        main,
        "const day=front(()=>openDoomvault(",
        "const day=restored?restored.day:front(()=>openDoomvault(",
    )
    main = single(
        main,
        " const branch=[];",
        " const branch=restored?structuredClone(restored.branch):[];",
    )
    main = single(
        main,
        " const watches=[];const settings={bed:q.bed,aid:q.aid,searchAfter:q.searchAfter,",
        """ const watches=restored?structuredClone(restored.watches):[];
 const settings={""",
    )
    main = single(
        main,
        ";let stop=reachLaboratory(p,settings);",
        """;
 if(hold){
   // A prefix may never inspect the three values hidden from it.
   const early=new Proxy(settings,{get(o,k){assert(!lateFields.has(k),'early option');return o[k];}});
   const boundary=reachLaboratory(p,early);
   assert.equal(boundary?.tag,'after patrol');
   return {day,branch,watches,hold:true,stop:boundary.stop,restart:delta.keep()};
 }
 assert(restored);
 Object.assign(settings,{bed:q.bed,aid:q.aid,searchAfter:q.searchAfter});
 let stop=settleCourt(p,settings,restored.stop);""",
    )
    return (main + (HERE / "court.inc").read_text()).encode()


def program(files):
    k = "doomvault_approach_policy.mjs"
    s = single(
        files[k].decode(),
        "  return settleCourt(p,options,stop);",
        "  return {tag:'after patrol',stop};",
    )
    files[k] = single(
        s,
        "function settleCourt(p,options,stop){",
        "export function settleCourt(p,options,stop){",
    ).encode()
    files["choice.mjs"] += b"""\nexport function keep(){
      const initial=structuredClone(run);
      return ()=>{run=structuredClone(initial);};
    }\n"""
    return files


def derive(src, dst, features):
    cases.restrict(dst)
    require(
        checksum(src / "index.json") == STUDY and checksum(src / "2E.mjs") == SCRIPT,
        "unaudited base",
    )
    dst.mkdir()
    folder = dst / "programs"
    folder.mkdir()

    def create(path):
        files = opened(path)
        base = json.loads(files["doomvault.json"])["native"]
        native = opened(src / "programs" / base)
        if (
            path.name
            == "79320574ab7a0a872b95d0d298f9b408b7fd693784ec89e173fdae3e1e639db8"
        ):
            seal(folder, native)
            return seal(folder, files).name
        if "court" in features:
            program(files)
        if "numeric" in features:
            from audit_dice import prepare

            prepare(files, native)
        if features - {"court", "reference", "numeric"}:
            from compact import improve

            improve(files, native, features)
        current = seal(folder, native).name
        require(current == base or features - {"court"}, "unreviewed change")
        return seal(
            folder,
            {k: v.replace(base.encode(), current.encode()) for k, v in files.items()},
        ).name

    index = {
        k: create(src / "programs" / v)
        for k, v in json.loads((src / "index.json").read_bytes()).items()
    }
    (dst / "index.json").write_bytes(encode(index))
    text = (src / "2E.mjs").read_bytes()
    body = runner(text.decode()) if "court" in features else text
    if "numeric" in features:
        body += b"\nconsole.log(JSON.stringify({numeric:(await load('doomvault_approach')).numericReport()}));\n"
    (dst / "2E.mjs").write_bytes(body)


def verify(before, after):
    start = time.perf_counter()
    rows = []
    for file in sorted(after.glob("*/*.gz")):
        name = file.relative_to(after)
        new = gzip.decompress(file.read_bytes())
        if before is not None:
            require(
                gzip.decompress((before / name).read_bytes()) == new,
                ("changed log", name),
            )
        rows.append([name.as_posix(), hashlib.sha256(new).hexdigest()])
    require(
        len(rows) == 104 and digest(rows) == SIGNED_LOG, "incomplete or changed output"
    )
    return dict(parts=len(rows), log=digest(rows), checkS=time.perf_counter() - start)


def evaluate(cache, base, ref, out, what, order, cap=99, trace=False):
    started = time.perf_counter()
    features = set(what.split("+"))
    derive(base, out, features)
    timings = []
    invoke = cases.run_jobs

    def measured(jobs, n):
        if "court" in features:
            work = groups(jobs, cap)
        else:
            work = []
            for i in range(n):
                sub = jobs[i::n]
                require(len({tuple(j.argv[:-1]) for j in sub}) == 1, "new edition")
                work.append(
                    replace(
                        sub[0],
                        argv=[
                            *sub[0].argv[:-1],
                            encode(
                                [q for j in sub for q in json.loads(j.argv[-1])]
                            ).decode(),
                        ],
                    )
                )
        if trace:
            work = [
                replace(
                    j,
                    argv=[
                        j.argv[0],
                        "--cpu-prof",
                        "--cpu-prof-interval=800",
                        "--cpu-prof-dir=" + str(out),
                        "--cpu-prof-name=" + str(i) + ".cpuprofile",
                        *j.argv[1:],
                    ],
                )
                for i, j in enumerate(work)
            ]
        if ref is None:
            from permit import execute, MiB

            # Whole recorded jobs only. One lane includes its runtime and
            # journal. Unknown capacity blocks the batch, never a sample cut.
            results = execute(work, n, unit=512 * MiB, minimum=384 * MiB, runner=invoke)
        else:
            results = invoke(work, n)
        for result in results:
            telemetry = [json.loads(x) for x in result.stdout.splitlines()]
            timings.append(dict(wall=result.elapsed, details=telemetry))
        return results

    cases.run_jobs = measured
    try:
        report = cases.run(cache, out, "2E", order)
    finally:
        cases.run_jobs = invoke
    require(report["proof"] == PROOF, "changed history")
    receipts = verify(ref / "2E-fast" if ref else None, out / ("2E-" + order))
    trial = dict(
        features=sorted(features),
        order=order,
        cap=cap,
        trace=trace,
        workers=timings,
        report=report,
        seconds=time.perf_counter() - started,
        receipts=receipts,
        rankEligible=False,
    )
    (out / "measured.json").write_bytes(encode(trial))
    return trial


def registered(cache, src, dest, order="fast"):
    # Keep failed outputs isolated. Recheck original package and resources
    # before starting a new reference run. The first error remains visible.
    cases.restrict(dest)
    require(
        not dest.exists() and order in ("fast", "reverse"), "fresh checked task needed"
    )
    dest.mkdir()
    started = time.perf_counter()
    try:
        r = evaluate(cache, src, None, dest / "shared", "court", order, 7)
        result = dict(selected="shared", rejected=None)
    except (
        ValueError,
        RuntimeError,
        AssertionError,
        KeyError,
        gzip.BadGzipFile,
    ) as error:
        print(
            "unusable shared state:",
            type(error).__name__,
            str(error)[:256],
            file=sys.stderr,
        )
        r = evaluate(cache, src, None, dest / "original", "reference", order, 99)
        result = dict(selected="original", rejected=type(error).__name__)
    result.update(
        seconds=time.perf_counter() - started,
        log=r["receipts"]["log"],
        rankEligible=False,
    )
    (dest / "accepted.json").write_bytes(encode(result))
    return result


if __name__ == "__main__" and sys.argv[1] == "auto":
    print(registered(*map(Path, sys.argv[2:5])))
elif __name__ == "__main__":
    evaluate(
        *map(Path, sys.argv[1:5]),
        sys.argv[5],
        sys.argv[6],
        int(sys.argv[7]),
        "profile" in sys.argv,
    )
