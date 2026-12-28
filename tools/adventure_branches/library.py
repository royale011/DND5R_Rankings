"""Keep verified parent returns outside the checkout. Clients start from a fresh output directory."""

import shutil
import sys
import time
from pathlib import Path

import balance
import bridge
import ledger
import matrix
import play
import resolve
import review
import settled

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from strength.storage import checksum


def inventory(work, bank):
    rows = play.read(work / "catalog.json")
    parts = {Path("catalog.json"): work / "catalog.json"}
    units = set()
    for r in rows:
        code = work / r["unit"]
        units.add(code)
        if r["day"] == "4C":
            _child, parent, base, _ref = bridge.index(code)
            units.update([code.parent / parent, code.parent / base])
        if r["day"] in ("2E", "doors"):
            units.add(code.parent / play.read(code / "doomvault.json")["native"])
        driver = Path("observers", play.lane(r) + ".mjs")
        parts[driver] = work / driver
    for p in units:
        for file in p.rglob("*"):
            if file.is_file():
                parts[file.relative_to(work)] = file
    for k in ledger.PLACES:
        for name in ("binding.json", "bank/entry.json", "bank/parent.bin", "bank/orders.bin"):
            parts[Path("saved") / k / name] = bank / k / name
    # The fast column script is derived from the original signed controller.
    for n in ("continuity_column.mjs", "evacuation_column_policy.mjs"):
        f = Path("cases/4C") / bridge.BASE["camp"] / n
        parts[f] = work / f
    require(
        all(
            not p.is_symlink()
            and p.resolve().is_relative_to(work.resolve())
            and ".." not in name.parts
            for name, p in parts.items()
        ),
        "unsafe scope",
    )
    return parts


def export(work, bank, loc):
    require(not loc.exists() and loc.is_absolute(), "new external folder")
    sources = inventory(work, bank)
    n = sum(f.stat().st_size for f in sources.values())
    need = sum((f.stat().st_size + 4095) // 4096 * 4096 for f in sources.values()) + 16 * (1 << 20)
    ledger.check_space(loc, need)
    loc.mkdir(mode=0o700, parents=True)
    for name, path in sorted(sources.items()):
        o = loc / name
        o.parent.mkdir(parents=True, exist_ok=True)
        with path.open("rb") as src, o.open("xb") as out:
            shutil.copyfileobj(src, out)
        require(checksum(o) == checksum(path), "copy mismatch")
    panel = play.read(loc / "catalog.json")
    keys = {}
    for day in ledger.PLACES:
        ref = play.read(loc / "saved" / day / "binding.json")
        key = ledger.key(loc, panel, day)
        ledger.load(loc, day, loc / "saved" / day / "bank", ref["entry"], key)
        keys[day] = [key, ref["entry"]]
    info = {
        "rankEligible": False,
        "items": len(sources),
        "bytes": n,
        "catalog": checksum(loc / "catalog.json"),
        "authorities": keys,
        "camp": {
            k: checksum(loc / "cases/4C" / bridge.BASE["camp"] / k)
            for k in ("continuity_column.mjs", "evacuation_column_policy.mjs")
        },
    }
    (loc / "register.json").write_bytes(encode(info))
    print("verified", len(sources), n, checksum(loc / "register.json"))


def validate(loc, day, pin):
    require(
        day in ledger.PLACES and checksum(loc / "register.json") == pin, "unknown cache or scope"
    )
    meta = play.read(loc / "register.json")
    require(
        not meta["rankEligible"] and checksum(loc / "catalog.json") == meta["catalog"],
        "wrong input",
    )
    rows = play.read(loc / "catalog.json")
    key, stamp = meta["authorities"][day]
    require(ledger.key(loc, rows, day) == key, "different program or initial state")
    if day == "4C":
        for k, h in meta["camp"].items():
            require(
                checksum(loc / "cases/4C" / bridge.BASE["camp"] / k) == h, "different controller"
            )
    root = loc / "saved" / day
    require(play.read(root / "binding.json")["entry"] == stamp, "unrecognised parent")
    return rows, ledger.load(loc, day, root / "bank", stamp, key)


def run(loc, pin, day, out, reference=review.DEST):
    # Figure out which computations to run before opening the independent comparison.
    start = time.perf_counter()
    ledger.check_space(out)
    require(
        len(physical_cpus()) == 16
        and not out.exists()
        and not out.resolve().is_relative_to(loc.resolve()),
        "new location on the same test machine",
    )
    rows, index = validate(loc, day, pin)
    bank = loc / "saved" / day / "bank"
    jobs, refs = ledger.plan(rows, day, "team", index, ledger.PAIR)
    # Normal initial state has one fixed conditional roster at each position.
    # Previous rolls and outcome values never enter this classifier.
    links = {(i, f): source for i, m, f, source, h in refs}
    answered = {}
    if day == "4C":
        settled.run(loc, loc / "saved", out, False)
    elif day == "2A":
        stats = balance.trial(loc, loc / "saved", out, 2, False)
        answered = {(i, f): (h, j) for i, f, who, h, j in stats["traces"]}
    else:
        play.exercise(loc, out, jobs)
    result = []
    for i, m, f in matrix.tests(rows, day, "team"):
        if (i, f) in answered:
            result.append([i, f, *answered[i, f]])
            continue
        if (i, f) in links:
            x = resolve.restore(bank, index, rows[i], i, m, links[i, f], day)
        else:
            x = play.data(ledger.file(out, i, m, f))
            if day == "4C":
                x.pop("hit")
                x.pop("owner")
        result.append([i, f, ledger.identify(x), digest(x["journal"])])
    elapsed = time.perf_counter() - start
    evidence = review.load(reference)[day]
    expected = {
        (i, int(f)): (h, digest(j))
        for i, req, q in evidence["cases"]
        for f, (h, j, _, _) in q["team"].items()
    }
    require(
        len(result) == len(expected) and all((h, j) == expected[i, f] for i, f, h, j in result),
        "out of sample condition",
    )
    note = {
        "day": day,
        "seconds": elapsed,
        "positionCount": len(result),
        "reused": len(links),
        "outputs": digest(result),
        "source": pin,
        "rankEligible": False,
    }
    (out / "accepted.json").write_bytes(encode(note))
    print(note, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "save":
        export(*map(Path, sys.argv[2:5]))
    else:
        require(sys.argv[1] == "run", "operation")
        run(
            Path(sys.argv[2]),
            sys.argv[3],
            sys.argv[4],
            Path(sys.argv[5]),
            *map(Path, sys.argv[6:7]),
        )
