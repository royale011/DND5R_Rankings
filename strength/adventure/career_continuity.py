"""Necessary continuity checks only. A cross-section is not a closed campaign ledger."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import opening_index
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import celestial_growth as celestial
    from . import celestial_lanes as lanes
else:
    import celestial_growth as celestial
    import celestial_lanes as lanes

PUBLIC = ROOT / "docs/work-notes/progression-20261226"


def match(a, b, permitted=1, rules=True):
    from collections import deque

    require(
        a and b and all(v > 0 for v in (*a.values(), *b.values())) and permitted == 1,
        "invalid mass or allowance",
    )
    src, sink = "a", "b"
    cap = defaultdict(Counter)

    a = {k: F(z) for k, z in a.items()}
    b = {k: F(z) for k, z in b.items()}

    def link(i, j, v):
        cap[i][j] = v
        cap[j][i] = F(0)

    for i, ((s, e), v) in enumerate(a.items()):
        link(src, i, v / sum(a.values()))
        for j, (t, z) in enumerate(b):
            if len(s - t - (z if rules else set())) <= permitted:
                link(i, ~j, F(1))
    for j, v in enumerate(b.values()):
        link(~j, sink, v / sum(b.values()))
    while True:
        at = {src: None}
        todo = deque([src])
        while todo and sink not in at:
            d = todo.popleft()
            for nxt, sz in cap[d].items():
                if sz > 0 and nxt not in at:
                    at[nxt] = d
                    todo.append(nxt)
        if sink not in at:
            break
        p = sink
        amount = F(1)
        path = []
        while p != src:
            path.append((at[p], p))
            amount = min(amount, cap[at[p]][p])
            p = at[p]
        for i, j in path:
            cap[i][j] -= amount
            cap[j][i] += amount
    return sum(cap[src].values())


def distributions(root):
    groups = defaultdict(dict)
    for k, t, l, var, f in opening_index.records(root):
        if t not in ("replacement", "build") and all(
            x["cls"] in celestial.TABLES for w, arm in f for x in arm
        ):
            mix = Counter()
            for weight, (row,) in f:
                before = frozenset(row["release"])
                extra = frozenset(row["known"]) - before
                exact = F(str(weight)).limit_denominator(10**8)
                require(
                    exact > 0 and abs(exact - F(str(weight))) < F(1, 10**12),
                    "unverified mass",
                )
                mix[before, extra] += exact
            groups[k][l] = mix
    rows = []
    for k, steps in sorted(groups.items()):
        require(set(steps) == set(range(1, len(steps) + 1)), "missing earlier level")
        for lv in range(2, len(steps) + 1):
            a, b = steps[lv - 1], steps[lv]
            direct = match(a, b, rules=False)
            relaxed = match(a, b)
            require(0 <= relaxed <= direct <= 1, "invalid pairing")
            rows.append(
                {
                    "key": k,
                    "level": lv,
                    "first": len(a),
                    "next": len(b),
                    "strict": float(direct),
                    "minUnmatched": float(relaxed),
                    "unmatched": relaxed,
                    "rankEligible": False,
                }
            )
    return rows


def current(raw, *, focus=celestial.CHOICES[0], first=celestial.FILL[0]):
    """Candidate-only adapter. Refuse unexpected names. Never change the published SQLite file."""
    require((raw["id"], raw["variant"]) in opening_index.admitted(), "not admitted")
    if raw["id"] == celestial.KEY:
        return celestial.revise(raw, focus, first)
    return raw


def exercise(root):
    count = 0
    changed = 0
    for k, var in opening_index.admitted():
        for level in range(1, 21):
            old = celestial.legacy.card(root / "cards", k, level, var)
            fresh = current(old)
            if digest(fresh) != digest(old):
                changed += 1
                require(
                    k == celestial.KEY
                    and level > 1
                    and fresh["pact_slots"] == old["pact_slots"]
                    and fresh["spell_slots"] == old["spell_slots"],
                    "extra resources",
                )
            count += 1
    require(count == 200 and changed == 19, "incomplete career adapter")


def write(root, report, measurement, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external workspace",
    )
    stock = json.loads((report / "evidence.json").read_bytes())
    stats = json.loads((measurement / "evidence.json").read_bytes())
    require(
        stock["program"]
        == stats["career"]
        == sha(Path(celestial.__file__).read_bytes())
        and stats["script"] == sha(Path(lanes.__file__).read_bytes())
        and stock["inputs"] == sha((root / "manifest.json").read_bytes()),
        "different trials",
    )

    def load(directory, entry):
        file, n, h = entry
        loc = directory / file
        result = data(loc)
        require(len(result) == n and sha(loc.read_bytes()) == h, "corrupt report")
        return result

    issue, names, chron, menus = [load(report, v) for v in stock["tables"]]
    receipts = load(measurement, stats["table"])
    exercise(root)
    edges = distributions(root)
    index = {(int(c["totalLevel"]), c["priority"]): c for c in chron}
    for rec in receipts:
        lv = int(rec["level"])
        name = rec["case"]
        prior = index[lv, celestial.CHOICES[0]]
        expected = (
            prior["prior"]
            if name == "published"
            else prior["revised"]
            if name == "priority"
            else index[lv, name]["revised"]
            if name in celestial.CHOICES
            else digest(
                current(
                    celestial.legacy.card(root / "cards", celestial.KEY, lv),
                    first=celestial.FILL[1],
                )
            )
        )
        require(
            expected == rec["actor"] and rec["rankEligible"] == "False",
            "wrong damage card",
        )
    out.mkdir()
    summaries = [
        save(out, k, table)
        for k, table in (
            ("limits", issue),
            ("namesakes", names),
            ("growth", chron),
            ("menus", menus),
            ("measurements", receipts),
            ("edges", edges),
        )
    ]
    result = {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "legacy": stock,
        "damage": stats,
        "tables": summaries,
    }
    (out / "evidence.json").write_bytes(encode(result))
    print(len(edges), sum(F(s["unmatched"]) > 0 for s in edges))
    verify(out)


def verify(out=PUBLIC):
    v = json.loads((out / "evidence.json").read_bytes())
    require(
        v["rankEligible"] is False
        and v["program"] == sha(Path(__file__).read_bytes())
        and v["legacy"]["program"]
        == sha(Path(celestial.__file__).read_bytes())
        == v["damage"]["career"]
        and v["damage"]["script"] == sha(Path(lanes.__file__).read_bytes()),
        "wrong programme",
    )
    require(
        v["legacy"]["rules"] == celestial.PINS
        and digest(v["legacy"]["books"]) == digest(celestial.book_levels()),
        "different materials",
    )
    expected = {
        "limits.csv",
        "namesakes.csv",
        "growth.csv",
        "menus.csv",
        "measurements.csv",
        "edges.csv",
    }
    for name, n, h in v["tables"]:
        require(
            name in expected
            and len(data(out / name)) == n
            and sha((out / name).read_bytes()) == h,
            "different measurements",
        )
        expected.remove(name)
    require(not expected, "lost table")
    return v


if __name__ == "__main__":
    verify() if len(sys.argv) == 1 else write(*map(Path, sys.argv[1:]))
