"""Replay only the already signed actual releases. Keep the full denominator."""

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.monster_editions import ordinary
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import physical_cpus


def bind():
    source = read(
        "adventure/adventure-pabtso.json",
        "/adventureData/0/data/1/entries/7/entries/4/entries",
    )
    require(
        "one wolf" in str(source[4])
        and "2 rounds" in str(source[4])
        and "release the wolves" in str(source[3]),
        "chapter",
    )
    return dict(
        H2=digest(source[3]),
        H3=digest(source[4]),
        wolves={
            k: digest(ordinary("Wolf", k, source="MM", variant=False))
            for k in ("MM", "XMM")
        },
    )


def cases(work, side):
    report = json.loads((work / "travel-report.json").read_bytes())
    items = {}
    marks = []
    for j in range(572):
        rows = json.loads(
            gzip.decompress((work / "travel" / side / f"{j}.gz").read_bytes())
        )
        indices = [i for i, v in enumerate(rows) if v["stop"] == "wolf-released"]
        if indices:
            items[j] = indices
        marks.append([j, digest(rows)])
    require(
        digest(marks) == report["source"][side] and not report["eligible"],
        "wrong contact",
    )
    return items, digest(marks)


def run(dest, rule, test=False):
    require(
        os.environ.get("PACK_ADVANCE", "off") in ("off", "on")
        and rule in ("defend", "calm", "food")
        and dest.is_absolute()
        and not dest.exists()
        and not dest.resolve().is_relative_to(Path.cwd())
        and __debug__,
        "fresh trial",
    )
    base = Path(os.environ["LC"])
    work = Path(os.environ["WATCH_WORK"])
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 16, "cores")
    dest.mkdir()
    chapter = bind()
    from village_facts import config

    data = config()
    (dest / "field.json").write_bytes(encode(data))
    for side, folder in (
        ("ranged", base),
        ("close", base / "history-first/near-travel"),
    ):
        addr = (folder / "level-one/address").read_text()
        verify_bundle(folder / "level-one" / addr, addr)
        all_rows, prior = cases(work, side)
        selected = list(all_rows)[: 4 if test else None]
        out = dest / side
        out.mkdir()

        def execute(i, selected=selected, out=out, folder=folder, side=side):
            targets = selected[i :: len(cpus)]
            if not targets:
                return
            cmd = [
                "taskset",
                "-c",
                str(cpus[i]),
                "node",
                "--v8-pool-size=1",
                Path(__file__).with_name("pack_start.mjs"),
                out,
                rule,
                json.dumps(targets),
            ]
            with (out / f"{i}.log").open("xb") as f:
                subprocess.run(
                    cmd,
                    env={
                        **os.environ,
                        "LC": str(folder),
                        "LIFE_FORK": side,
                        "H6_POLICY": "corners",
                        "WEST_TEND": "individual",
                        "WEST_POOL": "on",
                        "WEST_PAUSE": "actual",
                        "WEST_LIGHT": "restore",
                        "WEST_PICKUP": "on",
                        "RIDGE": str(dest),
                    },
                    stdout=f,
                    stderr=subprocess.STDOUT,
                    check=True,
                )

        with ThreadPoolExecutor(len(cpus)) as pool:
            list(pool.map(execute, range(len(cpus))))
        proof = []
        for j in selected:
            outrows = json.loads(gzip.decompress((out / f"{j}.gz").read_bytes()))
            require([q["key"][1] for q in outrows] == all_rows[j], "lost release")
            proof.append([j, digest(outrows)])
        mark = dict(
            eligible=False,
            field=digest(data),
            march=os.environ.get("PACK_ADVANCE") == "on",
            chapter=chapter,
            side=side,
            rule=rule,
            prior=prior,
            test=test,
            starts=572,
            indices=selected,
            actor=addr,
            proof=digest(proof),
        )
        (out / "proof.json").write_bytes(encode(mark))
        print(
            side,
            rule,
            len(selected),
            sum(len(all_rows[j]) for j in selected),
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], "--test" in sys.argv[3:])
