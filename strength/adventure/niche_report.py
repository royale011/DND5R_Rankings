"""Rebuild and authenticate the H8 study. Never write a ranked outcome."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_report, grid_policy
from . import niche_access as actors
from . import niche_contact as watch
from . import niche_patrol as wolf
from . import niche_play as play
from . import niche_role as role
from . import niche_second as order
from . import niche_tables as tables
from . import turn_population_report as parent
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/niche-20261223"
SCHEMA = "chimney-scout-v1"
LARGE = {
    "cases",
    "receipts",
    "contacts",
    "starts",
    "interrupted",
    "sequence",
    "observations",
}
BASIC = {
    "totals",
    "net",
    "history",
    "attempts",
    "order",
    "roster",
    "materials",
    "actives",
}
SHEETS = LARGE | BASIC
STAGES = order.STAGES


def pins():
    doc = "adventure/adventure-pabtso.json"
    path = "/adventureData/0/data/1/entries/7/entries/"
    entries = [
        (doc, path + "3"),
        *((doc, path + "4/entries/" + str(k)) for k in (3, 4, 7, 8, 9)),
        *(("bestiary/bestiary-mm.json", f"/monster/{n}") for n in (68, 196, 425)),
        ("races.json", "/race/94"),
        ("spells/spells-xphb.json", "/spell/135"),
        ("spells/spells-xphb.json", "/spell/209"),
        ("actions.json", "/action/23"),
        ("actions.json", "/action/37"),
        ("conditionsdiseases.json", "/condition/15"),
        ("senses.json", "/sense/3"),
        *(
            ("variantrules.json", f"/variantrule/{j}")
            for j in (32, 49, 55, 122, 136, 144, 166)
        ),
    ]
    return {k + "#" + p: digest(read(k, p)) for k, p in entries}


def files():
    paths = sorted(
        p for p in HERE.glob("niche_*") if p.suffix in (".mjs", ".py", ".inc")
    )
    paths.extend(
        [
            parent.PUBLIC / "evidence.json",
            HERE / "departure/salsvault.py",
            HERE / "departure/familiar_departure.mjs",
            HERE / "grid_policy.py",
            HERE / "cordon_grants.py",
            HERE / "crag_terms.mjs",
            HERE / "shaft_rules.mjs",
            HERE / "replay_csv.py",
        ]
    )
    return {str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in paths}


def file(k):
    require(k in SHEETS, "unknown table")
    return k + (".csv.gz" if k in LARGE else ".csv")


def rows(k, folder=PUBLIC):
    return captive_report.data(folder / file(k))


def entrants(source):
    sample = play.panel()
    index = play.prior.selected()
    expanded = play.extras()
    result = []
    for label, _, _, entries in play.prior.original(source):
        for key, original in entries.items():
            t = index[key]
            a = play.anchor(original)
            result.append(
                {
                    "leaf": key,
                    "level": t["level"],
                    "grid": t["grid"],
                    "seed": t["seed"],
                    "side": t["side"],
                    "face": t["face"],
                    "eligible": int(bool(a)),
                    "shielded": int(bool(a and a["shade"])),
                    "rotate": int(role.eligible(original) and int(t["seed"]) in sample),
                    "extra": int(key in expanded),
                    "base": label,
                    "head": a["head"] if a else "",
                }
            )
    require(
        len(result) == len(index) == len({t["leaf"] for t in result}),
        "missing approach",
    )
    return result


def rebuild(cases, receipts, weights, interrupted):
    entry = {x["leaf"]: int(x["shielded"]) for x in cases if int(x["eligible"])}
    rotated = {x["leaf"] for x in cases if int(x["rotate"])}
    possible = {
        s: {x["leaf"] for x in weights if x["group"] == s} for s in ("sample", "roles")
    }
    require(
        len(entry) == 1952
        and sum(entry.values()) == 1885
        and len(rotated) == 529
        and sum(int(x["extra"]) for x in cases) == 79,
        "wrong sample",
    )
    out = tables.reduce(receipts, entry, rotated, possible)
    out["order"] = watch.group(interrupted)
    orderTable = {
        (x["study"], str(x["level"]), x["grid"], x["side"], x["trigger"]): x
        for x in out["order"]
    }
    for x in out["totals"]:
        if x["part"] != "all":
            continue
        plan = x["plan"]
        if plan.split("/")[-1] not in (
            "embers-regular",
            "listen-first",
        ) or plan.startswith("more/"):
            continue
        about = {
            "": "base" if x["scope"] == "whole" else "subset",
            "lead": "roles",
            "wolf": "wolf",
            "wolf/lead": "wolf-roles",
        }[plan.rpartition("/")[0]]
        t = orderTable.get(
            (
                about,
                str(x["level"]),
                x["grid"],
                x["side"],
                "selective" if plan.endswith("listen-first") else "always",
            ),
            Counter(),
        )
        if about in ("base", "subset"):
            require(x["detected"] == t["n"], "unmatched contacts")
        # An unaffected role or guard condition reuses its on-record
        # counterpart, so its raw discovery subset is deliberately narrower.
    return out


def ruler(names, prior):
    checks = []
    require(set(names) == set(STAGES), "missing stage")
    for state in names.values():
        require(
            state["geometry"] and state["geometry"].keys() == state["blocks"].keys(),
            "unaudited phase",
        )
        checks.extend(state["geometry"].values())
    for v in checks:
        if set(v["quarantined"]) - {"square"}:
            raise grid_policy.RangeConflict("unusable comparison")
        require(
            v["primary"] == ("alternating" if v["quarantined"] else "square"),
            "mixed geometry",
        )
    return (
        "alternating"
        if any(x["primary"] == "alternating" for x in [prior, *checks])
        else "square"
    )


def verified(folder=PUBLIC):
    old = parent.verified()
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["files"] == files()
        and h["rules"] == pins()
        and h["schema"] == SCHEMA
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["primary"] == ruler(h["proof"], old),
        "different H8 edition",
    )
    names = {file(k): k for k in SHEETS}
    sizes = {
        "cases": 4504,
        "roster": 16,
        "materials": 18,
        "actives": 454,
        "sequence": 537,
        "interrupted": 1692,
        "starts": 62464,
        "receipts": 11518,
    }
    require(
        len(h["tables"]) == len(names) and set(names) == {t[0] for t in h["tables"]},
        "different table list",
    )
    for name, n, stamp in h["tables"]:
        k = names[name]
        require(
            len(rows(k, folder)) == n == sizes.get(k, n) > 0
            and sha((folder / name).read_bytes()) == stamp,
            "stale " + name,
        )
    require(
        h["sample"] == sorted(play.panel())
        and h["counts"]
        == {"sample": 435, "repeat": 1450, "roles": 529, "extra": 79, "guard": 454},
        "different population",
    )
    return h


def emit(source, root, out):
    require(
        not any(
            t.resolve().is_relative_to(ROOT.resolve()) for t in (source, root, out)
        ),
        "external only",
    )
    prev = parent.verified()
    parent.SCOUT.verified()
    h = {
        "schema": SCHEMA,
        "rankEligible": False,
        "scoresWritten": False,
        "sample": sorted(play.panel()),
        "files": files(),
        "rules": pins(),
        "proof": {},
        "counts": {},
    }
    data = {"receipts": [], "observations": []}
    for stage in STAGES:
        packet = load(root, "inspected-" + stage)
        h["proof"][stage] = packet["meta"]
        h["counts"][stage] = sum(v[0] for v in packet["meta"]["blocks"].values())
        data["receipts"].extend(t | {"stage": stage} for t in packet["rows"])
        data["observations"].extend(
            {
                "stage": stage,
                "leaf": t["leaf"],
                "plan": t["key"],
                "witness": json.dumps(
                    {k: v for k, v in t.items() if k not in ("key", "leaf")},
                    sort_keys=True,
                    separators=(",", ":"),
                ),
            }
            for t in packet["views"]
        )
    h["primary"] = ruler(h["proof"], prev)
    data["actives"] = [
        {"group": g, "leaf": k}
        for g in ("sample", "roles")
        for k in sorted(wolf.targets(root, g))
    ]
    data["sequence"] = [
        {"group": g, "leaf": k, "program": v, "original": a, "reordered": b}
        for g, k, v, a, b in order.verify(root)
    ]
    print("verified paid order", len(data["sequence"]), flush=True)
    data["cases"] = entrants(source)
    data["interrupted"] = watch.contacts(root)
    print("verified physical contacts", len(data["interrupted"]), flush=True)
    data["roster"], data["materials"] = actors.observed(source)
    data.update(
        rebuild(*(data[k] for k in ("cases", "receipts", "actives", "interrupted")))
    )
    require(data.keys() == SHEETS, "table mismatch")
    out.mkdir(parents=True, exist_ok=True)
    h["tables"] = [
        save(out, k, v, compress=k in LARGE) for k, v in sorted(data.items())
    ]
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    verified(out)
    print(h["primary"], h["counts"], len(h["tables"]), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
