"""Same eligibility and hourly payments. Compare starts, not just missions not delayed."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import lily_foresight as earlier
    from . import lily_morning as trial
else:
    import lily_foresight as earlier
    import lily_morning as trial
HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-morning-20261227"
NOCHANGE = {"guard": "guard", "singleUse": "guardOne", "reverse": "guardMirror"}
WAVES = ("team", "team3")
PAIRS = (
    ("guard", "middle"),
    ("guard", "normalBreak"),
    ("guard", "highOnly"),
    ("guard", "multiple"),
    ("guard", "hunt"),
    ("singleUse", "once"),
    ("reverse", "mirror"),
    ("middle", "multiple"),
    ("highOnly", "hunt"),
    ("middle", "highOnly"),
)


def meta():
    earlier.verify()
    files = json.loads((HERE / "lily_morning.json").read_bytes())
    require(
        len(files) == 6
        and all(digest(read(*k.split("#"))) == v for k, v in files.items()),
        "different start",
    )
    return {
        "rankEligible": False,
        "inputs": digest(files),
        "prior": sha((earlier.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(trial.__file__),
                Path(__file__),
                HERE / "lily_morning.mjs",
                HERE / "rest.mjs",
            )
        },
    }


def check(t, label):
    n = t["n"]
    gap = t["waits"]
    require(
        n == 4576 and all(type(v) is int and v >= 0 for v in t.values()),
        "unknown observation",
    )
    require(
        t["delays"] <= min(gap, n)
        and gap <= t["delays"] * (3 if label in ("multiple", "hunt") else 1)
        and t["added"] == 3600 * gap
        and t["records"] == 2 * n + t["short"]
        and t["short"] >= gap
        and t["late"] == (gap if label == "late" else 0),
        "unpaid time or unearned recovery",
    )
    require(
        t["entered"] + t["late"] <= n
        and t["freed"] <= t["full"] <= t["entered"]
        and t["changed"] == t["more"] + t["less"] <= n,
        "missing day",
    )
    require(
        (label != "normalBreak" or gap == n) and (label not in NOCHANGE or gap == 0),
        "wrong window",
    )


def tables(work):
    base = {
        (t["mode"], int(t["wave"]), t["entry"], t["use"]): t
        for t in data(earlier.PUBLIC / "readings.csv.gz")
        if t["identity"] == trial.sim.WITCH
    }
    all_ = earlier.sample(work)
    require(
        set(all_)
        == set(product(["warlock"], grid.MODES, (1, 2), WAVES, trial.CHOICES)),
        "missing decision",
    )
    for (kind, m, w, k, tag), z in list(all_.items()):
        check(z, tag)
        if tag in NOCHANGE:
            ref = base[m, w, k, NOCHANGE[tag]]
            require(
                all(
                    val == int(ref[field])
                    for field, val in z.items()
                    if field
                    not in (
                        "earlier",
                        "later",
                        "more",
                        "less",
                        "changed",
                        "waits",
                        "delays",
                        "added",
                        "late",
                    )
                ),
                "other clock",
            )
        if tag in (
            "guard",
            "normalBreak",
            "middle",
            "highOnly",
            "multiple",
            "hunt",
            "late",
        ):
            require(
                all_[kind, m, w, k, "guard"]["prior"] == z["prior"],
                "changed pre-rest test",
            )
        if w == 1:
            both = Counter(z)
            both.update(all_[kind, m, 2, k, tag])
            all_[kind, m, 0, k, tag] = both
    rows = []
    for (kind, m, w, k, tag), z in sorted(all_.items()):
        ref = all_[kind, m, w, k, "guard"]
        eligible = tag != "late"
        item = dict(
            mode=m,
            batch=w,
            entry=k,
            profile=tag,
            **z,
            change=F(z["equal"] - ref["equal"], 48 * z["n"]) if eligible else "",
            completeWindow=eligible,
            rankEligible=False,
        )
        rows.append(item)
        if tag == "late":
            visible = all_[kind, m, w, k, "highOnly"]
            require(
                visible["waits"] == z["late"] and z["earlier"] == 0 and z["more"] == 0,
                "late policy changed the other starts",
            )
    history = data(earlier.PUBLIC / "history.csv")
    require(len(history) == 2733, "missing observations")
    effects = []
    for m, k, (a, b) in product(grid.MODES, WAVES, PAIRS):
        group = [all_["warlock", m, 0, k, v] for v in (a, b)]
        p = base[m, 0, k, "guard"]
        quantity = F(int(p["equal"]), 48 * 9152) - F(p["equalRelative"])
        values = [F(z["equal"], 48 * z["n"]) for z in group] + [quantity, quantity]
        scope = f"5/morning/{m}/{k}/{a}/{b}"
        z = ledger.flow(
            scope,
            trial.sim.WITCH,
            "",
            "subclass",
            "equal",
            "Ref",
            values,
            lambda v: (v, v),
        )
        for slot in ("freed", "dead", "down", "waits", "entered", "claw", "missingHP"):
            z[slot + "Shift"] = group[1][slot] - group[0][slot]
        effects.append(z)
        history.append(
            dict(scope=scope, n=1, **{i: int(i == z["known"]) for i in ledger.LABELS})
        )
    return {"openings": rows, "effects": effects, "history": history}


def save_all(work, out):
    require(
        not out.exists()
        and all(not z.resolve().is_relative_to(ROOT.resolve()) for z in (work, out)),
        "external paths",
    )
    groups = tables(work)
    proof = meta()
    out.mkdir()
    proof["tables"] = [save(out, k, v) for k, v in groups.items()]
    (out / "evidence.json").write_bytes(encode(proof))
    print([len(v) for v in groups.values()])


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    keys = m.pop("tables")
    require(
        m == meta()
        and [(k, n) for k, n, h in keys]
        == [("openings.csv", 156), ("effects.csv", 40), ("history.csv", 2773)],
        "unverified data",
    )
    for k, n, h in keys:
        require(
            n == len(data(PUBLIC / k)) and sha((PUBLIC / k).read_bytes()) == h,
            "wrong summary",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, vol, doses, work, out = map(Path, sys.argv[1:6])
        trial.run(people, vol, doses, work, int(sys.argv[6]))
        save_all(work, out)
