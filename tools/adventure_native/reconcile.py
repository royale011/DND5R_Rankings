"""Rebuild the independent dice calculation and compare every support receipt."""

from __future__ import annotations
import json, sys, struct, csv
from pathlib import Path
from collections import Counter, defaultdict
from strength.adventure.validation import digest, encode
from strength.adventure.chain_catalog import require
from strength.storage import checksum, ROOT

ROW = struct.Struct("<13i")


def read(path):
    raw = path.read_bytes()
    require(len(raw) % ROW.size == 0, "incomplete receipt")
    return ROW.iter_unpack(raw)


def features():
    references = [
        (
            "class/class-rogue",
            "subclassFeature",
            91,
            "Psionic Power",
            "eaa6a233d6c1dcd9",
        ),
        (
            "class/class-rogue",
            "subclassFeature",
            93,
            "Psi-Bolstered Knack",
            "9ec14bca4f0c33e6",
        ),
        (
            "class/class-rogue",
            "classFeature",
            38,
            "Reliable Talent",
            "e91fb3fe3b0b06ba",
        ),
        ("class/class-cleric", "classFeature", 26, "Spellcasting", "0eef7e729201ec88"),
        ("spells/spells-xphb", "spell", 171, "Guidance", "0bc91bb41b340340"),
        ("actions", "action", 21, "Help", "de4ece3fff7adf4f"),
    ]
    pins = []
    for src, part, index, name, prefix in references:
        f = ROOT / "5etools-src/data" / (src + ".json")
        v = json.loads(f.read_bytes())[part][index]
        require(
            v["name"] == name
            and v["source"] == "XPHB"
            and digest(v).startswith(prefix),
            "unverified " + name,
        )
        pins.append((f.relative_to(ROOT).as_posix(), part, index, name, digest(v)))
    return pins


def expected(old, hero, one, two, bonus, u, sides):
    raw = max(one, two, 10 if hero else 1) + (6 if hero else 11) + bonus
    roll = 1 + u // (60 // sides) if raw < 20 and hero else 0
    amount = raw + roll
    cheap = amount >= 20
    fee = 250 if cheap else 500
    key = old * 16 + hero * 8 + bool(two) * 4 + bool(bonus) * 2 + cheap
    return (
        one,
        two,
        bonus,
        raw,
        roll,
        int(roll > 0 and cheap),
        amount,
        fee,
        1000 - fee,
        2,
        122 if cheap else 182,
    ), key


