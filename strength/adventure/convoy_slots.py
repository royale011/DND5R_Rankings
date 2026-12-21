"""Resource diagnostics for fixed drivers. This cannot tune the dispatcher or reassign anyone."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import convoy_audit as audit
from . import convoy_inputs as info
from . import convoy_report as report
from . import convoy_reserve as exp
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest


def detail(x, group, source):
    p = x["q"]
    role = p["driver"]
    nominal = 0 if role == "warlock" else 2
    contact = next((r for r in x["log"] if r["type"] == "contact"), None)
    hp, dead, _, slots = contact["group"][nominal][:4] if contact else (None, None, None, None)
    charges = Counter(r[2] for r in x["pays"])
    spells = Counter(t[2] for t in x["combat"] if t[0] == "h6")
    skipped = x["checkpoint"].get("heldSlots", [])
    require(
        all(t["room"] == "h6" and t["name"] == "wizard" and sum(t["slots"]) == 1 for t in skipped),
        "unobserved reserve",
    )
    require(
        not charges["Magic Missile"] if role == "wizard" else not charges["Armor of Agathys"], "remote spell"
    )
    return {
        "source": source,
        "level": p["level"],
        "grid": p["grid"],
        "seed": p["seed"],
        "mode": group,
        "driver": role,
        "caster": info.PEOPLE[nominal],
        "reached": int(bool(contact)),
        "charged": int(bool(contact and not dead and hp > 0 and sum(slots) > 0)),
        "empty": int(bool(contact and not dead and not sum(slots))),
        "deadAtDoor": int(bool(contact and dead)),
        "held": int(bool(skipped)),
        "skips": len(skipped),
        "firstMissile": spells["Magic Missile"],
        "innerMissile": charges["Magic Missile"],
        "armor": charges["Armor of Agathys"],
        "cargo": int(x["goals"][0] is True),
        "escort": int(x["delivered"]),
        "open": int(
            x["goals"][1] is None and not x["guide"]["dead"] and any(not q[2] for q in x["remaining"])
        ),
        "dead": sum(q[2] for q in x["remaining"]),
        "safe": sum(
            q[1] == "village" and not member[2] for q, member in zip(x["final"], x["remaining"], strict=True)
        ),
        "execution": digest(x),
    }


def totals(rows):
    groups = {}
    for r in rows:
        key = r["source"], r["level"], r["grid"], r["mode"]
        c = groups.setdefault(key, Counter())
        c["n"] += 1
        for f in (
            "reached",
            "charged",
            "empty",
            "deadAtDoor",
            "held",
            "skips",
            "firstMissile",
            "innerMissile",
            "armor",
            "cargo",
            "escort",
            "open",
            "dead",
            "safe",
        ):
            c[f] += r[f]
    labels = ("source", "level", "grid", "mode")
    return [{**dict(zip(labels, k, strict=True)), **c} for k, c in sorted(groups.items())]


def publish(src, keep, old, new, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    meta = report.public(out)
    root = src / "programs" / meta["programs"]["main"]
    path = exp.build(keep / "programs", root)
    require(load(keep, "links") == {"main": path.name}, "wrong experiment")
    changes = []
    masks = {}
    runs = {}
    for part, lv in product(info.BLOCKS, (1, 2)):
        key = f"{part}-{lv}-warlock-full"
        first = load(src, key)
        second = load(keep, key)
        alt = key.replace("warlock", "wizard")
        mage = load(src, alt)
        for k, t in ((key, first), (alt, mage)):
            require(meta["raw"][k] == [len(t), digest(t)], "control drift")
        runs[key] = [len(second), digest(second)]
        roster = info.sheet(old / "clock", lv, "full")
        obs = info.observations(old, new, part, "full")
        group = {mode: {} for mode in info.MODES}
        for x, y, z in zip(first, second, mage, strict=True):
            require(
                x["q"] == y["q"]
                and info.a.addr(y) == info.a.addr(z)
                and x["checkpoint"].get("arrival") == y["checkpoint"].get("arrival")
                and x["checkpoint"].get("entered") == y["checkpoint"].get("entered")
                and x["haul"]["received"] == y["haul"]["received"],
                "changed earlier expense",
            )
            if "heldSlots" not in y["checkpoint"]:
                require(x == y, "changed without trigger")
            addr = info.a.addr(y)
            audit.inspect(y, "full", obs[addr], roster)
            group[addr[2]][addr[:2]] = y
            for label, r in (("ordinary", x), ("save", y), ("pact", z)):
                changes.append(detail(r, label, part))
        masks[key] = info.j.grid.choose(group, info.a.audit.geometry)
        print(key, len(second), flush=True)
    summary = totals(changes)
    doc = {
        "rankEligible": False,
        "raw": runs,
        "controller": path.name,
        "geometry": masks,
        "primary": info.j.parent.prior.primary(meta, masks),
        "inputs": basis(out),
        "files": [save(out, "spell-use", changes, compress=True), save(out, "spell-check", summary)],
    }
    (out / "spells.json").write_text(json.dumps(doc, sort_keys=True, indent=2) + "\n")
    public(out)


def basis(out):
    return {p.name: sha(p.read_bytes()) for p in (Path(__file__), Path(exp.__file__), out / "evidence.json")}


def public(out=report.PUBLIC):
    doc = json.loads((out / "spells.json").read_bytes())
    require(
        doc["rankEligible"] is False
        and basis(out) == doc["inputs"]
        and len(doc["geometry"]) == 4
        and doc["primary"] == info.j.parent.prior.primary(report.public(out), doc["geometry"])
        and [(f, n) for f, n, _ in doc["files"]] == [("spell-use.csv.gz", 6144), ("spell-check.csv", 24)],
        "invalid spell witness",
    )
    for f, n, h in doc["files"]:
        require(sha((out / f).read_bytes()) == h and len(report.read(out / f)) == n, "wrong evidence")
    return doc


if __name__ == "__main__":
    publish(*(Path(k) for k in sys.argv[1:]))
