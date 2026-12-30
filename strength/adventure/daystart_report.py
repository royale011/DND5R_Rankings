"""Paired day histories. Never pool starting conditions or replace an unresolved trip by a failure."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import cordon_report as old
from . import daystart_audit as audit
from . import daystart_care as care
from . import daystart_prayer as prayer
from . import daystart_scope as scope
from . import daystart_trials as trial
from . import grid_policy as grid
from .chain_catalog import read, require
from .chapter_trials import save
from .cordon_tables import mask, sample
from .live_pilot import sha
from .margin_review import LABELS, classify
from .outpost_score import bounds
from .shelter_score import direct
from .sortie_results import rows
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PUBLIC = old.PUBLIC.parent / "daystart-20261220"
PINS = HERE / "daystart_sources.json"
LARGE = {"openings", "decisions"}
TABLES = LARGE | {"overview", "paired", "changes", "history", "schedule", "cave", "rest", "aid"}
GROUPS = ("Cleric", "Ref")
CASES = ("before", *trial.CASES, *prayer.CASES)
# Only these declared contrasts are interpreted. Do not pool conditions.
LINKS = [
    ("before", "march"),
    ("before", "rest"),
    ("march", "rest"),
    ("quiet", "calm"),
    *(("march", k) for k in ("early", "rope", "hold", "fire", "boon", "divine", "notes", "camp", "quiet")),
    ("rest", "calm"),
    ("march", "prayer"),
    ("rest", "prayer"),
    ("quiet", "prayer-quiet"),
    ("calm", "prayer-quiet"),
]
STEPS = ("pillar", "exit", "mage")
METRICS = (*STEPS, "score", "entered", "dead", "upright")


def code():
    return {
        p.name: sha(p.read_bytes())
        for p in sorted(HERE.glob("daystart*"))
        if p.suffix in (".py", ".mjs", ".inc")
    }


def verify():
    old.public()
    pins = json.loads(PINS.read_bytes())
    for f, ptr, h in pins["sources"]:
        require(digest(read(f, ptr)) == h, "changed source " + f + ptr)
    for f, h in pins["parents"].items():
        require(sha((ROOT / f).read_bytes()) == h, "changed parent " + f)
    return pins


def public(folder=PUBLIC):
    note = json.loads((folder / "audit.json").read_bytes())
    require(
        note["code"] == code()
        and note["pins"] == sha(PINS.read_bytes())
        and note["rankEligible"] is False
        and note["grid"]["primary"] in grid.MODES,
        "stale day histories",
    )
    expected = {k + (".csv.gz" if k in LARGE else ".csv") for k in TABLES}
    for f, n, h in note["tables"]:
        require(f in expected and n > 0 and sha((folder / f).read_bytes()) == h, "stale table " + f)
        expected.remove(f)
    require(not expected and len(note["files"]) == 2 * len(CASES), "partial day report")
    return note


def raw(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def opening(b, case):
    q, p = b["q"], b["prefix"]
    book = p.get("day", {})
    reach = book.get("status") == "continued" or case == "before"
    known = "goal" in b
    start = b["before"]["team"]
    last = b["goal"]["team"] if known else None
    code = mask(b) if "response" in p else direct(b)[0]
    if not reach:
        require(code == "???", "premature verdict")
    lo, hi = bounds(code)
    state = book.get("states", {}).get("at8", {})
    valid = bool(state)
    at8 = state.get("state")
    receipt = book.get("receipts", {}).get("march", {})
    pause = receipt.get("pause", {})
    prayer_cost = (book.get("muster", {}).get("prayer") or {}).get("sheets", [])
    rune = next((v for _, tag, v in book.get("steps", []) if tag == "rune"), {})
    duty = [(step, who, action, target, rank) for step, who, _, action, target, rank in b.get("orders", [])]
    pc = b.get("begin", {}).get("team")
    if known:
        require(b["initialEquipment"][0]["armorUntil"] == 28800 and b["epoch"] < 28800, "armor reset")
    return {
        "case": case,
        "team": q["who"],
        "batch": sample(q["seed"]),
        "seed": q["seed"],
        "grid": q["grid"],
        "stage": int(reach),
        "entered": int(known),
        "why": p["reason"],
        "result": code,
        "low2": lo,
        "high2": hi,
        "door": state.get("at"),
        "inner": b.get("epoch"),
        "rune": rune.get("loss", 0) if rune else None,
        "scout8": at8[3][1] if valid else None,
        "pact8": at8[2][3][4] if valid else None,
        "pactRoom": pc[2][7][4] if known else None,
        "scoutRoom": pc[3][2] if known else None,
        "hd": len(pause.get("spent", [])) + sum(len(z["spent"]) for z in prayer_cost),
        "spentRite": int(bool(p.get("muster", book.get("muster", {})).get("ritual"))),
        "oil": next((z["burn"] for _, k, z in book.get("steps", []) if k == "oil"), None),
        "contact": int(bool(receipt.get("patron"))),
        "oracle": (receipt.get("answer") or {}).get("route", ""),
        "paidHeal": sum(z["rank"] for z in receipt.get("cure", [])),
        "wish8": at8[0][3][8] if valid else None,
        "deputy8": int(at8[1][4]) if valid else None,
        "dead": sum(x[1] for x in last) if known else None,
        "upright": int(all(x[0] for x in last)) if known else None,
        "neutralized": sum(a == "dispel-pillar" and w == "warlock" for _, w, a, _, _ in duty)
        if known
        else None,
        "routePaid": sum(x[1] == "warlock" and x[4] == "Fly" for x in b.get("prepaid", b["paid"])),
        "refHP": start[1][2],
        "witness": digest(b),
    }, duty


def group(data):
    n = len(data)
    count = lambda field: sum((r[field] or 0) for r in data)
    return dict(
        n=n,
        stage=count("stage"),
        entered=count("entered"),
        **{key: sum(r["result"][i] == "Y" for r in data) for i, key in enumerate(STEPS)},
        pending=sum("?" in r["result"] for r in data),
        **{key + "Open": sum(r["result"][i] == "?" for r in data) for i, key in enumerate(STEPS)},
        low2=count("low2"),
        high2=count("high2"),
        dead=count("dead"),
        upright=count("upright"),
        dice=count("hd"),
        pactRoom=count("pactRoom"),
        pact8=count("pact8"),
        attempts=count("neutralized"),
        uses=count("spentRite"),
        contact=count("contact"),
        oracle=sum(bool(r["oracle"]) for r in data),
        noCopy=sum(r["why"] == "no-copy" for r in data),
        rejected=sum(r["why"] == "prior-day-required" for r in data),
        healing=count("paidHeal"),
        flights=count("routePaid"),
        rune=count("rune"),
        at8=count("door"),
    )


def limits(row, k):
    if k == "score":
        return row["low2"], row["high2"]
    v = row[k]
    # Confirmed outcomes, censoring and survival of the observed window
    # are separate metrics. A no-entry cannot supply a death count.
    if k in STEPS:
        return v, v + row[k + "Open"]
    if k == "entered":
        return v, v + row["n"] - row["stage"] + row["noCopy"]
    if k == "dead":
        return v, v + 4 * (row["n"] - row["entered"])
    if k == "upright":
        return v, v + (row["n"] - row["entered"])
    return v, v


def delta(a, b):
    return b[0] - a[1], b[1] - a[0]


def grouped(tables, singles):
    idx = {}
    for case in CASES:
        for mode in grid.MODES:
            for sampleName in ("all", "prior", "repeat"):
                use = []
                for who in GROUPS:
                    records = singles[case, mode, who]
                    r = group([x for x in records if sampleName == "all" or x["batch"] == sampleName])
                    require(r["n"] == (128 if sampleName == "all" else 64), "missing paired seed")
                    idx[case, mode, sampleName, who] = r
                    tables["overview"].append(dict(case=case, grid=mode, batch=sampleName, team=who, **r))
                    use.append(r)
                a, b = use
                tables["paired"].append(
                    dict(
                        case=case,
                        grid=mode,
                        batch=sampleName,
                        n=a["n"],
                        **{k: a[k] - b[k] for k in (*STEPS, "stage", "entered")},
                        low2=a["low2"] - b["high2"],
                        high2=a["high2"] - b["low2"],
                    )
                )
    for mode in grid.MODES:
        for before, after in LINKS:
            for metric in METRICS:
                labels = []
                confirmed = []
                for batch in ("prior", "repeat", "all"):
                    own, ref = (
                        delta(
                            limits(idx[before, mode, batch, who], metric),
                            limits(idx[after, mode, batch, who], metric),
                        )
                        for who in GROUPS
                    )
                    labels.append(classify(own, ref))
                    if metric in STEPS or metric == "entered":
                        increments = [
                            idx[after, mode, batch, t][metric] - idx[before, mode, batch, t][metric]
                            for t in GROUPS
                        ]
                        confirmed.append(classify(*[(v, v) for v in increments]))
                    else:
                        confirmed.append(labels[-1])
                tables["changes"].append(
                    {
                        "grid": mode,
                        "base": before,
                        "test": after,
                        "metric": metric,
                        "teamLow": own[0],
                        "teamHigh": own[1],
                        "refLow": ref[0],
                        "refHigh": ref[1],
                        "netLow": own[0] - ref[1],
                        "netHigh": own[1] - ref[0],
                        "label": labels[2],
                        "observed": confirmed[2],
                        "observedBoth": int(len(set(confirmed)) == 1),
                        "first": labels[0],
                        "repeat": labels[1],
                        "both": int(len(set(labels)) == 1),
                    }
                )
    history = tables["history"] = rows(old.PUBLIC / "history.csv")
    for cat, metrics in (
        ("completed", (*STEPS, "entered")),
        ("score", ("score",)),
        ("survival", ("dead", "upright")),
    ):
        c = Counter(v["label"] for v in tables["changes"] if v["metric"] in metrics)
        history.append(dict(scope="daystart-" + cat, n=sum(c.values()), **{key: c[key] for key in LABELS}))


def actions(tables, records):
    for mode in grid.MODES:
        for who in GROUPS:
            for base, test in LINKS:
                for (seed, a, x), (s, b, y) in zip(
                    records[base, mode, who], records[test, mode, who], strict=True
                ):
                    require(seed == s, "unpaired history")
                    if a == b:
                        continue
                    k = 0
                    while k < min(len(x), len(y)) and x[k] == y[k]:
                        k += 1

                    def fmt(t, at=k):
                        return json.dumps(t[at], separators=(",", ":")) if at < len(t) else ""

                    tables["decisions"].append(
                        {
                            "grid": mode,
                            "team": who,
                            "base": base,
                            "test": test,
                            "seed": s,
                            "previous": a,
                            "now": b,
                            "common": k,
                            "earlier": fmt(x),
                            "later": fmt(y),
                        }
                    )


def register(files, tables, paths, rawdir, baseline, case, pins):
    for who in GROUPS:
        name = f"{case}-{who}.json.gz"
        if case == "before":
            original = f"{who}-rite.json.gz"
            allrows = raw(baseline / original)
            require(
                digest(allrows) == old.public()["chamber"]["files"]["recovery1/" + original],
                "changed comparison",
            )
            data = [b for b in allrows if b["q"]["gate"] == "one"]
            expected = [{k: v for k, v in q.items() if k != "road"} for q in trial.prepare(who, "march")]
        else:
            data = raw(rawdir / name)
            expected = (prayer if case in prayer.CASES else trial).prepare(who, case)
        require([b["q"] for b in data] == expected, "wrong process or pairing")
        files[name] = digest(data)
        batches = {k: {} for k in grid.MODES}
        for b in data:
            audit.audit(b)
            if b["prefix"]["reason"] == "no-copy":
                tables["aid"].extend(care.replay(b, n) for n in (1, 3))
            p, q = b["prefix"], b["q"]
            k = q["seed"]
            book = p.get("day", {})
            batches[q["grid"]][k] = (b if p["timeline"] else None, book if "steps" in book else None)
            e, d = opening(b, case)
            tables["openings"].append(e)
            paths[case, q["grid"], who].append((k, e["result"], d))
        require(len(data) == 256 and all(len(r) == 128 for r in batches.values()), "duplicate trial")
        verdict = grid.choose(batches, audit.geometry)
        if verdict["quarantined"]:
            pins["quarantined"][case + "-" + who] = verdict["quarantined"]


def build(baseline, rawdir, fast, cave, out):
    require(
        not out.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (rawdir, fast, cave, baseline, out)),
        "external reporting folders",
    )
    pins = verify()
    verify_bundle(rawdir / pins["driver"], pins["driver"])
    verify_bundle(fast / pins["prayer"]["driver"], pins["prayer"]["driver"])
    files = {}
    tables = defaultdict(list)
    tables["schedule"] = scope.inventory()
    tables["cave"] = scope.evidence(cave)
    chosen = {"quarantined": {}}
    paths = defaultdict(list)
    for case in CASES:
        register(files, tables, paths, fast if case in prayer.CASES else rawdir, baseline, case, chosen)
        print(case, len(tables["openings"]), flush=True)
    require(files == pins["runs"] and sha(cave.read_bytes()) == pins["cave"], "unregistered full histories")
    chosen["primary"] = "alternating" if chosen["quarantined"] else "square"
    buckets = defaultdict(list)
    for e in tables["openings"]:
        buckets[e["case"], e["grid"], e["team"]].append(e)
    for mode in grid.MODES:
        for who in GROUPS:
            vec = buckets["camp", mode, who]
            for r in vec:
                dice, benefit = audit.rest(r["seed"], who)
                tables["rest"].append(
                    dict(
                        grid=mode,
                        team=who,
                        seed=r["seed"],
                        **dict(zip(audit.IDS, dice, strict=True)),
                        benefit="".join(str(int(v)) for v in benefit),
                        whole=int(all(benefit)),
                    )
                )
    grouped(tables, buckets)
    actions(tables, paths)
    opp = [r for r in tables["changes"] if r["label"].startswith("opposite")]
    note = {
        "rankEligible": False,
        "code": code(),
        "pins": sha(PINS.read_bytes()),
        "files": files,
        "grid": chosen,
        "cave": sha(cave.read_bytes()),
        "opposite": len(opp),
        "repeat": sum(r["both"] for r in opp),
    }
    require(set(tables) == TABLES, "output omission")
    out.mkdir()
    note["tables"] = [save(out, k, tables[k], compress=k in LARGE) for k in sorted(TABLES)]
    (out / "audit.json").write_bytes(trial.encode(note) + b"\n")
    public(out)
    print(chosen, note["opposite"], note["repeat"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
