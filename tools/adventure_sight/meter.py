"""Measure a second, optional payment-state test after profiling the first pass."""

import sys
from pathlib import Path

import adapt
import batch
import bench

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode
from strength.storage import checksum

STAMP = "b422b3941d16be9e92ad20d95723620565d0d05cd0854fc0b3a08fe002605d29"


def build(src, dest):
    require(checksum(src / "setup.json") == STAMP, "unverified authority")
    batch.check(dest)
    dest.mkdir()
    state = bench.load(src / "setup.json")
    state["source"] = STAMP
    for name, tag in list(state["units"].items()):
        raw = opened(src / tag)
        adapt.add(raw, "payment")
        key = "adventure/native_payments.mjs"
        text = raw[key].decode()
        text = adapt.insert(
            text,
            "    const resources=Object.fromEntries(['surge'",
            "    const body={",
            "    const resources=paymentResources(a);\n",
        )
        first = "rememberPayment" if name.startswith("road/") else "cache"
        text = bench.edit(
            text,
            "  function snapshot(){",
            "  const lookup=reuse("
            + first
            + ",issuedSnapshot,verifyTerms,validateTerms);\n  function snapshot(){",
        )
        text = bench.edit(
            text, "return " + first + "([nonce,epoch,", "return lookup([nonce,epoch,"
        )
        raw[key] = (
            "import {issuedSnapshot} from './last_tree.mjs';\nimport {resources as paymentResources,reuse} from './payment.mjs';\n"
            + text
        ).encode()
        state["units"][name] = seal(dest, raw).name
    for day in bench.DAY:
        f = src / (day + ".mjs")
        require(checksum(f) == state["driver"][day], "driver differs")
        (dest / f.name).write_bytes(f.read_bytes())
    (dest / "setup.json").write_bytes(encode(state))


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:3]))
