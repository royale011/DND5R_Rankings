"""A read-only, independently checked parent record. This is not a model for arbitrary subclasses."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import assemble
import matrix
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.storage import ROOT, checksum

HERE = Path(__file__).parent
PAIR = ("parent", "orders")
PLACES = {"3A": "junction", "2E": "shrine", "doors": "outpost", "2A": "street1", "4C": "bridge"}
STAMP = b"CASE002\0"
G = 1 << 30


def check_space(dest, bytes_needed=0):
    require(
        type(bytes_needed) is int and 0 <= bytes_needed <= G, "write estimate outside this trial"
    )
    require(shutil.disk_usage(Path.home()).free >= 316 * G + bytes_needed, "preserve user disk")
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "outside repository")
    folder = dest
    while not folder.exists():
        folder = folder.parent
    require(shutil.disk_usage(folder).free >= 8 * G + bytes_needed, "not enough scratch")


def file(path, index, mode, face):
    return path / (str(index) + "-" + mode + "-" + str(face) + ".gz")


def key(work, rows, day):
    selected = [(i, x) for i, x in enumerate(rows) if x["day"] == day]
    require(selected and day in PLACES, "unavailable subject")
    scripts = {play.lane(r) for _, r in selected}
    for rel in {r["unit"] for _, r in selected}:
        target = work / rel
        require(target.resolve().is_relative_to(work.resolve()), "not a lab")
        verify_bundle(target, target.name)
        if day == "4C":
            play.bridge.index(target)
        if day in ("2E", "doors"):
            old = target.parent / play.read(target / "doomvault.json")["native"]
            verify_bundle(old, old.name)
    for rel, helper in {(r["unit"], r["helper"]) for _, r in selected}:
        copy = (work / rel / helper).resolve()
        require(
            copy.is_relative_to(work.resolve()) and checksum(copy) == checksum(HERE / "choice.mjs"),
            "different monitor",
        )
    return digest(
        [
            selected,
            assemble.bind_rules(),
            {k: checksum(work / "observers" / (k + ".mjs")) for k in scripts},
            {
                k: checksum(HERE / k)
                for k in (
                    "assemble.py",
                    "choice.mjs",
                    "drivers.py",
                    "play.py",
                    "ledger.py",
                    "matrix.py",
                )
            },
            os.sys.version,
            subprocess.check_output(["node", "--version"], text=True).strip(),
        ]
    )


def identify(row):
    return digest({k: v for k, v in row.items() if k != "journal"})


def validate(journal):
    mode = journal["mode"]
    require(mode in assemble.MODES, "unknown branch")
    first = {}
    for i, (event, at, state, decisions) in enumerate(journal["tests"]):
        require(
            event
            in {
                "assign-aid",
                "slot-heal",
                "reserve-second",
                "cover-two-roads",
                "rescue-light",
                "speaker",
                "failed-check",
            }
            and set(decisions) == set(assemble.MODES)
            and type(at) is int
            and at >= 0,
            "unaccounted condition",
        )
        for other, action in decisions.items():
            if decisions[mode] != action:
                first.setdefault(other, i)
    require(first == journal["first"], "missing divergent decision")
    remaining = journal["initial"]
    for event in journal["paid"]:
        require(mode not in PAIR and event["cost"] >= 0, "inherited unearned ability")
        remaining -= event["cost"]
        require(remaining == event["left"] and remaining >= 0, "resource exhausted")
    require(remaining == journal["remaining"], "different resource balance")
    return first


def admit(row, mode, target, day):
    journal = row["journal"]
    require(
        row["q"] == target["request"]
        and journal["mode"] == mode
        and journal["key"] == row["q"].get("seed", row["q"].get("q", {}).get("seed")),
        "changed opening",
    )
    validate(journal)
    require(
        not journal["paid"] and mode in PAIR and journal["initial"] == journal["remaining"] == 0,
        "different ability lane",
    )
    if mode == "parent" and target["prior"]:
        require(digest(row["record"]) == target["prior"], "old evidence has moved")
    return {
        "digest": identify(row),
        "first": journal["first"],
        "journal": digest(journal),
        "tests": len(journal["tests"]),
        "case": digest(target),
    }


def save(work, day, out):
    check_space(out, G)
    require(not out.exists(), "parent already saved")
    rows = play.read(work / "catalog.json")
    folder = work / PLACES[day]
    start = time.perf_counter()
    keys = key(work, rows, day)
    lengths = [p.stat().st_size for m in PAIR for p in (folder / m).glob("*.gz")]
    require(
        lengths and sum(lengths) < G and len(lengths) == 2 * sum(r["day"] == day for r in rows),
        "wrong batch size",
    )
    out.mkdir(parents=True)
    table = []
    for mode in PAIR:
        test = play.read(folder / mode / "index.json")
        require(test["rankEligible"] is False, "not a timing test")
        with (out / (mode + ".bin")).open("xb") as body:
            body.write(STAMP)
            for (i, m, f), (index, label, face, h) in zip(
                matrix.tests(rows, day, mode), test["records"], strict=True
            ):
                old = file(folder / mode, i, m, f)
                require(
                    (i, m, f) == (index, label, face) and checksum(old) == h,
                    "broken earlier evidence",
                )
                receipt = admit(play.data(old), m, rows[i], day)
                size = old.stat().st_size
                require(0 < size < 8 << 20, "oversized result")
                table.append([i, m, f, body.tell(), size, h, receipt])
                body.write(old.read_bytes())
                if len(table) % 32 == 0:
                    check_space(out, max(0, sum(lengths) - body.tell()))
    summary = {
        "key": keys,
        "day": day,
        "catalog": table,
        "rankEligible": False,
        "sizes": {k: (out / (k + ".bin")).stat().st_size for k in PAIR},
        "sha": {k: checksum(out / (k + ".bin")) for k in PAIR},
    }
    (out / "entry.json").write_bytes(encode(summary))
    print("saved", day, len(table), summary["sizes"], flush=True)
    return {
        "entry": checksum(out / "entry.json"),
        "sizes": summary["sizes"],
        "key": keys,
        "seconds": time.perf_counter() - start,
    }


def load(work, day, folder, pin, keys):
    require(checksum(folder / "entry.json") == pin, "wrong publication")
    data = play.read(folder / "entry.json")
    require(
        data["key"] == keys and data["day"] == day and data["rankEligible"] is False,
        "input or dependency drift",
    )
    offsets = {}
    for name in PAIR:
        p = folder / (name + ".bin")
        require(
            p.stat().st_size == data["sizes"][name] and checksum(p) == data["sha"][name],
            "damaged cache",
        )
        with p.open("rb") as r:
            require(r.read(len(STAMP)) == STAMP, "wrong format")
        offsets[name] = len(STAMP)
    index = {}
    for i, m, f, start, width, h, guard in data["catalog"]:
        require(
            (i, m) not in index and m in PAIR and offsets[m] == start and width > 0,
            "missing intervals",
        )
        offsets[m] += width
        index[i, m] = [guard, start, width, h]
    require(offsets == data["sizes"], "missing bytes")
    return index


def plan(rows, day, mode, index, sources):
    require(mode in ("fixed", "team") and sources in (PAIR, PAIR[:1]), "out of scope")
    # The only candidates here are with and without the extra rule,
    # starting with the exact same loadout on each side.
    work = []
    references = []
    for i, m, f in matrix.tests(rows, day, mode):
        for parent in sources:
            record = index[i, parent][0]
            require(record["case"] == digest(rows[i]), "unproved opening")
            if mode not in record["first"]:
                references.append([i, m, f, parent, record["digest"]])
                break
        else:
            work.append((i, m, f))
    return work, references


def resolve(work, day, bank, pin, out, mode, sources=PAIR):
    check_space(out, G)
    start = time.perf_counter()
    rows = play.read(work / "catalog.json")
    proof = key(work, rows, day)
    cache = load(work, day, bank, pin, proof)
    todo, refs = plan(rows, day, mode, cache, sources)
    base, reused = plan(rows, day, mode, cache, PAIR[:1])
    allocations = time.perf_counter() - start
    play.exercise(work, out, todo)
    finish = time.perf_counter() - start
    trial = play.read(out / "index.json")
    info = {
        "key": proof,
        "mode": mode,
        "from": sources,
        "total": len(base) + len(reused),
        "onlyParent": len(reused),
        "actuallyRan": len(todo),
        "inherited": refs,
        "allocation": allocations,
        "seconds": finish,
        "trial": trial["timings"],
        "rankEligible": False,
    }
    (out / "route.json").write_bytes(encode(info))
    print(day, mode, len(base), len(todo), len(refs), round(finish, 3), flush=True)


def launch(work, base, days):
    for day in days:
        out = base / day
        state = save(work, day, out / "bank")
        (out / "binding.json").write_bytes(encode(state))
        for m in ("fixed", "team"):
            resolve(work, day, out / "bank", state["entry"], out / m, m)


if __name__ == "__main__":
    launch(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
