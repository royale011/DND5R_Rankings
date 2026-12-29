"""Build an isolated case directory from the reviewed T5 engine. No oracle in the input."""

from pathlib import Path
import shutil, sys
import bridge
import procession
import rates
from strength.resources.cold_cards import options
from strength.adventure.continuity_column import questions
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, verify_bundle
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
ACTORS = ["wizard", "cleric", "warlock", "rogue"]


def scenarios():
    # old/camp are different starting inventories, never two votes.
    result = []

    def append(
        q,
        old=0,
        capacity=1000,
        alt=0,
        until=9600,
        door=72000,
        delay=1,
        track=-1,
        start=0,
        stop=0,
        block=0,
        rest=0,
        suppress=1,
        poll=18,
    ):
        result.append(
            [
                len(result),
                old,
                q["seed"],
                ACTORS.index(q["spokesperson"]),
                int(q["term"] == "bargain"),
                q["feet"],
                capacity,
                alt,
                until,
                door,
                delay,
                track,
                start,
                stop,
                block,
                rest,
                suppress,
                poll,
            ]
        )

    for q in bridge.requests():
        for old in (0, 1):
            append(q, old)
    require(len(result) == 108, "historical questions")
    for cap, secondary, seconds in (
        (1000, 0, 9600),
        (500, 0, 9600),
        (500, 250, 9600),
        (500, 0, 19200),
        (500, 250, 19200),
    ):
        for q in questions()[1:5]:
            append(q, 0, cap, secondary, seconds)
    # Actual clock and policy, including stress branches. No probabilities attached.
    for q in (questions()[0], questions()[1], questions()[6]):
        for extras in [
            dict(door=0),
            dict(suppress=0),
            dict(door=300),
            dict(block=1, alt=240),
            dict(rest=2),
            dict(capacity=7, alt=33, until=1850),
            dict(track=0, start=250, stop=1100),
            dict(track=1, start=403, stop=930),
            dict(delay=120, poll=12),
            dict(capacity=0, until=2100),
        ]:
            append(q, **extras)
    require(len(result) == 158, "fixed benchmark")
    # Holdout family picked after the port, separate from any tactical tests.
    # Multi-turn timing offsets straddle crossing/landing and service events.
    for k in range(32):
        r = dict(
            seed=71 + 11 * k,
            term="promise-dragon" if k % 5 == 1 else "bargain",
            spokesperson=("rogue", "warlock", "cleric", "rogue")[k % 4],
            feet=(60, 1280, 5280)[k % 3],
        )
        append(
            r,
            old=k % 2,
            capacity=(0, 333, 479, 600, 1000)[k % 5],
            alt=(0, 53, 400)[k % 3],
            until=(204, 1980, 9800)[k % 3],
            door=(0, 271, 503, 72000)[k % 4],
            delay=1 + 3 * (k % 9),
            track=k % 2 if k % 3 == 0 else -1,
            start=254 + k if k % 3 == 0 else 0,
            stop=830 + k if k % 3 == 0 else 0,
            block=(0, 1, 4, 513)[k % 4],
            rest=7 if k % 5 == 2 else 0,
            poll=(6, 12, 18, 24)[k % 4],
        )
    for k, d in enumerate((370, 371, 372, 373, 374, 375)):
        append(questions()[0], door=d)
    # Additional acceptance set after correcting admissions for staggered landings.
    for k in range(24):
        extras = dict(
            block=4 if k % 3 == 1 else 0,
            rest=3 if k % 3 == 2 else 0,
            door=(226, 227, 228, 250, 251, 252, 500, 79999)[k % 8],
            capacity=(0, 4, 250, 1000)[k % 4],
            alt=31 if k % 2 else 0,
        )
        append(
            dict(
                seed=793 + 37 * k, term="promise-dragon", spokesperson="rogue", feet=60
            ),
            k % 2,
            **extras,
        )
    for k in range(12):
        append(
            dict(
                seed=10837 + 97 * k,
                term="bargain",
                spokesperson=("rogue", "cleric", "warlock")[k % 3],
                feet=280,
            ),
            k % 2,
            410,
            230,
            7600,
            block=3,
            delay=k * 7 + 1,
        )
    return result


def main(base, dst):
    require(
        not dst.exists() and not dst.resolve().is_relative_to(ROOT.resolve()),
        "new external folder",
    )
    src = procession.build(base)
    dst.mkdir()
    for k in [
        "reference.mjs",
        "column.cpp",
        "compact.mjs",
        "bench.py",
        "spool.cpp",
        "spool_bench.py",
        "native_time.hpp",
        "support.hpp",
        "revision.cpp",
        "placement.py",
        "tune.py",
        "increment.py",
    ]:
        shutil.copyfile(HERE / k, dst / k)
    shutil.copyfile(ROOT / "strength/physical_workers.py", dst / "physical_workers.py")
    shutil.copyfile(
        ROOT / "tools/adventure_structures/host_compare.py", dst / "host_compare.py"
    )
    units = []
    for version in ("camp", "old"):
        keys = bridge.index(src[version])
        for token in keys[:3]:
            if not (dst / token).exists():
                verify_bundle(base / token, token)
                shutil.copytree(base / token, dst / token)
        units.append(keys)
    (dst / "index.json").write_bytes(encode(units))

    def write(name, test):
        (dst / name).write_bytes(
            ("".join(" ".join(map(str, q)) + "\n" for q in test)).encode("ascii")
        )

    table = scenarios()
    requests = [(tag, q) for q in bridge.requests() for tag in bridge.BASE]
    write("timed.txt", [table[requests.index(item)] for item in rates.plan()])
    [(weight, (card, *_))] = options("Ref", 17, 0, 0)
    require(
        weight == 1
        and card["level"] == 17
        and card["speed"] == 30
        and not card["trained"]
        and card["stat"][5] == 2
        and card["hp"] == 104
        and not card["slots"],
        "unverified replacement",
    )
    write(
        "replacement.txt",
        [[3, card["hp"], card["hp"], 17, card["stat"][5], 1, 0, 0, card["speed"]]],
    )
    write("chain.txt", table[:158])
    write("unseen.txt", table[158:196])
    write("held.txt", table[196:])
    write("all.txt", table)
    write("single.txt", [table[6]])
    write(
        "small.txt",
        [
            table[i]
            for i in (
                0,
                1,
                2,
                4,
                18,
                52,
                80,
                108,
                116,
                120,
                127,
                128,
                129,
                130,
                131,
                132,
                133,
                134,
                135,
                136,
                137,
            )
        ],
    )
    write(
        "batch.txt",
        [
            table[i]
            for i in (
                0,
                1,
                2,
                3,
                4,
                5,
                18,
                19,
                34,
                35,
                52,
                53,
                80,
                81,
                94,
                95,
                108,
                109,
                112,
                113,
                116,
                119,
                121,
                125,
                128,
                129,
                130,
                131,
                132,
                133,
                134,
                135,
            )
        ],
    )
    print(len(table), checksum(dst / "chain.txt"))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
