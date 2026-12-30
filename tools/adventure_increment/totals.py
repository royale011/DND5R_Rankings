"""Report distinct work and disjoint clocks; no grading or replacement of a missing lane."""

from __future__ import annotations
from collections import Counter
from pathlib import Path
import sqlite3, json, sys, csv, hashlib
from contextlib import closing
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from strength.damage.rebuild import verify


def load(p):
    return json.loads(p.read_bytes())


def db(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True))


def table(p, rows):
    with p.open("w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)


def rolls(root):
    [path] = (root / "damage-work").glob("*.sqlite3")
    with db(path) as c:
        require(c.execute("pragma quick_check").fetchone() == ("ok",), "invalid cache")
        return dict(c.execute("select h,v from dice"))


def fingerprint(folder, lanes=6):
    [s] = (folder).glob("damage-rebuild-run-*.json")
    row = load(s)
    with db(folder / "damage.sqlite3") as c:
        cases = c.execute(
            "select identity,shelf,level,lane from identity i join cell c on c.who=i.id join current_cell q on q.cell=c.id order by 1,2,3,4"
        ).fetchall()
        require(
            len(cases) == lanes
            and len({s[:3] for s in cases}) == 1
            and cases[0][2] == 13,
            "different scope",
        )
        fixed = c.execute(
            "select shelf,level,lane,profile,weight,receipt,measurement from current_fixed f join identity i on i.id=f.who order by 1,2,3,4"
        ).fetchall()
        outcome = verify(folder, row["edition"], cases)
    with db(folder / "damage-actions.sqlite3") as c:
        receipts = {}
        for name in (
            "evaluation",
            "conditional_receipt",
            "menu_candidate",
            "geometry_use",
        ):
            hashes = []
            for values in c.execute("select * from " + name):
                h = hashlib.sha256()
                for v in values:
                    b = v if type(v) == bytes else encode(v)
                    h.update(len(b).to_bytes(8, "little") + b)
                hashes.append(h.hexdigest())
            receipts[name] = [len(hashes), digest(sorted(hashes))]
    return [outcome, digest(fixed), receipts]


def collect(root, label):
    p = load(root / label / "timed.json")
    guard = load(root / (label + ".json"))
    require(guard["status"] == 0, "no result")
    guard["child"] = p.pop("origin") - guard.pop("origin")
    p.update(guard=guard, evidence=fingerprint(root / label))
    require(p["verified"] == p["evidence"][0], "changed")
    return p


def check_pair(storage, base, cold, warm):
    a = rolls(cold)
    b = rolls(base)
    c = rolls(warm)
    require(
        a.keys() - b.keys() == c.keys()
        and all(v == (b[k] if k in b else c[k]) for k, v in a.items()),
        "unreproducible roll",
    )
    require(
        fingerprint(cold) == fingerprint(warm),
        "different decisions, raw values or controls",
    )
    storage.update(
        unique=len(a), parent=len(b), shared=len(a.keys() & b.keys()), added=len(c)
    )
    return storage


def readout(v):
    counter = Counter()
    guard = v["guard"]
    offsets = [(a - guard["child"], b - guard["child"]) for a, b in guard["intervals"]]

    def overlap(a, b):
        return sum(max(0, min(y, b) - max(x, a)) for x, y in offsets)

    cursor = 0
    for a, b, k in v["phases"]:
        require(a == cursor and a <= b, "timeline")
        counter[k] += b - a - overlap(a, b)
        cursor = b
    # JS times are nested inside the synchronous stream and may straddle a stop.
    # Attribute only the overlap of the solver window with a monitored pause;
    # the meter cannot separate pauses from individual syscalls within a packet.
    numerical = codec = 0
    for n, m, a, enc, wait, dec, parse, solve, jsout, _, _ in v["packets"]:
        paused = overlap(a + enc, a + enc + wait)
        numerical += max(0, solve - paused)
        codec += (
            parse
            + jsout
            + enc
            + dec
            - overlap(a, a + enc)
            - overlap(a + enc + wait, a + enc + wait + dec)
        )
    counter["node"] = numerical
    counter["json"] = codec
    counter["streamOther"] = counter.pop("transfer", 0) - numerical - codec
    idle = sum(b - a for a, b in offsets)
    total = guard["wall"] - idle
    counter["outside"] = total - sum(counter.values())
    require(
        total > 0 and min(counter.values()) >= 0 and sum(counter.values()) == total,
        "invalid clock",
    )
    columns = list(map(sum, zip(*v["calls"], strict=True))) or [0] * 6
    _, items, hits, dups, distinct, missing = columns
    require(
        items == hits + dups + distinct
        and distinct >= missing == sum(q[1] for q in v["packets"])
        and missing == v["measure"]["actual_new_dice_jobs"]
        and distinct - missing == v["measure"]["reused_dice_jobs"],
        "wrong units",
    )
    return dict(
        wall=guard["wall"] / 1e9,
        unpaused=round(total / 1e9, 5),
        pause=round(idle / 1e9, 5),
        requested=items,
        memory=hits,
        within=dups,
        after=distinct,
        disk=distinct - missing,
        new=missing,
        batches=len(v["packets"]),
        **{k: round(n / 1e9, 6) for k, n in sorted(counter.items())},
    )


if __name__ == "__main__":
    for name in sys.argv[2:]:
        row = collect(Path(sys.argv[1]), name)
        print(name, readout(row))
