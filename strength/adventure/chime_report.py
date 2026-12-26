"""Read native opening receipts. Each row has one judgment and one team."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import chime_audit as audit
from . import chime_baseline as base
from . import chime_checks as check
from . import chime_confirm as confirm
from . import chime_final_save as final
from . import chime_kas as kas
from . import chime_knock as knock
from . import chime_pressure as pressure
from . import chime_supply as supply
from .chain_catalog import read, require
from .chapter_trials import save
from .continuity_start import Chime
from .live_pilot import sha
from .validation import digest, encode

HERE = Path(__file__).parent
PIN = HERE / "chime_sources.json"
PUBLIC = ROOT / "docs/work-notes/chime-20261220"
LARGE = {"activation", "outcomes", "details", "carriers", "pairing"}
TABLES = LARGE | {"ritual", "steal", "costs", "crossing", "seeds", "clocks"}
NAMES = ("base", "pressure", "confirm", "knock", "supply", "form")
SETS = {
    "base": ["plain"],
    "pressure": list(pressure.PLANS),
    "confirm": list(pressure.PLANS),
    "knock": list(knock.PLANS),
    "supply": list(supply.SETTINGS),
    "form": list(final.MODES),
}
Q = {
    "pressure": pressure.questions,
    "confirm": confirm.questions,
    "knock": knock.questions,
    "supply": supply.questions,
    "form": final.questions,
}


def sources():
    pins = json.loads(PIN.read_bytes())
    for f, p, h in pins["sources"]:
        require(digest(read(f, p)) == h, "source changed " + f + p)
    for f, h in pins["parents"].items():
        require(sha((ROOT / f).read_bytes()) == h, "earlier address changed " + f)
    return pins


def code():
    return {
        p.name: sha(p.read_bytes())
        for p in sorted(HERE.glob("chime*"))
        if p.suffix in (".py", ".mjs", ".inc")
    }


def public(folder=PUBLIC):
    signed = json.loads((folder / "audit.json").read_bytes())
    require(
        signed["sources"] == sha(PIN.read_bytes())
        and signed["code"] == code()
        and signed["rankEligible"] is False,
        "stale assessment",
    )
    expected = {k + (".csv.gz" if k in LARGE else ".csv") for k in TABLES}
    for f, n, h in signed["tables"]:
        require(f in expected and n > 0 and sha((folder / f).read_bytes()) == h, "invalid file " + f)
        expected.remove(f)
    require(not expected, "missing evidence")
    return signed


def load(d, stem, pins):
    b = json.loads(gzip.decompress((d / (stem + ".gz")).read_bytes()))
    require(digest(b) == pins["raw"][stem], "different record " + stem)
    return b


def stage(f, k, rule, r):
    q = r["q"]
    c = r["ch"] or {}
    ops = r.get("ops", [])
    paid = Counter(x["name"] for x in ops)
    use = sum(x.get("spend", False) for x in ops)
    ready = bool(c.get("automaticFailure"))
    taken = bool(c.get("spend"))
    dead = r["alive"] == 0
    earlier = bool(c and not ready)
    closed = bool(r["won"])
    return {
        "test": f,
        "plan": k,
        "rule": rule,
        "mode": q["tableMode"],
        "enemy": q["npcPolicy"],
        "seed": q["seed"],
        "order": "".join(map(str, q["order"])),
        "entered": int(r["entered"]),
        "won": int(closed),
        "carrier": r["ch"]["id"] if c else "",
        "paid": int(bool(c)),
        "weak": int(ready),
        "tooEarly": int(earlier),
        "resisted": int(ready and taken),
        "slain": int(dead),
        "lost": int(r["stop"] == "no-acting-party"),
        "limit": int(r["stop"] == "round-budget"),
        "down": int(bool(r.get("sleep"))),
        "spell": sum(paid.values()),
        "counters": sum(x["denied"] for x in ops),
        "before": use,
        "empty": int(use == 5),
        "uses": r["uses"],
        "ray": paid["Disintegrate"],
        "bard": paid["Polymorph"],
        "form": int(any(o.get("form") for o in ops)),
        "prior": c.get("before", ""),
        "hp": r["alive"],
        "reason": r["stop"] or "completed",
        "witness": r["witness"],
    }


def chapter20(d, out, pins):
    keys = (
        "entered",
        "won",
        "paid",
        "weak",
        "tooEarly",
        "resisted",
        "slain",
        "lost",
        "limit",
        "down",
        "spell",
        "counters",
        "before",
        "empty",
        "ray",
        "bard",
        "form",
    )
    buckets = defaultdict(Counter)
    unique = defaultdict(set)
    examples = {}
    pairs = Counter()
    for f in NAMES:
        for k in SETS[f]:
            qs = base.questions() if f == "base" else Q[f](k)
            flags = base.RULES if f not in ("supply", "form") else ("strict",)
            ref = None
            for rule in flags:
                suffix = rule if f == "base" else (rule + "-" + k if len(flags) == 2 else k)
                data = load(d, f + "/" + suffix, pins)["trials"]
                require([r["q"] for r in data] == qs, "wrong expedition")
                if ref is None:
                    ref = data
                else:
                    ids = [i for i, (a, b) in enumerate(zip(ref, data, strict=True)) if a["won"] != b["won"]]
                    evidence = load(d, "boundary/" + f + "-" + k, pins) if ids else []
                    require([e["i"] for e in evidence] == ids, "unverified cast")
                    byId = {e["i"]: e for e in evidence}
                    for i, (a, b) in enumerate(zip(ref, data, strict=True)):
                        proof = byId.get(i)
                        audit.partner(a, b, proof)
                        if proof:
                            out["activation"].append(
                                {
                                    "test": f,
                                    "plan": k,
                                    "n": i,
                                    "seed": a["q"]["seed"],
                                    "at": proof["at"],
                                    "initial": proof["tx"],
                                    "costs": a["prior"],
                                    "chronology": json.dumps(proof["tail"], separators=(",", ":")),
                                    "later": int(proof["changed"]),
                                }
                            )
                            pairs["actorChanged"] += int(proof["changed"])
                        pairs["matched"] += 1
                        pairs["changed"] += int(a["won"] != b["won"])
                for r in data:
                    audit.vecna(r, rule)
                    row = stage(f, k, rule, r)
                    out["outcomes"].append(row)
                    nonce = row["seed"]
                    key = (f, k, rule, row["mode"], row["enemy"])
                    for part in (
                        "all",
                        "first" if nonce in base.SEEDS[:16] + confirm.SEEDS[:72] else "repeat",
                    ):
                        s = buckets[key + (part,)]
                        s["n"] += 1
                        for name in keys:
                            s[name] += row[name]
                        if row["won"]:
                            unique[key + (part,)].add(nonce)
                    if rule == "strict" and f in ("knock", "supply", "form"):
                        group = (nonce, row["enemy"])
                        if f == "knock" and k == "guarded":
                            examples[group] = r
                        elif f == "supply":
                            before = examples[group]
                            require(
                                before["sleep"] == r["sleep"] and before["entered"] == r["entered"],
                                "different opening physical outcome",
                            )
                            if k == "share":
                                require(before["won"] == r["won"], "payer reversal requires inspection")
                            if k == "spent":
                                require(r["ch"] is None and not r["won"], "used item twice")
                    if rule == "strict" and row["entered"]:
                        out["details"].append(
                            {
                                "test": f,
                                "plan": k,
                                "mode": row["mode"],
                                "enemy": row["enemy"],
                                "seed": nonce,
                                "order": row["order"],
                                "elapsed": r["at"],
                                "uses": r["uses"],
                                "rod": r["rod"],
                                "remaining": r["remaining"],
                                "costs": json.dumps(r["pay"], separators=(",", ":")),
                                "cast": json.dumps(r["ch"], separators=(",", ":")),
                                "sleep": json.dumps(r.get("sleep"), separators=(",", ":")),
                                "contest": json.dumps(r.get("ops", []), separators=(",", ":")),
                                "effect": r["prior"],
                                "rolls": digest(r.get("rolls", [])),
                            }
                        )
    for key, s in sorted(buckets.items()):
        f, k, rule, mode, enemy, part = key
        out["ritual"].append(
            dict(
                test=f,
                plan=k,
                rule=rule,
                mode=mode,
                enemy=enemy,
                part=part,
                n=s["n"],
                wonSeeds=len(unique[key]),
                **{field: s[field] for field in keys},
            )
        )
        out["seeds"].append(
            {
                "test": f,
                "plan": k,
                "rule": rule,
                "mode": mode,
                "enemy": enemy,
                "part": part,
                "ids": " ".join(map(str, sorted(unique[key]))),
            }
        )
    return dict(pairs)


def chapter19(d, out, pins):
    clocks = check.audit(d / "kas", d / "alt")
    require(clocks == pins["arrivals"], "earlier route changed")
    for mode, rec in enumerate(clocks["receipts"]):
        out["crossing"].append(
            {
                "bearer": kas.CARRIERS[mode],
                "primary": rec["primary"],
                "changed": int(bool(rec["quarantined"])),
                "n": 64,
            }
        )
    groups = defaultdict(Counter)
    for phase in ("direct", "capture"):
        expected = list(kas.scenarios(d / "kas", phase == "capture"))
        rows = [r for i in range(0, len(expected), 192) for r in load(d, f"kas/{phase}-{i}", pins)["rows"]]
        control = [
            r
            for i in range(0, len(expected) * 3 // 4, 192)
            for r in load(d, f"compare/{phase}-{i}", pins)["rows"]
        ]
        require(
            [v["key"] for v in expected] == [r["key"] for r in rows]
            and [v["key"] for v in expected if v["policy"] != "save"] == [r["key"] for r in control],
            "unpaired",
        )
        lookup = {r["key"]: r for r in control}
        for q, r in zip(expected, rows, strict=True):
            audit.kas(r)
            before = lookup.get(q["key"], r)
            if r["policy"] != "save":
                audit.kas(before)
            require(
                before["opening"] == r["opening"]
                and before["sealed"] == r["sealed"]
                and not before["shot"]
                and r["owner"] == q["record"]["loan"]["owner"]
                and r["seed"] == q["seed"],
                "unrelated control",
            )
            shot = r["shot"][0] if r["shot"] else None
            if r["policy"] == "signal":
                require(
                    (shot["at"] if shot else None) == before["paused"]
                    and all(before[x] == r[x] for x in ("end", "rolls", "informed"))
                    and before["magic"] == [v for v in r["magic"] if v[2] is not None],
                    "shifted by the pause",
                )
            else:
                require(shot or before["trace"] == r["trace"], "unrelated path changed")
            if shot:
                require(r["magic"] and r["policy"] != "save", "no action cost")
                c = Chime(r["owner"], None, True).spend(r["owner"], shot["at"])
                require(not c.ready(r["owner"], shot["at"] + 28800), "long rest is not dawn")
            row = {
                "phase": phase,
                "policy": r["policy"],
                "mode": r["mode"],
                "bearer": r["owner"],
                "seed": q["seed"],
                "used": int(bool(shot)),
                "exiled": int(r["learned"]),
                "heard": int(r["informed"]),
                "known": int(r["disclosed"]),
                "other": int(before["disclosed"]),
                "extra": int(r["disclosed"] and not before["disclosed"]),
                "minus": int(before["disclosed"] and not r["disclosed"]),
                "seal": int(r["sealed"]),
                "empty": int(r["remaining"] == 0),
                "left": r["remaining"],
                "prior": shot["prior"] if shot else "",
                "at": shot["at"] if shot else "",
                "hp": shot["hp"] if shot else "",
                "withChime": r["trace"],
                "control": before["trace"],
            }
            out["carriers"].append(row)
            for part in ("all", "first" if r["seed"] in kas.origin.SEEDS[:32] else "repeat"):
                s = groups[phase, r["policy"], r["mode"], r["owner"], part]
                s["n"] += 1
                for k in ("used", "exiled", "heard", "known", "other", "extra", "minus", "seal", "empty"):
                    s[k] += row[k]
            out["pairing"].append(
                {
                    "case": q["key"],
                    "control": digest(before),
                    "played": digest(r),
                    "attempts": json.dumps(r["charges"], separators=(",", ":")),
                    "chime": json.dumps(shot, separators=(",", ":")),
                    "casterCosts": json.dumps(r["magic"], separators=(",", ":")),
                }
            )
    for key, s in sorted(groups.items()):
        phase, policy, mode, owner, part = key
        out["steal"].append(dict(phase=phase, plan=policy, mode=mode, bearer=owner, part=part, **s))
    return clocks["receipts"]


def build(d, dest):
    require(
        not dest.exists() and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (d, dest)),
        "external reports only",
    )
    tables = defaultdict(list)
    pins = sources()
    summary = chapter20(d, tables, pins)
    rulers = chapter19(d, tables, pins)
    for row in tables["ritual"]:
        if row["test"] == "supply" and row["part"] == "all":
            k = row["plan"]
            rod, fresh, share = supply.SETTINGS[k]
            tables["costs"].append(
                {
                    "rod": rod,
                    "chime": fresh,
                    "priority": "Bard" if share else "Wizard",
                    "enemy": row["enemy"],
                    "entered": row["entered"],
                    "paid": row["paid"],
                    "won": row["won"],
                }
            )
    from .continuity_start import chime_panel

    tables["clocks"] = chime_panel()
    require(TABLES == set(tables), "missing evidence")
    dest.mkdir()
    note = {
        "rankEligible": False,
        "sources": sha(PIN.read_bytes()),
        "code": code(),
        "comparison": summary,
        "grid": rulers,
        "tables": [save(dest, k, tables[k], compress=k in LARGE) for k in sorted(tables)],
    }
    (dest / "audit.json").write_bytes(encode(note) + b"\n")
    public(dest)
    print(summary, [(k, len(v)) for k, v in tables.items()])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