def audit(root, out):
    # Both programs keep a literal full motion trace associated with each
    # distinct state. The per-position row restores all roll and payment fields.
    columns = {}
    for tag, folder in [("edit", root / "edit"), ("strategy", root / "strategies")]:
        columns[tag] = {
            p.name: checksum(p) for p in sorted(folder.iterdir()) if p.is_file()
        }
    require(
        columns["edit"]["updated.bin"] == columns["edit"]["independent.bin"],
        "cold replay",
    )
    traces = {}
    for f in (root / "strategies").glob("*.trace"):
        k = int(f.stem)
        rows = f.read_text().splitlines()
        last = rows[-7:]
        check = last[-1].split()
        require(
            check[0] == "Z"
            and check[1] == "88000"
            and check[-3] == "1,1"
            and check[-4] == "0",
            "closure",
        )
        require(int(check[7]) == 500 - 250 * (k % 2), "sacrifice")
        admissions = last[2].split(" ", 1)[1].split(",")
        issued = last[-2].split(" ", 1)[1].split(",")
        require(
            len(set(v.split("@")[0] for v in admissions) | set(issued)) == 1000
            and len(admissions) + len(issued) == 1000,
            "roster",
        )
        require(len(admissions) == int(check[-2]), "delivery")
        ready = [r.split() for r in rows if " completion " in r or " mutation " in r]
        guide = [
            int(r[0])
            for r in ready
            if r[1] == "completion" and r[3] == "prepare-guidance"
        ]
        help_at = [
            int(r[0]) for r in ready if r[1] == "completion" and r[3] == "offer-help"
        ]
        require(
            guide == ([24] if k & 2 else []) and help_at == ([36] if k & 4 else []),
            "actions",
        )
        require(
            [int(r[0]) for r in ready if r[1] == "completion" and r[3] == "bargain"]
            == [42],
            "order",
        )
        traces[k] = max(int(r.split("@")[1]) for r in admissions)
        if f.name in columns["edit"]:
            require(columns["edit"][f.name] == checksum(f), "changed arrival")
    require(len(traces) == 32, "missing receipt class")
    bins = defaultdict(Counter)

    def add(name, ctrl, hero, v):
        group = bins[name, ctrl, hero]
        group.update(
            n=1, roll=bool(v[4]), spent=v[5], success=int(v[7] == 250), admitted=v[8]
        )
        require(v[11] == traces[v[12]], "late handoff")

    changes = Counter()
    count = 0
    for ix, (a, b) in enumerate(
        zip(
            read(root / "edit/before.bin"), read(root / "edit/updated.bin"), strict=True
        )
    ):
        u = ix % 60
        y = 1 + ix // 60 % 20
        x = 1 + ix // 1200 % 20
        hero = (ix // 24000) % 2
        old = ix // 48000
        for record, sides in [(a, 12), (b, 10)]:
            expect, group = expected(old, hero, x, y, 0, u, sides)
            require(
                record[:11] == expect and record[12] == group, "independent rule check"
            )
            add("die" + str(sides), 1, hero, record)
        changes.update(
            changed=int(a != b), roll=int(bool(a[4])), rerun=int(a[7] != b[7])
        )
        count += 1
    require(count == 96000, "incomplete change")
    # Published d12 benchmark has 12 equal faces. Five intervals per face
    # reconstruct exactly its original masses without choosing the new result.
    with (ROOT / "docs/work-notes/late-20261229/crossing.csv").open(
        encoding="utf-8-sig"
    ) as f:
        anchor = next(row for row in csv.DictReader(f) if row["policy"] == "plain")
        a = bins["die12", 1, 1]
        require(
            a["n"] == int(anchor["cases"]) * 5
            and a["spent"] == int(anchor["spent"]) * 5
            and a["roll"] == int(anchor["uses"]) * 5
            and a["admitted"] / a["n"] == float(anchor["delivered"]),
            "unmatched psi distribution",
        )
    opportunities = 0
    for i, v in enumerate(read(root / "strategies/policy.bin")):
        ix = i // 8
        hero = ix // 24000 % 2
        g = i % 2
        expect, key = expected(
            ix // 48000,
            hero,
            1 + ix // 1200 % 20,
            1 + ix // 60 % 20,
            1 + i // 2 % 4 if g else 0,
            ix % 60,
            12,
        )
        require(v[:11] == expect and v[12] == key, "spell case")
        add("conditional", g, hero, v)
        opportunities += 1
    require(opportunities == 768000, "incomplete options")
    trials = defaultdict(dict)
    for i, v in enumerate(read(root / "strategies/held.bin")):
        k = i % 16
        hero = (k >> 2) & 1
        gain = k & 1
        aid = bool(k & 2)
        require(bool(v[1]) == aid and bool(v[2]) == bool(gain), "unavailable option")
        require(0 < v[0] <= 20 and 0 <= v[1] <= 20 and 0 <= v[2] <= 4, "invalid d20")
        expect, group = expected(
            k >> 3, hero, v[0], v[1], v[2], max(0, v[4] - 1) * 5, 12
        )
        require(v[:11] == expect and v[12] == group, "holdout eligibility")
        add("independentHelp" if aid else "independentSolo", gain, hero, v)
        trials[i // 16][k] = v
    require(
        len(trials) == 256 and all(len(d) == 16 for d in trials.values()),
        "incomplete extra openings",
    )
    for line in trials.values():
        require(len({v[0] for v in line.values()}) == 1, "shifted main roll")
        for col in (1, 2, 4):
            require(
                len({v[col] for v in line.values() if v[col]}) <= 1,
                "unpaired optional roll",
            )
    outcomes = [
        dict(arm=k, condition=flag, hero=hero, **v)
        for (k, flag, hero), v in sorted(bins.items())
    ]
    proof = dict(
        rankEligible=False,
        holdout=256,
        changes=changes,
        rows=outcomes,
        pins=features(),
        hashes=columns,
    )
    out.write_bytes(encode(proof))
    print(changes)
    for v in outcomes:
        print(
            v["arm"],
            v["condition"],
            v["hero"],
            v["admitted"] / v["n"],
            v["spent"] / v["n"],
        )


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]))
