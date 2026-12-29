"""Run the 2A/3A alternative, confirm every unpacked observation from both rulers."""

import sys
from pathlib import Path
import flight, bench, challenge, batch
from compact import matching, apply, piece, section, improve
from strength.adventure.verified_bytes import read_edition
from strength.adventure.aid_edition import seal
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.storage import checksum
from time import perf_counter
import hashlib

SIGNED = "b422b3941d16be9e92ad20d95723620565d0d05cd0854fc0b3a08fe002605d29"


def edit(s, road, features):
    key = "checked" if road else "vetted"
    if "plain" in features:
        replacement = piece("plain").replace("vetted", key)
        if not road:
            replacement += "export const npcSnapshot = x=>data(x);\n"
        s = section(
            s,
            "const checked = new WeakSet();" if road else "const vetted=new WeakSet();",
            "function index(rows",
            replacement,
        )
    if "actors" in features:
        s = section(
            s, "  #all() {" if road else "  #rosterIDs;", "  #able(s)", piece("actors")
        )
    if "members" in features:
        s = section(
            s,
            "  #all() {" if road else "  #rosterIDs;",
            "  #able(s)",
            piece("sessionRows"),
        )
    packet = {"session.mjs": s.encode()}
    improve(packet, {}, features & ({"menu"} if road else {"menu", "location"}))
    return packet["session.mjs"]


def make(src, dst, features):
    require(checksum(src / "setup.json") == SIGNED, "different execution packet")
    require(
        bool(features)
        and features
        <= {"plain", "menu", "actors", "location", "members", "keys", "constant"},
        "unknown change",
    )
    batch.check(dst)
    dst.mkdir()
    data = bench.load(src / "setup.json")
    for name, h in list(data["units"].items()):
        payload = read_edition(src / h)
        k = "adventure/session.mjs"
        payload[k] = edit(payload[k].decode(), name.startswith("road/"), features)
        if "keys" in features:
            matching(payload)
        if "constant" in features and not name.startswith("road/"):
            f = "adventure/giants_turns.mjs"
            text = apply(
                payload[f].decode(),
                "if(process.env.OBSERVE_COSTS==='check')need(v===ps.find",
                "if(checkPositions)need(v===ps.find",
            )
            payload[f] = (
                "const checkPositions=process.env.OBSERVE_COSTS==='check';\n" + text
            ).encode()
        data["units"][name] = seal(dst, payload).name
    for day in bench.DAY:
        path = src / (day + ".mjs")
        require(checksum(path) == data["driver"][day], "wrong controller")
        (dst / path.name).write_bytes(path.read_bytes())
    data.update(source=SIGNED, optimizations=sorted(features))
    (dst / "setup.json").write_bytes(encode(data))


def trial(work, cache, name, target, day, mode, order):
    meta = flight.run(
        cache,
        work / name,
        work / target,
        day,
        "standard",
        "mixed",
        mode,
        order == "reverse",
    )
    enrolled = []
    ref = work / ("town" if day == "2A" else "road")
    start = perf_counter()
    for group, h in flight.select(day, "mixed"):
        for i in group:
            raw = challenge.raw_equal(
                [batch.file(base, i, h) for base in (ref, work / target)]
            )
            enrolled.append([i, h, hashlib.sha256(raw).hexdigest()])
    require(len(enrolled) == meta["count"], "scope mismatch")
    data = dict(
        identity=digest(enrolled),
        verify=perf_counter() - start,
        **{
            k: meta[k]
            for k in (
                "setup",
                "seconds",
                "count",
                "scope",
                "packs",
                "rankEligible",
                "jobs",
            )
        },
    )
    (work / target / "verified.json").write_bytes(encode(data))
    print(day, target, data["identity"][:10], flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        make(Path(sys.argv[2]), Path(sys.argv[3]), set(sys.argv[4].split("+")))
    else:
        trial(*map(Path, sys.argv[1:3]), *sys.argv[3:8])
