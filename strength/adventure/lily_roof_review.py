"""Audit possible T11 roof recoveries after recorded failed door attempts."""

import json
import subprocess
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import lily_roles as roster
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import lily_effects as previous
    from . import lily_roof as sim
else:
    import lily_effects as previous
    import lily_roof as sim

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-roof-20261227"
VARIANTS = (
    "known",
    "listed",
    "banked",
    "tall",
    "offset",
    "obscured",
    "lateAnchor",
    "returnSoon",
    "companions",
    "noAnchor",
    "short",
    "easy",
    "noFeather",
)
STYLES = ("team", "team3")
REF = ("Ref", "")
NAMES = {
    7: "Artificer/Maverick/ExploringEberron24",
    296: "Psion/Psi Warper/XUA2025PsionUpdate",
    376: "Sorcerer/Draconic Sorcery/XPHB",
    377: "Sorcerer/Faerzress Sorcery/XUA2026UnderdarkOptions2",
    378: "Sorcerer/Frost Sorcery/24GriffonsSaddlebag1",
    380: "Sorcerer/Haunted Sorcery/GrimHollowPG24",
    410: "Warlock/Archfey Patron/XPHB",
    414: "Warlock/Exalted Assembly of the Feline Court/CthulhuTorchlight",
    422: "Warlock/Horned King Patron/CrookedMoon24",
    427: "Warlock/Primordial Patron/XUA2026VillainousOptions2",
    489: "Wizard/School of Invention (UA)/UAThreeSubclasses",
}


def check():
    before = json.loads((HERE / "lily_roof_rules.json").read_bytes())
    require(
        len(before) == 17
        and all(digest(read(*k.split("#"))) == h for k, h in before.items()),
        "review travel rules",
    )
    extra = json.loads((HERE / "lily_ledge_sources.json").read_bytes())
    keep = {}
    require(len(extra) == 19, "review spell grants")
    for k, h in extra.items():
        f, ref = k.split("#/")
        path = ROOT / f
        require(
            path.resolve().is_relative_to(ROOT.resolve())
            and f.startswith(
                ("5etools-src/", "5etools-unearthed-arcana/", "5etools-homebrew/")
            ),
            "unknown input",
        )
        if f not in keep:
            keep[f] = json.loads(path.read_bytes())
        table, index = ref.split("/")
        require(digest(keep[f][table][int(index)]) == h, "different spell access")
    rows = roster.identities()[0]
    require(all(rows[i]["identity"] == n for i, n in NAMES.items()), "identity moved")
    return digest([before, extra])


def meta():
    previous.verify()
    return {
        "rankEligible": False,
        "inputs": check(),
        "prior": sha((previous.PUBLIC / "evidence.json").read_bytes()),
        "scripts": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(sim.__file__),
                HERE / "lily_stranded.mjs",
                HERE / "lily_roof_report.mjs",
                HERE / "lily_roof_access.mjs",
                HERE / "grid_geometry.mjs",
            )
        },
    }


def audit(mode, key, q):
    _i, _b, variant = key
    height = 35 if variant == "tall" else 30
    # Acute height with two horizontal cells. Taking one step toward the
    # base leaves one diagonal, costing five feet in the alternate metric.
    origin = height + (5 if mode == "alternating" else 0)
    walk = origin > 30 and variant != "offset"
    last = height if walk else origin
    grid.consistent(
        q == {"height": height, "distance": origin, "move": walk, "reach": last},
        "wrong landing range",
    )


def perform(volume, work, joined, path):
    require(
        not any(
            t.resolve().is_relative_to(ROOT.resolve())
            for t in (volume, work, joined, path)
        )
        and not joined.exists()
        and not path.exists(),
        "new external files",
    )
    check()
    cases = [v for f in sorted(work.glob("*.part")) for v in json.loads(f.read_bytes())]
    require(len(cases) == 2280, "incomplete batches")
    joined.write_bytes(encode(cases))
    subprocess.run(
        [
            "node",
            str(HERE / "lily_roof_report.mjs"),
            str(volume),
            str(joined),
            str(path),
        ],
        check=True,
    )


def numbers(kind, q):
    require(
        all(type(y) is int and y >= 0 for y in q.values())
        and q["both"] <= min(q["safe"], q["back"])
        and q["safe"] <= q["raised"] <= q["met"] <= q["roof"] <= q["n"]
        and q["actor"] <= q["roof"]
        and q["back"] <= q["roof"]
        and q["roof"]
        == q["step"] + q["flew"] + q["climbed"]
        == q["normal2"] + q["normal3"] + q["pact"] + q["charge"] + q["climbed"]
        and q["slotCost"] == 2 * q["normal2"] + 3 * (q["normal3"] + q["pact"])
        and q["torches"] >= 2 * q["safe"]
        and q["knots"] >= 2 * q["safe"]
        and q["charge"] * (kind != "banked") == 0,
        "unpaid rescue",
    )
    if kind == "lateAnchor":
        require(q["roof"] == q["back"] and not q["safe"], "untested tie")
    if kind == "companions":
        require(not q["actor"], "wrong caster")
    if kind in ("short", "noAnchor"):
        require(not q["roof"], "incomplete rope")
    if kind in ("tall", "obscured"):
        require(not q["step"], "cannot see or reach")


