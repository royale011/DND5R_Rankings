"""Compare the same two itineraries before and after elapsed time is coalesced."""

import sys
from pathlib import Path

import compare
import pair
import quiet

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def program(folder, detail, mode):
    script = folder / (mode + ("-audit" if detail else "") + ".mjs")
    body = (
        pair.driver(detail)
        if mode == "prior"
        else quiet.driver(detail, mode != "field", mode == "shadow")
    )
    script.write_text(
        """import {gzipSync} from 'node:zlib';
const emit=text=>console.log(gzipSync(text).toString('base64'));
"""
        + body.replace("console.log(JSON.stringify(", "emit(JSON.stringify(")
    )
    return script


def main(base, folder, guided):
    require(not folder.exists(), "fresh output")
    engine = quiet.build(base, folder)
    refs = compare.load(guided)
    calls = []
    tests = [("wait", False), ("shadow", False), ("wait", True)]
    runs = ["prior", "field", "wait", "wait", "field", "prior"]
    for i, (mode, reverse) in enumerate(tests + [(m, False) for m in runs]):
        detail = i < len(tests)
        script = program(folder, detail, mode)
        values = compare.run(
            refs,
            base if mode == "prior" else engine,
            script,
            "pair",
            reverse,
            detail,
            8 if detail else 16,
        )
        values["mode"] = mode
        if detail and calls:
            for a, b in zip(calls[0]["rows"], values["rows"], strict=True):
                require(
                    a[3][4] == b[3][4],
                    ("clock or observation mismatch at cut", a[0], a[3][4], b[3][4]),
                )
        calls.append(values)
        (folder / "audit.json").write_bytes(encode(calls))
        if mode in ("wait", "shadow"):
            print(mode, [r[3][4]["merged"] for r in values["rows"]], flush=True)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))
