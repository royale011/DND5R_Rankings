"""Replay fixed 2A inputs. Native code only replaces search, not policy."""

import gzip
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host_compare import BASE, check, digest, limit, ms, phys, run


def build(work):
    target = work / "route.node"
    flags = [
        "-O3",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-std=c++17",
        "-fno-fast-math",
        "-ffp-contract=off",
        "-shared",
        "-I" + str(BASE),
    ]
    link = []
    if os.name == "nt":
        import re

        names = sorted(
            set(
                re.findall(
                    r"\b(napi_\w+)\s*\(",
                    (BASE / "route.cpp").read_text(encoding="utf-8"),
                )
            )
        )
        header = work / "node.def"
        header.write_text(
            "LIBRARY node.exe\nEXPORTS\n" + "\n".join(names) + "\n", encoding="ascii"
        )
        lib = work / "libnode.a"
        run([shutil.which("dlltool"), "-d", str(header), "-l", str(lib)], cwd=work)
        link.extend([str(lib), "-static-libgcc", "-static-libstdc++"])
    else:
        flags.append("-fPIC")
    run(
        [
            shutil.which("g++"),
            *flags,
            str(BASE / "route.cpp"),
            *link,
            "-o",
            str(target),
        ],
        cwd=work,
    )
    return target.read_bytes()


def trial(work, binary, mode, description, proof, cores):
    units = []
    for row in description["files"]:
        refs = row.copy()
        if mode == "native":
            refs["adventure/route.node"] = digest(binary)
        manifest = json.dumps(refs, sort_keys=True, separators=(",", ":")).encode()
        here = work / digest(manifest)
        if not here.exists():
            here.mkdir()
            (here / "manifest.json").write_bytes(manifest)
            for k, h in refs.items():
                content = (
                    binary
                    if k == "adventure/route.node"
                    else (BASE / "pool" / (h + ".txt")).read_bytes()
                )
                f = here / k
                check(
                    digest(content) == h and f.resolve().is_relative_to(here),
                    "changed asset",
                )
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(content)
        units.append(here)
    dest = work / mode
    dest.mkdir()

    def play(item):
        unit, env, data = item
        args = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
        command = [
            shutil.which("node"),
            "--v8-pool-size=1",
            str(BASE / "town.mjs"),
            str(units[unit]),
            "2A",
            args,
        ]
        t = ms()
        out = run(
            command,
            cwd=dest,
            env=dict(
                os.environ,
                **env,
                SIGHT_WAVE="no",
                SIGHT_STATS="no",
                SIGHT_LOCAL="no",
                SIGHT_CHECK="no",
            ),
        )
        check(out.count("timed ") == len(data), "lost jobs")
        return ms() - t

    limit(cores)
    start = ms()
    with ThreadPoolExecutor(len(cores)) as pool:
        times = list(pool.map(play, description["rows"]))
    wall = ms() - start

    def audit(f):
        check(
            digest(gzip.decompress(f.read_bytes())) == proof[f.name],
            "different journal " + f.name,
        )

    fs = sorted(dest.glob("*.gz"))
    check({f.name for f in fs} == set(proof), "missing trials")
    t = ms()
    with ThreadPoolExecutor(len(cores)) as pool:
        list(pool.map(audit, fs))
    verify = ms() - t
    t = ms()
    for f in fs:
        audit(f)
    serial = ms() - t
    return {
        "workers": len(cores),
        "mode": mode,
        "wall": wall,
        "parallelAudit": verify,
        "serialAudit": serial,
        "processMS": times,
        "count": len(fs),
    }


def main(dest):
    c = phys.physical_cpus()[:8]
    limit(c[:1])
    check(not dest.exists(), "non-empty")
    os.environ.update(NODE_OPTIONS="--v8-pool-size=1", UV_THREADPOOL_SIZE="1")
    a = json.loads((BASE / "tasks.json").read_bytes())
    work = dest.parent / "town-work"
    work.mkdir()
    try:
        os.environ.update(TMP=str(work), TEMP=str(work), TMPDIR=str(work))
        binary = build(work)
        results = []
        for k in ("js", "native"):
            results.append(trial(work, binary, k, a["modes"][k], a["proof"], c))
            print(k, results[-1]["wall"], flush=True)
        doc = {
            "platform": sys.platform,
            "cores": len(c),
            "node": run(["node", "-p", 'process.version+" / "+process.versions.v8']),
            "results": results,
            "proof": digest((BASE / "tasks.json").read_bytes()),
            "compiler": run(["g++", "-dumpfullversion"]),
        }
        dest.write_text(json.dumps(doc, sort_keys=True), encoding="ascii")
    finally:
        limit(c)
        check(work.parent == dest.parent and not work.is_symlink(), "staging changed")
        shutil.rmtree(work)


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]).resolve())
    except subprocess.CalledProcessError as e:
        print(e.stderr[:1350], file=sys.stderr)
        raise SystemExit(e.returncode)