def source(path):
    actors = roster.identities()[0]
    old = {
        (q["mode"], q["identity"], q["variant"], int(q["batch"]), q["entry"]): q
        for q in data(previous.PUBLIC / "rescue.csv.gz")
        if q["policy"] == "cooperate"
    }
    store = {}
    runs = {}
    for block in json.loads(path.read_bytes()):
        i, b, m = block["i"], block["batch"], block["mode"]
        name = actors[i]["identity"], actors[i]["variant"]
        require(
            tuple(block["data"]) == VARIANTS
            and set(block["geometry"]) == set(VARIANTS)
            and b in (1, 2),
            "unknown case",
        )
        for variant, out in block["data"].items():
            marker = i, b, variant
            require(marker not in runs.setdefault(m, {}), "duplicate path")
            runs[m][marker] = block["geometry"][variant]
            require(tuple(out) == STYLES, "unknown comparison")
            for k, q in out.items():
                base = old[m, *name, b, k]
                require(
                    q["n"] == int(base["fourth"]) - int(base["freed"]),
                    "replay all anomalous groups",
                )
                numbers(variant, q)
                store[m, *name, b, k, variant] = q
                store.setdefault((m, *name, 0, k, variant), Counter()).update(q)
    require(len(store) == 2 * 570 * 3 * 2 * len(VARIANTS), "incomplete starts")
    return old, store, grid.choose(runs, audit)


def tables(path):
    old, runs, decision = source(path)
    history = data(previous.PUBLIC / "history.csv")
    require(len(history) == 2573, "missing comparisons")
    seats = roster.identities()[0]
    rows = []
    shifts = []
    # Always use the full opening count. Keep sparse roof records only where
    # the participant or reserve actually had an unresolved fourth escape.
    for (m, name, v, b, k, s), r in sorted(runs.items()):
        orig = old[m, name, v, b, k]
        ref = runs[m, *REF, b, k, s]
        if not r["n"] and not ref["n"]:
            continue
        item = dict(
            identity=name,
            variant=v,
            mode=m,
            batch=b,
            entry=k,
            site=s,
            starts=int(orig["n"]),
            **r,
            rankEligible=False,
        )
        sub = old[m, *REF, b, k]
        for col, price in (("equal", 9), ("lost", 3)):
            gained = price * r["safe"]
            f = price * ref["safe"]
            item[col + "More"] = F(gained - f, 48 * int(orig["n"]))
            item[col + "Delta"] = F(
                int(orig[col]) - int(sub[col]) + gained - f, 48 * int(orig["n"])
            )
        rows.append(item)
    for m, k, s, metric in product(grid.MODES, STYLES, VARIANTS, ("equal", "lost")):
        scope = f"5/roof/{m}/{k}/{s}/{metric}"
        total = Counter()
        price = 9 if metric == "equal" else 3
        for t in seats:
            name = t["identity"], t["variant"]
            if name == REF:
                continue
            values = []
            for member in (name, REF):
                q = old[m, *member, 0, k]
                side = runs[m, *member, 0, k, s]
                before = int(q[metric])
                top = before + side["n"] * price
                denom = 48 * int(q["n"])
                values.extend(
                    [
                        (F(before, denom), F(top, denom)),
                        (F(before + side["safe"] * price, denom), F(top, denom)),
                    ]
                )
            u = ledger.flow(scope, *name, t["role"], metric, "Ref", values, lambda v: v)
            total[u["known"]] += 1
            if u["known"] != "same":
                shifts.append(u)
        history.append(dict(scope=scope, n=569, **{k: total[k] for k in ledger.LABELS}))
    return decision, {"roof": rows, "changes": shifts, "history": history}


def publish(path, out):
    require(
        not out.exists()
        and not any(f.resolve().is_relative_to(ROOT.resolve()) for f in (path, out)),
        "external results",
    )
    m = meta()
    flag, groups = tables(path)
    m.update(flag)
    out.mkdir()
    m["tables"] = [save(out, k, v, compress=k != "history") for k, v in groups.items()]
    (out / "evidence.json").write_bytes(encode(m))
    print(flag, [(k, len(v)) for k, v in groups.items()])


def verify():
    found = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables_ = found.pop("tables")
    primary = found.pop("primary")
    faults = found.pop("quarantined")
    require(
        found == meta()
        and primary == ("alternating" if faults else "square")
        and set(faults) <= {"square"}
        and [k for k, _, _ in tables_]
        == ["roof.csv.gz", "changes.csv.gz", "history.csv"],
        "unrecognized conditions",
    )
    for k, n, h in tables_:
        require(
            n and len(data(PUBLIC / k)) == n and sha((PUBLIC / k).read_bytes()) == h,
            "incorrect replay",
        )
    return primary


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(verify())
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        sim.run(people, volume, doses, work, int(sys.argv[6]))
        perform(volume, work, work / "starts", work / "returns")
        publish(work / "returns", out)
