"""Record actual same-seed changes. A changed open result is not a paired victory."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import field_window as field
from .chain_catalog import read, require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, encode, verify_bundle
from .veor_results import total

HERE = Path(__file__).parent
OUTCOMES = ["ties", "draws", "changed", "state", "goal", "definite", "open", "contact", "stand"]
BINS = [
    "offered",
    "answered",
    "pushed",
    "refusedWin",
    "noWin",
    "open",
    "lost",
    "hostageDead",
    "deadParty",
    "noYeemik",
    "available",
    "offeredBefore",
    "answeredBefore",
    "woke",
]
SCRIPT = (
    "field_edition_choices.py",
    "field_picker.mjs",
    "field_compare.mjs",
    "field_window.py",
    "target_draw.mjs",
    "outpost_gate.mjs",
    "den_checkpoint.mjs",
    "den_check.py",
    "field_records.py",
)


def episode(site, q, x):
    require(x["q"] == q, "different sample")
    before = x["old"]
    after = x["result"]
    first = 0
    seen = set()
    for e in x["rolls"]:
        pool = e["candidates"]
        address = e["address"]
        mark = (*address, *pool)
        require(
            len(pool) > 1 and pool == sorted(set(pool)) and address[0] == site and mark not in seen,
            "unstable tie",
        )
        seen.add(mark)
        d = roll(q["seed"], len(pool), "target-tie", *address)
        require(
            e["die"] == d and e["target"] == pool[d - 1] and e["first"] in pool,
            "wrong roll or unreachable target",
        )
        first += int(e["first"] != e["target"])
    # 2E also chooses its approach using actual distance rather than
    # the first intruder. A unique nearer target can be a real change.
    if site != "2E" and not seen:
        require(before == after, "different result without equal priorities")
    diffs = [(a, b) for a, b in zip(before["goal"], after["goal"], strict=True) if a != b]
    certain = any(None not in pair for pair in diffs)
    uncertain = any(None in pair for pair in diffs)
    if site == "3B":
        for action in (before, after):
            require(all(fee > 0 and cost == 3 for _, fee, cost in action["extra"]), "unpaid stand")
        if q["seed"] == 111734004:
            require(all(["Warlock", 12, 3] in a["extra"] for a in (before, after)), "missed prone traveler")
    return {
        "site": site,
        "variant": str(q["level"]) if "level" in q else "contact" if q.get("stress") else "current",
        "part": "a" if q["seed"] < 113000000 else "b",
        "seed": q["seed"],
        "ties": int(bool(seen)),
        "draws": len(seen),
        "changed": int(before != after),
        "state": int(before["party"] != after["party"]),
        "contact": int(before["extra"] != after["extra"]),
        "goal": int(bool(diffs)),
        "definite": int(certain),
        "open": int(uncertain),
        "stand": len(after["extra"]) if site == "3B" else 0,
        "prior": encode(before["goal"]).decode(),
        "now": encode(after["goal"]).decode(),
        "otherThanFirst": first,
        "trace": digest(x),
    }


def den(a, x):
    q = a["q"]
    t = a["a"]
    y = a["b"]
    require(
        q == x["q"]
        and a["rolls"] == x["rolls"]
        and t["final"] == x["result"]["party"]
        and t["guide"] == x["result"]["goal"][1]
        and not t["rankEligible"]
        and not y["rankEligible"],
        "wrong encounter",
    )
    response = t["answer"] is not None
    require(
        t["prefix"] == y["prefix"] and t["answer"] == y["answer"] and t["turnStart"] == y["turnStart"],
        "late comparison",
    )
    if response:
        require(
            t["decision"] == "refuse-parley"
            and y["decision"] == "parley-unbound"
            and y["guide"] is None
            and y["pushed"] is None
            and t["threat"] <= t["answer"]
            and any(hp > 0 for hp, *_ in y["answerState"]),
            "no opportunity",
        )
    else:
        require(t == y, "unearned parley")
    if t["unknown"]:
        require(
            t["lost"]
            and t["enemies"]
            and not any(z[0] for z in t["end"])
            and all("Post-defeat H6 custody" in reason for reason in t["reason"]),
            "different unresolved branch",
        )
    lost = t["lost"]
    absent = lost and t["hostageDead"]
    wiped = lost and not absent and all(v[1] for v in t["end"])
    live = lost and not absent and not wiped
    available = live and t["ye"]
    return {
        "level": q["level"],
        "seed": q["seed"],
        "part": "a" if q["seed"] < 113000000 else "b",
        "offered": int(t["threat"] is not None),
        "answered": int(response),
        "pushed": int(t["pushed"] is not None),
        "refusedWin": int(t["guide"] is True),
        "noWin": int(t["guide"] is False),
        "open": int(t["unknown"]),
        "lost": int(lost),
        "hostageDead": int(absent),
        "deadParty": int(wiped),
        "noYeemik": int(live and not t["ye"]),
        "available": int(available),
        "offeredBefore": int(available and t["threat"] is not None),
        "answeredBefore": int(available and response),
        "woke": int(lost and any(z[0] for z in t["final"])),
        "replyInOpen": int(t["unknown"] and response),
        "threatAt": t["threat"],
        "replyAt": t["answer"],
        "end": t["last"],
        "recovered": int(y["recovered"]),
        "speaker": y["speaker"] or "",
        "aloneAfterSave": int(response and not any(z[0] for z in y["turnStart"])),
        "presentAtReply": sum(z[0] > 0 for z in y["answerState"]) if response else None,
        "prefix": t["prefix"] or "",
        "witness": digest(a),
    }


def build(work, dest):
    require(not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (work, dest)), "external only")
    batch = []
    meta = {
        "rankEligible": False,
        "code": {name: sha((HERE / name).read_bytes()) for name in SCRIPT},
        "programs": {},
    }
    for site, (name, _) in field.sites.CONFIG.items():
        sample = load(work, site)
        if site != "3B":
            require(sample["parent"] == field.sites.PINS[name], "changed baseline")
        for p in ("program", "parent"):
            h = sample[p]
            verify_bundle(work / name / h, h)
        meta["programs"][site] = [field.sites.PINS[name], sample["parent"], sample["program"], digest(sample)]
        batch.extend(episode(site, q, x) for q, x in zip(field.cases(site), sample["rows"], strict=True))
    den_cases = [den(a, x) for a, x in zip(load(work, "hostage"), load(work, "1A")["rows"], strict=True)]
    data = "adventure/adventure-pabtso.json"
    meta["book"] = {
        p: digest(read(data, p))
        for p in (
            "/adventureData/0/data/1/entries/6/entries/4/entries/8",
            "/adventureData/0/data/1/entries/7/entries/4/entries/7",
        )
    }
    totals = total(batch, ["site"], OUTCOMES)
    cases = total(batch, ["site", "variant"], OUTCOMES)
    shelter = total(den_cases, ["level"], BINS + ["replyInOpen", "recovered", "aloneAfterSave"])
    dest.mkdir()
    meta["records"] = len(batch)
    meta["tables"] = [
        save(dest, "fields", batch, compress=True),
        save(dest, "comparison", totals),
        save(dest, "variants", cases),
        save(dest, "negotiation", den_cases),
        save(dest, "den", shelter),
    ]
    (dest / "fields.json").write_bytes(encode(meta) + b"\n")
    print(meta["records"], digest(meta))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
