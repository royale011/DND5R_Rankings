"""Separate a maximum-injury check, paid immediate care, and deliberate repeated falls."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import lily_aim_report as building
from strength.adventure import lily_fuel as earlier
from strength.adventure import lily_roles
from strength.adventure import lily_shares as shares
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import lily_backup as primary
    from . import lily_pulse as pulse
else:
    import lily_backup as primary
    import lily_pulse as pulse
HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-aid-20261227"
STUDY = (
    ("capacity", "care"),
    ("capacity", "watch"),
    ("care", "watch"),
    ("watch", "ready"),
    ("watch", "continue"),
    ("watch", "stop"),
    ("oneRisk", "continue"),
    ("last", "stop"),
)
REPEAT = (
    ("care", "watch"),
    ("watch", "watch1"),
    ("stop", "once"),
    ("watch", "press"),
    ("press", "press1"),
    ("watch1", "press1"),
)


def evidence():
    earlier.verify()
    choices = [
        ("class/class-paladin.json", "/classFeature/24"),
        ("spells/spells-xphb.json", "/spell/303"),
    ]
    for i, r in enumerate(
        read(
            "adventure/adventure-cm.json",
            "/adventureData/0/data/7/entries/5/entries/5/entries",
        )
    ):
        if type(r) is dict and r.get("name") == "Destroying the Paintings":
            choices.append(
                (
                    "adventure/adventure-cm.json",
                    f"/adventureData/0/data/7/entries/5/entries/5/entries/{i}",
                )
            )
    require(
        len(choices) == 3
        and "4d6" in str(read(*choices[2]))
        and "Bonus Action" in str(read(*choices[0])),
        "unknown source",
    )
    return {
        "rankEligible": False,
        "prior": sha((earlier.PUBLIC / "evidence.json").read_bytes()),
        "inputs": {f + "#" + k: digest(read(f, k)) for f, k in choices},
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(primary.__file__),
                Path(pulse.__file__),
                HERE / "lily_backup.mjs",
            )
        },
    }


def valid(q, rule, point):
    shares.valid(q["all"], 286)
    shares.valid(q["selected"], q["used"])
    u = q["support"]
    require(all(type(n) is int and n >= 0 for n in u.values()), "incomplete response")
    require(
        sum(u[k] for k in ("wounds", "word", "lay", "light", "spark", "focus"))
        == u["rescue"]
        and u["worker"] + u["saves"] <= u["rescue"] <= u["tryBelow"]
        and u["several"] <= u["repeated"] <= u["groups"] <= q["all"]["cleared"]
        and u["groups"] + u["repeated"] + 3 * u["several"] <= u["rescue"]
        and u["onLow"] <= u["rescue"]
        and u["waitSeconds"] >= 3600 * u["short"] + 6 * u["rescue"],
        "unaudited emergency",
    )
    if rule in ("capacity", "care", "later"):
        require(not u["tryBelow"], "avoidable exposure")
    if rule not in ("continue", "oneRisk", "last"):
        require(not u["onLow"], "wrong body")
    if rule in ("stop", "oneRisk", "last"):
        require(not u["repeated"] and u["rescue"] == u["groups"], "repeat after a fall")
    if rule in ("watch", "stop", "last"):
        require(not u["knownBelow"], "known harm ignored")
    if point:
        require(u["emergency"] == u["lay"] == u["minLay"], "unpaid touch")


def load_all(path, ids):
    raw = {}
    for f in sorted(path.glob("*.part")):
        for x in json.loads(f.read_bytes()):
            tag = x["i"], x["mode"], x["wave"]
            require(tag not in raw, "duplicate")
            raw[tag] = x
    require(set(raw) == set(product(ids, grid.MODES, (1, 2))), "coverage")
    return raw


def compile_rows(paths):
    old = {
        (int(t["i"]), t["mode"], int(t["batch"]), t["card"]): t
        for t in data(building.PUBLIC / "cards.csv.gz")
        if t["policy"] == "edge"
    }
    totals = []
    history = data(building.PUBLIC / "history.csv")
    require(len(history) == 2817, "changed history")
    changes = []
    samples = []
    check = {}
    matched = {}
    for design in ("opening", "repeat", "independent"):
        broad = design == "opening"
        same = design != "independent"
        ids = primary.focus.CASES if broad else pulse.ELIGIBLE
        sets = primary.STYLES if broad else pulse.CONFIG
        arms = {}
        for plan in sets:
            rule, point = (plan, False) if broad else pulse.CONFIG[plan]
            raw = load_all(paths[design, plan], ids)
            for (i, mode, b), x in sorted(raw.items()):
                group = x["choices"]
                v = {}
                require(
                    matched.setdefault((same, b), x["pairing"]) == x["pairing"],
                    "unmatched parties",
                )
                require(
                    len({z["key"] for z in group}) == len(group)
                    and sum(F(z["p"]) for z in group) == 1,
                    "profile share",
                )
                for z in group:
                    valid(z, rule, point)
                    key = i, mode, b, z["key"]
                    support = dict(z["support"])
                    support["monkFocus"] = support.pop("focus")
                    require(
                        not (support.keys() & (z["all"].keys() | z["usage"].keys())),
                        "overlapping observations",
                    )
                    snapshot = {**z["all"], **z["usage"], **support}
                    if same and i in primary.focus.CASES:
                        o = old[key]
                        require(
                            o["weight"] == z["p"]
                            and int(o["entered"]) == snapshot["entered"],
                            "different opening",
                        )
                        if plan == "capacity":
                            require(
                                all(
                                    int(o[f]) == snapshot[f]
                                    for f in (*shares.FIELDS, *z["usage"])
                                ),
                                "old policy did not replay",
                            )
                    if broad:
                        check[plan, *key] = snapshot
                    if not broad and same and i in primary.focus.CASES and not point:
                        require(
                            all(snapshot[k] == n for k, n in check[rule, *key].items()),
                            "changed cross-check",
                        )
                    for f, n in snapshot.items():
                        v[f] = v.get(f, F()) + F(z["p"]) * n
                    samples.append(
                        dict(
                            design=design,
                            plan=plan,
                            i=i,
                            mode=mode,
                            batch=b,
                            proof=z["key"],
                            share=z["p"],
                            pairing=x["pairing"],
                            **snapshot,
                            rankEligible=False,
                        )
                    )
                arms[plan, i, mode, b] = v
        for plan, i, mode in product(sets, ids, grid.MODES):
            x, y = [arms[plan, i, mode, b] for b in (1, 2)]
            arms[plan, i, mode, 0] = {k: x[k] + y[k] for k in x}
        if broad:
            for i, mode, b in product(ids, grid.MODES, (0, 1, 2)):
                require(
                    arms["care", i, mode, b] == arms["later", i, mode, b],
                    "unavailable response",
                )
        for (plan, i, m, b), q in sorted(arms.items()):
            base = arms[plan, 337, m, b]
            other = arms["capacity" if broad else "watch", i, m, b]
            require(
                all(
                    q[k] == other[k]
                    for k in (
                        "n",
                        "entered",
                        "dead",
                        "down",
                        "slots",
                        "tries",
                        "cast",
                        "cleared",
                    )
                ),
                "changed an earlier choice",
            )
            totals.append(
                dict(
                    design=design,
                    plan=plan,
                    i=i,
                    identity=IDENTITIES[i],
                    mode=m,
                    batch=b,
                    **q,
                    own=q["equal"] / (q["n"] * 48),
                    net=(q["equal"] - base["equal"]) / (q["n"] * 48),
                    rankEligible=False,
                )
            )
        for m, (left, right) in product(grid.MODES, STUDY if broad else REPEAT):
            label = f"5/immediate/{design}/{m}/{left}/{right}"
            flags = Counter()
            for i in ids:
                if i == 337:
                    continue
                q = [arms[p, t, m, 0] for t in (i, 337) for p in (left, right)]
                item = ledger.flow(
                    label,
                    IDENTITIES[i],
                    "",
                    "base" if i in (0, 266, 305) else "subclass",
                    "equal",
                    "Ref",
                    [v["equal"] / (v["n"] * 48) for v in q],
                    lambda v: (v, v),
                )
                for f in (
                    "rescue",
                    "freed",
                    "short",
                    "spent",
                    "remains",
                    "waitSeconds",
                ):
                    item[f + "Change"] = q[1][f] - q[0][f]
                    item[f + "RefChange"] = q[3][f] - q[2][f]
                flags[item["known"]] += 1
                changes.append(item)
            history.append(
                dict(
                    scope=label,
                    n=sum(flags.values()),
                    **{f: flags[f] for f in ledger.LABELS},
                )
            )
    require(len(set(matched.values())) == 4, "mixed openings")
    # Only the touch-price arms recorded these counters. An absent counter
    # must not become a zero observation in the first trial.
    for row in [*samples, *totals]:
        for field in ("minLay", "emergency", "deliberate", "ordinary", "peakCount"):
            if row["design"] == "opening":
                require(field not in row, "new observed payment")
                row[field] = ""
            else:
                require(field in row, "unknown payment")
    return {"cards": samples, "results": totals, "effects": changes, "history": history}


IDENTITIES = {
    i: t["identity"]
    for i, t in enumerate(lily_roles.identities()[0])
    if i in set(primary.focus.CASES + pulse.ELIGIBLE)
}


def build(paths, out):
    require(
        not out.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve())
            for p in (*paths.values(), out)
        ),
        "external logs",
    )
    outputs = compile_rows(paths)
    proof = evidence()
    out.mkdir()
    proof["tables"] = [
        save(out, k, v, compress=k != "history") for k, v in outputs.items()
    ]
    (out / "evidence.json").write_bytes(encode(proof))
    print([len(v) for v in outputs.values()])


def verify():
    proof = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = proof.pop("tables")
    require(
        proof == evidence()
        and [(k, n) for k, n, h in tables]
        == [
            ("cards.csv.gz", 2524),
            ("results.csv.gz", 852),
            ("effects.csv.gz", 208),
            ("history.csv", 2857),
        ],
        "incomplete observations",
    )
    for name, n, h in tables:
        require(
            len(data(PUBLIC / name)) == n and sha((PUBLIC / name).read_bytes()) == h,
            "incomplete check",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        require(
            not work.exists() and not work.resolve().is_relative_to(ROOT.resolve()),
            "new external workspace",
        )
        work.mkdir()
        paths = {}
        for design in ("opening", "repeat", "independent"):
            broad = design == "opening"
            for p in primary.STYLES if broad else pulse.CONFIG:
                folder = work / (design + "-" + p)
                paths[design, p] = folder
                if broad:
                    primary.run(people, volume, doses, folder, int(sys.argv[6]), p)
                else:
                    pulse.run(
                        people,
                        volume,
                        doses,
                        folder,
                        int(sys.argv[6]),
                        p,
                        56000000 if design == "independent" else 53000000,
                    )
        build(paths, out)
