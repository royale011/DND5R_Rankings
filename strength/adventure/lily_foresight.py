"""On the same actors' turns, vary foreknowledge without exposing the adjudicator's dice."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import lily_effects, lily_roles, lily_roof_review
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import lily_forecast as script
else:
    import lily_forecast as script

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-records-20261227"
MEMBERS = {"warlock": script.WITCH, "wizard": script.DIVINER}
COMBAT = ("guard", "guardOnly", "guardWhole", "guardOpen", "guardTight")
RUMOURS = ("guardLow", "guardHigh", "guardOne", "guardMirror")
COMMON = (
    ("none", "normal"),
    ("normal", "guard"),
    ("none", "guardOnly"),
    ("none", "guard"),
    ("guard", "guardWhole"),
    ("guard", "guardTight"),
    ("guard", "guardOpen"),
    ("normal", "alone"),
    ("priorOnly", "laterOnly"),
)
TRIALS = (
    ("normal", "once"),
    ("guard", "guardOne"),
    ("guard", "guardHigh"),
    ("guard", "guardLow"),
    ("guard", "guardMirror"),
)


def sources():
    table = json.loads((HERE / "lily_foresight.json").read_bytes())
    require(len(table) == 13, "check features")
    reads = {}
    for k, h in table.items():
        name, pos = k.split("#/")
        full = ROOT / name
        require(
            full.resolve().is_relative_to(ROOT.resolve())
            and name.startswith(("5etools-src/data/", "5etools-homebrew/collection/")),
            "wrong source",
        )
        if name not in reads:
            reads[name] = json.loads(full.read_bytes())
        entry = reads[name]
        for j in pos.split("/"):
            entry = entry[int(j)] if j.isdigit() else entry[j]
        require(digest(entry) == h, "check " + k)
    return digest(table)


def input_data():
    return {
        "rankEligible": False,
        "primary": lily_roof_review.verify(),
        "sources": sources(),
        "prior": sha((lily_roof_review.PUBLIC / "evidence.json").read_bytes()),
        "files": {
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                Path(script.__file__),
                HERE / "lily_forecast.mjs",
                HERE / "lily_foresight.mjs",
            )
        },
    }


def sample(folder):
    rows = {}
    roster = lily_roles.identities()[0]
    for file in sorted(folder.glob("*.part")):
        for v in json.loads(file.read_bytes()):
            require(
                MEMBERS[v["holder"]] == roster[v["i"]]["identity"], "wrong skill holder"
            )
            for e, arms in v["totals"].items():
                for k, t in arms.items():
                    key = v["holder"], v["mode"], v["wave"], e, k
                    require(t == rows.setdefault(key, t), "inconsistent replay")
    return rows


def scenarios(holder):
    return (
        "none",
        *script.BASES,
        *COMBAT,
        *((script.FUTURE + RUMOURS) if holder == "warlock" else ()),
    )


def check(t, kind, k):
    require(
        t["n"] == 4576
        and all(type(n) is int and n >= 0 for n in t.values())
        and t["freed"] <= t["full"] <= t["cleared"] <= t["entered"] <= t["n"]
        and t["more"] + t["less"] == t["changed"] <= t["n"]
        and t["active"] + t["dead"] <= 4 * t["entered"]
        and t["replaced"] == t["firstUse"] + t["again"] == t["prior"] + t["after"]
        and t["replaced"]
        == sum(t[f] for f in ("conversation", "tower", "claw", "paint"))
        and t["firstUse"] <= t["records"]
        and t["exposed"] <= min(t["firstUse"], t["lies"])
        and t["byHolder"] <= t["replaced"]
        and t["advantage"] <= t["replaced"]
        and t["attackEdge"] <= t["claw"],
        "different decision",
    )
    if k == "none":
        require(not t["records"] and not t["changed"], "missing no-feature reference")
    elif kind == "wizard":
        require(
            t["records"] == 4 * t["n"]
            and not any(t[f] for f in ("lies", "again", "short"))
            and t["spent"] == t["replaced"],
            "invalid Portent",
        )
    else:
        require(
            t["records"] == 2 * t["n"] + t["short"]
            and (
                (t["spent"] == t["replaced"] and not t["again"])
                if k in ("once", "wholeOnce", "guardOne")
                else t["spent"] == 0
            ),
            "bad renewal",
        )
    if not k.startswith("guard"):
        require(not t["claw"], "extra attack")
    if k == "guardOnly":
        require(t["replaced"] == t["claw"], "outside combat")
    if k == "alone":
        require(t["replaced"] == t["byHolder"], "out of sight")


def cases(a, b):
    off = sample(a)
    cover = sample(b)
    require(a.resolve() != b.resolve(), "independent folder")
    for kind, mode, w, e in product(MEMBERS, grid.MODES, (1, 2), ("team", "team3")):
        for name in ("none", "normal"):
            require(
                off[kind, mode, w, e, name] == cover[kind, mode, w, e, name],
                "different check or sight",
            )
    raw = off | cover
    base = {
        (t["identity"], t["mode"], int(t["batch"]), t["entry"]): t
        for t in data(lily_effects.PUBLIC / "rescue.csv.gz")
        if t["identity"] in (*MEMBERS.values(), "Ref") and t["policy"] == "cooperate"
    }
    require(
        set(raw)
        == {
            (kind, mode, w, s, k)
            for kind in MEMBERS
            for mode, w, s, k in product(
                grid.MODES, (1, 2), ("team", "team3"), scenarios(kind)
            )
        },
        "missing condition",
    )
    for key, t in list(raw.items()):
        kind, mode, w, e, k = key
        check(t, kind, k)
        if k == "none":
            earlier = base[MEMBERS[kind], mode, w, e]
            require(
                all(
                    t[f] == int(earlier[g])
                    for f, g in (
                        ("freed", "freed"),
                        ("full", "fourth"),
                        ("first", "first"),
                        ("equal", "equal"),
                        ("lost", "lost"),
                        ("dead", "dead"),
                        ("entered", "entered"),
                        ("hurt", "injury"),
                        ("spentLevels", "spells"),
                    )
                ),
                "unreplicated opening",
            )
        if k == "guard":
            prior = raw[kind, mode, w, e, "normal"]
            require(
                all(
                    prior[f] == t[f]
                    for f in (
                        "knows",
                        "help",
                        "entered",
                        "prior",
                        "conversation",
                        "tower",
                    )
                ),
                "combat changed earlier checks",
            )
        if w == 1:
            together = Counter(t)
            together.update(raw[kind, mode, 2, e, k])
            raw[kind, mode, 0, e, k] = together
    return raw, base


def tables(a, b):
    raw, control = cases(a, b)
    rows = []
    changes = []
    hist = data(lily_roof_review.PUBLIC / "history.csv")
    require(len(hist) == 2677, "lost comparisons")
    for (kind, m, w, s, k), q in sorted(raw.items()):
        r = control["Ref", m, w, s]
        values = dict(
            identity=MEMBERS[kind],
            mode=m,
            wave=w,
            entry=s,
            use=k,
            **q,
            rankEligible=False,
        )
        for p in ("equal", "lost"):
            values[p + "Relative"] = F(q[p] - int(r[p]), 48 * q["n"])
            values[p + "Added"] = F(q[p] - raw[kind, m, w, s, "none"][p], 48 * q["n"])
        rows.append(values)
    for m, s, (first, second) in product(
        grid.MODES, ("team", "team3"), COMMON + TRIALS
    ):
        tags = Counter()
        scope = f"5/foresight/{m}/{s}/{first}/{second}"
        for kind, name in MEMBERS.items():
            if kind == "wizard" and (first, second) in TRIALS:
                continue
            ends = [raw[kind, m, 0, s, i] for i in (first, second)]
            ref = control["Ref", m, 0, s]
            parts = [F(t["equal"], 48 * t["n"]) for t in ends] + [
                F(int(ref["equal"]), 48 * 9152)
            ] * 2
            action = ledger.flow(
                scope, name, "", "subclass", "equal", "Ref", parts, lambda x: (x, x)
            )
            for k in (
                "entered",
                "dead",
                "down",
                "missingHP",
                "spellCost",
                "spentLevels",
                "freed",
                "claw",
                "paint",
            ):
                action[k + "Shift"] = ends[1][k] - ends[0][k]
            tags[action["known"]] += 1
            changes.append(action)
        hist.append(
            dict(
                scope=scope, n=sum(tags.values()), **{k: tags[k] for k in ledger.LABELS}
            )
        )
    return {"readings": rows, "changes": changes, "history": hist}


def save_all(first, second, out):
    require(
        not out.exists()
        and not any(
            x.resolve().is_relative_to(ROOT.resolve()) for x in (first, second, out)
        ),
        "external folders",
    )
    groups = tables(first, second)
    meta = input_data()
    out.mkdir()
    meta["tables"] = [
        save(out, k, g, compress=k == "readings") for k, g in groups.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print([len(v) for v in groups.values()])


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    files = m.pop("tables")
    require(
        m == input_data()
        and [(k, n) for k, n, h in files]
        == [("readings.csv.gz", 420), ("changes.csv", 92), ("history.csv", 2733)],
        "incomplete receipts",
    )
    for k, n, h in files:
        require(
            len(data(PUBLIC / k)) == n and sha((PUBLIC / k).read_bytes()) == h,
            "different outputs",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, a, b, out = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        script.run(people, volume, doses, a, n)
        script.run(people, volume, doses, b, n, defense=True)
        save_all(a, b, out)
