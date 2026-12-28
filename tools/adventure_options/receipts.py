"""Deterministic, non-ranking evidence. Fresh execution must precede comparison with the recorded result."""

import csv
import io
import json
import lzma
import sys
from collections import Counter
from pathlib import Path

import junction
import ledger
import play
import review

from strength.adventure import road_audit
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
MODES = junction.MODES
STYLES = junction.STYLES
SAVED = ROOT / "docs/work-notes/options-20261228"


def read(f):
    return json.loads(f.read_bytes())


def csv_body(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def road_value(r):
    report = r["report"]
    held = sum(bool(t["halted"]) for t in report["forces"])
    missing = sum(not (t["halted"] or t["passed"]) for t in report["forces"])
    arrived = int(road_audit.transfer(r))
    dead = sum(x[2] for x in report["actors"])
    lower = 45 * held + 10 * arrived
    return [
        held,
        arrived,
        dead,
        lower,
        lower + 45 * missing + 10 * int(not arrived and dead < 4),
        report["at"],
    ]


def check_light(raw):
    j = raw["journal"]
    initial = 12 if j["mode"] not in ledger.PAIR else 0
    require(j["initial"] == initial, "healing supply")
    spent = 0
    active = set()
    moves = []
    for q in raw["checks"]:
        if q["action"] == "approach patient":
            require(0 <= q["charged"] <= q["budget"] + 1e-7, "unpaid movement")
            moves.append(q)
    used = [e for e in raw["checks"] if e["action"] == "Healing Light"]
    for src, c in zip(j["paid"], used, strict=True):
        spent += src["cost"]
        require(
            c["at"] not in active
            and c["id"] == "warlock"
            and c["channel"] == "bonus"
            and c["at"] == src["at"]
            and c["target"] == src["target"]
            and c["faces"] == src["faces"]
            and 1 <= len(src["faces"]) == src["cost"] <= 2
            and all(1 <= f <= 6 for f in c["faces"])
            and 0 < c["received"] == src["received"] <= sum(c["faces"])
            and c["after"] == src["after"] >= c["received"]
            and 0 <= src["left"] == initial - spent,
            "unproved healing",
        )
        active.add(c["at"])
    require(j["remaining"] == initial - spent, "lost resource")
    return [spent, len(moves), sum(int(q["arrived"]) for q in moves)]


def road(root, gold):
    runs = {}
    snapshots = []
    for style in STYLES:
        for mode in MODES:
            stem = style + "-" + mode
            traces = []
            for f in sorted((root / (stem + "-cold")).glob("*.gz")):
                i = int(f.stem)
                z = play.data(f)
                raw = {k: v for k, v in z.items() if k not in ("checks", "probe")}
                ident = ledger.identify(raw)
                journal = raw["journal"]
                if style == "original" or mode in ledger.PAIR:
                    h, j, *_ = gold[i, mode, 0]
                    require(ident == h and journal == j, "changed original")
                value = road_value(raw["record"])
                checks = check_light(z)
                traces.append([i, digest(z), ident, digest(journal)])
                snapshots.append(
                    [
                        i,
                        style,
                        mode,
                        *traces[-1][1:],
                        digest(z["record"]),
                        value,
                        checks,
                        z["probe"],
                        z["checks"],
                        z["journal"]["paid"],
                    ]
                )
            require(
                len(traces) == 32 and len({r[0] for r in traces}) == 32, "3A openings"
            )
            for folder in sorted(root.glob(stem + "-*")):
                if not (folder / "results.json").is_file() or folder.name.endswith(
                    "-test"
                ):
                    continue
                t = read(folder / "results.json")
                require(
                    t["digest"] == digest(traces) and not t["rankEligible"],
                    "3A records",
                )
                runs[folder.name] = t
    require(len(runs) == 34, "missing trial")
    return snapshots, runs


def bridge_one(data, i, extra, d12, mode):
    r = data["record"]
    p = r["price"]
    j = data["journal"]
    first = play.bridge.faces.SEEDS.index(data["q"]["seed"]) + 1
    rogue = mode in ("orders", "team")
    floor = 10 if rogue else 1
    mod = 6 if rogue else 11
    total = max(first, extra, floor) + mod
    roll = d12 if mode == "team" and total < 20 else 0
    passed = total + roll >= 20
    actual = bool(roll and passed)
    available = 12 if mode in ("fixed", "team") else 0
    require(
        j["mode"] == mode
        and j["initial"] == available
        and p["modifier"] == mod
        and p["minimum"] == floor
        and p["dc"] == 20
        and p["faces"] == ([first, extra] if extra else [first])
        and p["total"] == total + roll
        and p.get("die", 0) == roll
        and p["success"] == passed
        and r["q"]["spokesperson"] == ("rogue" if rogue else "warlock")
        and r["paid"] + r["delivered"] == 1000
        and r["guards"] == 2
        and r["delivered"] == (750 if passed else 500)
        and len(j["paid"]) == int(bool(roll))
        and j["remaining"] == available - int(actual)
        and sum(q["cost"] for q in j["paid"]) == int(actual)
        and not r["rankEligible"],
        "different crossing or die",
    )
    return [
        i,
        extra,
        d12,
        digest(data),
        first,
        roll,
        int(actual),
        r["delivered"],
        r["end"],
        digest([r, data["proof"]]),
    ]


def bridge(root, gold):
    panels = {}
    runs = {}
    for mode in MODES:
        rows = []
        for i in range(516, 556):
            for die in range(1, 13 if mode == "team" else 2):
                z = play.data(ledger.file(root / "direct/4C" / mode, i, mode, die))
                h, j, *_ = gold[i, mode, die]
                require(ledger.identify(z) == h and z["journal"] == j, "prior crossing")
                rows.append(bridge_one(z, i, 0, die, mode))
        panels[mode + "-alone"] = rows
    for path in sorted((root / "bridge").glob("*-*")):
        if not (path / "result.json").is_file() or path.name.endswith("-probe"):
            continue
        mode, style, method = path.name.split("-")
        data = read(path / "result.json")
        key = mode + "-" + style
        require(
            method == data["method"]
            and style == data["style"]
            and mode == data["mode"],
            "wrong run",
        )
        rows = []
        hits = 0
        for f in path.glob("*.gz"):
            for i, second, die, z, owner, hit in play.data(f):
                rows.append(bridge_one(z, i, second, die, mode))
                hits += hit
        rows.sort()
        require(
            rows == panels.setdefault(key, rows)
            and len(rows) == data["n"]
            and digest([r[:4] for r in rows]) == data["stamp"]
            and data["totals"]["hits"] == hits
            and not data["rankEligible"],
            "crossing differs",
        )
        runs[path.name] = data
    require(len(runs) == 10 and len(panels) == 8, "missing crossing")
    return panels, runs


def check_panels(panels):
    out = []
    for style in ("alone", "support"):
        for m in MODES:
            label = m + "-" + style
            rows = panels[label]
            dice = 12 if m == "team" else 1
            faces = range(1, 21) if style == "support" else [0]
            require(
                [r[:3] for r in rows]
                == [
                    [i, b, k]
                    for i in range(516, 556)
                    for b in faces
                    for k in range(1, dice + 1)
                ],
                "subset of rolls",
            )
            for pos, (i, b, k, checksum0, a, roll, paid, n, at, mark) in enumerate(
                rows
            ):
                require(
                    1 <= a <= 20 and len(mark) == len(checksum0) == 64,
                    "malformed price",
                )
                if m == "fixed":
                    require(
                        mark == panels["parent-" + style][pos][-1],
                        "idle die changed route",
                    )
                total = max(a, b, 10) + 6 if m in ("team", "orders") else max(a, b) + 11
                used = k if total < 20 and m == "team" else 0
                require(
                    used == roll
                    and paid == int(bool(used) and total + roll >= 20)
                    and n == (750 if total + roll >= 20 else 500),
                    "mispriced die",
                )
            for start in (516, 536):
                require(
                    Counter(r[4] for r in rows if start <= r[0] < start + 20)
                    == {d: len(faces) * dice for d in range(1, 21)},
                    "wrong initial mass",
                )
            out.append(
                {
                    "style": style,
                    "mode": m,
                    "positions": len(rows),
                    "passed": sum(r[7] == 750 for r in rows),
                    "mean": sum(r[7] for r in rows) / len(rows),
                    "rolls": sum(bool(r[5]) for r in rows),
                    "charged": sum(r[6] for r in rows),
                    "rankEligible": False,
                }
            )
    return out


def check_roads(rows):
    idx = {(x[0], x[1], x[2]): x for x in rows}
    ids = list(range(500, 516)) + list(range(556, 572))
    require(len(idx) == len(rows) == len(STYLES) * len(MODES) * len(ids), "3A count")
    out = []
    for s in STYLES:
        for m in MODES:
            base = "parent" if m in ("parent", "fixed") else "orders"
            z = Counter()
            for i in ids:
                r = idx[i, s, m]
                old = idx[i, "original", m]
                plain = idx[i, s, base]
                same = r[6] == plain[6]
                prev = old[6] == idx[i, "original", base][6]
                held, got, dead, low, high, _at = r[7]
                z.update(
                    unchanged=int(same),
                    invalidated=int(prev and not same),
                    paid=r[8][0],
                    approach=r[8][1],
                    arrived=r[8][2],
                    stops=held,
                    transfer=got,
                    deaths=dead,
                    low=low,
                    high=high,
                    different=int(old[7][3:5] != r[7][3:5]),
                    newly_scored=int(prev and not same and old[7][3:5] != r[7][3:5]),
                )
            out.append(dict(style=s, mode=m, n=len(ids), **z, rankEligible=False))
    return out


def sample(root):
    _, gold = review.index(review.load(review.DEST))
    rows, a = road(root / "jct", gold)
    prices, b = bridge(root, gold)
    data = {"road": rows, "bridge": prices, "timings": {"3A": a, "4C": b}}
    for t in check_roads(rows) + check_panels(prices):
        print(t)
    return data


def release(data):
    import halls

    from strength.adventure import exit_masks

    legacy = halls.read_old()
    agg = {}
    by = {}
    later = {}
    for key in ("full", "hold"):
        records = data[key]
        require(
            len(records) == (9724 if key == "full" else 572)
            and digest(records) == data["timings"]["colossus"][key]["stamp"],
            "giant replay",
        )
        seen = set()
        for j, tag, arm, choices in records:
            require(
                0 <= j < 572
                and (j, tag, arm) not in seen
                and [v[0] for v in choices] == ["square", "alternating"],
                "wrong crew",
            )
            seen.add((j, tag, arm))
            _, slot, groups = legacy[j]
            touch = next(r[-1] for r in groups if r[0] == tag)
            for grid, paths, book, roster in choices:
                proof = next(r for r in touch if r[:2] == [grid, arm])
                if key == "full":
                    require(
                        paths == proof[3]
                        and book
                        == {
                            k: v
                            for k, v in proof[4].items()
                            if k not in {"trail", "station"}
                        },
                        "changed earlier observation",
                    )
                else:
                    require((tag, arm) == ("neko", "lives"), "wrong reserve strategy")

                def active(event, book=book):
                    return sum(v.get("fired", 0) for v in book.get(event, {}).values())

                flags = []
                for plan, metrics, people in zip(
                    ("same", "fast"), paths, roster, strict=True
                ):
                    require(
                        people[0] == plan and len(people[3]) == 4,
                        "missing personal data",
                    )
                    exit_masks.verify(
                        people[1],
                        slot,
                        dict(zip(halls.engine.OUTPUT, metrics, strict=True)),
                    )
                    flags.append(
                        bool(active("den") + active("mouth") + active("exit-" + plan))
                    )
                by[j, tag, arm, grid, key] = (paths, roster, flags)
    for (j, tag, arm, grid, key), (paths, who, flags) in by.items():
        if key != "full" or arm == "off":
            continue
        off = by[j, tag, "off", grid, key]
        row = agg.setdefault((tag, arm, grid), Counter())
        row.update(
            n=1,
            no_trigger=int(not flags[0]),
            later=int(not flags[0] and flags[1]),
            lost=int(flags[0] and not flags[1]),
            duty=int(paths[0][4] != paths[1][4]),
        )
        for pos in (0, 1):
            same = paths[pos] == off[0][pos] and who[pos] == off[1][pos]
            if not flags[pos]:
                require(same, "unexplained inactive effect")
        if tag == "neko":
            alive = by[j, tag, arm, grid, "hold"]
            for ix, policy in enumerate(("same", "fast")):
                now = alive[0][ix]
                old = paths[ix]
                prior = not flags[ix]
                changed = now != old or who[ix] != alive[1][ix]
                stats = later.setdefault((grid, policy), Counter())
                stats.update(
                    n=1,
                    unchanged=int(prior),
                    different=int(changed),
                    misses=int(prior and changed),
                    heard=int(prior and alive[2][ix]),
                    old=old[4],
                    new=now[4],
                    shifts=int(old[4] != now[4]),
                    died=old[6],
                    heldDeaths=now[6],
                )
    return (
        [
            dict(tag=t, arm=a, grid=g, **v, rankEligible=False)
            for (t, a, g), v in sorted(agg.items())
        ],
        [
            dict(grid=g, plan=a, **v, rankEligible=False)
            for (g, a), v in sorted(later.items())
        ],
    )


def independent(data):
    stats = data["timings"]
    shore = stats["2D"]
    require(
        set(shore)
        == {"fast", "back", "prior", "check", "pool", "pool-back", "pool-prior"}
        and {(r["actor"], r["index"], r["n"]) for r in shore.values()}
        == {(data["result"], data["index"], 1472)},
        "lost bay comparison",
    )
    for mode, t in shore.items():
        require(
            t["mode"] == mode
            and not t["rankEligible"]
            and t["seconds"] > 0
            and len(t["calls"]) == (16 if mode.startswith("pool") else 368)
            and min(t["calls"]) > 0,
            "sea timing",
        )
    q = stats["colossus"]
    for k, expect, n in (
        ("cold", "fast", 1144),
        ("audit", "fast", 1144),
        ("hold", "hold-cold", 572),
    ):
        require(
            q[k]["stamp"] == q[expect]["stamp"] and q[k]["n"] == q[expect]["n"] == n,
            "changed route or balance",
        )
    require(q["audit"]["stats"]["checked"] > 0, "no route checks")
    for label, r in q.items():
        require(r["seconds"] > 0 and r["cpu"] > 0 and not r["rankEligible"], label)
    require(
        digest([r for r in data["full"] if r[1] == "neko"]) == q["fast"]["stamp"],
        "wrong cohort",
    )
    for m in MODES:
        for style in ("alone", "support"):
            records = data["bridge"][m + "-" + style]
            refs = [
                r
                for r in stats["4C"].values()
                if r["mode"] == m and r["style"] == style
            ]
            for r in refs:
                require(
                    digest([z[:4] for z in records]) == r["stamp"]
                    and r["n"] == len(records)
                    and sum(z[7] for z in records) == r["totals"]["delivered"]
                    and r["seconds"] > 0
                    and min(r["jobs"]) > 0
                    and not r["rankEligible"],
                    "crossing stamp",
                )
            if style == "support" and m != "fixed":
                require(
                    {"direct", "share"} <= {r["method"] for r in refs},
                    "missing independent run",
                )
    for s in STYLES:
        for m in MODES:
            rows = sorted([[r[0], *r[3:6]] for r in data["road"] if r[1:3] == [s, m]])
            refs = [
                r for k, r in stats["3A"].items() if k.startswith(s + "-" + m + "-")
            ]
            require(
                refs
                and all(
                    r["digest"] == digest(rows)
                    and r["time"] > 0
                    and not r["rankEligible"]
                    for r in refs
                ),
                "lost 3A replay",
            )
    attacks, hold = release(data)
    return {
        "roads.csv": csv_body(check_roads(data["road"])),
        "crossing.csv": csv_body(check_panels(data["bridge"])),
        "openings.csv": csv_body(attacks),
        "reserve.csv": csv_body(hold),
        "timing.json": encode(stats),
    }


def pack(j, dst):
    data = sample(j)
    hall = j / "hall"
    for label in ("full", "hold"):
        data[label] = json.loads(lzma.decompress((hall / (label + ".xz")).read_bytes()))
    data["timings"]["colossus"] = {p.stem: read(p) for p in hall.glob("*.json")}
    data["timings"]["2D"] = {
        p.parent.name: read(p)
        for p in (j / "tide").glob("*/result.json")
        if p.parent.name != "pilot"
    }
    before = read(j / "sea/trial.json")
    data.update(result=before["result"], index=digest(before["events"]))
    files = independent(data)
    dst.mkdir()
    for name, v in files.items():
        (dst / name).write_bytes(v)
    (dst / "cases.json.xz").write_bytes(lzma.compress(encode(data), preset=3))
    (dst / "index.json").write_bytes(
        encode(
            {
                "rankEligible": False,
                "files": {p.name: checksum(p) for p in dst.iterdir()},
                "cases": digest(data),
            }
        )
    )


def check(dst):
    d = read(dst / "index.json")
    require(
        d["rankEligible"] is False
        and set(d["files"])
        == {
            "timing.json",
            "cases.json.xz",
            "roads.csv",
            "reserve.csv",
            "openings.csv",
            "crossing.csv",
        }
        and all(checksum(dst / k) == v for k, v in d["files"].items()),
        "altered records",
    )
    data = json.loads(lzma.decompress((dst / "cases.json.xz").read_bytes()))
    require(
        d["cases"] == digest(data)
        and all(
            (dst / name).read_bytes() == v for name, v in independent(data).items()
        ),
        "wrong outcomes",
    )
    print("3A, 4C, 2D and L13 checks passed")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        pack(*map(Path, sys.argv[1:3]))
    else:
        check(Path(sys.argv[1]) if len(sys.argv) == 2 else SAVED)
