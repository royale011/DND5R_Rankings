"""Rejudge the sealed 4D openings and compare actual, replayed and strict exits."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from . import grid_policy as grid
from . import pursuit_report as parent
from . import pursuit_score as former
from . import shelter_audit as audit
from . import shelter_bow as bow
from . import shelter_breach as hit
from . import shelter_column as pillar
from . import shelter_draws as dice
from . import shelter_identity as intel
from . import shelter_outer as outer
from . import shelter_score as score
from . import shelter_style as style
from . import shelter_tables as tables
from . import shelter_trials as group
from .burden_report import compact
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = parent.PUBLIC.parent / "shelter-20261218"
SERIES = {
    "group": group,
    "outer": outer,
    "strike": hit,
    "shop": hit,
    "style": style,
    "bow": bow,
    "identity": intel,
}


def programs():
    return {
        p.name: sha(p.read_bytes())
        for p in HERE.glob("shelter_*")
        if p.suffix in (".py", ".inc", ".mjs")
    }


def pins():
    old = (parent.PUBLIC / "summary.json").read_bytes()
    v = json.loads(old)
    require(
        v["sources"] == parent.pins()
        and v["programs"] == parent.programs()
        and not v["rankEligible"],
        "changed parent",
    )
    read = group.prior.field.burden_sheets.read
    paths = {
        "spells/spells-xphb.json": ("spell", (79, 99, 125, 179, 225, 350, 373, 384)),
        "class/class-fighter.json": ("classFeature", (23, 25, 26, 30, 38, 45)),
        "class/class-barbarian.json": ("classFeature", (25, 29, 34, 40, 44, 46, 48)),
        "class/class-paladin.json": ("classFeature", (33, 35, 40)),
        "variantrules.json": ("variantrule", (14, 19, 38, 47, 161, 180)),
        "items-base.json": (
            "baseitem",
            (*[spec[0] for spec in hit.GEAR.values()], 157, 179, 115, 177, 7),
        ),
        "actions.json": ("action", (2, 11)),
        "feats.json": ("feat", (22, 95, 298)),
    }
    cfg = {}
    for f, (tag, indices) in paths.items():
        rows = read(f)[tag]
        for n in indices:
            require(rows[n]["source"] == "XPHB", "changed rule edition")
            cfg[f + "#/" + tag + "/" + str(n)] = digest(rows[n])
    mod = read("class/class-barbarian.json")["class"][1]["classTableGroups"][0]
    require(mod["rows"][16][1]["value"] == 4, "rage damage")
    return {
        "old": sha(old),
        "rules": cfg,
        "rage": digest(mod),
        "bow": digest([read("items-base.json")["itemProperty"][k] for k in (3, 12)]),
        "light": digest(read("items-base.json")["itemProperty"][14]),
        "masteries": digest(
            [read("items-base.json")["itemMastery"][k] for k in (2, 7)]
        ),
        "gear": parent.pins()["parent"],
    }


def schedule(stage):
    return list(hit.purchases() if stage == "shop" else SERIES[stage].schedule())


def sample(stage, k):
    rows = SERIES[stage].sample(*k)
    if stage == "shop":
        return [{**r, "shopping": "rapier"} for r in rows]
    return rows


def jobs(w):
    return [(s, k) for s in SERIES for k in schedule(s) if k[0] == w]


def index(stage, metadata):
    parts = schedule(stage)
    require(
        not metadata["pilot"]
        and metadata["rankEligible"] is False
        and set(metadata["versions"])
        == {k[2] if stage == "style" else k[0] for k in parts}
        and [z[0] for z in metadata["records"]] == ["-".join(k) for k in parts]
        and all(
            len(s) == 64 for s in [metadata["driver"], *metadata["versions"].values()]
        ),
        "unbound trial",
    )
    return dict(metadata["records"])


def sealed(who, source):
    f = who + ".json.gz"
    raw = (parent.PUBLIC / f).read_bytes()
    require(source["files"][f] == sha(raw), "stale inputs")
    controls = {}
    for (_, key), batch in zip(
        parent.cases(who), json.loads(gzip.decompress(raw)), strict=True
    ):
        for r in batch:
            k = (*key[1:], r["q"]["grid"], r["q"]["seed"])
            require(
                k not in controls and not r["rankEligible"],
                "duplicate historical entry",
            )
            controls[k] = r
    return controls


def money(b):
    # The old volley already charged both reactions on the native actors.
    # Recreate the inventory just before the live fight, then verify the
    # subsequent spells from the very same slots.
    if "response" not in b["prefix"]:
        return parent.audit.expenses(b)
    parent.audit.expenses({**b, "before": b["begin"], "prepaid": []})


def replay(stage, b, old, shared):
    if stage == "identity":
        intel.audit(old, b)
    elif stage == "group":
        audit.branch(old, b)
        parent.audit.clock(b)
        parent.audit.expenses(b)
    elif stage == "outer":
        audit.origin(old, b)
        if "goal" in b:
            parent.audit.clock(b)
            money(b)
    else:
        require(
            stage in ("strike", "shop", "style", "bow")
            and b["before"] == old["before"]
            and b["begin"] == old["begin"]
            and pillar.same_entrance(b, old),
            "changed party or cost",
        )
        pillar.audit(b, shared)


def compare_ruler(stage, b):
    if stage == "identity":
        intel.geometry(b)
    elif stage == "group":
        audit.membership(b)
    elif stage == "outer":
        audit.aperture(b)
    elif stage == "base":
        parent.audit.geometry(b["q"]["grid"], None, b)
    else:
        pillar.range_check(b)


def pricing(who, controls, arcs, batches, waiting, checks, draws, stats, swings):
    rows = {}
    options = {}
    for (stage, k), batch in zip(arcs, batches, strict=True):
        name = "-".join(k)
        require(
            digest(batch) == waiting[stage].pop(name)
            and sample(stage, k) == [b["q"] for b in batch],
            "altered panel",
        )
        for b in batch:
            q = b["q"]
            seed = q["seed"]
            mode = q["grid"]
            _, g, m, c = k
            key = stage, *k, mode, seed
            require(not b["rankEligible"] and key not in rows, "repeated trail")
            base = (g, m, c, mode, seed)
            if stage in ("strike", "shop", "style", "identity", "bow"):
                base = g, "linked", "west", mode, seed
            if stage == "outer" and (m == "linked" or c == "evade"):
                base = g, "pair", "clash", mode, seed
            replay(stage, b, controls[base], swings)
            if stage == "group":
                options[base] = b
            if "goal" in b:
                parent.audit.common(b, draws, stats)
            inspect(checks, key, b)
            rows[key] = tables.row(b)
    for base, b in controls.items():
        g, m, c, mode, seed = base
        key = ("base", who, g, m, c, mode, seed)
        inspect(checks, key, b)
        require(
            bool(score.final_cast(b)) == former.before_contact(b),
            "lost old certificate",
        )
        if "goal" in b:
            parent.audit.common(b, draws, stats)
        rows[key] = tables.row(b, options.get(base))
    return rows


def inspect(checks, key, b):
    stage, who, g, m, c, mode, seed = key
    tag = "/".join((stage, who, g, m, c, str(seed)))
    require(tag not in checks[mode], "duplicate input")
    error = None
    try:
        compare_ruler(stage, b)
    except grid.RangeConflict as e:
        error = str(e)
    checks[mode][tag] = error


def run(out=PUBLIC, root=None):
    build = root is not None
    if build:
        require(
            not out.exists()
            and not out.resolve().is_relative_to(ROOT)
            and not root.resolve().is_relative_to(ROOT),
            "external only",
        )
        out.mkdir(parents=True)
    else:
        old = json.loads((out / "summary.json").read_bytes())
        require(
            old["programs"] == programs()
            and old["sources"] == pins()
            and old["rankEligible"] is False,
            "inputs changed",
        )
    paths = {}

    def put(name, b):
        if build:
            write(out / name, b)
        else:
            require(b == (out / name).read_bytes(), "modified " + name)
        paths[name] = sha(b)

    source = json.loads((parent.PUBLIC / "summary.json").read_bytes())
    manifest = (
        {s: json.loads((root / s / "complete.json").read_bytes()) for s in SERIES}
        if build
        else json.loads((out / "manifest.json").read_bytes())
    )
    put("manifest.json", encode(manifest))
    waiting = {s: index(s, manifest[s]) for s in SERIES}
    entries = {}
    checks = {m: {} for m in grid.MODES}
    draws = {}
    swings = {}
    stats = Counter()
    for w in group.SUBJECTS:
        controls = sealed(w, source)
        name = w + ".json.gz"
        arcs = jobs(w)
        if build:
            groups = [
                parent.old.read_lines(root / s / ("-".join(k) + ".jsonl"))
                for s, k in arcs
            ]
            put(name, compact(groups))
        else:
            raw = (out / name).read_bytes()
            require(old["files"][name] == sha(raw), "corrupt branch archive")
            paths[name] = sha(raw)
            groups = json.loads(gzip.decompress(raw))
        entries.update(
            pricing(w, controls, arcs, groups, waiting, checks, draws, stats, swings)
        )
        print(w, len(entries), flush=True)
        del controls, groups
    require(not any(waiting.values()), "unread job")
    decision = grid.choose(checks, lambda mode, k, e: grid.consistent(e is None, e))
    admitted = parent.accepted(entries, decision)
    for name, value in tables.summarize(admitted).items():
        put(name, value)
    put("thresholds.csv", pillar.odds())
    put("independent.csv", dice.check())
    groups = Counter()
    for k, (masks, late, choice, c) in admitted.items():
        groups[k[0]] += 1
        if late:
            groups[k[0] + "/" + late] += 1
        if choice:
            groups["alternative/" + choice] += 1
        if not c["full"]:
            groups[k[0] + "/partial"] += 1
    result = {
        "rankEligible": False,
        "complete": False,
        "ruling": decision,
        "files": paths,
        "groups": groups,
        "draws": stats,
        "weaponRolls": len(swings),
        "programs": programs(),
        "sources": pins(),
    }
    if build:
        write(out / "summary.json", encode(result))
    else:
        require(
            result == old
            and {f.name for f in out.iterdir()} == {"summary.json", *paths},
            "wrong seal",
        )
    print(decision, dict(groups))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=PUBLIC)
    p.add_argument("--root", type=Path)
    z = p.parse_args()
    run(z.out, z.root)
